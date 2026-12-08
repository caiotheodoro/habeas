"""Packaging and wheel-installed CLI regressions for habeas-forge."""

from __future__ import annotations

import os
import subprocess
import tomllib
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
FORGE = ROOT / "forge"


def _run(args: list[str], **kwargs) -> subprocess.CompletedProcess:
    return subprocess.run(args, text=True, capture_output=True, check=True, **kwargs)


def test_forge_project_metadata_is_packaged_and_has_console_script():
    meta = tomllib.loads((FORGE / "pyproject.toml").read_text())
    assert meta["build-system"]["build-backend"] == "hatchling.build"
    assert meta["tool"]["uv"]["package"] is True
    assert meta["project"]["scripts"]["habeas-forge"] == "habeas_forge.cli:cli"


def test_direct_research_imports():
    import habeas_forge
    from habeas_forge import generate, score, verify
    from habeas_forge.domains import domain_names

    assert habeas_forge.__version__ == "0.1.0"
    assert habeas_forge.FormI9 is not None
    assert {"fixed", "randomized", "v2"}.issubset(domain_names())
    assert generate.DOMAINS == ("fixed", "randomized", "v2")
    assert callable(verify.verify)
    assert callable(score.score_predictions)


def test_forge_wheel_installs_and_console_script_runs(tmp_path):
    dist = tmp_path / "dist"
    venv = tmp_path / "venv"
    _run(["uv", "build", "--wheel", "--no-build-logs", "--out-dir", str(dist), str(FORGE)])
    wheel = next(dist.glob("habeas_forge-0.1.0-*.whl"))
    _run(["uv", "venv", str(venv)])
    python = venv / "bin" / "python"
    _run(["uv", "pip", "install", "--python", str(python), str(wheel)])

    env = os.environ.copy()
    env.pop("PYTHONPATH", None)
    script = venv / "bin" / "habeas-forge"
    help_run = _run([str(script), "--help"], env=env)
    assert "pilot" in help_run.stdout and "leakprobe" in help_run.stdout
    domains_run = _run([str(script), "domains"], env=env)
    assert "fixed" in domains_run.stdout
    assert "randomized" in domains_run.stdout
    assert "v2" in domains_run.stdout
    pilot_out = tmp_path / "pilot.jsonl"
    pilot_run = _run([str(script), "pilot", "--seed", "7600", "--n", "1",
                      "--no-render", "--out", str(pilot_out)], env=env)
    assert "wrote 1 tasks" in pilot_run.stdout
    assert len(pilot_out.read_text().strip().splitlines()) == 1
    import_run = _run([str(python), "-c",
                       "import habeas_forge; from habeas_forge.verify import verify; print('ok')"],
                      env=env)
    assert import_run.stdout.strip() == "ok"
