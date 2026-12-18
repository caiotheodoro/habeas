"""Adversarial regression tests for I9-IMG 2 prefreeze machinery.

All fixtures are synthetic machinery fixtures. They are not model rows, seed
4409 generation, page rendering for seed 4409, or measurement outcomes.
"""

from __future__ import annotations

import hashlib
import inspect
import json
import os
import subprocess
from pathlib import Path

import pytest
from click.testing import CliRunner
from habeas_forge import i9_layout as L
from habeas_forge.cli import make_tasks

from habeas_model import i9_protocol_2 as P2
from habeas_model import i9img2_custody as custody
from habeas_model.head_to_head import mcnemar_exact
from habeas_model.i9_image_2 import (
    cli,
    field_reader_rows,
    floor_rows,
    generation_precondition_errors,
    require_audit_pin,
    seed_file_ancestry_errors,
    seed_use_filesystem_hits,
    validate_vlm_rows,
)
from habeas_model.i9img2_records import (
    RECORDING_CONTRACT,
    blank_input_sha256,
    completions_by_task,
    donut_prompt_sha256,
    require_model_inference,
    validate_audit_rows,
    validate_donut_rows,
    validate_ocr_rows_and_meta,
    vlm_prompt_sha256,
    wrong_page_mapping,
)
from habeas_model.i9img2_stats import (
    exact_rate_summary,
    grid_accounting,
    holm_adjust,
    paired_bootstrap_difference,
    sign_flip_p,
)

ROOT = Path(__file__).resolve().parents[2]


def sha(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def tasks(n: int = 2):
    # Development seed 3102 only; the fixture never touches or generates 4409.
    return make_tasks(3102, n, False, "v2", verify_fn=None)


def manifest_for(ts):
    return {"seed": 3102, "n": len(ts), "pages": {t.task_id: sha("page:" + t.task_id) for t in ts}}


def donut_provenance(field: str, role: str = "model_inference") -> dict:
    return {"recorded_by": "fixture-validator", "recording_contract": RECORDING_CONTRACT,
            "evidence_role": role, "model": P2.DONUT_MODEL, "revision": P2.DONUT_REVISION,
            "prompt_sha256": donut_prompt_sha256(field)}


def vlm_provenance(field: str, role: str = "model_inference") -> dict:
    return {"recorded_by": "fixture-validator", "recorder_version": "fixture-recorder/v1",
            "recording_contract": RECORDING_CONTRACT, "evidence_role": role,
            "model": P2.VLM_MODEL, "revision": P2.VLM_REVISION,
            "prompt_sha256": vlm_prompt_sha256(field), "capture_event": "completed",
            "measurement_bundle_sha256": sha("vlm-bundle"), "custody_sha256": sha("vlm-custody"),
            "package_versions": {"torch": "fixture", "transformers": "fixture"}}


def donut_fixture_rows(ts, manifest, condition="image", role="model_inference"):
    rows = []
    wrong = wrong_page_mapping(len(ts)) if condition == "wrong_page" else {}
    pos = 0
    if condition == "blank":
        iterable = [("blank", None)]
    else:
        iterable = [(t.task_id, i) for i, t in enumerate(ts)]
    for task_id, task_index in iterable:
        for field in L.FIELD_KEYS:
            if condition == "blank":
                digest = blank_input_sha256()
            elif condition == "wrong_page":
                digest = manifest["pages"][ts[wrong[task_index]].task_id]
            else:
                digest = manifest["pages"][task_id]
            rows.append({"schema": "habeas.i9img2-donut-row/v1", "index": pos,
                         "task_id": task_id, "field": field, "condition": condition,
                         "page_sha256": digest, "input_sha256": digest,
                         "completion": "", "prompt_tokens": 1, "completion_tokens": 0,
                         "provenance": donut_provenance(field, role)})
            pos += 1
    return rows


def completed_runner(args, *, ancestry=0, dirty="", grep_code=1, grep_out=""):
    def cp(code, out=""):
        return subprocess.CompletedProcess(args, code, out, "")
    if args[:2] == ["cat-file", "-t"]:
        return cp(0, "tag\n")
    if args[:1] == ["rev-parse"] and args[1].startswith("refs/tags/"):
        return cp(0, "a" * 40 + "\n")
    if args[:1] == ["rev-parse"] and "^{commit}" in args[1]:
        return cp(0, "b" * 40 + "\n")
    if args[:1] == ["rev-parse"] and args[1] == "HEAD":
        return cp(0, "c" * 40 + "\n")
    if args[:2] == ["merge-base", "--is-ancestor"]:
        return cp(ancestry)
    if args[:1] == ["ls-remote"]:
        return cp(0, "a" * 40 + f"\trefs/tags/{P2.FREEZE_TAG}\n")
    if args[:1] == ["status"]:
        return cp(0, dirty)
    if args[:1] == ["grep"]:
        return cp(grep_code, grep_out)
    return cp(1)


def test_test_seed_is_fresh_and_registration_is_registered():
    # 2026-12-18: the owner authorized the freeze; the only byte change to the
    # protocol module is the status assignment (docs/I9IMG2-FREEZE-TARGET.md).
    assert P2.TEST_SEED == 4409 and P2.TEST_SEED not in P2.USED_SEEDS
    assert P2.TEST_N == 240 and P2.VLM_N == 40
    assert P2.PROTOCOL_STATUS == "registered"
    assert "owner_authorized_tag" in P2.missing_freeze_proof_fields()
    assert "base_revision" in P2.missing_freeze_proof_fields()
    P2.require_not_frozen()
    decisions = (ROOT / "docs" / "DECISIONS.md").read_text()
    assert P2.REGISTRATION_DRAFT_ENTRY in decisions
    for text in ("TEST_SEED = 4409", "n = 240", "VLM_N = 40", "H2-H4"):
        assert text in (ROOT / "docs" / "I9IMG2-PREFREEZE.md").read_text()


def test_power_arithmetic_is_registered_and_exact():
    assert P2.PASS_EXACT_K == 31 and P2.PASS_EXACT_N == 120
    assert P2.discordance_upper_bound() == pytest.approx(0.666667, abs=1e-6)
    assert P2.paired_proportion_n() == pytest.approx(P2.PLANNING_N_RAW, abs=0.01)
    assert round(P2.paired_proportion_n()) == 230
    assert int(P2.paired_proportion_n() + 0.999999) == P2.PLANNING_N_MINIMUM
    assert P2.power_at_n(240) == pytest.approx(P2.PLANNING_POWER_AT_240, abs=0.001)


def test_pages_refuses_spend_before_tag_wrong_ancestry_dirty_and_seed_reuse(tmp_path):
    page_dir = str(tmp_path / "pages")
    no_spend = generation_precondition_errors(str(tmp_path), page_dir, False, completed_runner)
    assert any("spend-test-seed" in e for e in no_spend)

    def no_tag(args):
        if args[:2] == ["cat-file", "-t"]:
            return subprocess.CompletedProcess(args, 1, "", "")
        return completed_runner(args)
    errors = generation_precondition_errors(str(tmp_path), page_dir, True, no_tag)
    assert any("not a local annotated/signed tag" in e for e in errors)

    wrong = generation_precondition_errors(str(tmp_path), page_dir, True,
                                           lambda a: completed_runner(a, ancestry=1))
    assert any("does not descend" in e for e in wrong)

    def equal_head(args):
        r = completed_runner(args)
        if args == ["rev-parse", "HEAD"]:
            return subprocess.CompletedProcess(args, 0, "b" * 40 + "\n", "")
        return r
    equal = generation_precondition_errors(str(tmp_path), page_dir, True, equal_head)
    assert any("strictly descending" in e for e in equal)
    dirty = generation_precondition_errors(str(tmp_path), page_dir, True,
                                           lambda a: completed_runner(a, dirty=" M x\n"))
    assert any("dirty or git status is ambiguous" in e for e in dirty)
    reused = generation_precondition_errors(str(tmp_path), page_dir, True,
                                            lambda a: completed_runner(a, grep_code=0, grep_out="results/x:4409\n"))
    assert any("already appears" in e for e in reused)


def test_pages_refuses_existing_output_and_ambiguous_custody(tmp_path):
    tag_dir = tmp_path / "i9-image"
    tag_dir.mkdir()
    existing = tag_dir / "v2-seed4409-n240.tasks.jsonl"
    existing.write_text("")
    errors = generation_precondition_errors(str(tmp_path), str(tmp_path / "pages"), True, completed_runner)
    assert any("already exists" in e for e in errors)
    page_dir = tmp_path / "pages"
    page_dir.mkdir()
    (page_dir / "partial.png").write_bytes(b"x")
    errors = generation_precondition_errors(str(tmp_path), str(page_dir), True, completed_runner)
    assert any("not empty" in e for e in errors)


def test_seed_use_scan_ignores_hash_substrings_but_catches_generation_use(tmp_path):
    benign = tmp_path / "ocr.jsonl"
    benign.write_text('{"sha":"abc4409def","size":14409316}')
    assert seed_use_filesystem_hits(str(tmp_path)) == []
    bad = tmp_path / "note.txt"
    bad.write_text('{"seed": 4409}\n')
    assert seed_use_filesystem_hits(str(tmp_path)) == [str(bad)]
    named = tmp_path / "v2-seed4409-n240.tasks.jsonl"
    named.write_text("")
    assert str(named) in seed_use_filesystem_hits(str(tmp_path))


def test_seed_files_postdate_protocol_tag_or_fail_closed(tmp_path):
    assert seed_file_ancestry_errors(str(tmp_path), completed_runner) == [
        "seed-4409 task file is absent; no spent seed exists to validate"]
    tag_dir = tmp_path / "i9-image"
    tag_dir.mkdir()
    tasks_path = tag_dir / "v2-seed4409-n240.tasks.jsonl"
    tasks_path.write_text("fixture only\n")
    pages_path = tag_dir / "v2-seed4409-n240.pages.json"
    pages_path.write_text(json.dumps({"generated_at_commit": "c" * 40}))

    def runner(args):
        if args == ["rev-parse", "--show-toplevel"]:
            return subprocess.CompletedProcess(args, 0, str(tmp_path) + "\n", "")
        if args[:2] == ["rev-list", "-1"]:
            return subprocess.CompletedProcess(args, 0, "c" * 40 + "\n", "")
        if args[:2] == ["merge-base", "--is-ancestor"]:
            return subprocess.CompletedProcess(args, 0, "", "")
        return completed_runner(args)
    assert seed_file_ancestry_errors(str(tmp_path), runner) == []

    def bad_ancestry(args):
        r = runner(args)
        if args[:2] == ["merge-base", "--is-ancestor"]:
            return subprocess.CompletedProcess(args, 1, "", "")
        return r
    errors = seed_file_ancestry_errors(str(tmp_path), bad_ancestry)
    assert any("does not descend" in e for e in errors)


def test_pages_uses_corrected_verify_not_legacy_labels():
    source = inspect.getsource(__import__("habeas_model.i9_image_2", fromlist=["generate_pages_once"]).generate_pages_once)
    assert "verify_fn=None" in source
    assert "verify_legacy_missing_expiration" not in source


def test_wrong_page_permutation_is_deterministic_disjoint_and_complete():
    ts = tasks(4)
    a = wrong_page_mapping(len(ts))
    b = wrong_page_mapping(len(ts))
    assert a == b and sorted(a) == list(range(4))
    assert sorted(a.values()) == list(range(4))
    assert all(i != j for i, j in a.items())
    assert len(set(a.values())) == 4


def test_donut_rows_validate_complete_grid_and_hashes():
    ts = tasks(2)
    manifest = manifest_for(ts)
    for condition in ("image", "wrong_page", "blank"):
        rows = donut_fixture_rows(ts, manifest, condition)
        info = validate_donut_rows(rows, ts, manifest, condition)
        want = len(rows)
        assert info == {"condition": condition, "required_rows": want, "rows": want,
                        "complete": True, "missing": 0, "extra": 0, "unavailable": 0}
    blank = donut_fixture_rows(ts, manifest, "blank")
    assert all(r["input_sha256"] == blank_input_sha256() for r in blank)
    comp = completions_by_task(donut_fixture_rows(ts, manifest, "image"), ts, manifest, "image")
    assert set(comp) == {t.task_id for t in ts}
    assert all(set(v) == set(L.FIELD_KEYS) for v in comp.values())


def test_donut_incomplete_missing_extra_reordered_duplicate_and_schema_laundering_refuse():
    ts = tasks(2)
    manifest = manifest_for(ts)
    rows = donut_fixture_rows(ts, manifest)
    with pytest.raises(ValueError, match="incomplete grid"):
        validate_donut_rows(rows[:-1], ts, manifest, "image")
    with pytest.raises(ValueError, match="incomplete grid"):
        validate_donut_rows(rows + [dict(rows[-1])], ts, manifest, "image")
    reordered = [rows[1], rows[0], *rows[2:]]
    with pytest.raises(ValueError, match="reordered|missing|extra|duplicated|schema-laundered"):
        validate_donut_rows(reordered, ts, manifest, "image")
    duplicate = [rows[0], rows[0], *rows[2:]]
    with pytest.raises(ValueError, match="reordered|missing|extra|duplicated|schema-laundered"):
        validate_donut_rows(duplicate, ts, manifest, "image")
    laundered = [dict(r, schema="habeas.i9img2-donut-row/v1") for r in rows]
    laundered[1]["field"] = rows[0]["field"]
    with pytest.raises(ValueError, match="schema-laundered|reordered|missing|extra|duplicated"):
        validate_donut_rows(laundered, ts, manifest, "image")


def test_donut_wrong_blank_input_hash_binding_and_completion_schema_fail_closed():
    ts = tasks(2)
    manifest = manifest_for(ts)
    rows = donut_fixture_rows(ts, manifest, "wrong_page")
    bad = [dict(r) for r in rows]
    bad[0]["input_sha256"] = manifest["pages"][ts[0].task_id]
    with pytest.raises(ValueError, match="input hash"):
        validate_donut_rows(bad, ts, manifest, "wrong_page")
    blank = donut_fixture_rows(ts, manifest, "blank")
    blank[0]["input_sha256"] = manifest["pages"][ts[0].task_id]
    with pytest.raises(ValueError, match="input hash"):
        validate_donut_rows(blank, ts, manifest, "blank")
    invalid = donut_fixture_rows(ts, manifest)
    invalid[0]["completion"] = None
    with pytest.raises(ValueError, match="completion"):
        validate_donut_rows(invalid, ts, manifest, "image")
    extra = donut_fixture_rows(ts, manifest)
    extra[0]["repaired"] = True
    with pytest.raises(ValueError, match="keys differ"):
        validate_donut_rows(extra, ts, manifest, "image")
    wrong_prompt = donut_fixture_rows(ts, manifest)
    wrong_prompt[0]["provenance"] = dict(wrong_prompt[0]["provenance"], prompt_sha256=sha("wrong"))
    with pytest.raises(ValueError, match="prompt hash"):
        validate_donut_rows(wrong_prompt, ts, manifest, "image")


def test_fixture_donut_rows_are_not_measurement_evidence():
    ts = tasks(1)
    manifest = manifest_for(ts)
    rows = donut_fixture_rows(ts, manifest, role="fixture")
    validate_donut_rows(rows, ts, manifest, "image")
    with pytest.raises(ValueError, match="not measurement evidence"):
        require_model_inference(rows, "fixture test")


def audit_fixture_rows(ts, event="unavailable", raw=None, custody=True):
    rows = []
    for i, t in enumerate(ts):
        prov = {"recorded_by": "fixture-validator", "recording_contract": RECORDING_CONTRACT,
                "evidence_role": "model_inference", "model": "fixture-model", "revision": "fixture-revision",
                "system_prompt_sha256": sha("system"), "prompt_sha256": sha("audit"),
                "measurement_bundle_sha256": sha("bundle"),
                "custody_sha256": sha("custody") if custody else "not-a-sha"}
        rows.append({"schema": "habeas.i9img2-audit-row/v1", "index": i, "task_id": t.task_id,
                     "arm": "base_qwen", "page_sha256": sha("page:" + t.task_id),
                     "input_sha256": sha("page:" + t.task_id), "capture_event": event,
                     "raw_completion": raw, "provenance": prov})
    return rows


def test_audit_rows_fail_closed_for_custody_input_and_capture_contradictions():
    ts = tasks(2)
    manifest = manifest_for(ts)
    rows = audit_fixture_rows(ts)
    assert validate_audit_rows(rows, ts, manifest, ["base_qwen"])["unavailable"] == 2
    bad = [dict(r) for r in rows]
    bad[0]["input_sha256"] = sha("other")
    with pytest.raises(ValueError, match="manifest page"):
        validate_audit_rows(bad, ts, manifest, ["base_qwen"])
    bad_custody = audit_fixture_rows(ts, custody=False)
    with pytest.raises(ValueError, match="custody_sha256"):
        validate_audit_rows(bad_custody, ts, manifest, ["base_qwen"])
    contradiction = audit_fixture_rows(ts, raw="bytes")
    with pytest.raises(ValueError, match="cannot carry completion"):
        validate_audit_rows(contradiction, ts, manifest, ["base_qwen"])
    with pytest.raises(ValueError, match="incomplete"):
        validate_audit_rows(rows[:-1], ts, manifest, ["base_qwen"])
    extra = [dict(rows[0], unexpected=True), *rows[1:]]
    with pytest.raises(ValueError, match="keys differ"):
        validate_audit_rows(extra, ts, manifest, ["base_qwen"])


def test_audit_measurement_requires_exact_registered_pin_prefreeze():
    ts = tasks(1)
    rows = audit_fixture_rows(ts)
    with pytest.raises(ValueError, match="no exact registered"):
        require_audit_pin("base", rows)
    with pytest.raises(ValueError, match="no exact registered"):
        require_audit_pin("frontier", rows)


def test_unavailable_audit_rows_are_accounted_not_scored_as_failures():
    from habeas_model.i9_image_2 import audit_rows_by_arm
    ts = tasks(2)
    rows = audit_fixture_rows(ts)
    scored = audit_rows_by_arm(rows, ts, ["base_qwen"])["base_qwen"]
    assert scored["accounting"]["required"] == 2
    assert scored["accounting"]["scored"] == 0
    assert scored["accounting"]["unavailable"] == 2
    assert scored["exact"] == []
    assert "not failure" in scored["status"]


def test_corrected_instance_multiset_scoring_and_floors_are_integrated():
    ts = tasks(2)
    manifest = manifest_for(ts)
    comp = completions_by_task(donut_fixture_rows(ts, manifest), ts, manifest, "image")
    rows = field_reader_rows(ts, comp)
    assert "exact_instance_multiset" in rows[0] and "exact_set" not in rows[0]
    assert rows[0]["strict"]["parsed"] == 0.0
    floors = floor_rows(ts)
    assert set(floors) == {"always_pass", "flag_every_type"}
    assert all("exact_instance_multiset" in row for rows_ in floors.values() for row in rows_)
    pass_exact = sum(bool(r["exact_instance_multiset"]) for r in floors["always_pass"])
    assert pass_exact == sum(t.expected.verdict == "PASS" for t in ts)


def test_mcnemar_sign_flip_holm_bootstrap_and_clopper_pearson_edges():
    assert mcnemar_exact(8, 2) == pytest.approx(2 * 56 / 1024)
    assert mcnemar_exact(0, 0) == 1.0
    boot = paired_bootstrap_difference([True, True], [False, False], B=10, seed=0)
    assert boot["difference"] == 1.0 and boot["ci95"] == [1.0, 1.0]
    assert sign_flip_p([0.0, 0.0], draws=10, seed=0) == 1.0
    adjusted = holm_adjust({"H2": 0.01, "H3": 0.04, "H4": None}, P2.HOLM_FAMILY)
    assert adjusted == {"H2": pytest.approx(0.02), "H3": pytest.approx(0.04), "H4": None}
    rate = exact_rate_summary([True, False, False])
    assert rate["k"] == 1 and rate["n"] == 3
    assert 0 <= rate["clopper_pearson_ci95"][0] < rate["value"] < rate["clopper_pearson_ci95"][1] <= 1
    with pytest.raises(ValueError):
        exact_rate_summary([])


def test_check_absent_artifact_refuses_cleanly_and_fabricates_no_outcome(tmp_path):
    missing = tmp_path / "results" / "i9-image-2-study.json"
    result = CliRunner().invoke(cli, ["study", "--results", str(tmp_path), "--check", str(missing)])
    assert result.exit_code != 0
    assert "NOT_RUN" in result.output and "no outcome is fabricated" in result.output
    assert not missing.exists()


def test_vlm_rows_are_complete_ordered_and_page_hash_bound():
    ts = tasks(2)
    manifest = manifest_for(ts)
    rows = []
    pos = 0
    for t in ts:
        for field in L.FIELD_KEYS:
            rows.append({"schema": "habeas.i9img2-vlm-row/v2", "index": pos,
                         "task_id": t.task_id, "field": field,
                         "page_sha256": manifest["pages"][t.task_id],
                         "input_sha256": manifest["pages"][t.task_id], "completion": "",
                         "prompt_tokens": 1, "completion_tokens": 0,
                         "provenance": vlm_provenance(field)})
            pos += 1
    assert validate_vlm_rows(rows, ts, manifest, vlm_n=2)["complete"] is True
    with pytest.raises(ValueError, match="incomplete"):
        validate_vlm_rows(rows[:-1], ts, manifest, vlm_n=2)
    with pytest.raises(ValueError, match="page slice is incomplete"):
        validate_vlm_rows(rows, ts, manifest, vlm_n=3)
    bad = [rows[1], rows[0], *rows[2:]]
    with pytest.raises(ValueError, match="reordered|missing|extra|duplicated"):
        validate_vlm_rows(bad, ts, manifest, vlm_n=2)
    bad_hash = [dict(r) for r in rows]
    bad_hash[0]["page_sha256"] = sha("wrong")
    with pytest.raises(ValueError, match="wrong page/input hash"):
        validate_vlm_rows(bad_hash, ts, manifest, vlm_n=2)
    bad_completion = [dict(r) for r in rows]
    bad_completion[0]["completion"] = None
    with pytest.raises(ValueError, match="completion"):
        validate_vlm_rows(bad_completion, ts, manifest, vlm_n=2)

    minimal = [{"index": r["index"], "task_id": r["task_id"], "field": r["field"],
                "page_sha256": r["page_sha256"], "completion": r["completion"]} for r in rows]
    with pytest.raises(ValueError, match="keys differ"):
        validate_vlm_rows(minimal, ts, manifest, vlm_n=2)
    no_custody = [dict(r) for r in rows]
    no_custody[0]["provenance"] = dict(no_custody[0]["provenance"], custody_sha256="not-a-sha")
    with pytest.raises(ValueError, match="custody_sha256"):
        validate_vlm_rows(no_custody, ts, manifest, vlm_n=2)
    no_packages = [dict(r) for r in rows]
    no_packages[0]["provenance"] = dict(no_packages[0]["provenance"], package_versions={})
    with pytest.raises(ValueError, match="package/environment"):
        validate_vlm_rows(no_packages, ts, manifest, vlm_n=2)
    wrong_prompt = [dict(r) for r in rows]
    wrong_prompt[0]["provenance"] = dict(wrong_prompt[0]["provenance"], prompt_sha256=sha("wrong-prompt"))
    with pytest.raises(ValueError, match="prompt hash"):
        validate_vlm_rows(wrong_prompt, ts, manifest, vlm_n=2)
    fixture_rows = [dict(r) for r in rows]
    fixture_rows[0]["provenance"] = dict(fixture_rows[0]["provenance"], evidence_role="fixture")
    with pytest.raises(ValueError, match="not measurement evidence"):
        validate_vlm_rows(fixture_rows, ts, manifest, vlm_n=2)
    inconsistent = [dict(r) for r in rows]
    inconsistent[-1]["provenance"] = dict(inconsistent[-1]["provenance"], custody_sha256=sha("other-custody"))
    with pytest.raises(ValueError, match="differs within one record"):
        validate_vlm_rows(inconsistent, ts, manifest, vlm_n=2)
    empty_bad = [dict(r) for r in rows]
    empty_bad[0]["provenance"] = dict(empty_bad[0]["provenance"], capture_event="empty_capture")
    empty_bad[0]["completion"] = "not-empty"
    with pytest.raises(ValueError, match="empty capture contradicts"):
        validate_vlm_rows(empty_bad, ts, manifest, vlm_n=2)


def ocr_fixture(ts, manifest):
    canonical = json.dumps({t.task_id: manifest["pages"][t.task_id] for t in ts}, sort_keys=True, separators=(",", ":"))
    meta = {"schema": "habeas.i9img2-ocr-meta/v2", "engine": "RapidOCR", "engine_config": "fixture-defaults",
            "packages": {"rapidocr-onnxruntime": "fixture", "onnxruntime": "fixture"},
            "models": {"det.onnx": sha("det"), "rec.onnx": sha("rec")},
            "rows": len(ts), "registered_rows": len(ts), "recorded_by": "fixture-validator",
            "recorder_version": "fixture-recorder/v1", "evidence_role": "machine_capture",
            "measurement_bundle_sha256": sha("ocr-bundle"), "custody_sha256": sha("ocr-custody"),
            "page_hashes_sha256": sha(canonical), "platform": "fixture-platform", "gpu": "none",
            "external_cost_usd": 0, "cpu_s_sum": 0.1 * len(ts), "wall_s_sum": 0.1 * len(ts)}
    rows = []
    for i, task in enumerate(ts):
        prov = {"recorded_by": "fixture-validator", "recorder_version": "fixture-recorder/v1",
                "recording_contract": RECORDING_CONTRACT, "evidence_role": "machine_capture",
                "engine": "RapidOCR", "measurement_bundle_sha256": sha("ocr-bundle"),
                "custody_sha256": sha("ocr-custody")}
        rows.append({"schema": "habeas.i9img2-ocr-row/v2", "index": i, "task_id": task.task_id,
                     "page_sha256": manifest["pages"][task.task_id],
                     "input_sha256": manifest["pages"][task.task_id],
                     "lines": [], "ink": {}, "wall_s": 0.1, "cpu_s": 0.1,
                     "capture_event": "completed", "provenance": prov})
    return rows, meta


def test_ocr_rows_require_meta_provenance_not_merely_row_order_or_hashes():
    ts = tasks(2)
    manifest = manifest_for(ts)
    rows, meta = ocr_fixture(ts, manifest)
    assert validate_ocr_rows_and_meta(rows, meta, ts, manifest)["complete"] is True
    minimal = [{"index": r["index"], "task_id": r["task_id"], "page_sha256": r["page_sha256"],
                "lines": [], "ink": {}, "wall_s": 0.1, "cpu_s": 0.1} for r in rows]
    with pytest.raises(ValueError, match="keys differ"):
        validate_ocr_rows_and_meta(minimal, meta, ts, manifest)
    bad_meta = dict(meta, packages={})
    with pytest.raises(ValueError, match="package/environment"):
        validate_ocr_rows_and_meta(rows, bad_meta, ts, manifest)
    bad_meta = dict(meta, measurement_bundle_sha256="self-declared")
    with pytest.raises(ValueError, match="measurement_bundle_sha256"):
        validate_ocr_rows_and_meta(rows, bad_meta, ts, manifest)
    bad_meta = dict(meta, page_hashes_sha256=sha("wrong-pages"))
    with pytest.raises(ValueError, match="page-hash digest"):
        validate_ocr_rows_and_meta(rows, bad_meta, ts, manifest)
    bad_rows = [dict(r) for r in rows]
    bad_rows[0]["provenance"] = dict(bad_rows[0]["provenance"], custody_sha256=sha("other"))
    with pytest.raises(ValueError, match="custody_sha256"):
        validate_ocr_rows_and_meta(bad_rows, meta, ts, manifest)
    bad_meta = dict(meta, cpu_s_sum=0.01)
    with pytest.raises(ValueError, match="row accounting sum"):
        validate_ocr_rows_and_meta(rows, bad_meta, ts, manifest)
    bad_rows = [dict(r) for r in rows]
    bad_rows[0]["provenance"] = dict(bad_rows[0]["provenance"], recorder_version="other-recorder")
    with pytest.raises(ValueError, match="recorder identity or version"):
        validate_ocr_rows_and_meta(bad_rows, meta, ts, manifest)
    bad_rows = [dict(r) for r in rows]
    bad_rows[0]["capture_event"] = "empty_capture"
    bad_rows[0]["lines"] = [{"x0": 0, "y0": 0, "x1": 1, "y1": 1, "text": "x", "conf": 0.9}]
    with pytest.raises(ValueError, match="empty capture contradicts"):
        validate_ocr_rows_and_meta(bad_rows, meta, ts, manifest)
    bad_rows = [dict(r) for r in rows]
    bad_rows[0]["ink"] = {"box": -1}
    with pytest.raises(ValueError, match="ink accounting"):
        validate_ocr_rows_and_meta(bad_rows, meta, ts, manifest)


def test_symlinked_scan_and_output_roots_fail_closed(tmp_path):
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "note.txt").write_text('{"seed": 4409}\n')
    linked = tmp_path / "results-link"
    linked.symlink_to(outside, target_is_directory=True)
    hits = seed_use_filesystem_hits(str(linked))
    assert any("symlinked custody" in h for h in hits)

    results = tmp_path / "results"
    results.mkdir()
    external_pages = tmp_path / "external-pages"
    external_pages.mkdir()
    page_link = tmp_path / "page-link"
    page_link.symlink_to(external_pages, target_is_directory=True)
    errors = generation_precondition_errors(str(results), str(page_link), True, completed_runner)
    assert any("page directory has a symlink component" in e for e in errors)
    assert any("nonregular or symlinked" in e for e in errors)

    hard = results / "hardlink-artifact.jsonl"
    hard.write_text("x")
    os.link(hard, results / "hardlink-artifact-copy.jsonl")
    hits = seed_use_filesystem_hits(str(results))
    assert any("hardlinked custody artifact" in h for h in hits)

    fifo = results / "fifo-custody-path"
    os.mkfifo(fifo)
    hits = seed_use_filesystem_hits(str(results))
    assert any("nonregular custody path" in h for h in hits)
    locked = results / "locked"
    locked.mkdir()
    locked.chmod(0)
    try:
        hits = seed_use_filesystem_hits(str(results))
        assert any("unreadable custody scan" in h for h in hits)
    finally:
        locked.chmod(0o700)


def _git(repo: Path, *args: str) -> subprocess.CompletedProcess[str]:
    return subprocess.run(["git", "-C", str(repo), *args], capture_output=True, text=True, check=False)


def _git_runner_for(repo: Path):
    def run(args: list[str]) -> subprocess.CompletedProcess[str]:
        return subprocess.run(["git", "-C", str(repo), "--no-replace-objects", *args],
                              capture_output=True, text=True, check=False)
    return run


def _init_freeze_repo(tmp_path: Path, *, include_target: bool, registered: bool) -> tuple[Path, bytes]:
    repo = tmp_path / ("freeze-repo" + str(len(list(tmp_path.iterdir()))))
    repo.mkdir()
    assert _git(repo, "init", "-q").returncode == 0
    assert _git(repo, "config", "user.name", "fixture").returncode == 0
    assert _git(repo, "config", "user.email", "fixture@example.invalid").returncode == 0
    assert _git(repo, "remote", "add", "origin", str(repo)).returncode == 0
    if include_target:
        for rel in ("docs/I9IMG2-FREEZE-TARGET.md", "docs/I9IMG2-PREFREEZE.md",
                    "model/src/habeas_model/i9_protocol.py",
                    "model/src/habeas_model/funsd_protocol_2.py",
                    "forge/src/habeas_forge/score.py"):
            src = ROOT / rel
            dst = repo / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            dst.write_bytes(src.read_bytes())
        (repo / "docs/DECISIONS.md").write_bytes((ROOT / "docs/DECISIONS.md").read_bytes())
        protocol = (ROOT / "model/src/habeas_model/i9_protocol_2.py").read_text()
        # The live module is registered since 2026-12-18; the draft fixture
        # is rebuilt by reversing the single permitted status transition.
        if not registered:
            protocol = protocol.replace('PROTOCOL_STATUS = "registered"',
                                        'PROTOCOL_STATUS = "prefreeze_draft_not_registered"')
        dst = repo / "model/src/habeas_model/i9_protocol_2.py"
        dst.write_text(protocol)
    else:
        (repo / "README.md").write_text("wrong target ancestor\n")
        protocol = b""
    assert _git(repo, "add", ".").returncode == 0
    assert _git(repo, "commit", "-q", "-m", "target").returncode == 0
    assert _git(repo, "tag", "-a", P2.FREEZE_TAG, "-m", "fixture protocol tag").returncode == 0
    # A strict post-tag descent is required for generation custody.
    (repo / "post.txt").write_text("post-freeze descent\n")
    assert _git(repo, "add", "post.txt").returncode == 0
    assert _git(repo, "commit", "-q", "-m", "post").returncode == 0
    controlled = (repo / "model/src/habeas_model/i9_protocol_2.py").read_bytes() if include_target else b""
    return repo, controlled


def test_wrong_target_ancestor_tag_is_rejected_by_tagged_tree_inspection(tmp_path):
    repo, _controlled = _init_freeze_repo(tmp_path, include_target=False, registered=True)
    _code, target = custody._runner_text(_git_runner_for(repo), ["rev-parse", f"{P2.FREEZE_TAG}^{{commit}}"])
    errors = custody.freeze_target_tree_errors(target, _git_runner_for(repo))
    assert any("lacks docs/I9IMG2-FREEZE-TARGET.md" in e for e in errors)
    assert any("lacks model/src/habeas_model/i9_protocol_2.py" in e for e in errors)
    assert any("frozen dependency" in e for e in errors)


def test_lightweight_freeze_ref_is_not_annotated_tag_custody(tmp_path):
    repo, _registered = _init_freeze_repo(tmp_path, include_target=True, registered=True)
    runner = _git_runner_for(repo)
    _code, annotated_target = custody._runner_text(runner, ["rev-parse", f"{P2.FREEZE_TAG}^{{commit}}"])
    assert custody.freeze_tag_object_errors(annotated_target, runner) == []
    assert _git(repo, "tag", "-d", P2.FREEZE_TAG).returncode == 0
    assert _git(repo, "tag", P2.FREEZE_TAG).returncode == 0
    _code, target = custody._runner_text(runner, ["rev-parse", f"{P2.FREEZE_TAG}^{{commit}}"])
    assert custody.freeze_tag_object_errors(target, runner) == [
        "freeze ref is not an annotated/signed tag object"
    ]


def test_draft_status_tagged_bytes_and_registered_bytes_are_distinguished(tmp_path, monkeypatch):
    repo, draft = _init_freeze_repo(tmp_path, include_target=True, registered=False)
    runner = _git_runner_for(repo)
    _code, target = custody._runner_text(runner, ["rev-parse", f"{P2.FREEZE_TAG}^{{commit}}"])
    monkeypatch.setattr(custody, "_controlled_protocol_bytes", lambda: draft)
    errors = custody.freeze_target_tree_errors(target, runner)
    assert any("not statically registered" in e for e in errors)

    repo2, registered = _init_freeze_repo(tmp_path, include_target=True, registered=True)
    runner2 = _git_runner_for(repo2)
    _code, target2 = custody._runner_text(runner2, ["rev-parse", f"{P2.FREEZE_TAG}^{{commit}}"])
    monkeypatch.setattr(custody, "_controlled_protocol_bytes", lambda: registered)
    assert custody.freeze_target_tree_errors(target2, runner2) == []

    mutated = registered.replace(b"clean custody, and no prior seed-4409 use",
                                 b"clean custody, and no prior seed-4409 use whatsoever")
    assert mutated != registered
    monkeypatch.setattr(custody, "_controlled_protocol_bytes", lambda: mutated)
    # Write the same mutation into a fresh immutable tagged tree: equality of
    # working/tagged bytes is not permission to alter science beyond status.
    repo3 = tmp_path / "mutated-freeze-repo"
    repo3.mkdir()
    assert _git(repo3, "init", "-q").returncode == 0
    assert _git(repo3, "config", "user.name", "fixture").returncode == 0
    assert _git(repo3, "config", "user.email", "fixture@example.invalid").returncode == 0
    assert _git(repo3, "remote", "add", "origin", str(repo3)).returncode == 0
    for rel in ("docs/I9IMG2-FREEZE-TARGET.md", "docs/I9IMG2-PREFREEZE.md",
                "model/src/habeas_model/i9_protocol.py",
                "model/src/habeas_model/funsd_protocol_2.py",
                "forge/src/habeas_forge/score.py"):
        dst = repo3 / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_bytes((ROOT / rel).read_bytes())
    (repo3 / "docs/DECISIONS.md").write_bytes((ROOT / "docs/DECISIONS.md").read_bytes())
    (repo3 / "model/src/habeas_model/i9_protocol_2.py").write_bytes(mutated)
    assert _git(repo3, "add", ".").returncode == 0
    assert _git(repo3, "commit", "-q", "-m", "mutated target").returncode == 0
    assert _git(repo3, "tag", "-a", P2.FREEZE_TAG, "-m", "mutated fixture").returncode == 0
    runner3 = _git_runner_for(repo3)
    _code, target3 = custody._runner_text(runner3, ["rev-parse", f"{P2.FREEZE_TAG}^{{commit}}"])
    errors = custody.freeze_target_tree_errors(target3, runner3)
    assert any("beyond the allowed registration-status transition" in e for e in errors)


def test_required_decision_entry_digest_is_append_only_stable():
    heading = custody.REQUIRED_DECISION_HEADINGS[-1]
    text = (ROOT / "docs/DECISIONS.md").read_text()
    entry = custody._decision_entry(text, heading)
    appended = text + "\n## 2026-12-13 — future unrelated entry\n\n- future text\n"
    assert custody._decision_entry(appended, heading) == entry
    mutated = entry.decode("utf-8")[:-1] + " \n"
    assert custody._decision_entry(mutated, heading) != entry


def test_replacement_refs_are_rejected_and_do_not_launder_tag_object_reads(tmp_path, monkeypatch):
    repo, registered = _init_freeze_repo(tmp_path, include_target=True, registered=True)
    runner = _git_runner_for(repo)
    _code, target = custody._runner_text(runner, ["rev-parse", f"{P2.FREEZE_TAG}^{{commit}}"])
    other = tmp_path / "other.txt"
    other.write_text("replacement fixture\n")
    assert _git(repo, "add", "-f", str(other)).returncode != 0  # outside repo: no mutation
    (repo / "docs/I9IMG2-FREEZE-TARGET.md").write_text("laundered replacement contract\n")
    (repo / "replacement.txt").write_text("replacement fixture\n")
    assert _git(repo, "add", "replacement.txt", "docs/I9IMG2-FREEZE-TARGET.md").returncode == 0
    assert _git(repo, "commit", "-q", "-m", "replacement source").returncode == 0
    _code, replacement_commit = custody._runner_text(runner, ["rev-parse", "HEAD"])
    assert _git(repo, "replace", target, replacement_commit).returncode == 0
    monkeypatch.setattr(custody, "_controlled_protocol_bytes", lambda: registered)
    # Object reads themselves are replacement-disabled: the laundered tree is
    # not what `_git_file_bytes` returns for the tagged target.
    original = (ROOT / "docs/I9IMG2-FREEZE-TARGET.md").read_bytes()
    assert custody._git_file_bytes(runner, target, "docs/I9IMG2-FREEZE-TARGET.md") == original
    errors = custody.freeze_target_tree_errors(target, runner)
    assert any("replacement refs are present" in e for e in errors)


def test_controlled_draft_working_tree_always_refuses_generation_even_with_git_shape(tmp_path, monkeypatch):
    # A draft module refuses generation even if every git-shaped check is
    # otherwise favorable.
    monkeypatch.setattr(P2, "PROTOCOL_STATUS", "prefreeze_draft_not_registered")
    errors = generation_precondition_errors(str(tmp_path), str(tmp_path / "pages"), True, completed_runner)
    assert any("controlled working-tree protocol bytes remain draft/not registered" in e for e in errors)


def test_grid_accounting_distinguishes_missing_extra_duplicate_and_unavailable():
    account = grid_accounting(["a", "b"], ["a", "c", "c"], unavailable=["a"])
    assert account["complete"] is False
    assert account["missing"] == ["b"]
    assert account["extra"] == ["c"]
    assert account["duplicates"] == ["c"]
    assert account["unavailable"] == ["a"]
    assert account["scorable"] == 0
    complete = grid_accounting(["a"], ["a"], unavailable=[])
    assert complete["complete"] is True and complete["scorable"] == 1


def test_no_torch_transformers_or_network_model_imported_by_validation_modules():
    import sys
    for name in ("habeas_model.i9_protocol_2", "habeas_model.i9img2_records",
                 "habeas_model.i9img2_stats", "habeas_model.i9_image_2"):
        __import__(name)
    assert "torch" not in sys.modules
    assert "transformers" not in sys.modules
