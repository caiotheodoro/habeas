"""Focused execution-governance tests for the F-KV 2.0 pre-outcome harness."""

import json
import subprocess
from pathlib import Path

import pytest

from habeas_model import funsd_execution as X
from habeas_model import funsd_kie as KIE
from habeas_model import funsd_protocol_2 as P2

ROOT = Path(__file__).resolve().parents[2]


def _want(n=3):
    return [{"item_id": f"test/f/{i}", "form_id": "f", "kind": "answered", "gold": "x", "label": "x"}
            for i in range(n)]


def _write(path, rows):
    path.write_text("".join(json.dumps(r, sort_keys=True) + "\n" for r in rows))


def _row(i, payload="x"):
    return {"index": i, "item_id": f"test/f/{i}", "completion": payload, "cpu_s": 0.1}


def test_protocol_commit_is_exact_tag_target_and_meta_carries_it(tmp_path):
    assert X.protocol_commit() == X.FKV2_PROTOCOL_COMMIT == "15f1a4b440f0572f1e30601d7a65f97ef7e92af7"
    out = tmp_path / "rows.jsonl"
    meta = KIE._meta_common(str(out), [], 0, {})
    assert meta["protocol_commit"] == X.FKV2_PROTOCOL_COMMIT
    assert json.loads((tmp_path / "rows.jsonl.meta.json").read_text())["protocol_commit"] == X.FKV2_PROTOCOL_COMMIT


def test_smolvlm_registered_meta_writes_exact_protocol_commit():
    src = (ROOT / "model" / "src" / "habeas_model" / "funsd_kv.py").read_text()
    assert 'meta["protocol_commit"] = protocol_commit()' in src
    assert 'if registered:' in src


def test_protocol_commit_fails_closed_when_tag_is_absent_or_moved(monkeypatch):
    def absent(*args, **kwargs):
        return subprocess.CompletedProcess(args[0], 128, "", "missing")
    monkeypatch.setattr(X.subprocess, "run", absent)
    with pytest.raises(RuntimeError, match="tag is absent"):
        X.protocol_commit()

    def moved(*args, **kwargs):
        return subprocess.CompletedProcess(args[0], 0, "0" * 40 + "\n", "")
    monkeypatch.setattr(X.subprocess, "run", moved)
    with pytest.raises(RuntimeError, match="expected"):
        X.protocol_commit()


def test_registered_output_file_set_is_exact_and_commands_bind_output_paths():
    assert set(P2.FILES.values()) == {
        "funsd-kv2/smolvlm500m-test-all.jsonl",
        "funsd-kv2/donut-docvqa-test.jsonl",
        "funsd-kv2/donut-docvqa-test-wrong-image.jsonl",
        "funsd-kv2/donut-docvqa-test-blank-image.jsonl",
        "funsd-kv2/layoutlmv3-funsd-test.jsonl"}
    plan = X.execution_commands("python")
    assert [x["arm"] for x in plan] == ["smolvlm500m", "donut_docvqa",
                                        "donut_docvqa_wrong_image", "donut_docvqa_blank_image",
                                        "layoutlmv3_funsd_rule"]
    for spec in plan:
        rel = P2.FILES[spec["arm"]]
        assert "../results/" + rel in spec["command"]
        assert X.registered_file_for_output("../results/" + rel) == spec["arm"]
        assert "--threads 4" in spec["command"] and "--order-seed 20261203" in spec["command"]


def test_output_shape_binding_rejects_wrong_smolvlm_and_layout_invocations():
    good_smol = {"split": "test", "condition": "image", "n_forms": 50,
                 "order_seed": P2.VLM_ORDER_SEED, "max_new_tokens": 24,
                 "model": P2.VLM_MODEL, "revision": P2.VLM_REVISION, "threads": 4,
                 "output_arm": "smolvlm500m"}
    X.require_smolvlm_fkv2(good_smol)
    with pytest.raises(SystemExit, match="not the registered"):
        X.require_smolvlm_fkv2(dict(good_smol, n_forms=20))
    with pytest.raises(SystemExit, match="not the registered"):
        X.require_smolvlm_fkv2(dict(good_smol, revision="0" * 40))
    good_layout = {"split": "test", "n_forms": 50, "threads": 4,
                   "order_seed": P2.VLM_ORDER_SEED,
                   "ocr_sha256": X.REQUIRED_OCR_TEST_SHA256,
                   "output_arm": "layoutlmv3_funsd_rule"}
    X.require_kie_fkv2("layoutlmv3_funsd_rule", good_layout)
    with pytest.raises(SystemExit, match="50 forms"):
        X.require_kie_fkv2("layoutlmv3_funsd_rule", dict(good_layout, n_forms=8))
    with pytest.raises(SystemExit, match="OCR input hash"):
        X.require_kie_fkv2("layoutlmv3_funsd_rule", dict(good_layout, ocr_sha256="0" * 64))


def test_registered_runtime_is_exact_and_fails_closed():
    X.require_runtime_versions("2.15.0+cpu", "4.49.0")
    with pytest.raises(SystemExit, match="expected torch"):
        X.require_runtime_versions("2.5.1+cpu", "4.49.0")
    with pytest.raises(SystemExit, match="expected torch"):
        X.require_runtime_versions("2.15.0+cpu", "4.50.0")


def test_resume_requires_explicit_attestation_and_accepts_only_exact_prefix(tmp_path):
    want = _want()
    path = tmp_path / "rows.jsonl"
    _write(path, [_row(0)])
    with pytest.raises(SystemExit, match="fresh registered run refuses"):
        X.resume_done(str(path), want, completion=True, allow_resume=False)
    done = X.resume_done(str(path), want, completion=True, allow_resume=True)
    assert list(done) == [want[0]["item_id"]]


def test_stale_or_inconsistent_meta_fails_closed(tmp_path):
    want = _want()
    out = tmp_path / "rows.jsonl"
    (tmp_path / "rows.jsonl.meta.json").write_text("{}")
    with pytest.raises(SystemExit, match="stale meta"):
        X.resume_done(str(out), want, completion=True, allow_resume=True)
    (tmp_path / "rows.jsonl.meta.json").unlink()
    _write(out, [_row(0)])
    (tmp_path / "rows.jsonl.meta.json").write_text("{}")
    with pytest.raises(SystemExit, match="incomplete record has meta"):
        X.resume_done(str(out), want, completion=True, allow_resume=True)


def test_required_record_meta_must_carry_exact_protocol_commit(tmp_path):
    X.require_protocol_meta(str(tmp_path / "rows.jsonl"), {"protocol_commit": X.FKV2_PROTOCOL_COMMIT})
    with pytest.raises(SystemExit, match="protocol_commit"):
        X.require_protocol_meta(str(tmp_path / "rows.jsonl"), {})


def test_inherited_exact_smolvlm_rows_are_rejected(tmp_path):
    want = _want()
    inherited = tmp_path / "inherited.jsonl"
    rows = [_row(0, payload="copied"), dict(_row(1), wall_s=9.0)]
    _write(inherited, rows)
    out = tmp_path / "new.jsonl"
    _write(out, [rows[0]])
    with pytest.raises(SystemExit, match="inherited 98-row"):
        X.resume_done(str(out), want, completion=True, allow_resume=True,
                      inherited_path=str(inherited))
    altered = dict(rows[0], cpu_s=0.2)
    _write(out, [altered])
    assert X.resume_done(str(out), want, completion=True, allow_resume=True,
                         inherited_path=str(inherited))


@pytest.mark.parametrize("bad,match", [
    ("not json\n", "invalid JSON"),
    ("\n", "blank line"),
    (json.dumps({"index": 0, "completion": "x"}) + "\n", "string item_id"),
    (json.dumps({"index": 1, "item_id": "test/f/0", "completion": "x"}) + "\n", "wrong index"),
    (json.dumps({"index": 0, "item_id": "test/f/0"}) + "\n", "no string completion"),
    (json.dumps({"index": 0, "item_id": "test/zz/0", "completion": "x"}) + "\n", "not registered"),
])
def test_malformed_incomplete_or_unregistered_output_invalidates(tmp_path, bad, match):
    path = tmp_path / "rows.jsonl"
    path.write_text(bad)
    with pytest.raises(SystemExit, match=match):
        X.validate_record_rows(str(path), _want(), completion=True)


def test_study_loader_does_not_turn_a_missing_payload_into_an_empty_prediction(tmp_path):
    path = tmp_path / "rows.jsonl"
    path.write_text(json.dumps({"index": 0, "item_id": "test/f/0"}) + "\n")
    with pytest.raises(SystemExit, match="no string completion"):
        KIE._strict_predictions(str(path), _want(), completion=True)


def test_nonprefix_and_duplicate_rows_invalidate(tmp_path):
    path = tmp_path / "rows.jsonl"
    _write(path, [_row(1)])
    with pytest.raises(SystemExit, match="prefix"):
        X.validate_record_rows(str(path), _want(), completion=True)
    _write(path, [_row(0), _row(0)])
    with pytest.raises(SystemExit, match="duplicate"):
        X.validate_record_rows(str(path), _want(), completion=True)
