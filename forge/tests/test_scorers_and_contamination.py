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
    ("i9-777-997742588", "ff5d7e3f982df8e9685c7b21dff0babddee8c293a89aee4c78fdb07d17165545"),
    ("i9-777-335278651", "34d9a537bc2b9f29286276d9932f14cc04cfd7cb0b3c9e09e8ea934c61440a4f"),
    ("i9-777-101210304", "c71ab66625c5082465b728e6ff383d495da224b8464c82f93f7a75d0733ef70c"),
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
    """Frozen pre-round-82 generation replay: legacy oracle, legacy injection."""
    from habeas_forge.verify import verify_legacy_missing_expiration
    rng = random.Random(seed)
    return [generate.task(rng, seed, n_violations=rng.choice([0, 1, 1, 2]),
                          difficulty=round(rng.random(), 2),
                          verify_fn=verify_legacy_missing_expiration,
                          injection_mode=generate.INJECTION_LEGACY_WITH_REPLACEMENT)
            for _ in range(n)]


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


def test_unparsed_prediction_keeps_its_weight_in_the_recall_denominator():
    """CONTRACTS.md §2/§6: unparseable = miss. Abstaining must never raise recall."""
    high = Verdict(verdict="FLAG", violations=[_v(ViolationType.DOC_EXPIRED)])
    low = Verdict(verdict="FLAG", violations=[_v(ViolationType.DATA_INCONSISTENT)])
    clean = Verdict(verdict="PASS", violations=[])
    for scorer in (score_predictions, score_contract):
        miss = scorer(high, None)
        assert miss["parsed"] == 0.0 and miss["caught"] == 0.0
        assert miss["total"] == scorer(high, high)["total"] > 0
        assert scorer(clean, None)["total"] == 0.0
        # never parses: recall 0, not 1
        never = summarize([scorer(e, None) for e in (high, low, clean)])
        assert never["severity_weighted_recall"] == 0.0
        assert never["parse_rate"] == 0.0 and never["verdict_accuracy"] == 0.0
        # answers the easy task, abstains on the hard one: below answering both wrong-free
        partial = summarize([scorer(low, low), scorer(high, None)])
        w_low, w_high = scorer(low, low)["total"], scorer(high, high)["total"]
        assert partial["severity_weighted_recall"] == pytest.approx(w_low / (w_low + w_high))
        # abstaining scores the same recall as answering with nothing
        empty = Verdict(verdict="FLAG", violations=[])
        assert partial["severity_weighted_recall"] == summarize(
            [scorer(low, low), scorer(high, empty)])["severity_weighted_recall"]


def test_paired_recall_diff_is_exact_and_resamples_the_same_units():
    from habeas_forge.score import paired_recall_diff_ci
    def row(caught):
        return {"caught": caught, "total": 1.0, "fp": 0.0, "parsed": 1.0,
                "verdict_correct": 1.0}
    a = [row(1.0)] * 6 + [row(0.0)] * 4
    b = [row(1.0)] * 10
    d = paired_recall_diff_ci(a, b, groups=[i // 2 for i in range(10)], B=500, seed=0)
    assert d["recall_diff"] == -0.4 and d["discordant_tasks"] == 4 and d["n_units"] == 5
    assert d["ci"][0] <= -0.4 <= d["ci"][1] <= 0.0
    same = paired_recall_diff_ci(b, b, B=200)
    assert same["recall_diff"] == 0.0 and same["ci"] == [0.0, 0.0]
    with pytest.raises(ValueError):
        paired_recall_diff_ci(a, b[:-1])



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


# ---- round-13 cause-aware instance-multiset scoring -------------------------

def _remote(observed: str, cfr: str = TYPE_CFR[ViolationType.REMOTE_EXAM_INVALID]) -> Violation:
    return Violation(type=ViolationType.REMOTE_EXAM_INVALID, severity=Severity.HIGH,
                     field="SECTION2.REMOTE_EXAM", observed=observed,
                     expected="", cfr=cfr, correction="")


def _with_cause(v: Violation, cause: str) -> Violation:
    return v.model_copy(update={"cause": cause})


def test_duplicate_remote_causes_are_two_instances_not_one_set_member():
    enrollment = _remote("remote examination used without E-Verify enrollment")
    copies = _remote("clear copies of remotely examined documents not retained")
    exp = _flag(enrollment, copies)
    one = _flag(enrollment)
    strict = score_predictions(exp, one)
    coarse = __import__("habeas_forge.score", fromlist=["score_type_severity_coarse"]).score_type_severity_coarse(exp, one)
    assert strict["total"] == 2.0 and strict["caught"] == 1.0
    assert strict["exact_instance_multiset"] == 0.0
    assert coarse["total"] == 1.0 and coarse["caught"] == 1.0
    assert coarse["exact_type_severity_coarse"] == 1.0
    explicit_enrollment = _with_cause(enrollment, "remote:enrollment")
    explicit_copies = _with_cause(copies, "remote:copies")
    both = score_predictions(exp, _flag(explicit_enrollment, explicit_copies))
    assert both["exact_instance_multiset"] == 1.0 and both["fp"] == 0.0
    implicit = score_predictions(exp, _flag(enrollment, copies))
    assert implicit["exact_instance_multiset"] == 0.0


def test_an_underspecified_prediction_consumes_only_one_duplicate_instance():
    enrollment = _remote("remote examination used without E-Verify enrollment")
    copies = _remote("clear copies of remotely examined documents not retained")
    generic = _remote("the alternative procedure was invalid")
    got = score_predictions(_flag(enrollment, copies), _flag(generic))
    assert got["caught"] == 1.0 and got["total"] == 2.0 and got["fp"] == 0.0
    explicit_enrollment = _with_cause(enrollment, "remote:enrollment")
    padded = score_predictions(_flag(enrollment), _flag(explicit_enrollment, explicit_enrollment))
    assert padded["caught"] == 1.0 and padded["fp"] == 1.0
    assert padded["exact_instance_multiset"] == 0.0
    wrong_cause_twice = score_predictions(_flag(enrollment, copies), _flag(explicit_enrollment, explicit_enrollment))
    assert wrong_cause_twice["caught"] == 1.0 and wrong_cause_twice["fp"] == 1.0
    assert wrong_cause_twice["exact_instance_multiset"] == 0.0


def test_legacy_contract_scorer_is_explicit_and_replays_set_collapsed_contract():
    from habeas_forge.score import score_contract_type_coarse
    exp = _flag(_v(ViolationType.FIELD_INCOMPLETE))
    pred = _flag(_v(ViolationType.FIELD_INCOMPLETE, Severity.HIGH),
                 _v(ViolationType.FIELD_INCOMPLETE, Severity.HIGH))
    assert score_contract_type_coarse(exp, pred)["fp"] == 0.0
    assert score_contract(exp, pred)["fp"] == 1.0


def test_generic_rows_cover_but_are_never_exact_cause_aware_matches():
    enrollment = _remote("remote examination used without E-Verify enrollment")
    copies = _remote("clear copies of remotely examined documents not retained")
    generic = _remote("the alternative procedure was invalid")
    exp = _flag(enrollment, copies)
    got = score_predictions(exp, _flag(generic, generic))
    assert (got["caught"], got["total"], got["fp"]) == (2.0, 2.0, 0.0)
    assert got["exact_instance_multiset"] == 0.0
    exact = score_predictions(exp, _flag(_with_cause(copies, "remote:copies"),
                                         _with_cause(enrollment, "remote:enrollment")))
    assert exact["exact_instance_multiset"] == 1.0


def test_empty_prediction_cause_with_cause_like_boilerplate_is_not_exact():
    """Free text in a prediction is not identity: even wording that resembles
    the oracle cannot manufacture the explicit cause exactness requires."""
    enrollment = _remote("remote examination used without E-Verify enrollment")
    boilerplate = _remote("the alternative procedure was invalid")
    boilerplate = boilerplate.model_copy(update={
        "correction": "either enroll in E-Verify or retain copies, as applicable",
        "expected": "employer enrolled in E-Verify in good standing",
    })
    got = score_predictions(_flag(enrollment), _flag(boilerplate))
    assert got["caught"] == 1.0  # lenient recall coverage remains separate
    assert got["exact_instance_multiset"] == 0.0


def test_ambiguous_prediction_mentioning_both_causes_is_not_exact():
    enrollment = _remote("remote examination used without E-Verify enrollment")
    copies = _remote("clear copies of remotely examined documents not retained")
    ambiguous = _remote("the alternative procedure was invalid").model_copy(update={
        "correction": "either enroll in E-Verify or retain copies, as applicable",
    })
    got = score_predictions(_flag(enrollment, copies), _flag(ambiguous, ambiguous))
    assert got["caught"] == 2.0 and got["fp"] == 0.0
    assert got["exact_instance_multiset"] == 0.0


def _incomplete(field: str, severity: Severity, cause: str = "") -> Violation:
    return Violation(type=ViolationType.FIELD_INCOMPLETE, severity=severity,
                     field=field, observed="", expected="",
                     cfr=TYPE_CFR[ViolationType.FIELD_INCOMPLETE], correction="",
                     cause=cause)


def test_instance_matcher_is_order_independent_under_contract_leniency():
    """The round-13 greedy scan let a HIGH specific row steal coverage needed
    for a MEDIUM lenient row in one ordering only. Maximum bipartite
    cardinality plus specificity makes the score a function of the multiset."""
    exp = _flag(_incomplete("SECTION2.passport", Severity.MEDIUM,
                            "missing-expiration:passport"),
                _incomplete("SECTION1", Severity.MEDIUM, "section1"))
    high = _incomplete("SECTION2.passport", Severity.HIGH,
                       "missing-expiration:passport")
    generic = _incomplete("", Severity.MEDIUM)
    a = score_contract(exp, _flag(generic, high))
    b = score_contract(exp, _flag(high, generic))
    assert a == b
    assert (a["caught"], a["total"], a["fp"]) == (1.2, 1.2, 0.0)
    # The HIGH wrong-severity row covered the MEDIUM oracle row under contract
    # leniency, but exact cause-aware equality still requires exact severity.
    assert a["exact_instance_multiset"] == 0.0


def test_instance_matching_is_permutation_invariant_on_conflicting_causes():
    enrollment = _remote("remote examination used without E-Verify enrollment")
    copies = _remote("clear copies of remotely examined documents not retained")
    exp = _flag(enrollment, copies)
    base = [_with_cause(copies, "remote:copies"),
            _with_cause(enrollment, "remote:enrollment"),
            _remote("the alternative procedure was invalid")]
    rows = []
    for order in ((0, 1, 2), (2, 1, 0), (1, 2, 0), (0, 2, 1)):
        rows.append(score_predictions(exp, _flag(*(base[i] for i in order))))
    assert rows[0] == rows[1] == rows[2] == rows[3]
    assert rows[0]["fp"] == 1.0 and rows[0]["caught"] == 2.0


def test_frozen_task_serialization_omits_the_compatibility_cause_field():
    """`cause` is explicit in memory/model output, but frozen task JSONL keeps
    its pre-round-13 bytes; oracle_cause deterministically reconstructs it."""
    import json
    from habeas_forge.schema import FormI9, Task, task_dump_legacy_json
    enrollment = _remote("remote examination used without E-Verify enrollment")
    form = FormI9(edition="2023-08-01", hire_date="2026-01-01",
                  section2_date="2026-01-02", section1_complete=True,
                  habeasation_category="citizen", documents=[], reverified=False,
                  work_auth_expiration=None, name_section1="A B", name_section2="A B",
                  dob_section1="1990-01-01", dob_section2="1990-01-01",
                  audit_date="2026-02-01")
    task = Task(task_id="x", seed=0, form=form, image_form_sha256="",
                expected=_flag(enrollment), signature="")
    raw = task_dump_legacy_json(task)
    assert '"cause"' not in raw
    loaded = Task.model_validate_json(raw)
    from habeas_forge.score import oracle_cause
    assert oracle_cause(loaded.expected.violations[0]) == "remote:enrollment"
    assert json.loads(raw)["expected"]["violations"][0]["type"] == "REMOTE_EXAM_INVALID"
