"""Fixture/mutation tests for the prefreeze adversarial scoring machinery."""

from __future__ import annotations

import copy
import json
from pathlib import Path

import pytest

import habeas_model.adversarial_prefreeze as prefreeze
from habeas_model.adversarial_prefreeze import (
    ARTIFACT_STATUS,
    INPUT_ARTIFACT_SHA256,
    PREDICTION_SCHEMA,
    RECORDING_CONTRACT,
    artifact_bytes,
    artifact_digest,
    build_artifact,
    canonical_bytes,
    check_artifact,
    classify_prediction_row,
    validate_artifact,
    validate_prediction_row,
    write_artifact,
)
from habeas_model.adversarial_replay import score_arm_rows, validate_replay, write_replay_artifact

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


def _writer_control_rows(artifact: dict) -> list[dict]:
    """Synthetic writer-contract rows: a provenance positive control, never a measurement."""
    rows = copy.deepcopy(_complete_fixture_rows(artifact))
    for row in rows:
        row["arm"] = "writer-contract-positive-control"
        row["provenance"]["recorded_by"] = "pytest synthetic writer positive control; no inference or measurement claim"
        row["provenance"]["evidence_role"] = "model_inference"
    return rows


def test_artifact_is_deterministic_unscored_byte_checked_and_digest_pinned(tmp_path: Path):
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
    assert artifact_digest(first) == INPUT_ARTIFACT_SHA256
    assert validate_artifact(copy.deepcopy(first)) == first
    out = tmp_path / "adversarial-suite.json"
    digest = write_artifact(out)
    assert digest == INPUT_ARTIFACT_SHA256
    assert check_artifact(out) == digest
    assert out.read_bytes() == artifact_bytes()
    with pytest.raises(FileExistsError, match="refusing to overwrite"):
        write_artifact(out)


def test_fixed_input_artifact_pin_rejects_byte_and_builder_drift(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    out = tmp_path / "adversarial-suite.json"
    write_artifact(out)
    mutated = bytearray(out.read_bytes())
    mutated[-2] = ord("0") if mutated[-2] != ord("0") else ord("1")
    drifted_bytes = tmp_path / "drifted-bytes.json"
    drifted_bytes.write_bytes(bytes(mutated))
    with pytest.raises(ValueError, match="pinned frozen input artifact SHA-256"):
        check_artifact(drifted_bytes)

    drifted = build_artifact()
    drifted["suite"]["cases"] = 141
    monkeypatch.setattr(prefreeze, "build_artifact", lambda: drifted)
    with pytest.raises(ValueError, match="builder drifted from the pinned frozen input artifact SHA-256"):
        write_artifact(tmp_path / "builder-drift.json")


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
    assert replay["input_artifact_sha256"] == INPUT_ARTIFACT_SHA256
    assert replay["n_cases"] == 142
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
    # Valid fixture positive control: exact recomputation accepts the scorer product.
    assert validate_replay(replay, artifact, rows, arm="fixture-arm") == replay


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
    assert validate_replay(replay, artifact, rows, arm="fixture-arm") == replay


def test_missing_duplicate_extra_or_wrongly_bound_rows_fail_closed():
    artifact = build_artifact()
    rows = _complete_fixture_rows(artifact)
    with pytest.raises(ValueError, match="complete-grid cardinality|incomplete or wrong scoring grid"):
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
    bad = copy.deepcopy(rows[0])
    bad["case_id"] = "not-a-canonical-case"
    with pytest.raises(ValueError, match="unknown case"):
        validate_prediction_row(bad, artifact)
    bad = copy.deepcopy(rows[0])
    bad["raw_completion"] = None
    with pytest.raises(ValueError, match="must carry exact raw completion bytes"):
        validate_prediction_row(bad, artifact)
    bad = copy.deepcopy(rows[0])
    bad["provenance"]["recording_contract"] = "wrong-contract"
    with pytest.raises(ValueError, match="recording contract is wrong"):
        validate_prediction_row(bad, artifact)
    rendered = copy.deepcopy(rows[0])
    rendered["channel"] = "rendered_page"
    with pytest.raises(ValueError, match="no frozen input binding"):
        validate_prediction_row(rendered, artifact)


def test_replay_recomputation_rejects_hand_shaped_grid_digest_and_aggregate_mutations():
    artifact = build_artifact()
    rows = _complete_fixture_rows(artifact)
    replay = score_arm_rows(artifact, rows, arm="fixture-arm")

    def rejected(mutate, label: str):
        bad = copy.deepcopy(replay)
        mutate(bad)
        with pytest.raises(ValueError, match="recomputed from canonical inputs and original rows"):
            validate_replay(bad, artifact, rows, arm="fixture-arm"), label

    def incomplete_grid(bad):
        removed = bad["rows"].pop()
        bad["n_rows"] -= 1
        bad["class_counts"][removed["classification"]] -= 1

    def missing_controls(bad):
        bad["rows"] = [row for row in bad["rows"] if row["condition"] != "blank_input"]
        bad["n_rows"] = len(bad["rows"])
        bad["class_counts"]["false_fill"] -= 142

    def duplicate_cell(bad):
        bad["rows"][1] = copy.deepcopy(bad["rows"][0])

    rejected(incomplete_grid, "hand-shaped incomplete grid")
    rejected(lambda bad: bad.update(input_artifact_sha256="0" * 64), "wrong input artifact digest")
    rejected(lambda bad: bad["class_counts"].update(false_fill=0), "contradictory class counts")
    rejected(lambda bad: bad["linked"].update(exact_instance_multiset_k=0, exact_instance_multiset_rate=0.0), "false exactness counts/rates")
    rejected(lambda bad: bad["rows"][0].update(case_id="unknown-case"), "unknown case id in replay row")
    rejected(duplicate_cell, "duplicate replay cell")
    rejected(missing_controls, "missing control cells")
    rejected(lambda bad: bad.update(n_cases=141), "wrong grid metadata")
    rejected(lambda bad: bad["linked"]["strict_numerator_denominators"].update(total=0), "contradictory numerator denominator")
    rejected(lambda bad: bad["controls"]["wrong_case"].update(false_fill=0, false_fill_rate=0.0), "contradictory control slice")
    rejected(lambda bad: bad["families"][next(iter(bad["families"]))].update(exact_k=0, exact_rate=0.0), "contradictory family slice")
    rejected(lambda bad: bad.update(channel="rendered_page"), "wrong channel grid metadata")
    rejected(lambda bad: bad.update(n_unavailable=1, status="incomplete_unavailable_evidence"), "contradictory unavailable/status metadata")


def test_simple_fixture_to_model_replay_relabel_fails_recomputation():
    artifact = build_artifact()
    rows = _complete_fixture_rows(artifact)
    replay = score_arm_rows(artifact, rows, arm="fixture-arm")
    relabelled = copy.deepcopy(replay)
    relabelled["evidence_role"] = "model_inference"
    relabelled["is_model_evidence"] = True
    relabelled["status"] = "complete_model_replay"
    relabelled["publication_status"] = "model_replay_input_only"
    for row in relabelled["rows"]:
        row["provenance"]["evidence_role"] = "model_inference"
    with pytest.raises(ValueError, match="recomputed from canonical inputs and original rows"):
        validate_replay(relabelled, artifact, rows, arm="fixture-arm")


def test_scoring_does_not_mutate_artifact_or_rows():
    artifact = build_artifact()
    rows = _complete_fixture_rows(artifact)
    artifact_before = canonical_bytes(artifact)
    rows_before = copy.deepcopy(rows)
    score_arm_rows(artifact, rows, arm="fixture-arm")
    assert canonical_bytes(artifact) == artifact_before
    assert rows == rows_before


def test_writer_rejects_fixture_incomplete_unknown_missing_raw_and_overwrite(tmp_path: Path):
    artifact = build_artifact()
    rows = _complete_fixture_rows(artifact)
    with pytest.raises(ValueError, match="fixture or non-model"):
        write_replay_artifact(tmp_path / "fixture.json", artifact, rows, arm="fixture-arm")

    # A replay object is not a substitute for the canonical artifact plus original rows.
    replay = score_arm_rows(artifact, rows, arm="fixture-arm")
    with pytest.raises(ValueError, match="artifact keys differ"):
        write_replay_artifact(tmp_path / "self-shaped.json", replay, rows, arm="fixture-arm")

    with pytest.raises(ValueError, match="complete-grid cardinality|incomplete or wrong scoring grid"):
        write_replay_artifact(tmp_path / "missing.json", artifact, rows[:-1], arm="fixture-arm")

    unknown_rows = copy.deepcopy(rows)
    unknown_rows[0]["case_id"] = "unknown-case"
    with pytest.raises(ValueError, match="unknown case"):
        write_replay_artifact(tmp_path / "unknown.json", artifact, unknown_rows, arm="fixture-arm")

    missing_raw = copy.deepcopy(rows)
    missing_raw[0]["raw_completion"] = None
    with pytest.raises(ValueError, match="must carry exact raw completion bytes"):
        write_replay_artifact(tmp_path / "missing-raw.json", artifact, missing_raw, arm="fixture-arm")

    # Synthetic provenance positive control only: this is harness validation, not inference or a measurement.
    model_rows = _writer_control_rows(artifact)
    existing = tmp_path / "existing.json"
    existing.write_bytes(b"frozen outcome bytes")
    with pytest.raises(FileExistsError, match="refusing to overwrite"):
        write_replay_artifact(existing, artifact, model_rows, arm="writer-contract-positive-control")
    assert existing.read_bytes() == b"frozen outcome bytes"

    unavailable_rows = copy.deepcopy(model_rows)
    unavailable_rows[0]["capture_event"] = "unavailable"
    unavailable_rows[0]["raw_completion"] = None
    with pytest.raises(ValueError, match="incomplete or unavailable"):
        write_replay_artifact(tmp_path / "incomplete.json", artifact, unavailable_rows, arm="writer-contract-positive-control")


def test_writer_positive_control_writes_exact_recomputed_product_in_temp(tmp_path: Path):
    artifact = build_artifact()
    rows = _writer_control_rows(artifact)
    expected = score_arm_rows(artifact, rows, arm="writer-contract-positive-control")
    out = tmp_path / "writer-positive-control.json"
    digest = write_replay_artifact(out, artifact, rows, arm="writer-contract-positive-control")
    written = json.loads(out.read_text(encoding="utf-8"))
    # This is a temporary synthetic writer-contract control. It is not inference,
    # not a model outcome, and not evidence that external provenance was honest.
    assert written == expected
    assert validate_replay(written, artifact, rows, arm="writer-contract-positive-control") == written
    assert digest == prefreeze.sha256_bytes(out.read_bytes())
    assert written["input_artifact_sha256"] == INPUT_ARTIFACT_SHA256
