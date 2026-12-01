"""Contract scorer, clustered bootstrap, structural contamination signature.

These tests pin behaviour added on 2026-12-01 (docs/DECISIONS.md) and the
invariants that change had to preserve: no task id, exact signature or
strict-scorer number may move.
"""

import random

import pytest

from habeas_forge import contamination, generate
from habeas_forge.schema import Severity, Verdict, Violation, ViolationType
from habeas_forge.score import (SCORERS, bootstrap_ci, score_contract,
                                score_predictions, summarize)
from habeas_forge.verify import _SEV, TYPE_CFR

# First three tasks of the golden set (seed 777), fully rendered, with the
# locked package set. If these move, results/data-manifest.json is stale and
# every committed number has to be regenerated.
GOLDEN_HEAD = [
    ("i9-777-997742588", "4a88a24786121bd418b670baebc9143c1f994886e56b1e83bb30f67a87bf7f99"),
    ("i9-777-335278651", "a1171ba05a8223e258e928956498b9ba989ceff1f268a3cc1e1f97848aeaef8d"),
    ("i9-777-101210304", "2bea3382a9b2a20416ab9c454c3b78f660bb705aa1d134a9a5a545e646f8796e"),
]


def _stub_render(form, ocr_noise_level=0.0, rng=None):
    """Consumes the RNG exactly as `render_form` does and draws no pixels,
    so task ids and signatures are those of the rendered pipeline."""
    if ocr_noise_level > 0:
        level = max(0.0, min(1.0, ocr_noise_level))
        rng.randint(0, 2**31 - 1)
        if level > 0.5:
            rng.uniform(-1.5, 1.5)
    return b"stub"


def _pilot(seed, n):
    rng = random.Random(seed)
    return [generate.task(rng, seed, n_violations=rng.choice([0, 1, 1, 2]),
                          difficulty=round(rng.random(), 2)) for _ in range(n)]


def _v(t, severity=None, cfr=None):
    return Violation(type=t, severity=severity or _SEV[t], field="", observed="",
                     expected="", cfr=TYPE_CFR[t] if cfr is None else cfr, correction="")


def _flag(*violations):
    return Verdict(verdict="FLAG" if violations else "PASS", violations=list(violations))


# ---- golden bytes are unchanged -------------------------------------------

def test_golden_head_ids_and_signatures_unchanged_with_real_rendering():
    assert [(t.task_id, t.signature) for t in _pilot(777, 3)] == GOLDEN_HEAD


def test_render_stub_reproduces_the_rendered_task_stream(monkeypatch):
    """Licenses the stub used by the fast tests here and in model/tests."""
    monkeypatch.setattr(generate, "render_form", _stub_render)
    assert [(t.task_id, t.signature) for t in _pilot(777, 3)] == GOLDEN_HEAD


def test_structural_signature_is_not_a_task_field():
    assert "structural" not in " ".join(generate.Task.model_fields)


# ---- structural contamination signature ------------------------------------

def test_structural_probe_negative_control(monkeypatch):
    """Ten train tasks copied with only the names and document numbers
    changed: the exact probe must report 0 and the structural probe 10."""
    monkeypatch.setattr(generate, "render_form", _stub_render)
    train = _pilot(7, 40)
    twins = []
    for i, t in enumerate(train[:10]):
        form = t.form.model_copy(deep=True)
        suffix = " Jr." if form.name_section1 != form.name_section2 else ""
        form.name_section1 = f"Twin Number{i}"
        form.name_section2 = form.name_section1 + suffix
        for d in form.documents:
            d.number = f"X{i:08d}"
        twins.append(t.model_copy(update={
            "task_id": f"twin-{i}", "form": form,
            "signature": generate.signature(form)}))
    assert contamination.split_overlap(train, twins) == 0
    report = contamination.structural_probe(train, twins)
    assert report["eval_tasks_sharing_template_with_train"] == 10
    assert report["eval_template_disjoint_tasks"] == 0


def test_structural_signature_separates_what_the_oracle_separates(monkeypatch):
    """Same structural signature => same expected verdict and violation types
    (otherwise the lookup floor would not be a floor)."""
    monkeypatch.setattr(generate, "render_form", _stub_render)
    by_sig = {}
    for t in _pilot(7, 300):
        key = contamination.structural_signature(t.form)
        label = (t.expected.verdict,
                 tuple(sorted(v.type.value for v in t.expected.violations)))
        assert by_sig.setdefault(key, label) == label


def test_structural_signature_changes_with_an_oracle_relevant_field(monkeypatch):
    monkeypatch.setattr(generate, "render_form", _stub_render)
    t = _pilot(7, 1)[0]
    form = t.form.model_copy(deep=True)
    form.section2_date = "2026-09-30"
    assert (contamination.structural_signature(form)
            != contamination.structural_signature(t.form))


# ---- contract scorer --------------------------------------------------------

def test_scorers_agree_on_exact_predictions_and_on_none():
    exp = _flag(_v(ViolationType.TIMELINESS), _v(ViolationType.DOC_EXPIRED))
    assert score_contract(exp, exp) == score_predictions(exp, exp)
    assert score_contract(exp, None) == score_predictions(exp, None)
    assert score_contract(_flag(), _flag()) == score_predictions(_flag(), _flag())


def test_non_high_class_with_wrong_severity_strict_double_counts_contract_does_not():
    exp = _flag(_v(ViolationType.FIELD_INCOMPLETE))               # MEDIUM
    pred = _flag(_v(ViolationType.FIELD_INCOMPLETE, Severity.HIGH))
    strict, contract = score_predictions(exp, pred), score_contract(exp, pred)
    assert (strict["caught"], strict["fp"]) == (0.0, 1)           # a miss AND a false positive
    assert (contract["caught"], contract["fp"]) == (0.6, 0.0)
    assert contract["cfr_total"] == 1.0 and contract["cfr_correct"] == 1.0


def test_high_class_still_needs_severity_under_the_contract():
    exp = _flag(_v(ViolationType.DOC_EXPIRED))                    # HIGH
    pred = _flag(_v(ViolationType.DOC_EXPIRED, Severity.LOW))
    contract = score_contract(exp, pred)
    assert (contract["caught"], contract["fp"]) == (0.0, 1.0)


def test_contract_scorer_still_charges_unrelated_false_positives():
    exp = _flag(_v(ViolationType.TIMELINESS))
    pred = _flag(_v(ViolationType.TIMELINESS, Severity.LOW), _v(ViolationType.EDITION_WRONG))
    contract = score_contract(exp, pred)
    assert (contract["caught"], contract["fp"]) == (0.6, 1.0)


def test_contract_scorer_citation_mismatch_is_counted():
    exp = _flag(_v(ViolationType.TIMELINESS))
    pred = _flag(_v(ViolationType.TIMELINESS, Severity.HIGH, cfr="wrong"))
    contract = score_contract(exp, pred)
    assert (contract["cfr_total"], contract["cfr_correct"]) == (1.0, 0.0)


def test_summarize_labels_its_scorer_and_leaves_the_unlabelled_form_alone():
    exp = _flag(_v(ViolationType.TIMELINESS))
    rows = [score_predictions(exp, exp)]
    plain = summarize(rows)
    assert "scorer" not in plain
    assert summarize(rows, scorer="strict") == {"scorer": "strict", **plain}
    assert set(SCORERS) == {"strict", "contract"}
    with pytest.raises(ValueError):
        summarize(rows, scorer="lenient")


# ---- clustered bootstrap ----------------------------------------------------

def _clustered_rows():
    """40 templates x 10 identical tasks; a template is wholly caught or
    wholly missed. Tasks within a template carry no independent information."""
    rng = random.Random(3)
    rows, groups = [], []
    for g in range(40):
        hit = 1.0 if rng.random() < 0.7 else 0.0
        for _ in range(10):
            rows.append({"caught": hit, "total": 1.0, "fp": 0.0, "parsed": 1.0,
                         "verdict_correct": hit, "cfr_correct": hit, "cfr_total": hit})
            groups.append(g)
    return rows, groups


def test_template_bootstrap_is_wider_than_task_bootstrap_on_clustered_data():
    rows, groups = _clustered_rows()
    by_task = bootstrap_ci(rows, None, B=1000, seed=0)
    by_group = bootstrap_ci(rows, groups, B=1000, seed=0)
    assert (by_task["n_units"], by_group["n_units"]) == (400, 40)
    width = lambda ci: ci["severity_weighted_recall"][1] - ci["severity_weighted_recall"][0]
    # 10 perfectly correlated tasks per unit: the honest interval is ~sqrt(10) wider.
    assert width(by_group) > 2.5 * width(by_task)
    point = summarize(rows)["severity_weighted_recall"]
    lo, hi = by_group["severity_weighted_recall"]
    assert lo < point < hi


def test_bootstrap_is_seeded_and_degenerate_arms_have_zero_width():
    rows, groups = _clustered_rows()
    assert bootstrap_ci(rows, groups, B=200, seed=5) == bootstrap_ci(rows, groups, B=200, seed=5)
    assert bootstrap_ci(rows, groups, B=200, seed=5) != bootstrap_ci(rows, groups, B=200, seed=6)
    perfect = [dict(r, caught=1.0, verdict_correct=1.0) for r in rows]
    ci = bootstrap_ci(perfect, groups, B=200, seed=0)
    assert ci["severity_weighted_recall"] == [1.0, 1.0]
    with pytest.raises(ValueError):
        bootstrap_ci(rows, groups[:-1])
