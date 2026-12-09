"""Packaging, provider-registry, and wheel-installed CLI regressions."""

from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import tomllib
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
FORGE = ROOT / "forge"
MODEL = ROOT / "model"


def _run(args: list[str], **kwargs) -> subprocess.CompletedProcess:
    return subprocess.run(args, text=True, capture_output=True, check=True, **kwargs)


def test_model_project_metadata_is_packaged_and_has_console_script():
    meta = tomllib.loads((MODEL / "pyproject.toml").read_text())
    assert meta["build-system"]["build-backend"] == "hatchling.build"
    assert meta["tool"]["uv"]["package"] is True
    assert meta["project"]["scripts"]["habeas-model"] == "habeas_model.cli:cli"
    assert "habeas-forge>=0.1.0" in meta["project"]["dependencies"]
    assert not any(d.startswith("torch") for d in meta["project"]["dependencies"])
    assert any(d.startswith("torch") for d in meta["project"]["optional-dependencies"]["train"])


def test_direct_research_imports_and_builtin_provider_registry():
    import habeas_model
    from habeas_model import benchmark_eval, dataset_builder
    from habeas_model.providers import create_provider, provider_names

    assert habeas_model.__version__ == "0.1.0"
    assert callable(benchmark_eval.run_eval)
    assert hasattr(dataset_builder, "Provider")
    assert {"vertex", "local-hf", "llama-cpp"}.issubset(provider_names())

    class DirectProvider:
        def complete(self, system: str, user: str, image_b64: str = "") -> str:
            return '{"verdict":"PASS","violations":[]}'

    name = "test-direct-provider"
    if name not in provider_names():
        from habeas_model.providers import register_provider
        register_provider(name, lambda **kwargs: DirectProvider())
    assert create_provider(name).complete("s", "u").startswith('{"verdict"')
    from habeas_model.providers import get_provider, register_provider
    with pytest.raises(ValueError, match="already registered"):
        register_provider(name, get_provider(name).factory)
    # Importing the registry must not import the CUDA-sized training stack.
    assert "torch" not in sys.modules
    assert "transformers" not in sys.modules


def test_model_and_forge_wheels_install_and_console_scripts_run(tmp_path):
    dist = tmp_path / "dist"
    venv = tmp_path / "venv"
    for project in (FORGE, MODEL):
        _run(["uv", "build", "--wheel", "--no-build-logs", "--out-dir", str(dist), str(project)])
    forge_wheel = next(dist.glob("habeas_forge-0.1.0-*.whl"))
    model_wheel = next(dist.glob("habeas_model-0.1.0-*.whl"))
    _run(["uv", "venv", str(venv)])
    python = venv / "bin" / "python"
    _run(["uv", "pip", "install", "--python", str(python), str(forge_wheel), str(model_wheel)])

    env = os.environ.copy()
    env.pop("PYTHONPATH", None)
    model_script = venv / "bin" / "habeas-model"
    help_run = _run([str(model_script), "--help"], env=env)
    for command in ("dataset", "baselines", "robustness", "i9-image", "train-sft"):
        assert command in help_run.stdout
    providers_run = _run([str(model_script), "providers"], env=env)
    assert "vertex" in providers_run.stdout
    assert "local-hf" in providers_run.stdout
    assert "llama-cpp" in providers_run.stdout
    import_run = _run([str(python), "-c",
                       "import habeas_forge, habeas_model; print('ok')"], env=env)
    assert import_run.stdout.strip() == "ok"

    example = _run([str(python), str(ROOT / "examples" / "minimal_extension.py")], env=env)
    row = json.loads(example.stdout)
    assert row["domain_verdict"] == "PASS"
    assert json.loads(row["provider_completion"]) == {"verdict": "PASS", "violations": []}

GPU_PACKAGES = ("torch", "unsloth", "bitsandbytes", "liger-kernel", "trl", "peft", "transformers")


def test_dev_extras_hold_no_training_stack():
    for rel in ("forge/pyproject.toml", "model/pyproject.toml"):
        dev = tomllib.loads((ROOT / rel).read_text())["project"]["optional-dependencies"].get("dev", [])
        names = [re.split(r"[<>=!~;\[ ]", d, maxsplit=1)[0] for d in dev]
        assert not [n for n in names if n in GPU_PACKAGES], rel


def test_documented_module_entry_points_answer_help():
    text = (ROOT / "docs" / "PACKAGING.md").read_text()
    section = text.split("## Explicit module entry points", 1)[1].split("```sh", 1)[1].split("```", 1)[0]
    commands = [line.split() for line in section.splitlines() if line.startswith("python -m ")]
    assert len(commands) >= 10
    env = os.environ.copy()
    env["PYTHONPATH"] = str(MODEL / "src") + os.pathsep + str(FORGE / "src")
    for cmd in commands:
        module = cmd[2]
        args = [sys.executable, "-m", module] + cmd[3:]
        # Every documented entry point is expected to import without torch; the
        # training modules lazy-import that stack inside their run functions.
        out = subprocess.run(args, cwd=ROOT, env=env, text=True, capture_output=True, check=False)
        assert out.returncode == 0, (module, out.stderr[-1000:])
