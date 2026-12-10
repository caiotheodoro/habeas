"""Torch-free tests for eval harness provenance helpers."""

import json

import pytest

from habeas_model.eval_cli import _adapter_meta, _read_prompt, sha256_bytes, write_eval_meta


def test_system_prompt_file_is_read_as_exact_bytes(tmp_path):
    path = tmp_path / "prompt.txt"
    text = "synthetic prompt\nwith exact whitespace\n"
    path.write_text(text, encoding="utf-8")
    prompt, meta = _read_prompt(str(path))
    assert prompt == text
    assert meta["source"] == "file"
    assert meta["sha256"] == sha256_bytes(text.encode())


def test_system_prompt_file_preserves_crlf_bytes(tmp_path):
    path = tmp_path / "prompt.txt"
    raw = b"line one\r\nline two"
    path.write_bytes(raw)
    prompt, meta = _read_prompt(str(path))
    assert prompt == raw.decode("utf-8")
    assert meta["sha256"] == sha256_bytes(raw)


def test_empty_system_prompt_file_fails_closed(tmp_path):
    path = tmp_path / "empty.txt"
    path.write_text("", encoding="utf-8")
    with pytest.raises(ValueError, match="empty"):
        _read_prompt(str(path))


def test_base_only_adapter_meta_is_explicit():
    meta = _adapter_meta(None)
    assert meta["kind"] == "base-only"
    assert meta["path"] is None
    assert meta["adapter_model_safetensors_sha256"] is None


def test_missing_adapter_directory_fails_before_model_loading(tmp_path):
    with pytest.raises(FileNotFoundError):
        _adapter_meta(str(tmp_path / "absent"))


def test_write_eval_meta_is_deterministic_and_carries_required_identity(tmp_path):
    tasks = tmp_path / "tasks.jsonl"
    tasks.write_text('{"task_id":"synthetic"}\n', encoding="utf-8")
    out = tmp_path / "preds.jsonl"
    out.write_text('{"task_id":"synthetic","raw_completion":"{}"}\n', encoding="utf-8")
    prompt_meta = {"source": "file", "path": "synthetic", "sha256": "0" * 64}
    adapter_meta = _adapter_meta(None)
    kwargs = dict(tasks_path=str(tasks), set_name="synthetic-set", seed=0, prompt_name="synthetic", prompt_meta=prompt_meta,
                  adapter_name="base", adapter_meta=adapter_meta, base_model="synthetic/base",
                  base_revision=None, max_new_tokens=512)
    first = write_eval_meta(str(out), **kwargs)
    first_bytes = (tmp_path / "preds.jsonl.meta.json").read_bytes()
    second = write_eval_meta(str(out), **kwargs)
    second_bytes = (tmp_path / "preds.jsonl.meta.json").read_bytes()
    assert first == second == str(out) + ".meta.json"
    assert first_bytes == second_bytes
    meta = json.loads(second_bytes)
    assert meta["schema_version"] == "habeas.model-eval-meta/v1"
    assert meta["set_name"] == "synthetic-set"
    assert meta["tasks"]["sha256"] != meta["output"]["sha256"]
    assert len(meta["tasks"]["sha256"]) == 64
    assert meta["seed"] == 0
    assert meta["prompt_name"] == "synthetic"
    assert meta["adapter_name"] == "base"
    assert meta["prompt"]["sha256"] == "0" * 64
    assert meta["adapter"]["kind"] == "base-only"
    assert meta["base_model"]["revision"] is None
    assert meta["status"].startswith("harness provenance only")


def test_local_provider_base_only_seam_loads_no_peft_adapter(monkeypatch):
    import sys
    import types

    from habeas_model.local_provider import LocalHFProvider

    calls = {}

    class FakeBase:
        def eval(self):
            calls["eval"] = True

    class FakeAutoModel:
        @staticmethod
        def from_pretrained(*args, **kwargs):
            calls["base"] = (args, kwargs)
            return FakeBase()

    class FakeAutoProcessor:
        @staticmethod
        def from_pretrained(*args, **kwargs):
            calls["processor"] = (args, kwargs)
            return object()

    class FakeBitsAndBytesConfig:
        def __init__(self, **kwargs):
            calls["bnb"] = kwargs

    fake_transformers = types.SimpleNamespace(
        AutoModelForMultimodalLM=FakeAutoModel,
        AutoProcessor=FakeAutoProcessor,
        BitsAndBytesConfig=FakeBitsAndBytesConfig)
    monkeypatch.setitem(sys.modules, "torch", types.SimpleNamespace())
    monkeypatch.setitem(sys.modules, "transformers", fake_transformers)
    monkeypatch.delitem(sys.modules, "peft", raising=False)

    provider = LocalHFProvider(None, base_model="synthetic/base", base_revision="a" * 40)
    assert isinstance(provider.model, FakeBase)
    assert calls["base"][1]["revision"] == "a" * 40
    assert calls["processor"][1]["revision"] == "a" * 40
    assert "peft" not in sys.modules


def test_run_seeds_before_provider_load_and_writes_meta_without_model(monkeypatch, tmp_path):
    import sys
    import types

    import habeas_model.eval_cli as eval_cli

    order = []

    def fake_set_seed(seed):
        order.append(("seed", seed))

    class FakeProvider:
        def __init__(self, adapter_path, **kwargs):
            order.append(("provider", adapter_path, kwargs))

    def fake_run_eval(tasks_path, provider, out_path, max_workers, system_prompt):
        order.append(("eval", system_prompt))
        with open(out_path, "w", encoding="utf-8") as f:
            f.write('{"task_id":"synthetic","raw_completion":"{}"}\n')
        return {"n_tasks": 1.0}

    monkeypatch.setitem(sys.modules, "transformers",
                        types.SimpleNamespace(set_seed=fake_set_seed))
    monkeypatch.setattr(eval_cli, "LocalHFProvider", FakeProvider)
    monkeypatch.setattr(eval_cli, "run_eval", fake_run_eval)
    tasks = tmp_path / "tasks.jsonl"
    tasks.write_text('{"task_id":"synthetic"}\n', encoding="utf-8")
    prompt = tmp_path / "prompt.txt"
    prompt.write_text("synthetic exact prompt", encoding="utf-8")
    out = tmp_path / "preds.jsonl"
    summary = eval_cli.run(None, str(tasks), str(out), set_name="synthetic-set",
                           system_prompt_file=str(prompt), seed=123,
                           base_revision=None)
    assert summary == {"n_tasks": 1.0}
    assert order[0] == ("seed", 123)
    assert order[1][0] == "provider"
    assert order[1][1] is None
    assert order[2] == ("eval", "synthetic exact prompt")
    meta = json.loads((tmp_path / "preds.jsonl.meta.json").read_text())
    assert meta["set_name"] == "synthetic-set"
    assert meta["seed"] == 123
    assert meta["prompt"]["sha256"] == sha256_bytes(b"synthetic exact prompt")
    assert meta["prompt_name"] == "file"
    assert meta["adapter"]["kind"] == "base-only"
    assert meta["adapter_name"] == "base"


def test_run_rejects_non_commit_base_revision(tmp_path):
    import habeas_model.eval_cli as eval_cli

    tasks = tmp_path / "tasks.jsonl"
    tasks.write_text('{"task_id":"synthetic"}\n', encoding="utf-8")
    with pytest.raises(ValueError, match="full lowercase commit"):
        eval_cli.run(None, str(tasks), str(tmp_path / "preds.jsonl"),
                     set_name="synthetic-set", base_revision="main")
