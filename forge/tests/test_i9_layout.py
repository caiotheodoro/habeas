"""The I-9-layout page and the v2 domain (docs/DECISIONS.md, 2026-12-04).

Dev seeds only. Seed 1009 is never generated here.
"""

import hashlib
import io
import random

import pytest
from PIL import Image

from habeas_forge import i9_layout as L
from habeas_forge.cli import make_tasks
from habeas_forge.generate import DOMAINS, repair_v2
from habeas_forge.verify import verify

SEED = 3103


def _pairs(v):
    return {(x.type, x.severity) for x in v.violations}


@pytest.fixture(scope="module")
def v2():
    return make_tasks(SEED, 400, False, "v2")


@pytest.fixture(scope="module")
def randomized():
    return make_tasks(SEED, 400, False, "randomized")


def test_v2_is_a_domain():
    assert DOMAINS == ("fixed", "randomized", "v2")


def test_v2_repairs_change_no_label(v2, randomized):
    assert [t.expected for t in v2] == [t.expected for t in randomized]
    assert [t.ocr_noise_level for t in v2] == [t.ocr_noise_level for t in randomized]
    assert sum(a.form != b.form for a, b in zip(v2, randomized, strict=False)) > 0


def test_v2_has_no_2025_edition_before_2025(v2, randomized):
    def anachronisms(tasks):
        return sum(t.form.edition == "2025-01-20"
                   and min(t.form.hire_date, t.form.section2_date) < "2025-01-20" for t in tasks)
    assert anachronisms(randomized) > 0   # the defect the repair is for
    assert anachronisms(v2) == 0


def test_v2_list_a_expiry_follows_the_authorization(v2):
    seen = 0
    for t in v2:
        f = t.form
        if f.habeasation_category != "authorized" or not f.work_auth_expiration:
            continue
        if f.work_auth_expiration < f.section2_date:
            continue
        for d in f.documents:
            if d.list_type == "A" and d.doc_type in ("ead", "foreign_passport_i94", "parole") \
                    and d.expiration and d.expiration >= f.section2_date:
                assert d.expiration == f.work_auth_expiration
                seen += 1
    assert seen > 0


def test_repair_is_idempotent_and_oracle_neutral(randomized):
    for t in randomized[:100]:
        once = repair_v2(t.form.model_copy(deep=True))
        assert repair_v2(once.model_copy(deep=True)) == once
        assert _pairs(verify(once)) == _pairs(t.expected)


@pytest.mark.parametrize("domain", ["v2", "randomized", "fixed"])
def test_fields_assemble_verify_round_trip(domain):
    """What the page prints is enough for the oracle: nothing is lost."""
    for t in make_tasks(SEED, 300, False, domain):
        v = verify(L.assemble(L.fields(t.form)))
        assert _pairs(v) == _pairs(t.expected), t.task_id
        assert v.verdict == t.expected.verdict


def test_page_prints_no_boolean_and_no_field_dump(v2):
    for t in v2[:100]:
        f = L.fields(t.form)
        assert set(f) == set(L.FIELD_KEYS)
        for v in f.values():
            assert "True" not in v and "False" not in v
        assert f["category"] in L.MARKS["category"]
        if not t.form.section1_complete:
            assert f["s1_signed"] == ""
        if not t.form.remote_examination:
            assert f["everify"] == "" and f["copies"] == ""


def test_boxes_do_not_depend_on_the_form(v2):
    boxes = [L.draw(t.form)[1] for t in v2[:5]]
    assert all(b == boxes[0] for b in boxes)
    assert set(L.LABELS) <= set(boxes[0])


def test_render_is_deterministic_and_page_sized(v2):
    t = v2[1]
    seed = int(t.signature[:16], 16)
    a = L.render_i9_page(t.form, t.ocr_noise_level, random.Random(seed))
    b = L.render_i9_page(t.form, t.ocr_noise_level, random.Random(seed))
    assert hashlib.sha256(a).hexdigest() == hashlib.sha256(b).hexdigest()
    assert Image.open(io.BytesIO(a)).size == L.PAGE


def test_a_marked_box_has_more_ink_than_an_empty_one(v2):
    t = next(t for t in v2 if t.form.habeasation_category == "citizen")
    img, boxes = L.draw(t.form)
    g = img.convert("L")

    def dark(k):
        x0, y0, x1, y1 = boxes[k]
        return sum(p < 128 for p in g.crop((x0, y0, x1, y1)).tobytes())
    assert dark("category_1") > dark("category_2") == dark("category_3")


def test_assemble_repairs_nothing(v2):
    f = L.fields(v2[0].form)
    with pytest.raises(ValueError):
        L.assemble({**f, "hire": "03/18"})
    with pytest.raises(ValueError):
        L.assemble({**f, "edition": "August 2023"})
    assert L.assemble({**f, "s1_signed": ""}).section1_complete is False
    assert L.assemble({**f, "category": "none"}).habeasation_category == "none"
    odd = L.assemble({**f, "a_title": "Library Card", "a_exp": "N/A"})
    assert any(d.doc_type == "Library Card" for d in odd.documents)
    remote = L.assemble({**f, "alt_procedure": "yes", "everify": "", "copies": ""})
    assert remote.everify_enrolled is False and remote.remote_copies_retained is False


def test_malformed_optional_date_is_unparsed_not_absent():
    f = {k: "" for k in L.FIELD_KEYS}
    f.update({"edition": "08/01/23", "hire": "01/01/2026", "s2_signed": "01/02/2026",
              "s1_dob": "01/01/1990", "sb_dob": "01/01/1990", "inspection": "02/01/2026",
              "a_title": "U.S. Passport", "a_exp": "garbage-not-a-date"})
    assert L.assemble(f).documents[0].expiration is None  # frozen legacy conflation
    with pytest.raises(ValueError):
        L.assemble(f, strict_malformed=True)
    f["a_exp"] = "N/A"
    assert L.assemble(f, strict_malformed=True).documents[0].expiration is None


def _minimal_fields_with_overflow(additional: str) -> dict[str, str]:
    f = {k: "" for k in L.FIELD_KEYS}
    f.update({"edition": "08/01/23", "hire": "01/01/2026", "s2_signed": "01/02/2026",
              "s1_dob": "01/01/1990", "sb_dob": "01/01/1990", "inspection": "02/01/2026",
              "a_title": "U.S. Passport", "a_exp": "01/01/2027",
              "additional": additional})
    return f


def test_strict_overflow_entries_are_anchored_delimited_and_total():
    valid = ("Second List B document: Driver's License, expires 01/05/2026; "
             "Second List C document: Social Security Card, expires none")
    form = L.assemble(_minimal_fields_with_overflow(valid), strict_malformed=True)
    assert [(d.doc_type, d.list_type, d.expiration) for d in form.documents[1:]] == [
        ("driver_license", "B", "2026-01-05"), ("ssn_card", "C", None)]


@pytest.mark.parametrize("suffix", ["-bad", "!bad", "n/a-ish", "none-ish", ""])
def test_strict_overflow_malformed_or_blank_expiration_is_unparsed(suffix):
    entry = f"Second List B document: Driver's License, expires {suffix}"
    with pytest.raises(ValueError):
        L.assemble(_minimal_fields_with_overflow(entry), strict_malformed=True)


def test_strict_overflow_document_evidence_cannot_vanish_when_entry_is_incomplete():
    for entry in ("Second List B document: Driver's License",
                  "Second List B document: Driver's License, expires 01/05/2026; ",
                  "Second List B document",
                  "second list b document",
                  "Second List B document Driver's License",
                  "SecondListBdocumentDriver'sLicense",
                  "Second List B document:",
                  "Second List B document:  , expires 01/05/2026"):
        with pytest.raises(ValueError):
            L.assemble(_minimal_fields_with_overflow(entry), strict_malformed=True)
    # Nearby label bleed or a bare N/A in the large Additional Information
    # box is not overflow-document evidence and is ignored; strict totality
    # starts at the printed document-entry marker.
    for noise in ("Check here if you used an alternative procedure", "N/A", "0."):
        assert len(L.assemble(_minimal_fields_with_overflow(noise),
                              strict_malformed=True).documents) == 1


def test_strict_optional_signature_date_junk_is_not_a_clean_signature():
    f = _minimal_fields_with_overflow("")
    f["s1_signed"] = "garbage-not-date"
    assert L.assemble(f).section1_complete is True  # frozen legacy surface
    with pytest.raises(ValueError):
        L.assemble(f, strict_malformed=True)


def test_strict_orphan_expiration_evidence_is_unparsed_not_dropped():
    f = _minimal_fields_with_overflow("")
    f.update({"a_title": "", "a_exp": "garbage-not-date"})
    assert len(L.assemble(f).documents) == 0  # frozen legacy surface drops it
    with pytest.raises(ValueError):
        L.assemble(f, strict_malformed=True)
    f["a_exp"] = "N/A"
    assert len(L.assemble(f, strict_malformed=True).documents) == 0
    f["a_exp"] = "01/05/2027"
    assert len(L.assemble(f, strict_malformed=True).documents) == 0
