"""Synthetic-fixture tests for the prefreeze model rescore scaffolding."""

import hashlib
import json
import random

import pytest
from habeas_forge import generate
from habeas_forge.contamination import structural_signature
from habeas_forge.schema import task_dump_legacy_json
from habeas_forge.verify import verify

from habeas_model import model_protocol
from habeas_model.model_rescore import (
    CoverageError,
    ProtocolNotFrozenError,
    adapter_lost_status,
    adapter_record,
    check_adapter_lost_status,
    check_json,
    model_arm,
    require_frozen_before_run,
    scan_adapters,
    score_rows,
    template_groups,
    validate_adapter_record,
    validate_exact_coverage,
    validate_meta_against_protocol,
    write_eval_sets,
    write_json,
)


def _task(seed=4):
    return generate.task(random.Random(seed), seed=seed, n_violations=1)


def _raw_for(task):
    return json.dumps({
        "verdict": task.expected.verdict,
        "violations": [v.model_dump(mode="json") for v in task.expected.violations],
    }, separators=(",", ":"))


def test_rescore_reparses_raw_completions_not_stored_verdicts(tmp_path):
    task = _task()
    raw = _raw_for(task)
    path = tmp_path / "synthetic.jsonl"
    path.write_text(json.dumps({
        "task_id": task.task_id,
        "raw_completion": raw,
        "predicted": {"verdict": "PASS", "violations": []},
    }) + "\n")
    arm = model_arm(path)
    assert arm[task.task_id] is not None
    assert arm[task.task_id].verdict == task.expected.verdict
    assert len(arm[task.task_id].violations) == len(task.expected.violations)


def test_corrected_labels_come_from_verify_not_the_task_file():
    task = _task()
    legacy_wrong = task.model_copy(deep=True, update={
        "expected": task.expected.model_copy(update={"verdict": "PASS", "violations": []})})
    predictions = {task.task_id: verify(task.form)}
    corrected = score_rows([legacy_wrong], predictions, "corrected")["strict"][0]
    legacy = score_rows([legacy_wrong], predictions, "legacy")["strict"][0]
    assert corrected["verdict_correct"] == 1.0
    assert corrected["caught"] == corrected["total"] > 0
    assert legacy["verdict_correct"] == 0.0


def test_every_task_is_covered_once():
    task = _task()
    validate_exact_coverage([task], {task.task_id: None})
    with pytest.raises(CoverageError, match="missing=1"):
        validate_exact_coverage([task], {})
    with pytest.raises(CoverageError, match="extra=1"):
        validate_exact_coverage([task], {task.task_id: None, "synthetic-extra": None})


def test_template_groups_are_structural_signatures():
    tasks = [_task(4), _task(5)]
    assert template_groups(tasks) == [structural_signature(t.form) for t in tasks]


def test_meta_hashes_must_match_the_protocol(monkeypatch):
    # Synthetic in-memory registration fixture only; no adapter, base revision,
    # prompt, protocol tag, or model outcome is asserted to exist in reality.
    adapter_hash = hashlib.sha256(b"synthetic adapter fixture").hexdigest()
    prompt_hash = hashlib.sha256(b"synthetic prompt fixture").hexdigest()
    base_revision = "a" * 40
    monkeypatch.setattr(model_protocol, "PROTOCOL_STATUS", "registered")
    monkeypatch.setattr(model_protocol, "DECISION_ENTRY", "synthetic fixture entry")
    monkeypatch.setattr(model_protocol, "BASE_REVISION", base_revision)
    monkeypatch.setattr(model_protocol, "PROMPTS", {**model_protocol.PROMPTS, "current": prompt_hash})
    monkeypatch.setattr(model_protocol, "ADAPTERS", {"synthetic_adapter": adapter_hash})
    meta = {
        "base_model": {"name": model_protocol.BASE_MODEL, "revision": base_revision},
        "prompt_name": "current",
        "prompt": {"sha256": prompt_hash},
        "adapter_name": "synthetic_adapter",
        "adapter": {"adapter_model_safetensors_sha256": adapter_hash},
        "set_name": "golden",
        "seed": model_protocol.TORCH_SEED,
        "decoding": {"max_new_tokens": model_protocol.MAX_NEW_TOKENS},
    }
    validate_meta_against_protocol(meta)
    bad = json.loads(json.dumps(meta))
    bad["adapter"]["adapter_model_safetensors_sha256"] = "0" * 64
    with pytest.raises(ValueError, match="adapter hash"):
        validate_meta_against_protocol(bad)


def test_meta_validation_fails_closed_before_registration():
    with pytest.raises(ProtocolNotFrozenError):
        validate_meta_against_protocol({})


def test_adapter_hash_schema_uses_fixture_bytes_without_reading_weights(tmp_path):
    root = tmp_path / "sft-fixture"
    root.mkdir()
    weights = b"not weights; synthetic fixture bytes"
    (root / "adapter_model.safetensors").write_bytes(weights)
    (root / "adapter_config.json").write_text(json.dumps({
        "base_model_name_or_path": "synthetic/base", "r": 8,
        "lora_alpha": 16, "target_modules": ["q_proj"]}))
    (root / "trainer_state.json").write_text(json.dumps({
        "global_step": 3, "log_history": [{"loss": 2.0}, {"loss": 1.0}]}))
    rec = adapter_record(root)
    validate_adapter_record(rec)
    assert rec["adapter_model_safetensors_sha256"] == hashlib.sha256(weights).hexdigest()
    assert rec["adapter_config"]["r"] == 8
    assert rec["trainer_state"]["global_step"] == 3
    assert rec["trainer_state"]["last_loss"] == 1.0
    assert rec["provenance_status"] == "unknown"
    assert rec["complete"] is True


def test_adapter_scan_absence_is_honest_not_a_lost_adapter_decision(tmp_path):
    scan = scan_adapters(tmp_path / "absent")
    assert scan["status"] == "checkpoints_absent"
    assert "not a lost-adapter decision" in scan["note"]
    assert scan["adapters"] == {}
    assert scan["archives"] == {}

    archive_dir = tmp_path / "with-archive"
    archive_dir.mkdir()
    archive = archive_dir / "sft-final.tar"
    archive.write_bytes(b"synthetic opaque archive bytes")
    scan = scan_adapters(archive_dir)
    assert scan["archives"]["sft-final.tar"]["archive_sha256"] == hashlib.sha256(b"synthetic opaque archive bytes").hexdigest()
    assert scan["archives"]["sft-final.tar"]["status"] == "opaque_archive_not_an_adapter_hash"


def _write_set_inputs(data_dir):
    data_dir.mkdir()
    golden = [_task(4), _task(5)]
    train = [_task(14)]
    r0 = [_task(24)]
    for name, tasks in (("golden.jsonl", golden), ("train.jsonl", train),
                        ("r0-seed2777.jsonl", r0)):
        with open(data_dir / name, "w", encoding="utf-8") as f:
            for task in tasks:
                f.write(task_dump_legacy_json(task) + "\n")


def test_deterministic_set_writing_is_byte_identical(tmp_path):
    data_dir = tmp_path / "data"
    _write_set_inputs(data_dir)
    out1 = tmp_path / "sets1"
    out2 = tmp_path / "sets2"
    manifest1 = write_eval_sets(data_dir, out1)
    manifest2 = write_eval_sets(data_dir, out2)
    assert manifest1 == manifest2
    for name in ("golden", "g_disjoint", "g_m5", "r0"):
        assert (out1 / f"{name}.jsonl").read_bytes() == (out2 / f"{name}.jsonl").read_bytes()
        assert len(manifest1["sets"][name]["sha256"]) == 64
    assert (out1 / "manifest.json").read_bytes() == (out2 / "manifest.json").read_bytes()


def test_rescore_run_fails_closed_while_protocol_is_prefreeze():
    with pytest.raises(ProtocolNotFrozenError):
        require_frozen_before_run()


def test_check_fails_on_a_changed_row(tmp_path):
    artifact = tmp_path / "synthetic-rescore.json"
    original = {"rows": [{"task_id": "synthetic", "score": 1.0}], "effort": {"volatile": 1}}
    write_json(artifact, original)
    check_json({**original, "effort": {"volatile": 2}}, artifact)
    changed = {"rows": [{"task_id": "synthetic", "score": 0.0}]}
    with pytest.raises(ValueError, match="differs"):
        check_json(changed, artifact)


def test_lost_adapter_status_is_checked(tmp_path):
    status = adapter_lost_status("synthetic dated owner entry fixture")
    artifact = tmp_path / "model-rescore.json"
    write_json(artifact, status)
    check_adapter_lost_status(status, artifact)
    broken = dict(status)
    broken["entry"] = "a different synthetic fixture entry"
    with pytest.raises(ValueError, match="differs"):
        check_adapter_lost_status(broken, artifact)
    with pytest.raises(ValueError, match="requires"):
        adapter_lost_status("")
