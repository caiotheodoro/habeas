"""Fixture/mutation tests for the prefreeze adversarial scoring machinery."""

from __future__ import annotations

import copy
import json
from pathlib import Path

import pytest

from habeas_model.adversarial_prefreeze import (
    ARTIFACT_STATUS,
    PREDICTION_SCHEMA,
    RECORDING_CONTRACT,
    artifact_bytes,
    build_artifact,
    canonical_bytes,
    check_artifact,
    classify_prediction_row,
    score_arm_rows,
    validate_artifact,
    validate_prediction_row,
    write_artifact,
    write_replay_artifact,
)

PASS_RAW = '{"verdict":"PASS","violations":[]}'


def _oracle_raw(case: dict) -> str:
    return json.dumps(case["task"]["expected"], separators=(",", ":"), ensure_ascii=False)


def _row(case: dict, condition: str, raw: str | None, *, event: str = "completed", role: str = "fixture", arm: str = "fixture-arm") -> dict:
    return {
        "schema": PREDICTION_SCHEMA,
        "case_id": case["case_id"],
        "arm": arm,
        "condition": condition,
        "channel": "structured_text",
        "capture_event": event,
        "raw_completion": raw,
        "input_sha256": case["input_bindings"][condition]["structured_text"],
        "provenance": {
            "recorded_by": "pytest synthetic fixture",
            "recording_contract": RECORDING_CONTRACT,
            "evidence_role": role,
        },
    }


def _complete_fixture_rows(artifact: dict) -> list[dict]:
    rows = []
    for case in artifact["cases"]:
        rows.append(_row(case, "linked", _oracle_raw(case)))
        rows.append(_row(case, "wrong_case", PASS_RAW))
        rows.append(_row(case, "blank_input", PASS_RAW))
    return rows


def test_artifact_is_deterministic_unscored_and_byte_checked(tmp_path: Path):
    first = build_artifact()
    second = build_artifact()
    assert first == second
    assert first["status"] == ARTIFACT_STATUS
    assert first["artifact_role"] == "input_labels_only"
    assert len(first["cases"]) == 142
    scan = first["scoring_contract"]["oracle_output_contract_scan"]
    assert scan["n_valid"] == 141
    assert scan["n_invalid"] == 1
    assert scan["invalid_case_ids"] == ["adv-1-combination-unknown-doc"]
    assert scan["status"].endswith("not a model outcome")
    assert first["input_channels"]["rendered_page"]["status"] == "not_frozen"
    assert validate_artifact(copy.deepcopy(first)) == first
    out = tmp_path / "adversarial-suite.json"
    digest = write_artifact(out)
    assert check_artifact(out) == digest
    assert out.read_bytes() == artifact_bytes()
    with pytest.raises(FileExistsError, match="refusing to overwrite"):
        write_artifact(out)


def test_artifact_reconstruction_rejects_label_or_hash_mutation():
    artifact = build_artifact()
    mutated = copy.deepcopy(artifact)
    mutated["cases"][0]["label_sha256"] = "0" * 64
    with pytest.raises(ValueError, match="does not reconstruct exactly"):
        validate_artifact(mutated)
    mutated = copy.deepcopy(artifact)
    mutated["cases"][0]["task"]["expected"]["verdict"] = "FLAG" if mutated["cases"][0]["task"]["expected"]["verdict"] == "PASS" else "PASS"
    with pytest.raises(ValueError, match="does not reconstruct exactly"):
        validate_artifact(mutated)


def test_complete_fixture_grid_classifies_false_fill_and_never_calls_it_absence():
    artifact = build_artifact()
    rows = _complete_fixture_rows(artifact)
    replay = score_arm_rows(artifact, rows, arm="fixture-arm")
    assert replay["status"] == "complete_fixture_validation"
    assert replay["publication_status"] == "fixture_validation_not_model_evidence"
    assert replay["is_model_evidence"] is False
    assert replay["n_rows"] == 426
    assert replay["linked"]["exact_instance_multiset_k"] == 141
    assert replay["linked"]["exact_instance_multiset_rate"] == round(141 / 142, 6)
    assert replay["class_counts"]["false_fill"] == 284
    assert replay["class_counts"]["invalid_output"] == 1
    assert replay["controls"]["wrong_case"]["false_fill"] == 142
    assert replay["controls"]["blank_input"]["false_fill"] == 142
    assert replay["controls"]["wrong_case"]["correct_absence_misclassified"] == 0
    assert "correct_linked_absence" in replay["class_counts"]
    assert "correct_linked_detection" in replay["class_counts"]


def test_empty_invalid_abstained_and_unavailable_are_distinct_classes():
    artifact = build_artifact()
    case = artifact["cases"][0]
    empty = classify_prediction_row(_row(case, "linked", "  \n\t", event="empty_capture"), artifact)
    assert empty["classification"] == "empty_output"
    invalid = classify_prediction_row(_row(case, "linked", "I abstain from answering"), artifact)
    assert invalid["classification"] == "invalid_output"
    assert invalid["classification"] != "explicit_abstention"
    abstained = classify_prediction_row(_row(case, "linked", None, event="explicit_abstention"), artifact)
    assert abstained["classification"] == "explicit_abstention"
    unavailable = classify_prediction_row(_row(case, "linked", None, event="unavailable"), artifact)
    assert unavailable["classification"] == "unavailable_evidence"


def test_unavailable_evidence_makes_replay_incomplete_not_zero_or_abstention():
    artifact = build_artifact()
    rows = _complete_fixture_rows(artifact)
    case = artifact["cases"][0]
    rows[0] = _row(case, "linked", None, event="unavailable")
    replay = score_arm_rows(artifact, rows, arm="fixture-arm")
    assert replay["status"] == "incomplete_unavailable_evidence"
    assert replay["n_unavailable"] == 1
    assert replay["linked"]["exact_instance_multiset_rate"] is None
    assert replay["class_counts"]["unavailable_evidence"] == 1
    assert replay["class_counts"].get("explicit_abstention", 0) == 0


def test_missing_duplicate_extra_or_wrongly_bound_rows_fail_closed():
    artifact = build_artifact()
    rows = _complete_fixture_rows(artifact)
    with pytest.raises(ValueError, match="incomplete or wrong scoring grid"):
        score_arm_rows(artifact, rows[:-1], arm="fixture-arm")
    with pytest.raises(ValueError, match="duplicate prediction cells"):
        score_arm_rows(artifact, rows + [rows[0]], arm="fixture-arm")
    bad = copy.deepcopy(rows[0])
    bad["unexpected"] = "cannot be smuggled"
    with pytest.raises(ValueError, match="keys differ"):
        validate_prediction_row(bad, artifact)
    bad = copy.deepcopy(rows[0])
    bad["input_sha256"] = "0" * 64
    with pytest.raises(ValueError, match="input hash does not match"):
        validate_prediction_row(bad, artifact)
    rendered = copy.deepcopy(rows[0])
    rendered["channel"] = "rendered_page"
    with pytest.raises(ValueError, match="no frozen input binding"):
        validate_prediction_row(rendered, artifact)


def test_scoring_does_not_mutate_artifact_or_rows():
    artifact = build_artifact()
    rows = _complete_fixture_rows(artifact)
    artifact_before = canonical_bytes(artifact)
    rows_before = copy.deepcopy(rows)
    score_arm_rows(artifact, rows, arm="fixture-arm")
    assert canonical_bytes(artifact) == artifact_before
    assert rows == rows_before


def test_fixture_cannot_be_written_as_model_evidence_and_outcomes_are_not_overwritten(tmp_path: Path):
    artifact = build_artifact()
    replay = score_arm_rows(artifact, _complete_fixture_rows(artifact), arm="fixture-arm")
    with pytest.raises(ValueError, match="fixture or non-model"):
        write_replay_artifact(tmp_path / "replay.json", replay)

    simple_relabel = copy.deepcopy(replay)
    simple_relabel["evidence_role"] = "model_inference"
    simple_relabel["is_model_evidence"] = True
    simple_relabel["status"] = "complete_model_replay"
    simple_relabel["publication_status"] = "model_replay_input_only"
    with pytest.raises(ValueError, match="provenance disagrees"):
        write_replay_artifact(tmp_path / "simple-relabel.json", simple_relabel)

    model_marked_shape = copy.deepcopy(simple_relabel)
    for row in model_marked_shape["rows"]:
        row["provenance"]["evidence_role"] = "model_inference"
    existing = tmp_path / "existing.json"
    existing.write_bytes(b"frozen outcome bytes")
    with pytest.raises(FileExistsError, match="refusing to overwrite"):
        write_replay_artifact(existing, model_marked_shape)
    assert existing.read_bytes() == b"frozen outcome bytes"

    unavailable_rows = _complete_fixture_rows(artifact)
    first_case = artifact["cases"][0]
    unavailable_rows[0] = _row(first_case, "linked", None, event="unavailable")
    incomplete = score_arm_rows(artifact, unavailable_rows, arm="fixture-arm")
    incomplete["evidence_role"] = "model_inference"
    incomplete["is_model_evidence"] = True
    incomplete["publication_status"] = "model_replay_input_only"
    for row in incomplete["rows"]:
        row["provenance"]["evidence_role"] = "model_inference"
    with pytest.raises(ValueError, match="incomplete or unavailable"):
        write_replay_artifact(tmp_path / "incomplete.json", incomplete)
