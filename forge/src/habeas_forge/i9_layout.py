"""An I-9-layout page for a `FormI9`: boxed fields, check boxes, three
document columns, a Supplement B block. No field dump.

`generate.render_form` prints twelve typed lines, booleans included
("Complete: False", "Reverified: True"). This page prints none of them.
What the oracle needs has to be read the way it is read off the paper form:

- the attestation is one of four check boxes, or none;
- an incomplete Section 1 is an empty signature box and an empty date box;
- a document is a title, a number and a date under List A, B or C;
- reverification is a filled or an empty Supplement B block;
- the alternative procedure is a check box.

It is not the USCIS form and says so on its face. It is a synthetic specimen
laid out after the 08/01/23 edition, changed where the `FormI9` schema
required it. Every departure is listed in `DEPARTURES` and printed in
docs/I9-IMAGE.md.

`fields(form)` is the single source for what is drawn: the renderer draws
it, the tests read it back, and `habeas_model.i9_image` scores readers
against it. Dates are printed mm/dd/yyyy, the edition mm/dd/yy.
"""

from __future__ import annotations

import datetime as dt
import io
import random
import re

from PIL import Image, ImageDraw, ImageFont

from .schema import FormI9, PresentedDoc

PAGE = (1275, 1650)  # US Letter at 150 dpi

DEPARTURES = (
    "Every box carries its own label; the paper form labels document rows once, at the left.",
    "List B and List C have one document slot and List A has one; a second document under "
    "the same list is written in the Additional Information box.",
    "Supplement B repeats the date of birth from Section 1; the paper form repeats the "
    "name only.",
    "The employer file note (inspection date, E-Verify enrolment, retained copies) is not "
    "part of Form I-9. The oracle reads those three values, so the page carries them in a "
    "separate, labelled block.",
    "An attestation the oracle does not accept is drawn as no box checked; which invalid "
    "word the generator drew is not on the page.",
    "An incomplete Section 1 is always the same omission: no employee signature and no "
    "signature date.",
    "Address, signatures, issuing authority and document numbers are filler the oracle "
    "never reads.",
    "One page, one font, typed values. No handwriting, stamps or instructions pages.",
)

DOC_TITLES: dict[str, str] = {
    "passport": "U.S. Passport",
    "green_card": "Permanent Resident Card",
    "ead": "Employment Authorization Document",
    "foreign_passport_i94": "Foreign Passport with Form I-94",
    "parole": "Parole Document",
    "driver_license": "Driver's License",
    "state_id": "State ID Card",
    "military_id": "U.S. Military Card",
    "ssn_card": "Social Security Card",
    "birth_certificate": "Birth Certificate",
}
_ISSUER = {
    "passport": "U.S. Department of State", "green_card": "USCIS", "ead": "USCIS",
    "foreign_passport_i94": "Foreign government / CBP", "parole": "DHS",
    "driver_license": "State DMV", "state_id": "State DMV",
    "military_id": "U.S. Department of Defense",
    "ssn_card": "Social Security Administration", "birth_certificate": "County Registrar",
}
CATEGORY_BOX = {"citizen": "1", "noncitizen_national": "2", "lpr": "3", "authorized": "4"}
CATEGORY_TEXT = (
    ("1", "1. A citizen of the United States"),
    ("2", "2. A noncitizen national of the United States"),
    ("3", "3. A lawful permanent resident"),
    ("4", "4. A noncitizen authorized to work"),
)
ALT_PROCEDURE_TEXT = ("Check here if you used an alternative procedure authorized by DHS "
                      "to examine documents.")
EVERIFY_TEXT = "Employer enrolled in E-Verify:"
COPIES_TEXT = "Copies of examined documents retained:"

# key -> the label printed in the box. Every label is unique on the page.
LABELS: dict[str, str] = {
    "s1_last": "Last Name (Family Name)",
    "s1_first": "First Name (Given Name)",
    "s1_dob": "Date of Birth (mm/dd/yyyy)",
    "work_until": "Authorized to Work Until (mm/dd/yyyy)",
    "s1_signed": "Employee Signature Date (mm/dd/yyyy)",
    "a_title": "List A Document Title", "a_exp": "List A Expiration Date",
    "b_title": "List B Document Title", "b_exp": "List B Expiration Date",
    "c_title": "List C Document Title", "c_exp": "List C Expiration Date",
    "additional": "Additional Information",
    "hire": "First Day of Employment (mm/dd/yyyy)",
    "s2_signed": "Employer Signature Date (mm/dd/yyyy)",
    "sb_last": "Last Name from Section 1",
    "sb_first": "First Name from Section 1",
    "sb_dob": "Date of Birth from Section 1",
    "rev_title": "Reverification Document Title",
    "inspection": "Inspection Date (mm/dd/yyyy)",
    "edition": "Form I-9 Edition",
}
# Check marks: key -> the values a reader may return.
MARKS: dict[str, tuple[str, ...]] = {
    "category": ("1", "2", "3", "4", "none"),
    "alt_procedure": ("yes", "no"),
    "everify": ("yes", "no"),
    "copies": ("yes", "no"),
}
FIELD_KEYS = tuple(LABELS) + tuple(MARKS)


def us_date(iso: str | None) -> str:
    if not iso:
        return ""
    d = dt.date.fromisoformat(iso)
    return f"{d.month:02d}/{d.day:02d}/{d.year:04d}"


def edition_text(iso: str) -> str:
    d = dt.date.fromisoformat(iso)
    return f"{d.month:02d}/{d.day:02d}/{d.year % 100:02d}"


def split_name(name: str) -> tuple[str, str]:
    """(first box, last box). The schema holds one string; the first word goes
    to the given-name box and the rest to the family-name box, so
    `first + " " + last` is the string again."""
    first, _, last = name.partition(" ")
    return first, last


def overflow_text(doc: PresentedDoc) -> str:
    exp = us_date(doc.expiration) or "none"
    return f"Second List {doc.list_type} document: {DOC_TITLES.get(doc.doc_type, doc.doc_type)}, expires {exp}"


def slots(form: FormI9) -> tuple[dict[str, PresentedDoc], list[PresentedDoc]]:
    """The first document under each list takes the column; the rest go to
    Additional Information, in order."""
    col: dict[str, PresentedDoc] = {}
    extra: list[PresentedDoc] = []
    for d in form.documents:
        if d.list_type in ("A", "B", "C") and d.list_type not in col:
            col[d.list_type] = d
        else:
            extra.append(d)
    return col, extra


def fields(form: FormI9) -> dict[str, str]:
    """What is on the page, by field key. "" is an empty box."""
    first1, last1 = split_name(form.name_section1)
    first2, last2 = split_name(form.name_section2)
    col, extra = slots(form)
    out = {
        "s1_last": last1, "s1_first": first1, "s1_dob": us_date(form.dob_section1),
        "work_until": us_date(form.work_auth_expiration),
        "s1_signed": us_date(form.hire_date) if form.section1_complete else "",
        "additional": "; ".join(overflow_text(d) for d in extra),
        "hire": us_date(form.hire_date), "s2_signed": us_date(form.section2_date),
        "sb_last": last2, "sb_first": first2, "sb_dob": us_date(form.dob_section2),
        "rev_title": DOC_TITLES["ead"] if form.reverified else "",
        "inspection": us_date(form.audit_date),
        "edition": edition_text(form.edition),
        "category": CATEGORY_BOX.get(form.habeasation_category, "none"),
        "alt_procedure": "yes" if form.remote_examination else "no",
        # The file note is filled only when the alternative procedure was used;
        # the oracle reads the two values only then.
        "everify": ("yes" if form.everify_enrolled else "no") if form.remote_examination else "",
        "copies": ("yes" if form.remote_copies_retained else "no")
        if form.remote_examination else "",
    }
    for k in "abc":
        d = col.get(k.upper())
        out[f"{k}_title"] = DOC_TITLES.get(d.doc_type, d.doc_type) if d else ""
        out[f"{k}_exp"] = (us_date(d.expiration) or "N/A") if d else ""
    return out


# --- reading back ------------------------------------------------------------

TITLE_DOC = {v.lower(): k for k, v in DOC_TITLES.items()}
BOX_CATEGORY = {v: k for k, v in CATEGORY_BOX.items()}
_US_DATE = re.compile(r"(\d{1,2})/(\d{1,2})/(\d{4})")
_EDITION = re.compile(r"(\d{1,2})/(\d{1,2})/(\d{2})")
_OVERFLOW = re.compile(r"Second List (\w+) document: (.+?), expires ([\w/]+)")
# Strict replay is total once overflow-document evidence is present:
# entries are delimited by exactly "; " and each entry must fill this shape
# through the end. The expiration capture is deliberately broad so malformed text reaches
# `_opt_iso` and raises instead of being truncated or making the row vanish.
_OVERFLOW_STRICT = re.compile(r"Second List ([ABC]) document: (.+?), expires ([^;]*)")
REQUIRED_DATES = ("s1_dob", "sb_dob", "hire", "s2_signed", "inspection")


def iso_date(text: str) -> str:
    """mm/dd/yyyy -> ISO. Raises ValueError on anything else."""
    m = _US_DATE.fullmatch(text.strip())
    if not m:
        raise ValueError(f"not a date: {text!r}")
    return dt.date(int(m[3]), int(m[1]), int(m[2])).isoformat()


def _opt_iso(text: str, strict_malformed: bool = False) -> str | None:
    """A box that deliberately holds no date is no date: empty, "N/A",
    "none". The frozen pre-round-13 reader conflated arbitrary non-date text
    with that absence. Corrected additive analyses pass `strict_malformed`:
    malformed evidence raises and the page is unparsed rather than silently
    rewarded under fail-closed missing-expiration semantics."""
    if text.strip().lower() in ("", "n/a", "none"):
        return None
    try:
        return iso_date(text)
    except ValueError:
        if strict_malformed:
            raise
        return None


def _overflow_rows(text: str, strict_malformed: bool) -> list[tuple[str, str, str]]:
    """Parse Additional Information overflow document entries.

    The legacy path is the frozen pre-round-13 best-effort regex. The strict
    path is anchored and total once overflow-document evidence is present:
    the evidenced content must be a sequence of complete overflow entries,
    and a document entry whose expiration is blank, truncated, or malformed
    is a parse failure rather than absence or a dropped document.
    """
    if not strict_malformed:
        return _OVERFLOW.findall(text)
    if not text.strip():
        return []
    # Additional Information is a large box adjacent to other prose. A reader
    # can hallucinate or bleed nearby non-document text into it; that noise is
    # not overflow-document evidence. Strict totality begins once the printed
    # overflow-document marker is present: from then on the whole box must be
    # well-formed entries, so malformed evidence cannot be truncated away.
    if not re.search(r"second\s*list\s*\w+\s*document", text, re.IGNORECASE):
        return []
    rows = []
    for entry in text.strip().split("; "):
        m = _OVERFLOW_STRICT.fullmatch(entry.strip())
        if not m:
            raise ValueError(f"malformed overflow document entry: {entry!r}")
        lst, title, exp = m.groups()
        if not title.strip():
            raise ValueError(f"overflow document has blank title: {entry!r}")
        if not exp.strip():
            raise ValueError(f"overflow document has blank expiration: {entry!r}")
        rows.append((lst, title, exp))
    return rows


def _join_name(first: str, last: str) -> str:
    return f"{first} {last}" if last else first


def assemble(f: dict[str, str], strict_malformed: bool = False) -> FormI9:
    """The inverse of `fields`: field values as printed -> `FormI9`.

    Total on what `fields` emits, and `verify(assemble(fields(form)))` finds
    the violation types `verify(form)` finds (tests/test_i9_layout.py). Raises
    ValueError when one of `REQUIRED_DATES` or the edition is not a date; the
    caller scores that page as an unparsed prediction. No value is repaired:
    an unknown document title is kept as an unknown document type, and a
    check box that was not read as "yes" is not "yes". Document numbers are
    not read back; the oracle does not read them. With `strict_malformed`,
    Additional Information is parsed totally: malformed overflow evidence
    raises instead of being dropped or canonicalized as absence. Malformed
    expiration text in an otherwise empty document column is malformed orphan
    evidence; a well-formed orphan date is non-document reader noise.
    """
    m = _EDITION.fullmatch(f["edition"].strip())
    if not m:
        raise ValueError(f"not an edition date: {f['edition']!r}")
    edition = dt.date(2000 + int(m[3]), int(m[1]), int(m[2])).isoformat()
    docs: list[PresentedDoc] = []
    for k in "abc":
        title = f[f"{k}_title"].strip()
        exp_text = f[f"{k}_exp"]
        if (strict_malformed and not title and exp_text.strip()
                and exp_text.strip().lower() not in ("n/a", "none")):
            try:
                iso_date(exp_text)
            except ValueError:
                raise ValueError(f"malformed orphan expiration evidence: {k}_exp={exp_text!r}") from None
            # A well-formed date in an otherwise empty document column is not
            # document evidence; it is reader noise and does not create a document.
        if title:
            docs.append(PresentedDoc(doc_type=TITLE_DOC.get(title.lower(), title),
                                     list_type=k.upper(), number="",
                                     expiration=_opt_iso(exp_text, strict_malformed)))
    for lst, title, exp in _overflow_rows(f["additional"], strict_malformed):
        docs.append(PresentedDoc(doc_type=TITLE_DOC.get(title.strip().lower(), title.strip()),
                                 list_type=lst, number="", expiration=_opt_iso(exp, strict_malformed)))
    if strict_malformed and f["s1_signed"].strip():
        # A signed Section 1 date is optional evidence, but when present it is
        # still date evidence. Strict replay may not treat junk as a clean signature.
        iso_date(f["s1_signed"])
    remote = f["alt_procedure"] == "yes"
    return FormI9(
        edition=edition, hire_date=iso_date(f["hire"]),
        section2_date=iso_date(f["s2_signed"]),
        section1_complete=bool(f["s1_signed"].strip()),
        habeasation_category=BOX_CATEGORY.get(f["category"], "none"),
        documents=docs, reverified=bool(f["rev_title"].strip()),
        work_auth_expiration=_opt_iso(f["work_until"], strict_malformed),
        name_section1=_join_name(f["s1_first"], f["s1_last"]),
        name_section2=_join_name(f["sb_first"], f["sb_last"]),
        dob_section1=iso_date(f["s1_dob"]), dob_section2=iso_date(f["sb_dob"]),
        remote_examination=remote,
        everify_enrolled=f["everify"] == "yes",
        remote_copies_retained=f["copies"] == "yes" if remote else True,
        audit_date=iso_date(f["inspection"]))


# --- drawing -----------------------------------------------------------------

_LBL, _VAL, _HDR, _TXT = 15, 22, 22, 17
_M = 40  # page margin


def _font(size: int):
    return ImageFont.load_default(size=size)


class _Pen:
    def __init__(self) -> None:
        self.img = Image.new("RGB", PAGE, "white")
        self.d = ImageDraw.Draw(self.img)
        self.boxes: dict[str, tuple[int, int, int, int]] = {}

    def box(self, key: str | None, label: str, value: str, x: int, y: int, w: int,
            h: int = 58) -> None:
        self.d.rectangle((x, y, x + w, y + h), outline="black", width=1)
        self.d.text((x + 5, y + 3), label, fill="black", font=_font(_LBL))
        if value:
            self.d.text((x + 8, y + 26), value, fill=(10, 10, 60), font=_font(_VAL))
        if key:
            self.boxes[key] = (x, y, x + w, y + h)

    def check(self, key: str, checked: bool, x: int, y: int, size: int = 20) -> None:
        self.d.rectangle((x, y, x + size, y + size), outline="black", width=2)
        if checked:
            self.d.line((x + 3, y + 3, x + size - 3, y + size - 3), fill="black", width=3)
            self.d.line((x + 3, y + size - 3, x + size - 3, y + 3), fill="black", width=3)
        self.boxes[key] = (x, y, x + size, y + size)

    def header(self, text: str, y: int) -> int:
        self.d.rectangle((_M, y, PAGE[0] - _M, y + 32), fill=(215, 215, 215), outline="black")
        self.d.text((_M + 8, y + 4), text, fill="black", font=_font(_HDR))
        return y + 32

    def text(self, text: str, x: int, y: int, size: int = _TXT) -> None:
        self.d.text((x, y), text, fill="black", font=_font(size))


def draw(form: FormI9) -> tuple[Image.Image, dict[str, tuple[int, int, int, int]]]:
    """The clean page and the pixel box of every field and check box."""
    f = fields(form)
    col, _ = slots(form)
    p = _Pen()
    W = PAGE[0] - 2 * _M
    y = 28
    p.text("Employment Eligibility Verification", _M, y, 30)
    p.text("SYNTHETIC SPECIMEN - NOT A GOVERNMENT FORM", 760, y + 8, 17)
    y += 40
    p.text("Laid out after USCIS Form I-9. Generated data; no real person.", _M, y, 15)
    y += 28

    y = p.header("Section 1. Employee Information and Attestation", y)
    p.box("s1_last", LABELS["s1_last"], f["s1_last"], _M, y, 420)
    p.box("s1_first", LABELS["s1_first"], f["s1_first"], _M + 420, y, 420)
    p.box(None, "Middle Initial", "", _M + 840, y, 140)
    p.box(None, "Other Last Names Used", "N/A", _M + 980, y, W - 980)
    y += 58
    p.box(None, "Address (Street Number and Name)", "100 Example Street", _M, y, 520)
    p.box(None, "City or Town", "Springfield", _M + 520, y, 320)
    p.box(None, "State", "XX", _M + 840, y, 140)
    p.box(None, "ZIP Code", "00000", _M + 980, y, W - 980)
    y += 58
    p.box("s1_dob", LABELS["s1_dob"], f["s1_dob"], _M, y, 420)
    p.box(None, "U.S. Social Security Number", "", _M + 420, y, 420)
    p.box(None, "Employee's Telephone Number", "", _M + 840, y, W - 840)
    y += 70
    p.text("I attest, under penalty of perjury, that I am (check one of the following boxes):",
           _M, y)
    y += 30
    for box, text in CATEGORY_TEXT:
        p.check(f"category_{box}", f["category"] == box, _M + 10, y)
        p.text(text, _M + 44, y)
        y += 32
    p.box("work_until", LABELS["work_until"], f["work_until"], _M + 520, y - 64, 420)
    y += 8
    signed = form.section1_complete
    p.box(None, "Signature of Employee", f"/s/ {form.name_section1}" if signed else "",
          _M, y, 700)
    p.box("s1_signed", LABELS["s1_signed"], f["s1_signed"], _M + 700, y, W - 700)
    y += 74

    y = p.header("Section 2. Employer Review and Verification", y)
    cw = W // 3
    for i, k in enumerate("abc"):
        x = _M + i * cw
        d = col.get(k.upper())
        L = k.upper()
        p.d.rectangle((x, y, x + cw, y + 30), outline="black")
        p.text(f"List {L}", x + cw // 2 - 28, y + 5, 19)
        yy = y + 30
        p.box(f"{k}_title", LABELS[f"{k}_title"], f[f"{k}_title"], x, yy, cw)
        p.box(None, f"List {L} Issuing Authority",
              _ISSUER.get(d.doc_type, "") if d else "", x, yy + 58, cw)
        p.box(None, f"List {L} Document Number", d.number if d else "", x, yy + 116, cw)
        p.box(f"{k}_exp", LABELS[f"{k}_exp"], f[f"{k}_exp"], x, yy + 174, cw)
    y += 30 + 4 * 58
    p.box("additional", LABELS["additional"], f["additional"], _M, y, W)
    y += 70
    p.check("alt_procedure", f["alt_procedure"] == "yes", _M + 10, y)
    p.text(ALT_PROCEDURE_TEXT, _M + 44, y)
    y += 36
    p.box("hire", LABELS["hire"], f["hire"], _M, y, 380)
    p.box(None, "Signature of Employer or Authorized Representative", "/s/ H. R. Officer",
          _M + 380, y, 435)
    p.box("s2_signed", LABELS["s2_signed"], f["s2_signed"], _M + 815, y, W - 815)
    y += 74

    y = p.header("Supplement B. Reverification and Rehire", y)
    p.box("sb_last", LABELS["sb_last"], f["sb_last"], _M, y, 420)
    p.box("sb_first", LABELS["sb_first"], f["sb_first"], _M + 420, y, 420)
    p.box("sb_dob", LABELS["sb_dob"], f["sb_dob"], _M + 840, y, W - 840)
    y += 58
    rev = form.reverified
    p.box(None, "Date of Rehire (if applicable)", "", _M, y, 300)
    p.box("rev_title", LABELS["rev_title"], f["rev_title"], _M, y + 58, 520)
    p.box(None, "Reverification Document Number", "R000000000" if rev else "",
          _M + 520, y + 58, 320)
    p.box(None, "Reverification Signature Date", us_date(form.work_auth_expiration) if rev
          else "", _M + 840, y + 58, W - 840)
    y += 132

    y = p.header("Employer file note (not part of Form I-9)", y)
    p.box("inspection", LABELS["inspection"], f["inspection"], _M, y, 380)
    x = _M + 400
    p.text(EVERIFY_TEXT, x, y + 6)
    p.check("everify_yes", f["everify"] == "yes", x + 270, y + 4)
    p.text("Yes", x + 298, y + 6)
    p.check("everify_no", f["everify"] == "no", x + 350, y + 4)
    p.text("No", x + 378, y + 6)
    p.text(COPIES_TEXT, x, y + 34)
    p.check("copies_yes", f["copies"] == "yes", x + 350, y + 32)
    p.text("Yes", x + 378, y + 34)
    p.check("copies_no", f["copies"] == "no", x + 430, y + 32)
    p.text("No", x + 458, y + 34)
    y += 74

    p.box("edition", LABELS["edition"], f["edition"], _M, y, 240)
    p.text("Page 1 of 1", PAGE[0] - _M - 110, y + 20)
    assert y + 58 < PAGE[1], "page overflow"
    return p.img, p.boxes


def render_i9_page(form: FormI9, ocr_noise_level: float = 0.0,
                   rng: random.Random | None = None) -> bytes:
    """PNG bytes of the I-9-layout page, with the same rendering-layer noise
    `generate.render_form` applies."""
    from .generate import _apply_ocr_noise, canonicalize_png

    img, _ = draw(form)
    if ocr_noise_level > 0:
        img = _apply_ocr_noise(img, ocr_noise_level, rng or random.Random())
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return canonicalize_png(buf.getvalue())
