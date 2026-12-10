"""Construct-fidelity tests for the additive evidence-localization helper.

These tests pin the round-85 distinction: the frozen exactness cell is
identity exactness over `(type,severity,cause)`, while field localization is
a separate, deliberately narrow machine-checkable construct. Neither is full
semantic evidence fidelity.
"""

from pathlib import Path

import pytest

from habeas_forge.evidence_fidelity import (
    field_localization_row,
    identity_exact_multiset,
    normalize_field_path,
    summarize_field_localization,
)
from habeas_forge.schema import Severity, Verdict, Violation, ViolationType
from habeas_forge.score import score_predictions
from habeas_forge.verify import TYPE_CFR


def _v(vtype: ViolationType = ViolationType.REMOTE_EXAM_INVALID,
       severity: Severity = Severity.HIGH,
       field: str = "SECTION2.REMOTE_EXAM",
       cause: str = "remote:enrollment") -> Violation:
    return Violation(
        type=vtype,
        severity=severity,
        field=field,
        observed="remote examination used without E-Verify enrollment",
        expected="employer enrolled in E-Verify in good standing",
        cfr=TYPE_CFR[vtype],
        correction="revert to in-person physical examination or enroll in E-Verify",
        cause=cause,
    )


def _flag(*violations: Violation) -> Verdict:
    return Verdict(verdict="FLAG" if violations else "PASS", violations=list(violations))


def test_literal_x_narrative_zero_localization_while_identity_exactness_remains_possible():
    oracle = _v()
    predicted_row = oracle.model_copy(update={
        "field": "x",
        "observed": "x",
        "expected": "x",
        "correction": "x",
    })
    expected, predicted = _flag(oracle), _flag(predicted_row)

    frozen = score_predictions(expected, predicted)
    assert frozen["exact_instance_multiset"] == 1.0
    row = field_localization_row(expected, predicted)
    assert row["identity_exact_multiset"] == 1.0
    assert row["field_localization_correct"] == 0.0
    assert row["field_localization_total"] == 1.0
    assert row["field_localization_accuracy"] == 0.0


def test_frozen_scorer_output_shape_is_not_extended_by_this_helper():
    expected = _flag(_v())
    frozen = score_predictions(expected, expected)
    assert set(frozen) == {
        "caught", "total", "fp", "parsed", "verdict_correct",
        "cfr_correct", "cfr_total", "exact_instance_multiset",
    }
    assert "identity_exact_multiset" not in frozen
    assert "field_localization_accuracy" not in frozen


def test_correct_canonical_field_receives_credit_after_only_path_normalization():
    oracle = _v()
    predicted_row = oracle.model_copy(update={"field": "  section2.remote_exam\n"})
    row = field_localization_row(_flag(oracle), _flag(predicted_row))
    assert row["field_localization_correct"] == 1.0
    assert row["field_localization_total"] == 1.0
    assert row["field_localization_accuracy"] == 1.0
    assert normalize_field_path("  section2.remote_exam\n") == "SECTION2.REMOTE_EXAM"


def test_wrong_field_is_zero_even_when_oracle_prose_is_copied_verbatim():
    """Copying oracle narrative cannot rescue a wrong locator: there is no
    free-text similarity or template-imitation component to game."""
    oracle = _v()
    predicted_row = oracle.model_copy(update={"field": "SECTION2.DOCUMENTS"})
    row = field_localization_row(_flag(oracle), _flag(predicted_row))
    assert row["identity_exact_multiset"] == 1.0
    assert row["field_localization_accuracy"] == 0.0


def test_empty_localization_denominators_are_null_not_perfect():
    clean_expected = _flag()
    clean_predicted = _flag()
    clean_row = field_localization_row(clean_expected, clean_predicted)
    assert clean_row["identity_exact_multiset"] == 1.0
    assert clean_row["field_localization_total"] == 0.0
    assert clean_row["field_localization_accuracy"] is None

    violation_expected = _flag(_v())
    unparsed_row = field_localization_row(violation_expected, None)
    assert unparsed_row["identity_exact_multiset"] == 0.0
    assert unparsed_row["field_localization_total"] == 0.0
    assert unparsed_row["field_localization_accuracy"] is None

    summary = summarize_field_localization([clean_row, unparsed_row])
    assert summary["n_tasks"] == 2.0
    assert summary["field_localization_total"] == 0.0
    assert summary["field_localization_accuracy"] is None


def test_false_positive_only_has_no_localization_denominator():
    """An unmatched false positive has no expected counterpart to localize;
    it is already charged by the main scorer's false-positive count."""
    predicted_only = _v()
    row = field_localization_row(_flag(), _flag(predicted_only))
    assert row["identity_exact_multiset"] == 0.0
    assert row["field_localization_total"] == 0.0
    assert row["field_localization_accuracy"] is None


def test_localization_is_order_independent_among_semantic_ties_and_cannot_change_coverage():
    """One expected row plus two semantically identical predictions: the
    correct locator is selected whether it appears first or last. Only one
    instance is matched either way; the spare duplicate remains a false
    positive for the main scorer and does not enter the denominator."""
    oracle = _v()
    correct = oracle.model_copy()
    wrong_field = oracle.model_copy(update={"field": "x"})
    for ordered in ((correct, wrong_field), (wrong_field, correct)):
        row = field_localization_row(_flag(oracle), _flag(*ordered))
        assert row["field_localization_total"] == 1.0
        assert row["field_localization_correct"] == 1.0
        assert row["field_localization_accuracy"] == 1.0
        # The extra duplicate still destroys exact multiset identity; the
        # localization tie-break never erases multiplicity or false positives.
        assert row["identity_exact_multiset"] == 0.0


def test_localization_never_outweighs_one_semantic_point_beyond_ten_instances(monkeypatch):
    """Regression for the fixed-factor amplification boundary.

    With eleven matched pairs, a fixed semantic multiplier of ten would let
    eleven correct locators outweigh one net semantic point. The synthetic
    reward/localization maps below make that exact boundary explicit: the
    deranged matching has one more semantic point and zero localized pairs,
    while the identity matching has one less semantic point and eleven
    localized pairs. Semantic-first assignment must choose the deranged
    matching regardless of row order.
    """
    import habeas_forge.evidence_fidelity as fidelity

    n = 11
    expected_rows = [
        _v(field=f"SECTION2.E{i}", cause="remote:enrollment") for i in range(n)
    ]
    predicted_rows = [
        _v(field=f"SECTION2.E{i}", cause="remote:enrollment") for i in range(n)
    ]
    expected_index = {id(row): i for i, row in enumerate(expected_rows)}
    predicted_index = {id(row): i for i, row in enumerate(predicted_rows)}

    def fake_edge_reward(ev, pv):
        ei = expected_index[id(ev)]
        pi = predicted_index[id(pv)]
        if pi == (ei + 1) % n:
            return 1000
        if pi == ei:
            return 999 if ei == 0 else 1000
        return -10**9

    def fake_localized_pair(ev, pv):
        return expected_index[id(ev)] == predicted_index[id(pv)]

    monkeypatch.setattr(fidelity, "_edge_reward", fake_edge_reward)
    monkeypatch.setattr(fidelity, "_localized_pair", fake_localized_pair)

    # The maximum-semantic perfect matching is the derangement i -> i+1 mod n:
    # its semantic total is 11000 and it has no identity (localized) edges.
    # The identity perfect matching has semantic total 10999 and eleven correct
    # locators. A multiplier of ten would incorrectly prefer it (110001 > 110000);
    # a scale of n+1 preserves the one-point semantic priority (132000 > 131999).
    for exp_order, pred_order in (
        (expected_rows, predicted_rows),
        (list(reversed(expected_rows)), list(reversed(predicted_rows))),
    ):
        row = field_localization_row(_flag(*exp_order), _flag(*pred_order))
        assert row["field_localization_total"] == float(n)
        assert row["field_localization_correct"] == 0.0
        assert row["field_localization_accuracy"] == 0.0


def test_empty_field_is_not_a_valid_localization_even_when_both_sides_empty():
    oracle = _v(field="")
    predicted_row = _v(field="")
    row = field_localization_row(_flag(oracle), _flag(predicted_row))
    assert row["identity_exact_multiset"] == 1.0
    assert row["field_localization_correct"] == 0.0
    assert row["field_localization_accuracy"] == 0.0


def test_partial_localization_is_pooled_over_matched_instances():
    first = _v(ViolationType.TIMELINESS, Severity.MEDIUM,
               field="SECTION2.TIMELINESS", cause="")
    second = _v(ViolationType.EDITION_WRONG, Severity.MEDIUM,
                field="SECTION1.EDITION", cause="")
    pred_first = first.model_copy()
    pred_second = second.model_copy(update={"field": "x"})
    row = field_localization_row(_flag(first, second), _flag(pred_first, pred_second))
    assert row["field_localization_correct"] == 1.0
    assert row["field_localization_total"] == 2.0
    assert row["field_localization_accuracy"] == 0.5

    summary = summarize_field_localization([row], scorer="strict")
    assert summary["scorer"] == "strict"
    assert summary["identity_exact_multiset_rate"] == 1.0
    assert summary["field_localization_accuracy"] == 0.5


def test_contract_leniency_changes_matching_denominator_but_not_identity_exactness():
    oracle = _v(ViolationType.FIELD_INCOMPLETE, Severity.MEDIUM,
                field="SECTION1", cause="section1")
    predicted_row = oracle.model_copy(update={"severity": Severity.HIGH})

    strict = field_localization_row(_flag(oracle), _flag(predicted_row))
    assert strict["field_localization_total"] == 0.0
    assert strict["field_localization_accuracy"] is None

    contract = field_localization_row(_flag(oracle), _flag(predicted_row), scorer="contract")
    assert contract["field_localization_total"] == 1.0
    assert contract["field_localization_accuracy"] == 1.0
    # Leniency is recall coverage only. Severity is still part of identity,
    # so exact identity is zero under both labels.
    assert strict["identity_exact_multiset"] == 0.0
    assert contract["identity_exact_multiset"] == 0.0


def test_identity_exact_multiset_fail_closed_on_clean_pass_with_no_prediction():
    assert identity_exact_multiset(_flag(), None) == 0.0
    assert identity_exact_multiset(_flag(), _flag()) == 1.0


def test_summary_empty_corpus_has_null_ratios_and_rejects_unknown_scorer():
    empty = summarize_field_localization([])
    assert empty == {
        "n_tasks": 0.0,
        "identity_exact_multiset_rate": None,
        "field_localization_correct": 0.0,
        "field_localization_total": 0.0,
        "field_localization_accuracy": None,
    }
    with pytest.raises(ValueError):
        summarize_field_localization([], scorer="lenient")
    with pytest.raises(ValueError):
        field_localization_row(_flag(), _flag(), scorer="lenient")


def test_design_doc_states_limitations_and_pre_freeze_requirements():
    text = (Path(__file__).resolve().parents[2] / "docs" / "EVIDENCE-FIDELITY.md").read_text()
    assert "not full semantic evidence fidelity" in text
    assert "No free-text similarity" in text
    assert "structured-evidence output contract" in text
    assert "underspecification" in text
    assert "contradiction" in text
    assert "lenient recall coverage" in text
    assert "does not freeze anything" in text
