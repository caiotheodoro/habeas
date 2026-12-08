"""Adversarial regression tests: zero-denominator metrics are undefined
(None), never fabricated as a perfect 1.0 (corrected 2026-12-08).

Before the correction, an evaluation over only clean-PASS tasks reported
severity_weighted_recall 1.0 — a flawless detection score on a corpus that
contained nothing to detect — and a run that caught nothing reported
citation_exact_match 1.0. The bootstrap scored zero-weight replicates as
perfect too. Every assertion below fails against the pre-correction code.
"""

import random

from habeas_forge import generate
from habeas_forge.schema import Severity, Verdict, Violation, ViolationType
from habeas_forge.score import (bootstrap_ci, class_recall,
                                paired_recall_diff_ci, score_predictions,
                                summarize)


def _pass_task_row():
    exp = Verdict(verdict="PASS", violations=[])
    return score_predictions(exp, Verdict(verdict="PASS", violations=[]))


def test_summarize_all_pass_corpus_recall_is_none_not_one():
    rows = [_pass_task_row() for _ in range(5)]
    s = summarize(rows)
    assert all(r["total"] == 0.0 for r in rows)
    assert s["severity_weighted_recall"] is None
    assert s["n_violation_tasks"] == 0.0
    # metrics with a real denominator stay defined
    assert s["verdict_accuracy"] == 1.0
    assert s["parse_rate"] == 1.0
    assert s["false_positives_per_task"] == 0.0
    # nothing was caught anywhere, so there is no citation denominator either
    assert s["citation_exact_match"] is None


def test_summarize_scorer_labelled_form_carries_the_none_through():
    s = summarize([_pass_task_row()], scorer="strict")
    assert s["scorer"] == "strict"
    assert s["severity_weighted_recall"] is None


def test_summarize_mixed_corpus_recall_still_defined():
    v = Violation(type=ViolationType.DOC_EXPIRED, severity=Severity.HIGH,
                  field="x", observed="o", expected="e", cfr="c", correction="")
    exp = Verdict(verdict="FLAG", violations=[v])
    rows = [score_predictions(exp, exp), _pass_task_row()]
    s = summarize(rows)
    assert s["severity_weighted_recall"] == 1.0
    assert s["citation_exact_match"] == 1.0


def test_class_recall_absent_class_is_none_not_one():
    v = Violation(type=ViolationType.DOC_EXPIRED, severity=Severity.HIGH,
                  field="x", observed="o", expected="e", cfr="c", correction="")
    exp = [Verdict(verdict="FLAG", violations=[v])]
    pred = [Verdict(verdict="FLAG", violations=[v])]
    # the class the corpus never tests cannot be "perfectly recalled"
    assert class_recall(exp, pred, ViolationType.REMOTE_EXAM_INVALID) is None
    # a tested class keeps its real value, both ways
    assert class_recall(exp, pred, ViolationType.DOC_EXPIRED) == 1.0
    pred_missing = [Verdict(verdict="PASS", violations=[])]
    assert class_recall(exp, pred_missing, ViolationType.DOC_EXPIRED) == 0.0


def _zero_weight_row(caught=0.0):
    return {"caught": caught, "total": 0.0, "fp": 0.0, "parsed": 1.0,
            "verdict_correct": 1.0, "cfr_correct": 0.0, "cfr_total": 0.0}


def test_bootstrap_all_zero_weight_recall_interval_is_null_pair():
    rows = [_zero_weight_row() for _ in range(10)]
    out = bootstrap_ci(rows, B=200, seed=0)
    # the output schema is unchanged: seeded replays of weighted corpora,
    # including every frozen artifact in results/, stay byte-comparable
    assert set(out) == {"n_units", "n_tasks", "B", "seed", "level",
                        "severity_weighted_recall", "verdict_accuracy",
                        "false_positives_per_task"}
    assert out["severity_weighted_recall"] == [None, None]
    # verdict accuracy and fp rates have nonzero denominators: still defined
    assert out["verdict_accuracy"] == [1.0, 1.0]
    assert out["false_positives_per_task"] == [0.0, 0.0]


def test_bootstrap_never_fabricates_perfect_recall_from_zero_weight_replicates():
    """Corpus: one violation-carrying template drowned in nine clean-PASS
    templates, all violations caught. Resampled replicates that draw only
    clean templates have no defined recall; before the correction they were
    scored 1.0, which could only ever inflate the interval's lower bound."""
    hit = {"caught": 1.0, "total": 1.0, "fp": 0.0, "parsed": 1.0,
           "verdict_correct": 1.0, "cfr_correct": 1.0, "cfr_total": 1.0}
    rows = [hit] + [_zero_weight_row() for _ in range(9)]
    groups = list(range(10))
    out = bootstrap_ci(rows, groups, B=500, seed=0)
    # every defined replicate caught everything, so the interval is exact —
    # but it is built only from replicates that contained anything to recall
    assert out["severity_weighted_recall"] == [1.0, 1.0]
    out_missed = bootstrap_ci([dict(hit, caught=0.0)] + rows[1:], groups, B=500, seed=0)
    assert out_missed["severity_weighted_recall"] == [0.0, 0.0]


def test_bootstrap_defined_replicates_are_seed_reproducible():
    hit = {"caught": 1.0, "total": 1.0, "fp": 0.0, "parsed": 1.0,
           "verdict_correct": 1.0, "cfr_correct": 1.0, "cfr_total": 1.0}
    rows = [hit] + [_zero_weight_row() for _ in range(9)]
    groups = list(range(10))
    assert bootstrap_ci(rows, groups, B=100, seed=3) == bootstrap_ci(rows, groups, B=100, seed=3)


def test_paired_diff_zero_denominator_is_none_not_zero():
    rows = [_zero_weight_row() for _ in range(6)]
    out = paired_recall_diff_ci(rows, rows, B=200, seed=0)
    assert set(out) == {"n_units", "n_tasks", "B", "seed", "level",
                        "discordant_tasks", "recall_diff", "ci"}
    assert out["recall_diff"] is None
    assert out["ci"] == [None, None]


def test_paired_diff_defined_denominator_unaffected():
    def row(caught):
        return {"caught": caught, "total": 1.0, "fp": 0.0, "parsed": 1.0,
                "verdict_correct": 1.0}
    a = [row(1.0)] * 5 + [row(0.0)] * 5
    b = [row(1.0)] * 10
    out = paired_recall_diff_ci(a, b, B=200, seed=0)
    assert out["recall_diff"] == -0.5
    assert out["ci"][0] <= -0.5 <= out["ci"][1]


def test_generated_pass_only_corpus_end_to_end():
    """Through the real generator and scorer, not synthetic rows: a corpus
    of clean-PASS tasks scored perfectly must not claim perfect recall."""
    rng = random.Random(11)
    rows = []
    for _ in range(4):
        t = generate.task(rng, seed=11, n_violations=0)
        assert t.expected.verdict == "PASS"
        rows.append(score_predictions(t.expected, t.expected))
    s = summarize(rows)
    assert s["severity_weighted_recall"] is None
    assert s["verdict_accuracy"] == 1.0
