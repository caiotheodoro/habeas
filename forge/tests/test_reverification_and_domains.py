"""The reverification rule, the second checker, the randomised domain and the
exact interval (docs/DECISIONS.md, 2026-12-03)."""

import datetime as dt
import random

import pytest

from habeas_forge import generate, second_checker
from habeas_forge import verify as verify_mod
from habeas_forge.schema import FormI9, PresentedDoc, ViolationType
from habeas_forge.score import exact_binomial_ci
from habeas_forge.verify import types_of, verify

R = ViolationType.REVERIFICATION


def _form(**kw) -> FormI9:
    base = dict(
        edition="2023-08-01", hire_date="2026-08-03", section2_date="2026-08-05",
        section1_complete=True, habeasation_category="authorized",
        documents=[PresentedDoc(doc_type="ead", list_type="A", number="E1",
                                expiration="2030-01-01")],
        reverified=False, work_auth_expiration="2026-11-30",
        name_section1="A B", name_section2="A B",
        dob_section1="1990-01-01", dob_section2="1990-01-01", audit_date="2027-02-01")
    return FormI9(**{**base, **kw})


def test_lapse_after_hire_without_reverification_is_flagged():
    assert types_of(verify(_form())) == {R}


def test_reverified_lapse_is_not_flagged():
    assert types_of(verify(_form(reverified=True))) == set()


@pytest.mark.parametrize("category", ["citizen", "noncitizen_national", "lpr"])
def test_citizens_nationals_and_permanent_residents_are_never_reverified(category):
    """The defect this entry fixes: before it, 55 of 93 golden REVERIFICATION
    labels sat on citizens."""
    assert types_of(verify(_form(habeasation_category=category))) == set()


def test_invalid_category_gets_its_own_class_and_no_reverification():
    assert types_of(verify(_form(habeasation_category="undocumented"))) == {
        ViolationType.CATEGORY_MISMATCH}


@pytest.mark.parametrize("expiry,audit,flagged", [
    ("2026-08-03", "2027-02-01", True),    # lapses on the hire date itself
    ("2026-08-02", "2027-02-01", False),   # lapsed before hire: not a reverification matter
    ("2025-06-01", "2027-02-01", False),   # the old generator's literal
    ("2027-01-31", "2027-02-01", True),    # lapsed the day before inspection
    ("2027-02-01", "2027-02-01", False),   # lapses on the inspection date: not yet due
    ("2028-12-31", "2027-02-01", False),
])
def test_reverification_window_boundaries(expiry, audit, flagged):
    got = types_of(verify(_form(work_auth_expiration=expiry, audit_date=audit)))
    assert (R in got) is flagged


def test_audit_date_is_required_and_validated():
    with pytest.raises(ValueError):
        _form(audit_date="2027-02-31")
    dumped = _form().model_dump()
    del dumped["audit_date"]
    with pytest.raises(ValueError):
        FormI9(**dumped)


@pytest.mark.parametrize("domain", generate.DOMAINS)
def test_no_generated_reverification_label_off_the_authorized_category(domain, monkeypatch):
    monkeypatch.setattr(generate, "render_form", lambda *a, **k: b"stub")
    rng = random.Random(11)
    n = 0
    for _ in range(1500):
        t = generate.task(rng, 11, n_violations=rng.choice([0, 1, 1, 2]), render=False,
                          domain=domain)
        if R in types_of(t.expected):
            n += 1
            assert t.form.habeasation_category == "authorized"
            hire = dt.date.fromisoformat(t.form.hire_date)
            lapse = dt.date.fromisoformat(t.form.work_auth_expiration)
            assert hire <= lapse < dt.date.fromisoformat(t.form.audit_date)
    assert n > 50


def test_unknown_domain_is_refused():
    with pytest.raises(ValueError):
        generate.generate_packet(random.Random(0), [], domain="other")


def test_randomized_domain_reaches_every_class_and_carries_distractors():
    rng = random.Random(3)
    tasks = [generate.task(rng, 3, n_violations=rng.choice([0, 1, 1, 2]), render=False,
                           domain="randomized") for _ in range(2000)]
    seen = set().union(*(types_of(t.expected) for t in tasks))
    assert seen == set(ViolationType)
    forms = [t.form for t in tasks]
    assert len({f.hire_date for f in forms}) > 300
    assert len({f.dob_section1 for f in forms}) > 1000
    assert {d.doc_type for f in forms for d in f.documents} == set(verify_mod.DOC_LIST)
    # Distractors: a lapse that was reverified and a permanent resident with
    # a lapsed date -- neither flagged.
    clean = [t.form for t in tasks if t.expected.verdict == "PASS"]
    assert any(f.reverified and f.work_auth_expiration < f.audit_date for f in clean)
    assert any(f.habeasation_category == "lpr" and f.work_auth_expiration
               and f.work_auth_expiration < f.audit_date for f in clean)


def test_fixed_domain_stream_is_independent_of_the_randomized_code_path():
    a = generate.task(random.Random(5), 5, render=False)
    b = generate.task(random.Random(5), 5, render=False, domain="fixed")
    assert a == b and a.form.audit_date == generate.FIXED_AUDIT_DATE


# ---- second checker --------------------------------------------------------

def test_second_checker_does_not_import_the_oracle_at_module_level():
    import ast
    import inspect
    tree = ast.parse(inspect.getsource(second_checker))
    top = [n for n in tree.body if isinstance(n, (ast.Import, ast.ImportFrom))]
    names = {getattr(n, "module", None) or n.names[0].name for n in top}
    assert not any("verify" in (n or "") or "schema" in (n or "") for n in names)
    src = inspect.getsource(second_checker.check)
    import re
    assert not re.search(r"\bverify\b|habeas_forge", src)   # "everify_enrolled" is a field


def test_second_checker_agrees_with_verify_on_generated_and_fuzzed_forms():
    rng = random.Random(9)
    forms = [generate.task(rng, 9, n_violations=rng.choice([0, 1, 1, 2]), render=False,
                           domain=d).form.model_dump(mode="json")
             for d in generate.DOMAINS for _ in range(600)]
    assert second_checker.differential(forms)["n_forms_disagreeing"] == 0
    fuzz = second_checker.differential(second_checker.fuzz_forms(1, 3000))
    assert fuzz["n_forms_disagreeing"] == 0
    assert set(fuzz["labels_by_class"]) == {t.value for t in ViolationType}
    assert min(fuzz["labels_by_class"].values()) >= 50


def test_differential_is_sensitive_to_the_old_reverification_rule(monkeypatch):
    """Had verify() kept flagging every category, the differential says so."""
    monkeypatch.setattr(verify_mod, "REVERIFICATION_CATEGORIES",
                        {"citizen", "noncitizen_national", "lpr", "authorized"})
    d = second_checker.differential(second_checker.fuzz_forms(1, 3000))
    assert d["disagreements_by_class"].get("REVERIFICATION", 0) > 0
    assert set(d["disagreements_by_class"]) == {"REVERIFICATION"}


def test_differential_is_sensitive_to_an_off_by_one_in_the_deadline(monkeypatch):
    real = verify_mod._add_business_days
    monkeypatch.setattr(verify_mod, "_add_business_days", lambda d, n: real(d, n + 1))
    d = second_checker.differential(second_checker.fuzz_forms(1, 3000))
    assert d["disagreements_by_class"].get("TIMELINESS", 0) > 0


# ---- exact interval ---------------------------------------------------------

def test_exact_interval_boundary_cells_are_not_zero_width():
    lo, hi = exact_binomial_ci(0, 60)
    assert lo == 0.0 and hi == pytest.approx(1 - 0.025 ** (1 / 60), abs=1e-5)
    lo, hi = exact_binomial_ci(60, 60)
    assert hi == 1.0 and lo == pytest.approx(0.025 ** (1 / 60), abs=1e-5)


def test_exact_interval_known_value_and_large_n():
    # Clopper-Pearson for 5 of 20 at 95%: [0.0866, 0.4910].
    lo, hi = exact_binomial_ci(5, 20)
    assert lo == pytest.approx(0.0866, abs=5e-4) and hi == pytest.approx(0.4910, abs=5e-4)
    lo, hi = exact_binomial_ci(1500, 1597)
    assert 0.92 < lo < 1500 / 1597 < hi < 0.96
    with pytest.raises(ValueError):
        exact_binomial_ci(3, 2)


# ---- round-13 missing expiration fails closed --------------------------------

def test_missing_expiration_on_valid_list_a_or_b_document_fails_closed():
    base = _form()
    assert verify_mod.types_of(verify(base)) == {R}
    for doc in base.documents:
        doc.expiration = None
    got = verify(base)
    missing = [v for v in got.violations if v.type.value == "FIELD_INCOMPLETE"
               and "expiration" in v.observed]
    assert missing, got
    assert got.verdict == "FLAG"
    legacy = verify_mod.verify_legacy_missing_expiration(base)
    assert not [v for v in legacy.violations if "expiration" in v.observed]


def test_missing_expiration_is_not_invented_for_wrong_list_or_list_c():
    form = _form()
    form.documents[0].expiration = None
    form.documents[0].list_type = "C"   # wrong list: DOC_INVALID dominates
    types = verify_mod.types_of(verify(form))
    assert "DOC_INVALID" in types
    assert not any(v.type.value == "FIELD_INCOMPLETE" and "expiration" in v.observed
                   for v in verify(form).violations)


def test_corrected_generation_does_not_emit_silent_missing_expirations():
    rng = random.Random(41)
    tasks = [generate.task(rng, 41, n_violations=rng.choice([0, 1]), render=False,
                           domain="v2") for _ in range(100)]
    for t in tasks:
        for d in t.form.documents:
            if d.list_type in ("A", "B") and verify_mod.DOC_LIST.get(d.doc_type) == d.list_type:
                assert d.expiration is not None, t.task_id


def test_second_checker_compares_remote_instance_and_cause_multiplicity():
    form = _form(remote_examination=True, everify_enrolled=False,
                 remote_copies_retained=False).model_dump(mode="json")
    got = second_checker.differential([form])
    assert got["comparison"] == "instance_multiset_type_severity_cause"
    assert got["n_forms_disagreeing"] == 0
    rows = second_checker.check_rows(form)
    assert rows[("REMOTE_EXAM_INVALID", "HIGH", "remote:enrollment")] == 1
    assert rows[("REMOTE_EXAM_INVALID", "HIGH", "remote:copies")] == 1
    # A type-set checker would see one REMOTE_EXAM_INVALID member; the row
    # checker must see two separately caused instances.
    assert sum(n for (t, _, _), n in rows.items() if t == "REMOTE_EXAM_INVALID") == 2


def test_second_checker_detects_a_missing_oracle_instance():
    form = _form(remote_examination=True, everify_enrolled=False,
                 remote_copies_retained=False).model_dump(mode="json")
    real_verify = verify_mod.verify

    def missing_copies(f):
        got = real_verify(f)
        got.violations = [v for v in got.violations
                          if "copies" not in v.observed]
        return got

    d = second_checker.differential([form], verify_fn=missing_copies)
    assert d["n_forms_disagreeing"] == 1
    assert d["disagreements_by_class"]["REMOTE_EXAM_INVALID"] == 1
