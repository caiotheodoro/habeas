"""Round-82 contract corrections: exact combinations and distinct injection."""

import random

import pytest

from habeas_forge import generate, second_checker
from habeas_forge.schema import FormI9, PresentedDoc, ViolationType
from habeas_forge.verify import verify


def _form(docs: list[PresentedDoc]) -> FormI9:
    return FormI9(
        edition="2023-08-01", hire_date="2026-08-03", section2_date="2026-08-05",
        section1_complete=True, habeasation_category="citizen", documents=docs,
        reverified=False, work_auth_expiration=None,
        name_section1="Test Person", name_section2="Test Person",
        dob_section1="1990-01-01", dob_section2="1990-01-01",
        audit_date="2027-02-01")


def _doc(doc_type: str, list_type: str, expiration: str | None = "2030-01-01") -> PresentedDoc:
    return PresentedDoc(doc_type=doc_type, list_type=list_type,
                        number="X12345678", expiration=expiration)


def _types(form: FormI9) -> set[ViolationType]:
    return {v.type for v in verify(form).violations}


def test_exactly_one_list_a_or_exactly_one_b_plus_one_c():
    valid_a = _form([_doc("passport", "A")])
    valid_bc = _form([_doc("driver_license", "B"),
                      _doc("ssn_card", "C", expiration=None)])
    assert ViolationType.COMBINATION_INVALID not in _types(valid_a)
    assert ViolationType.COMBINATION_INVALID not in _types(valid_bc)

    for docs in (
        [_doc("passport", "A"), _doc("driver_license", "B"),
         _doc("ssn_card", "C", expiration=None)],
        [_doc("passport", "A"), _doc("green_card", "A")],
        [_doc("driver_license", "B"), _doc("ssn_card", "C", expiration=None),
         _doc("birth_certificate", "C", expiration=None)],
    ):
        got = _types(_form(docs))
        assert ViolationType.COMBINATION_INVALID in got
        assert second_checker.check(_form(docs).model_dump(mode="json")) == {
            v.value for v in got}


def test_wrongly_columed_document_is_doc_invalid_without_combination_cascade():
    form = _form([_doc("passport", "B")])
    got = _types(form)
    assert ViolationType.DOC_INVALID in got
    assert ViolationType.COMBINATION_INVALID not in got
    assert second_checker.check(form.model_dump(mode="json")) == {v.value for v in got}


def test_two_requested_violations_are_two_distinct_types_without_replacement():
    for seed in range(40):
        rng = random.Random(20_000 + seed)
        t = generate.task(rng, seed=20_000 + seed, n_violations=2, render=False)
        assert len({v.type for v in t.expected.violations}) == 2


def test_injection_draw_rejects_impossible_distinct_count_and_bad_mode():
    rng = random.Random(0)
    with pytest.raises(ValueError, match="distinct"):
        generate.draw_injections(rng, len(generate.ALL) + 1)
    with pytest.raises(ValueError, match="unknown injection mode"):
        generate.draw_injections(rng, 1, "with-replacement")


def test_legacy_with_replacement_mode_is_explicit_replay_only():
    rng = random.Random(7)
    got = generate.draw_injections(
        rng, 2, generate.INJECTION_LEGACY_WITH_REPLACEMENT)
    assert len(got) == 2  # draws happen; duplicates are the legacy collapse semantics
