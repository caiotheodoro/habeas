"""A second implementation of the CONTRACTS.md section 3 rules.

Written from the prose of CONTRACTS.md section 3 and the 2026-12-03 entry of
docs/DECISIONS.md, over the plain dict a task dumps to. It imports nothing
from `verify`, does its date arithmetic on proleptic ordinals rather than by
stepping a `date`, and carries its own tables. `differential()` compares it
with `verify()`.

It has the same author as `verify()` and reads the same prose, so agreement
shows that two encodings of one reading agree. It is not an independent
label source and it cannot show that the reading is right.
"""

from __future__ import annotations

import datetime as dt
import random
from collections import Counter

CURRENT_EDITIONS = ("2023-08-01", "2025-01-20")
ATTESTATIONS = ("citizen", "noncitizen_national", "lpr", "authorized")
LIST_OF = {
    "A": ("passport", "green_card", "ead", "foreign_passport_i94", "parole"),
    "B": ("driver_license", "state_id", "military_id"),
    "C": ("ssn_card", "birth_certificate"),
}


def _ordinal(iso: str) -> int:
    y, m, d = (int(x) for x in iso.split("-"))
    return dt.date(y, m, d).toordinal()


def _business_deadline(hire: int, n: int = 3) -> int:
    """Ordinal of the n-th business day after `hire`. Ordinal 1 is a Monday,
    so (ordinal - 1) % 7 is 0 for Monday and 5, 6 for the weekend."""
    full_weeks, rest = divmod(n, 5)
    day = hire + 7 * full_weeks
    while rest:
        day += 1
        if (day - 1) % 7 < 5:
            rest -= 1
    return day


def _combination_invalid_exact(docs: list[dict]) -> bool:
    counts = {"A": 0, "B": 0, "C": 0}
    for doc in docs:
        for letter, types in LIST_OF.items():
            if doc["doc_type"] in types:
                counts[letter] += 1
                break
    return not ((counts["A"] == 1 and counts["B"] == 0 and counts["C"] == 0)
                or (counts["A"] == 0 and counts["B"] == 1 and counts["C"] == 1))


def _check_impl(form: dict, fail_closed_missing_expiration: bool,
                exact_combination: bool = True) -> set[str]:
    found: set[str] = set()
    if form["edition"] not in CURRENT_EDITIONS:
        found.add("EDITION_WRONG")
    if form["section1_complete"] is not True:
        found.add("FIELD_INCOMPLETE")
    if (form["name_section1"], form["dob_section1"]) != (form["name_section2"], form["dob_section2"]):
        found.add("DATA_INCONSISTENT")
    if form["habeasation_category"] not in ATTESTATIONS:
        found.add("CATEGORY_MISMATCH")

    section2 = _ordinal(form["section2_date"])
    hire = _ordinal(form["hire_date"])
    lists_present = set()
    for doc in form["documents"]:
        lists_present.add(doc["list_type"])
        if doc["doc_type"] not in LIST_OF.get(doc["list_type"], ()):
            found.add("DOC_INVALID")
        elif doc["list_type"] != "C":
            if not doc["expiration"]:
                if fail_closed_missing_expiration:
                    # Round-13 fail-closed reading: a missing/N-A expiration on a
                    # List A/B document does not establish that it was unexpired.
                    found.add("FIELD_INCOMPLETE")
            elif _ordinal(doc["expiration"]) < section2:
                found.add("DOC_EXPIRED")
    if exact_combination:
        if _combination_invalid_exact(form["documents"]):
            found.add("COMBINATION_INVALID")
    elif "A" not in lists_present and not {"B", "C"} <= lists_present:
        found.add("COMBINATION_INVALID")

    if section2 > _business_deadline(hire):
        found.add("TIMELINESS")

    lapse = form["work_auth_expiration"]
    if form["habeasation_category"] == "authorized" and lapse and not form["reverified"]:
        if hire <= _ordinal(lapse) < _ordinal(form["audit_date"]):
            found.add("REVERIFICATION")

    if form["remote_examination"] and not (form["everify_enrolled"] and form["remote_copies_retained"]):
        found.add("REMOTE_EXAM_INVALID")
    return found


def check(form: dict) -> set[str]:
    """The corrected violation types of a dumped FormI9."""
    return _check_impl(form, True, exact_combination=True)


def check_legacy_missing_expiration(form: dict) -> set[str]:
    """Pre-round-13 violation types, for committed-artifact replay only."""
    return _check_impl(form, False, exact_combination=False)


_SEV = {
    "COMBINATION_INVALID": "HIGH", "DOC_INVALID": "HIGH", "DOC_EXPIRED": "HIGH",
    "REVERIFICATION": "HIGH", "TIMELINESS": "MEDIUM", "FIELD_INCOMPLETE": "MEDIUM",
    "EDITION_WRONG": "MEDIUM", "CATEGORY_MISMATCH": "MEDIUM",
    "DATA_INCONSISTENT": "LOW", "REMOTE_EXAM_INVALID": "HIGH",
}


def _rows_impl(form: dict, fail_closed_missing_expiration: bool,
                 exact_combination: bool = True) -> Counter:
    """Normalized oracle-visible violation instances: (type,severity,cause).

    This is intentionally a second construction of multiplicity rather than a
    count of violations emitted by `verify`. In particular, the two remote
    examination failures are separate rows and document causes are explicit.
    """
    rows: Counter = Counter()

    def add(t: str, cause: str = ""):
        rows[(t, _SEV[t], cause)] += 1

    if form["edition"] not in CURRENT_EDITIONS:
        add("EDITION_WRONG")
    if form["section1_complete"] is not True:
        add("FIELD_INCOMPLETE", "section1")
    if (form["name_section1"], form["dob_section1"]) != (form["name_section2"], form["dob_section2"]):
        add("DATA_INCONSISTENT")
    if form["habeasation_category"] not in ATTESTATIONS:
        add("CATEGORY_MISMATCH")

    section2 = _ordinal(form["section2_date"])
    hire = _ordinal(form["hire_date"])
    lists_present = set()
    for doc in form["documents"]:
        lists_present.add(doc["list_type"])
        if doc["doc_type"] not in LIST_OF.get(doc["list_type"], ()):
            add("DOC_INVALID", f"document:{doc['doc_type']}")
        elif doc["list_type"] != "C":
            if not doc["expiration"]:
                if fail_closed_missing_expiration:
                    add("FIELD_INCOMPLETE", f"missing-expiration:{doc['doc_type']}")
            elif _ordinal(doc["expiration"]) < section2:
                add("DOC_EXPIRED", f"document:{doc['doc_type']}")
    if exact_combination:
        if _combination_invalid_exact(form["documents"]):
            add("COMBINATION_INVALID")
    elif "A" not in lists_present and not {"B", "C"} <= lists_present:
        add("COMBINATION_INVALID")

    if section2 > _business_deadline(hire):
        add("TIMELINESS")
    lapse = form["work_auth_expiration"]
    if form["habeasation_category"] == "authorized" and lapse and not form["reverified"]:
        if hire <= _ordinal(lapse) < _ordinal(form["audit_date"]):
            add("REVERIFICATION")
    if form["remote_examination"]:
        if not form["everify_enrolled"]:
            add("REMOTE_EXAM_INVALID", "remote:enrollment")
        if not form["remote_copies_retained"]:
            add("REMOTE_EXAM_INVALID", "remote:copies")
    return rows


def check_rows(form: dict) -> Counter:
    """Corrected oracle-visible instance multiset of a dumped FormI9."""
    return _rows_impl(form, True, exact_combination=True)


def check_rows_legacy_missing_expiration(form: dict) -> Counter:
    """Legacy-oracle rows, for committed-artifact replay only."""
    return _rows_impl(form, False, exact_combination=False)


def fuzz_forms(seed: int, n: int) -> list[dict]:
    """Dumped forms the generator cannot produce: every field drawn
    independently, dates within a few weeks of each other so that the
    boundaries of every date rule are hit, document types paired with any
    list, any category with any expiry."""
    rng = random.Random(seed)
    base = dt.date(2025, 1, 1).toordinal()
    types = [t for ts in LIST_OF.values() for t in ts] + ["library_card"]

    def day(lo: int, hi: int, anchor: int) -> str:
        return dt.date.fromordinal(anchor + rng.randint(lo, hi)).isoformat()

    out = []
    for _ in range(n):
        hire = base + rng.randint(0, 800)
        s2 = hire + rng.randint(-2, 9)
        audit = s2 + rng.randint(-3, 40)
        docs = [{"doc_type": rng.choice(types), "list_type": rng.choice("ABC"),
                 "number": str(rng.randint(0, 999)),
                 "expiration": rng.choice([None, day(-3, 3, s2), day(-400, 400, s2)])}
                for _ in range(rng.randint(0, 3))]
        name, dob = rng.choice(["A B", "A C"]), day(0, 1, base - 9000)
        out.append({
            "edition": rng.choice(CURRENT_EDITIONS + ("2021-10-21", "2019-10-21")),
            "hire_date": dt.date.fromordinal(hire).isoformat(),
            "section2_date": dt.date.fromordinal(s2).isoformat(),
            "section1_complete": rng.random() < 0.8,
            "habeasation_category": rng.choice(ATTESTATIONS + ("undocumented", "student")),
            "documents": docs,
            "reverified": rng.random() < 0.4,
            "work_auth_expiration": rng.choice(
                [None, day(-3, 3, hire), day(-3, 3, audit), day(-60, 60, hire)]),
            "name_section1": name,
            "name_section2": name if rng.random() < 0.8 else rng.choice(["A B", "A C"]),
            "dob_section1": dob,
            "dob_section2": dob if rng.random() < 0.8 else day(0, 1, base - 9000),
            "remote_examination": rng.random() < 0.5,
            "everify_enrolled": rng.random() < 0.5,
            "remote_copies_retained": rng.random() < 0.5,
            "audit_date": dt.date.fromordinal(audit).isoformat(),
        })
    return out


def _oracle_rows(form: dict, verify_fn) -> Counter:
    from .schema import FormI9
    # Local import of the fallback discriminator would violate this module's
    # oracle-independent surface, so mirror the oracle-visible causes here.
    got = verify_fn(FormI9.model_validate(form))
    out: Counter = Counter()
    for v in got.violations:
        cause = getattr(v, "cause", "")
        if not cause:
            text = " ".join((v.field, v.observed, v.expected, v.correction)).lower()
            if v.type.value == "REMOTE_EXAM_INVALID":
                if "e-verify" in text or "everify" in text or "enroll" in text:
                    cause = "remote:enrollment"
                elif "cop" in text or "retain" in text:
                    cause = "remote:copies"
            elif v.type.value in ("DOC_EXPIRED", "DOC_INVALID") and v.field.upper().startswith("SECTION2."):
                cause = f"document:{v.field.split('.', 1)[1].strip().lower()}"
            elif v.type.value == "FIELD_INCOMPLETE":
                if "expiration" in text and v.field.upper().startswith("SECTION2."):
                    cause = f"missing-expiration:{v.field.split('.', 1)[1].strip().lower()}"
                elif v.field.upper().startswith("SECTION1"):
                    cause = "section1"
        out[(v.type.value, v.severity.value, cause)] += 1
    return out


def differential(forms: list[dict], check_fn=None, verify_fn=None,
                 check_rows_fn=None) -> dict:
    """Compare a checker with an oracle on dumped forms.

    The default corrected path compares normalized `(type,severity,cause)`
    instance multisets, so duplicate or missing causes are disagreements even
    when the type set is identical. When a legacy type-set checker is passed
    explicitly (`check_fn`), the legacy type-set comparison is preserved for
    committed-artifact replay.
    """
    from .schema import FormI9  # the only place the oracle is touched
    from .verify import types_of, verify
    verify_fn = verify_fn or verify
    row_mode = check_fn is None
    check_rows_fn = check_rows_fn or check_rows
    check_fn = check_fn or check

    raised: Counter = Counter()
    disagreements: Counter = Counter()
    examples: list[dict] = []
    n_disagree = 0
    for form in forms:
        if row_mode:
            ours_rows = check_rows_fn(form)
            theirs_rows = _oracle_rows(form, verify_fn)
            ours = {t for t, _, _ in ours_rows}
            theirs = {t for t, _, _ in theirs_rows}
            row_diff = ours_rows - theirs_rows | theirs_rows - ours_rows
            disagree = bool(row_diff)
            diff_labels = sorted({t for t, _, _ in row_diff} | (ours ^ theirs))
        else:
            ours = check_fn(form)
            theirs = {t.value for t in types_of(verify_fn(FormI9.model_validate(form)))}
            disagree = ours != theirs
            diff_labels = sorted(ours ^ theirs)
        for t in theirs:
            raised[t] += 1
        if disagree:
            n_disagree += 1
        for t in diff_labels:
            disagreements[t] += 1
            if len(examples) < 5:
                examples.append({"class": t, "second_checker": t in ours, "form": form})
    out = {"n_forms": len(forms),
           "n_forms_disagreeing": n_disagree,
           "labels_by_class": dict(sorted(raised.items())),
           "disagreements_by_class": dict(sorted(disagreements.items())),
           "examples": examples}
    if row_mode:
        out["comparison"] = "instance_multiset_type_severity_cause"
    return out
