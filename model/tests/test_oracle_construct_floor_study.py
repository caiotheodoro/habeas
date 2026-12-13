"""Focused OCF-1 deterministic comparator/construct-study tests.

These tests are focused module gates, not the repository's full validation run.
"""
import json
import shutil
from pathlib import Path

import pytest

from habeas_model import oracle_construct_floor_protocol as P
from habeas_model import oracle_construct_floor_study as S

ROOT = Path(__file__).resolve().parents[2]
ARTIFACT = ROOT / "results" / "oracle-construct-floor-study.json"


@pytest.fixture(scope="module")
def artifact():
    return json.loads(ARTIFACT.read_text(encoding="utf-8"))


def test_input_is_pinned_and_reconstructs_exactly():
    obj, tasks, inputs = S.load_and_validate_input(ROOT)
    assert len(obj["cases"]) == len(tasks) == 142
    assert len(inputs) == 426
    first = obj["cases"][0]
    assert S.sha256_text(inputs[f"{first['case_id']}/linked"]) == first["input_bindings"]["linked"]["structured_text"]
    source = first["input_bindings"]["wrong_case"]["source_case_id"]
    assert inputs[f"{first['case_id']}/wrong_case"] == inputs[f"{source}/linked"]
    assert inputs[f"{first['case_id']}/blank_input"] == ""


def test_grid_is_exact_once_ordered_and_digest_bound(artifact):
    grid = artifact["grid"]
    rows = grid["rows"]
    assert artifact["schema"] == "habeas.oracle-construct-floor-study/v1"
    assert artifact["status"] == "deterministic_comparator_measurement_not_model_evidence"
    assert grid["row_count"] == len(rows) == 2556
    cases = json.loads((ROOT / "results" / "adversarial-suite.json").read_text())["cases"]
    expected = []
    for case in cases:
        for condition in P.CONDITIONS:
            for arm in P.ARMS:
                expected.append((case["case_id"], condition, arm))
    assert [(r["case_id"], r["condition"], r["arm"]) for r in rows] == expected
    assert len({(r["case_id"], r["condition"], r["arm"]) for r in rows}) == 2556
    assert all(set(r) == set(P.GRID_ROW_KEYS) for r in rows)
    assert all(len(r["input_sha256"]) == len(r["output_sha256"]) == 64 for r in rows)
    assert "raw_completion" not in artifact and "raw_output" not in artifact


def test_scoring_rows_are_exact_integers_and_control_fail_closed(artifact):
    rows = artifact["grid"]["rows"]
    for row in rows:
        if row["condition"] == "linked":
            for scorer in ("strict", "contract"):
                assert isinstance(row[scorer]["exact_instance_multiset"], bool)
                assert isinstance(row[scorer]["caught_weight_tenths"], int)
                assert isinstance(row[scorer]["total_weight_tenths"], int)
        else:
            assert row["strict"] is None and row["contract"] is None
            if row["parse_status"] == "parsed":
                assert row["classification"] == "false_fill"
    never = [r for r in rows if r["arm"] == "never_parses" and r["condition"] == "linked"]
    assert all(r["parse_status"] == "empty_output" for r in never)
    assert all(r["strict"]["caught_weight_tenths"] == 0 for r in never)
    blank = [r for r in rows if r["arm"] == "prompt_text_to_oracle" and r["condition"] == "blank_input"]
    assert all(r["parse_status"] == "empty_output" for r in blank)


def test_construct_audits_and_predictions_are_registered_shape(artifact):
    audit = artifact["construct_audit"]
    rt = audit["strict_output_oracle_round_trip"]
    assert rt["valid_count"] == 141 and rt["invalid_count"] == 1
    assert rt["invalid_case_ids"] == ["adv-1-combination-unknown-doc"]
    assert rt["collision_classes"][0]["class"] == "document_cause_for_unlisted_document_type"
    cat = audit["category_metamorphic"]
    assert cat["eligible_case_count"] + cat["ineligible_case_count"] == 142
    assert cat["valid_pair_comparisons"]["pair_count"] == cat["eligible_case_count"] * 6
    assert cat["invalid_probe_comparisons"]["row_count"] == cat["eligible_case_count"] * 5
    assert audit["same_author_second_checker"]["total"]["form_count"] == 142 + cat["eligible_case_count"] * 9
    assert len(artifact["fixed_suite_contrasts"]) == 3
    assert len(artifact["predictions"]) == len(P.SUBSTANTIVE_EXPECTATIONS) == 8
    assert {r["verdict"] for r in artifact["predictions"]} <= {"pass", "missed"}
    assert artifact["absences"]["category_document_consistency"] == "out_of_scope_no_independent_review"


def test_checker_accepts_committed_bytes_twice():
    assert S.check_artifact(ARTIFACT) == S.check_artifact(ARTIFACT)


def test_writer_emits_byte_identical_artifact_repeatedly(tmp_path):
    path = tmp_path / "oracle-construct-floor-study.json"
    digest = S.write_artifact(path)
    assert digest == S.sha256_bytes(ARTIFACT.read_bytes())
    assert path.read_bytes() == ARTIFACT.read_bytes()
    assert S.write_artifact(path) == digest
    assert path.read_bytes() == ARTIFACT.read_bytes()


def test_strict_byte_mutations_fail(tmp_path):
    original = ARTIFACT.read_bytes()
    mutations = {
        "one_byte": original[:100] + b"X" + original[101:],
        "no_terminal_lf": original.rstrip(b"\n"),
        "double_terminal_lf": original + b"\n",
        "duplicate_key": original.replace(b'"schema"', b'"schema_dup","schema"', 1),
        "float_inserted": original.replace(b'"row_count": 2556', b'"row_count": 2556.0', 1),
    }
    for name, raw in mutations.items():
        path = tmp_path / f"{name}.json"
        path.write_bytes(raw)
        with pytest.raises((ValueError, TypeError, KeyError)):
            S.check_artifact(path)


def test_missing_or_wrong_input_digest_refuses_generation(tmp_path):
    (tmp_path / "results").mkdir()
    target = tmp_path / "results" / "adversarial-suite.json"
    shutil.copy(ROOT / "results" / "adversarial-suite.json", target)
    raw = bytearray(target.read_bytes())
    raw[-10] ^= 1
    target.write_bytes(bytes(raw))
    with pytest.raises(ValueError, match="pinned SHA-256"):
        S.load_and_validate_input(tmp_path)
