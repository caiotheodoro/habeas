"""Field readers for I9-IMG pages."""
from __future__ import annotations

import random
import re
from collections.abc import Callable
from typing import Any

from habeas_forge import i9_layout as L
from habeas_forge.schema import Verdict
from habeas_forge.verify import verify

from . import i9_protocol as P

TEXT_KEYS = tuple(L.LABELS)


MARK_KEYS = tuple(L.MARKS)


DATE_KEYS = ("s1_dob", "work_until", "s1_signed", "hire", "s2_signed", "sb_dob", "inspection")


EXP_KEYS = ("a_exp", "b_exp", "c_exp")


MARK_BOXES = ("category_1", "category_2", "category_3", "category_4", "alt_procedure",
              "everify_yes", "everify_no", "copies_yes", "copies_no")


EMPTY_WORDS = {"", "empty", "none", "nothing", "blank"}


NO_DATE_WORDS = {"n/a", "na", "none"}


_DATE = re.compile(r"(?<!\d)(\d{1,2})/(\d{1,2})/(\d{4})(?!\d)")


_EDITION = re.compile(r"(?<![\d/])(\d{1,2})/(\d{1,2})/(\d{2})(?![\d/])")


_SQ_OVERFLOW = re.compile(r"secondlist(\w)document:(.+?),expires(\d{1,2}/\d{1,2}/\d{4}|none)")


_SQ_OVERFLOW_VALID = re.compile(r"secondlist([abc])document:(.+?),expires(\d{1,2}/\d{1,2}/\d{4}|none)")


_SQ_OVERFLOW_MARKER = re.compile(r"secondlist\wdocument")


OPTIONAL_DATE_KEYS = ("work_until", "s1_signed") + EXP_KEYS


def squash(s: str) -> str:
    return re.sub(r"\s+", "", s).lower()


def title_key(s: str) -> str:
    """The engine reads the I of "I-94" as l or 1 (dev seed 3101); a title is
    matched with the three made one letter. No two titles collide."""
    return squash(s).replace("l", "i").replace("1", "i")


SQ_LABELS = {squash(v) for v in L.LABELS.values()}


SQ_TITLES = {title_key(v): v for v in L.DOC_TITLES.values()}


assert len(SQ_TITLES) == len(L.DOC_TITLES)


def _clean(text: str) -> str:
    return text.strip().strip("\"'").rstrip(".").strip()


def _date_in(text: str) -> str:
    m = _DATE.search(text)
    return f"{int(m[1]):02d}/{int(m[2]):02d}/{m[3]}" if m else ""


def _full_date(text: str) -> str:
    m = _DATE.fullmatch(text.strip())
    return f"{int(m[1]):02d}/{int(m[2]):02d}/{m[3]}" if m else ""


def _label_noise_only(text: str) -> bool:
    """True only for complete printed-label text, which is layout noise rather
    than evidence in the box. A partial label fragment is ambiguous visible
    text, not a deliberate absence."""
    return squash(text) in SQ_LABELS


def _strip_printed_label(text: str) -> str:
    """Remove an exact printed-label echo surrounding a value. This is the
    narrow reader normalization needed because a model sometimes repeats the
    question's label; it never removes non-label evidence."""
    out = text.strip()
    for label in sorted(L.LABELS.values(), key=len, reverse=True):
        out = re.sub(re.escape(label), "", out, flags=re.IGNORECASE).strip()
    return out.strip(" :")


def _strict_date_evidence(key: str, text: str) -> str:
    """Strict-reader normalization for date/expiration evidence.

    A clean complete date is canonicalized; explicit empty/N-A wording and
    complete printed-label-only echoes remain absence. Any other visible text is
    preserved verbatim enough for strict assembly to reject it, rather than
    being silently converted to an empty box. Unlike the frozen legacy reader,
    a valid date is not extracted out of surrounding prose: the evidence is
    then ambiguous and fail-closed.
    """
    visible = _strip_printed_label(_clean(text))
    if not visible or _label_noise_only(visible):
        return ""
    low = visible.lower()
    if key in EXP_KEYS and low in NO_DATE_WORDS:
        return "N/A"
    if low in EMPTY_WORDS or low in NO_DATE_WORDS:
        return ""
    return _full_date(visible) or visible


def optional_date_evidence_status(key: str, text: str) -> str:
    """Raw-reader audit class for optional date evidence, before strict assembly."""
    value = _strict_date_evidence(key, text)
    if not value:
        return "absent_or_label_noise"
    if key in EXP_KEYS and value == "N/A":
        return "explicit_no_date"
    if _full_date(value):
        try:
            L.iso_date(value)
        except ValueError:
            return "malformed"
        return "valid_date"
    return "malformed"


def read_completion(key: str, text: str, strict_evidence: bool = True) -> str:
    """One completion -> one field value in the vocabulary of `fields()`.

    With the default strict evidence semantics, a date/expiration field is a
    clean complete mm/dd/yyyy, explicit absence, or the malformed visible text
    itself so strict assembly can fail closed. With ``strict_evidence=False``
    the frozen legacy reader instead takes the first mm/dd/yyyy in the
    completion, or empty; that mode exists for byte-for-byte replay of frozen
    artifacts. A text field is the completion without its final period; a
    completion that is a printed label, or a word for nothing, is an empty box.
    A mark field is read by its first word.
    """
    t = _clean(text)
    low = t.lower()
    if key in DATE_KEYS or key in EXP_KEYS:
        if strict_evidence:
            return _strict_date_evidence(key, t)
    if key in DATE_KEYS:
        return _date_in(t)
    if key in EXP_KEYS:
        return _date_in(t) or ("N/A" if low in NO_DATE_WORDS else "")
    if key == "edition":
        m = _EDITION.search(t)
        return f"{int(m[1]):02d}/{int(m[2]):02d}/{m[3]}" if m else ""
    if key == "category":
        m = re.search(r"(?<!\d)([1-4])(?!\d)", t)
        return m[1] if m else "none"
    if key == "alt_procedure":
        return "yes" if low.startswith("yes") else "no"
    if key in ("everify", "copies"):
        return "yes" if low.startswith("yes") else "no" if low.startswith("no") else ""
    if low in EMPTY_WORDS or squash(t) in SQ_LABELS:
        return ""
    return t


def vlm_fields(completions: dict[str, str], strict_evidence: bool = True) -> dict[str, str]:
    return {k: read_completion(k, completions.get(k, ""), strict_evidence=strict_evidence)
            for k in L.FIELD_KEYS}


def ink(img: Any, box: tuple[int, int, int, int]) -> int:
    """Pixels darker than MARK_DARK in a check box and MARK_PAD around it."""
    import numpy as np
    x0, y0, x1, y1 = box
    a = np.asarray(img.convert("L").crop((x0 - P.MARK_PAD, y0 - P.MARK_PAD,
                                          x1 + P.MARK_PAD // 2, y1 + P.MARK_PAD)))
    return int((a < P.MARK_DARK).sum())


def template_boxes() -> dict[str, tuple[int, int, int, int]]:
    """Box coordinates. They do not depend on the form."""
    from habeas_forge.generate import _valid_packet
    return L.draw(_valid_packet(random.Random(0)))[1]


def _canon_overflow(sq: str, strict_evidence: bool = True) -> str:
    """Canonicalize OCR'd overflow entries without dropping evidence.

    The frozen legacy path keeps only complete valid-looking entries. In
    strict-evidence mode every document-marker segment is represented: valid
    entries keep the legacy canonical form, while malformed/truncated entries
    are reconstructed in a marker-preserving form that strict assembly rejects.
    Non-document noise before the first marker is not overflow evidence.
    """
    if not strict_evidence:
        out = []
        for lst, title, exp in _SQ_OVERFLOW.findall(sq):
            out.append(f"Second List {lst.upper()} document: "
                       f"{SQ_TITLES.get(title_key(title), title)}, "
                       f"expires {exp}")
        return "; ".join(out)

    marks = list(_SQ_OVERFLOW_MARKER.finditer(sq))
    if not marks:
        return ""
    pieces = []
    for i, mark in enumerate(marks):
        end = marks[i + 1].start() if i + 1 < len(marks) else len(sq)
        seg = sq[mark.start():end]
        had_delimiter = seg.endswith(";")
        if i + 1 < len(marks) and had_delimiter:
            seg = seg[:-1]
        valid = _SQ_OVERFLOW_VALID.fullmatch(seg)
        if valid:
            lst, title, exp = valid.groups()
            piece = (f"Second List {lst.upper()} document: "
                     f"{SQ_TITLES.get(title_key(title), title)}, expires {exp}")
        else:
            m = re.match(r"secondlist(\w)document(.*)", seg)
            if not m:  # defensive: finditer and this prefix are the same evidence
                continue
            lst, rest = m.groups()
            colon = rest.startswith(":")
            if colon:
                rest = rest[1:]
            # Keep the malformed text in the entry shape it evidences. Do not
            # invent a missing expires clause or repair a bad date; strict
            # assembly fails on either. A missing colon is preserved as a
            # missing colon after the canonical marker words.
            if ",expires" in rest:
                title, exp = rest.split(",expires", 1)
                body = f"{title}, expires {exp}"
            else:
                body = rest
            piece = f"Second List {lst.upper()} document"
            piece += (": " if colon else " ") + body
            if i + 1 == len(marks) and had_delimiter and not body.endswith(";"):
                piece += ";"
        pieces.append((piece, had_delimiter))
    # A missing internal delimiter is not repaired: concatenating the entries
    # leaves one malformed expiration tail rather than two well-formed docs.
    out_text = pieces[0][0] if pieces else ""
    for idx in range(1, len(pieces)):
        out_text += ("; " if pieces[idx - 1][1] else "") + pieces[idx][0]
    return out_text


def ocr_text_fields(row: dict, boxes: dict) -> dict[str, str]:
    """Raw text observed in each text box before reader normalization."""
    raw_out: dict[str, str] = {}
    for k in TEXT_KEYS:
        x0, y0, x1, y1 = boxes[k]
        toks = []
        for t in row["lines"]:
            cx, cy = (t["x0"] + t["x1"]) / 2, (t["y0"] + t["y1"]) / 2
            if x0 <= cx < x1 and y0 + P.LABEL_BAND <= cy < y1 and squash(t["text"]) not in SQ_LABELS:
                toks.append((t["x0"], t["text"]))
        raw_out[k] = " ".join(t for _, t in sorted(toks))
    return raw_out


def ocr_fields(row: dict, boxes: dict, strict_evidence: bool = True) -> dict[str, str]:
    """`row` is one line of an ocr-record file: tokens with their boxes and
    the ink count of each check box. A token belongs to the box that holds its
    centre, below the label band; a token that is a printed label is dropped.
    The engine drops spaces, so titles are matched without them. With the
    default strict evidence semantics malformed dates and overflow entries are
    preserved for strict assembly; ``strict_evidence=False`` is the frozen
    legacy normalization used only to replay frozen artifacts."""
    out: dict[str, str] = {}
    raw_fields = ocr_text_fields(row, boxes)
    for k in TEXT_KEYS:
        raw = raw_fields[k]
        if strict_evidence and (k in DATE_KEYS or k in EXP_KEYS):
            out[k] = _strict_date_evidence(k, raw)
        elif k in DATE_KEYS:
            out[k] = _date_in(raw)
        elif k in EXP_KEYS:
            out[k] = _date_in(raw) or ("N/A" if raw.strip().lower() in NO_DATE_WORDS else "")
        elif k == "edition":
            m = _EDITION.search(raw)
            out[k] = f"{int(m[1]):02d}/{int(m[2]):02d}/{m[3]}" if m else ""
        elif k == "additional":
            out[k] = _canon_overflow(squash(raw), strict_evidence=strict_evidence)
        elif k.endswith("_title"):
            out[k] = SQ_TITLES.get(title_key(raw), raw)
        else:
            out[k] = raw
    on = {b: row["ink"][b] >= P.MARK_THRESHOLD for b in MARK_BOXES}
    cats = [c for c in "1234" if on[f"category_{c}"]]
    out["category"] = cats[0] if len(cats) == 1 else "none"
    out["alt_procedure"] = "yes" if on["alt_procedure"] else "no"
    for k in ("everify", "copies"):
        y, n = on[f"{k}_yes"], on[f"{k}_no"]
        out[k] = "yes" if y and not n else "no" if n and not y else ""
    return out


def predict(f: dict[str, str], verify_fn: Callable[[Any], Verdict] = verify) -> Verdict | None:
    """None when the page does not assemble: an unparsed prediction."""
    try:
        return verify_fn(L.assemble(f))
    except ValueError:
        return None
