"""Offline evidence-matrix schema, provenance-class, and byte-drift tests."""

import copy
import json
from pathlib import Path

import pytest
from click.testing import CliRunner

from habeas_model import evidence_matrix as EM

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture(scope="module")
def obj():
    return EM.compute()


def test_closed_vocabulary_and_required_classes_are_used(obj):
    assert set(obj["closed_evidence_classes"]) == {
        "pure_seed_regeneration",
        "deterministic_algorithmic_replay",
        "external_fetch_hash_pinned",
        "recorded_inference_replay_only",
        "historical_nonreproducible",
        "external_attestation_not_offline_verifiable",
        "external_manual_legal_human_required",
        "blocked_or_absent_non_evidence",
    }
    counts = obj["summary"]["rows_by_evidence_class"]
    assert set(counts) == set(obj["closed_evidence_classes"])
    assert all(counts[name] > 0 for name in counts)
    assert sum(counts.values()) == obj["summary"]["row_count"] == len(obj["rows"])
    assert all(row["evidence_class"] in obj["closed_evidence_classes"] for row in obj["rows"])


def test_every_cited_path_exists_and_every_cited_make_target_is_real(obj):
    targets = EM.make_targets()
    for row in obj["rows"]:
        if row["verification_target"] is not None:
            assert row["verification_target"] in targets
        assert row["references"], row["id"]
        for ref in row["references"]:
            path = ROOT / ref["path"]
            assert path.is_file(), (row["id"], ref["path"])
            assert ref["sha256"] == EM.sha256_file(path)
            assert ref["bytes"] == path.stat().st_size


def test_recorded_external_manual_and_historical_rows_are_not_pure_regeneration(obj):
    by_id = {row["id"]: row for row in obj["rows"]}
    assert by_id["recorded-page-ocr-and-r0-domain-replay"]["evidence_class"] == "recorded_inference_replay_only"
    assert by_id["i9-recorded-reader-inputs"]["evidence_class"] == "recorded_inference_replay_only"
    assert by_id["funsd-recorded-engine-and-model-rows"]["evidence_class"] == "recorded_inference_replay_only"
    assert by_id["funsd-hash-pinned-corpus-dependent-scoring"]["evidence_class"] == "external_fetch_hash_pinned"
    assert by_id["withdrawn-fine-tune-row"]["evidence_class"] == "historical_nonreproducible"
    assert by_id["superseded-open-model-completions"]["evidence_class"] == "historical_nonreproducible"
    assert by_id["oracle-practitioner-review"]["evidence_class"] == "external_manual_legal_human_required"
    assert by_id["live-ci-state"]["evidence_class"] == "external_attestation_not_offline_verifiable"
    for row in obj["rows"]:
        assert row["byte_identity_scope"]
        if row["evidence_class"] == "pure_seed_regeneration":
            paths = [ref["path"] for ref in row["references"]]
            assert not any(any(marker in path for marker in EM.RECORDED_PATH_MARKERS) for path in paths)


def test_every_committed_results_file_except_matrix_is_cited_exactly_once(obj):
    cited = [ref["path"] for row in obj["rows"] for ref in row["references"] if ref["path"].startswith("results/")]
    assert len(cited) == len(set(cited))
    actual = {p.relative_to(ROOT).as_posix() for p in (ROOT / "results").rglob("*") if p.is_file()}
    actual.remove("results/evidence-matrix.json")
    assert set(cited) == actual


def test_newly_merged_l2_l3_surfaces_are_included(obj):
    by_id = {row["id"]: row for row in obj["rows"]}
    boundary = by_id["i9-study-corrected-and-boundary-replay"]
    privacy = by_id["funsd-derived-privacy-surface"]
    fidelity = by_id["evidence-fidelity-design-not-measurement"]
    assert "results/i9-image-boundary-analysis.json" in [r["path"] for r in boundary["references"]]
    assert "results/funsd-derived-privacy.json" in [r["path"] for r in privacy["references"]]
    assert "results/FUNSD-NOTICE.md" in [r["path"] for r in privacy["references"]]
    assert "docs/EVIDENCE-FIDELITY.md" in [r["path"] for r in fidelity["references"]]
    assert fidelity["evidence_class"] == "blocked_or_absent_non_evidence"


def test_validation_rejects_unknown_target_missing_path_and_recorded_pure_row(obj):
    bad_target = copy.deepcopy(obj)
    bad_target["rows"][0]["verification_target"] = "not-a-real-target"
    with pytest.raises(ValueError, match="make target"):
        EM.validate_matrix(bad_target)

    bad_path = copy.deepcopy(obj)
    bad_path["rows"][0]["references"][0]["path"] = "results/no-such-artifact.json"
    with pytest.raises(ValueError, match="cited path does not exist"):
        EM.validate_matrix(bad_path)

    bad_pure = copy.deepcopy(obj)
    pure = next(row for row in bad_pure["rows"] if row["evidence_class"] == "pure_seed_regeneration")
    pure["references"].append({"path": "results/i9-image/blank.smolvlm500m.jsonl", "role": "recorded_input"})
    with pytest.raises(ValueError, match="pure regeneration row cites recorded inference"):
        EM.validate_matrix(bad_pure)


def test_committed_json_and_markdown_are_byte_identical(obj):
    assert EM.ARTIFACT.read_text() == EM.canonical_text(obj)
    assert EM.DOC.read_text() == EM.markdown(obj)
    assert json.loads(EM.ARTIFACT.read_text()) == obj
    assert obj["byte_determinism"]["runtime_metadata_fields"] == "none"


def test_matrix_does_not_pretend_live_ci_or_badge_state_is_offline_evidence(obj):
    row = next(row for row in obj["rows"] if row["id"] == "live-ci-state")
    assert row["evidence_class"] == "external_attestation_not_offline_verifiable"
    assert row["verification_target"] is None
    text = EM.ARTIFACT.read_text() + EM.DOC.read_text()
    assert "badge-backed claim" in text
    assert "offline proof that CI passed" in text
    assert "ci passed at" not in text.lower()
    assert "![ci]" not in text.lower()


def test_cli_check_mode_compares_both_generated_surfaces():
    result = CliRunner().invoke(EM.cli, ["--check"])
    assert result.exit_code == 0, result.output
    assert "byte-identical" in result.output


def test_make_target_is_the_only_ci_added_command():
    makefile = (ROOT / "Makefile").read_text()
    workflow = (ROOT / ".github/workflows/ci.yml").read_text()
    assert "evidence-matrix-check:" in makefile
    assert "habeas_model.evidence_matrix --check" in makefile
    assert "- run: make evidence-matrix-check" in workflow
