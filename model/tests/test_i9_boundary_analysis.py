"""Round-85 boundary analysis: ratio degeneracy and Bernoulli audit events
must remain distinct, and the additive artifact must regenerate byte-exactly."""

import json
from pathlib import Path

import pytest
from click.testing import CliRunner

from habeas_model import i9_boundary_analysis as B

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture(scope="module")
def obj():
    return B.compute()


def test_corrected_weighted_ratio_is_not_given_a_bernoulli_bound(obj):
    metric = obj["corrected_replay"]["arms"]["truth_fields"]["ratio_and_rate_metrics"]["severity_weighted_recall"]
    assert metric["estimand_kind"] == "weighted_ratio"
    assert metric["bootstrap_ci95"] == [1.0, 1.0]
    assert metric["bootstrap_assessment"]["degenerate_boundary"] is True
    assert metric["bootstrap_assessment"]["boundary"] == "upper"
    assert metric["exact_bound_status"] == "not_defined_for_weighted_ratio"
    assert "exact_clopper_pearson_ci95" not in metric


def test_defined_binary_audit_event_has_exact_bound_but_is_not_ratio_bound(obj):
    audit = obj["corrected_replay"]["arms"]["truth_fields"]["bernoulli_audit_events"]["any_expected_severity_weight_missed"]
    assert audit["estimand_kind"] == "binary_bernoulli_audit_event"
    assert audit["unit"] == "violation-bearing task/page"
    assert audit["n_tasks_in_arm"] == 120
    assert audit["n_trials"] == 89
    assert audit["n_excluded_no_expected_severity_weight"] == 31
    assert audit["k_events"] == 0
    assert audit["exact_clopper_pearson_ci95"] == [0.0, 0.040601]
    assert "not an upper or lower bound" in audit["relationship_to_ratio_metrics"]
    assert "weighted-ratio" in audit["relationship_to_ratio_metrics"]


def test_degenerate_scan_counts_and_estimand_labels(obj):
    summary = obj["summary"]
    assert summary["n_corrected_degenerate_boundary_cells"] == 12
    assert summary["n_corrected_degenerate_boundary_cells_by_estimand_kind"] == {
        "binary_task_proportion": 2,
        "count_rate": 4,
        "weighted_ratio": 6,
    }
    assert summary["n_frozen_degenerate_boundary_cells"] == 38
    assert summary["n_frozen_degenerate_boundary_cells_by_estimand_kind"] == {
        "binary_task_proportion": 11,
        "count_rate": 4,
        "ratio_of_sums": 17,
        "weighted_ratio": 6,
    }
    assert summary["n_frozen_contrast_zero_width_cells"] == 4
    assert summary["n_frozen_contrast_degenerate_boundary_cells"] == 1
    ratio_cells = [c for c in obj["corrected_replay"]["degenerate_scan"]["degenerate_boundary_cells"]
                   if c["estimand_kind"] == "weighted_ratio"]
    assert ratio_cells
    assert all(c["exact_bound_status"] == "not_defined_for_weighted_ratio" for c in ratio_cells)


def test_frozen_scan_preserves_existing_binary_cp_without_extending_it_to_ratios(obj):
    cells = obj["frozen_study_degenerate_scan"]["degenerate_boundary_cells"]
    truth_recall = next(c for c in cells if c["arm"] == "truth_fields" and c["metric"] == "severity_weighted_recall")
    assert truth_recall["estimand_kind"] == "weighted_ratio"
    assert "existing_exact_binomial_ci95" not in truth_recall
    truth_exact = next(c for c in cells if c["arm"] == "truth_fields" and c["metric"] == "exact_set")
    assert truth_exact["estimand_kind"] == "binary_task_proportion"
    assert truth_exact["existing_exact_binomial_ci95"] == [0.9697, 1.0]


def test_paired_difference_is_not_mislabeled_as_bernoulli_or_interior_boundary(obj):
    cells = obj["frozen_study_contrast_zero_width_scan"]["zero_width_cells"]
    parse_boundary = next(c for c in cells if c["contrast"] == "vlm_minus_blank_page" and c["metric"] == "parse_rate")
    assert parse_boundary["estimand_kind"] == "paired_difference_of_binary_task_proportion"
    assert parse_boundary["degenerate_boundary"] is True
    assert parse_boundary["boundary"] == "upper"
    assert "not a Bernoulli proportion" in parse_boundary["exact_interval_context"]
    exact_interior = next(c for c in cells if c["contrast"] == "vlm_minus_blank_page" and c["metric"] == "exact_set")
    assert exact_interior["bootstrap_ci95"] == [0.0, 0.0]
    assert exact_interior["degenerate_boundary"] is False
    assert exact_interior["boundary"] is None


def test_committed_artifact_is_byte_identical_to_regeneration(obj):
    committed = B.OUT.read_text()
    assert committed == B.canonical_text(obj)
    assert json.loads(committed) == obj
    assert obj["byte_determinism"]["runtime_metadata_fields"] == "none"


def test_check_mode_compares_bytes_exactly():
    runner = CliRunner()
    ok = runner.invoke(B.cli, ["--check", str(B.OUT)])
    assert ok.exit_code == 0, ok.output
    assert "matches byte-deterministic boundary regeneration" in ok.output


def test_no_lane_forbidden_surface_was_needed():
    assert B.OUT.relative_to(ROOT) == Path("results/i9-image-boundary-analysis.json")
