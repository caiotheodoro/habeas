"""Boundary-statistics primitives: degeneracy labels stay distinct from exact
Bernoulli intervals."""

import math

import pytest

from habeas_forge.boundary_stats import assess_bootstrap_interval, bernoulli_audit_bound, ratio_bootstrap_record
from habeas_forge.score_ci import exact_binomial_ci


def test_clopper_pearson_known_boundary_cases():
    assert exact_binomial_ci(0, 10) == [0.0, 0.308497]
    assert exact_binomial_ci(10, 10) == [0.691503, 1.0]
    assert exact_binomial_ci(0, 89) == [0.0, 0.040601]
    assert exact_binomial_ci(89, 89) == [0.959399, 1.0]
    # The boundary formulas are 1 - (alpha/2)^(1/n) and (alpha/2)^(1/n).
    assert exact_binomial_ci(0, 10)[1] == round(1.0 - math.pow(0.025, 1.0 / 10.0), 6)
    assert exact_binomial_ci(10, 10)[0] == round(math.pow(0.025, 1.0 / 10.0), 6)


def test_zero_width_bootstrap_boundary_detection():
    lower = assess_bootstrap_interval([0.0, 0.0])
    upper = assess_bootstrap_interval([1.0, 1.0])
    interior = assess_bootstrap_interval([0.2, 0.2])
    ordinary = assess_bootstrap_interval([0.2, 0.8])
    assert lower["degenerate_boundary"] is True and lower["boundary"] == "lower"
    assert upper["degenerate_boundary"] is True and upper["boundary"] == "upper"
    assert "not a finite-sample confidence statement" in upper["interpretation"]
    assert interior["zero_width"] is True and interior["degenerate_boundary"] is False
    assert ordinary["zero_width"] is False and ordinary["degenerate_boundary"] is False
    assert assess_bootstrap_interval([None, None])["status"] == "missing_or_malformed"


def test_ratio_record_never_fabricates_an_exact_bernoulli_bound():
    rec = ratio_bootstrap_record(
        estimand="sum caught severity weight / sum expected severity weight",
        estimand_kind="weighted_ratio",
        unit="task/page",
        value=1.0,
        ci95=[1.0, 1.0],
    )
    assert rec["bootstrap_assessment"]["degenerate_boundary"] is True
    assert rec["exact_bound_status"] == "not_defined_for_weighted_ratio"
    assert "exact_clopper_pearson_ci95" not in rec
    assert "silently change the estimand" in rec["exact_bound_note"]
    count_at_one = ratio_bootstrap_record(
        estimand="false-positive violation rows / pages",
        estimand_kind="count_rate",
        unit="task/page",
        value=1.0,
        ci95=[1.0, 1.0],
        upper_boundary=None,
    )
    assert count_at_one["bootstrap_assessment"]["zero_width"] is True
    assert count_at_one["bootstrap_assessment"]["degenerate_boundary"] is False
    assert count_at_one["bootstrap_assessment"]["upper_boundary"] is None
    count_at_zero = ratio_bootstrap_record(
        estimand="false-positive violation rows / pages",
        estimand_kind="count_rate",
        unit="task/page",
        value=0.0,
        ci95=[0.0, 0.0],
        upper_boundary=None,
    )
    assert count_at_zero["bootstrap_assessment"]["degenerate_boundary"] is True
    assert count_at_zero["bootstrap_assessment"]["boundary"] == "lower"
    with pytest.raises(ValueError, match="not a ratio/rate"):
        ratio_bootstrap_record(estimand="binary", estimand_kind="binary_task_proportion",
                               unit="task/page", value=1.0, ci95=[1.0, 1.0])


def test_bernoulli_audit_bound_is_explicitly_a_different_estimand():
    audit = bernoulli_audit_bound(
        event="any_expected_severity_weight_missed",
        definition="caught severity weight is below expected severity weight on a violation-bearing page",
        unit="violation-bearing task/page",
        k_events=0,
        n_trials=89,
        clustering_caveat="independent-trial calculation; clustering would narrow it",
    )
    assert audit["estimand_kind"] == "binary_bernoulli_audit_event"
    assert audit["observed_event_rate"] == 0.0
    assert audit["exact_clopper_pearson_ci95"] == [0.0, 0.040601]
    assert "not an upper or lower bound" in audit["relationship_to_ratio_metrics"]
    with pytest.raises(ValueError):
        bernoulli_audit_bound(event="x", definition="x", unit="page", k_events=1,
                              n_trials=0, clustering_caveat="x")
