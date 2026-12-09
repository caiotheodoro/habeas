"""Habeas verifier-as-oracle: M-274 Handbook + 8 CFR 274a.2 rules engine.

Sources: USCIS M-274 Handbook for Employers, 8 CFR 274a.2 (eCFR/govinfo,
CFR-2025-title8-vol1, current as of 2026-08-17 verification pass — see
docs/DECISIONS.md). Deterministic rules over the synthetic packet per
CONTRACTS.md §3.
"""

from __future__ import annotations

import datetime as dt

from .schema import FormI9, PresentedDoc, Severity, Verdict, Violation, ViolationType

VALID_EDITIONS = {"2023-08-01", "2025-01-20"}
VALID_CATEGORIES = {"citizen", "noncitizen_national", "lpr", "authorized"}
# Only a noncitizen authorized to work until a date is ever reverified.
REVERIFICATION_CATEGORIES = {"authorized"}

# doc_type -> acceptable List
DOC_LIST: dict[str, str] = {
    "passport": "A",
    "green_card": "A",
    "ead": "A",
    "foreign_passport_i94": "A",
    "parole": "A",
    "driver_license": "B",
    "state_id": "B",
    "military_id": "B",
    "ssn_card": "C",
    "birth_certificate": "C",
}

_SEV = {
    ViolationType.COMBINATION_INVALID: Severity.HIGH,
    ViolationType.DOC_INVALID: Severity.HIGH,
    ViolationType.DOC_EXPIRED: Severity.HIGH,
    ViolationType.REVERIFICATION: Severity.HIGH,
    ViolationType.TIMELINESS: Severity.MEDIUM,
    ViolationType.FIELD_INCOMPLETE: Severity.MEDIUM,
    ViolationType.EDITION_WRONG: Severity.MEDIUM,
    ViolationType.CATEGORY_MISMATCH: Severity.MEDIUM,
    ViolationType.DATA_INCONSISTENT: Severity.LOW,
    ViolationType.REMOTE_EXAM_INVALID: Severity.HIGH,
}

# Every violation type below fires from exactly one CFR/M-274 citation
# (REMOTE_EXAM_INVALID's two failure branches both cite the same
# subsection) — a fixed type->citation mapping, same shape as `_SEV`
# above. Exposed as a module constant (not left as inline literals in
# each `_v()` call below) so `habeas_model.schema.SYSTEM_PROMPT` can cite
# it directly instead of the model having to infer citations purely from
# SFT examples — found live: adding `_SEV` to the prompt fixed the
# severity-inversion bug but then citation_exact_match dropped on the
# newly-caught instances, because citations were still un-stated (see
# docs/DECISIONS.md).
TYPE_CFR: dict[ViolationType, str] = {
    ViolationType.EDITION_WRONG: "M-274 Ch.1 / 8 CFR 274a.2(a)(2)",
    ViolationType.FIELD_INCOMPLETE: "8 CFR 274a.2(b)(1)(i)(A)",
    ViolationType.DATA_INCONSISTENT: "M-274 Ch.4 (Completing Section 2) / Ch.9 (Correcting Errors)",
    ViolationType.COMBINATION_INVALID: "8 CFR 274a.2(b)(1)(v)",
    ViolationType.DOC_INVALID: "M-274 Ch.4 / 8 CFR 274a.2(b)(1)(v)(A)-(C)",
    ViolationType.DOC_EXPIRED: "8 CFR 274a.2(b)(1)(v)",
    ViolationType.TIMELINESS: "8 CFR 274a.2(b)(1)(ii)",
    ViolationType.REVERIFICATION: "8 CFR 274a.2(b)(1)(vii)",
    # (a)(3) "Attestation Under Penalty and Perjury". Until 2026-12-02 this row
    # cited (b)(3), which is "Copying of documentation" (docs/DECISIONS.md).
    ViolationType.CATEGORY_MISMATCH: "8 CFR 274a.2(a)(3)",
    ViolationType.REMOTE_EXAM_INVALID: "8 CFR 274a.2(b)(1)(ix)",
}


def _v(t: ViolationType, field: str, observed: str, expected: str,
       cfr: str, correction: str, cause: str = "") -> Violation:
    return Violation(type=t, severity=_SEV[t], field=field, observed=observed,
                     expected=expected, cfr=cfr, correction=correction, cause=cause)


def _add_business_days(d: dt.date, n: int) -> dt.date:
    while n > 0:
        d += dt.timedelta(days=1)
        if d.weekday() < 5:
            n -= 1
    return d


def _biz_days_between(a: dt.date, b: dt.date) -> int:
    days = 0
    cur = a
    while cur < b:
        cur += dt.timedelta(days=1)
        if cur.weekday() < 5:
            days += 1
    return days


def _verify_impl(form: FormI9, fail_closed_missing_expiration: bool,
                 exact_combination: bool = True) -> Verdict:
    out: list[Violation] = []

    if form.edition not in VALID_EDITIONS:
        out.append(_v(ViolationType.EDITION_WRONG, "SECTION1.EDITION",
                      f"edition {form.edition}", "2023-08-01 or 2025-01-20",
                      TYPE_CFR[ViolationType.EDITION_WRONG],
                      "use the current I-9 edition"))
    if not form.section1_complete:
        out.append(_v(ViolationType.FIELD_INCOMPLETE, "SECTION1",
                      "required fields missing", "all Section 1 fields completed",
                      TYPE_CFR[ViolationType.FIELD_INCOMPLETE], "complete Section 1", cause="section1"))
    if form.name_section1 != form.name_section2 or form.dob_section1 != form.dob_section2:
        out.append(_v(ViolationType.DATA_INCONSISTENT, "SECTION1/2",
                      "name or DOB differs across sections",
                      "identical name and DOB in Sections 1 and 2",
                      TYPE_CFR[ViolationType.DATA_INCONSISTENT],
                      "reconcile the data-entry"))

    if exact_combination:
        # Count regulatory document categories, not the column in which the
        # employer happened to write the document. Mis-columning is charged
        # separately as DOC_INVALID below; without that separation the two
        # violation classes could never occur independently. Over-presentation
        # is not acceptable under the written contract: exactly one List A
        # document, or exactly one List B plus exactly one List C document.
        counts = {"A": 0, "B": 0, "C": 0}
        for d in form.documents:
            regulatory_list = DOC_LIST.get(d.doc_type)
            if regulatory_list in counts:
                counts[regulatory_list] += 1
        valid_combination = ((counts["A"] == 1 and counts["B"] == 0 and counts["C"] == 0)
                             or (counts["A"] == 0 and counts["B"] == 1 and counts["C"] == 1))
        if not valid_combination:
            # Preserve the frozen wire text for the simple under-presentation
            # cases committed before this correction; multiplicity cases are
            # explicit so over-documentation cannot hide behind the old wording.
            simple_underpresentation = sum(counts.values()) <= 1
            observed = ("no List A and no (List B + List C)" if simple_underpresentation else
                        f"{counts['A']} List A, {counts['B']} List B, "
                        f"{counts['C']} List C documents")
            expected = ("one List A OR one List B + one List C" if simple_underpresentation else
                        "exactly one List A OR exactly one List B + exactly one List C")
            out.append(_v(ViolationType.COMBINATION_INVALID, "SECTION2.DOCUMENTS",
                          observed, expected,
                          TYPE_CFR[ViolationType.COMBINATION_INVALID], "obtain an acceptable combination"))
    else:
        # Pre-round-82 lax presence test, retained only for byte-for-byte replay
        # of artifacts generated before the exact-combination correction.
        has_a = any(d.list_type == "A" for d in form.documents)
        has_b = any(d.list_type == "B" for d in form.documents)
        has_c = any(d.list_type == "C" for d in form.documents)
        if not (has_a or (has_b and has_c)):
            out.append(_v(ViolationType.COMBINATION_INVALID, "SECTION2.DOCUMENTS",
                          "no List A and no (List B + List C)",
                          "one List A OR one List B + one List C",
                          TYPE_CFR[ViolationType.COMBINATION_INVALID], "obtain an acceptable combination"))

    s2 = dt.date.fromisoformat(form.section2_date)
    for d in form.documents:
        valid_list = DOC_LIST.get(d.doc_type)
        if valid_list is None or d.list_type != valid_list:
            out.append(_v(ViolationType.DOC_INVALID, f"SECTION2.{d.doc_type}",
                          f"{d.doc_type} presented as List {d.list_type}",
                          f"List {valid_list or 'unknown'}",
                          TYPE_CFR[ViolationType.DOC_INVALID],
                          "reclassify or replace the document",
                          cause=f"document:{d.doc_type}"))
            continue
        if d.list_type in ("A", "B"):
            if fail_closed_missing_expiration and not d.expiration:
                # A List A/B document whose expiration box is blank or marked N/A
                # does not establish that the document was unexpired. Some identity
                # documents have non-expiring variants and the synthetic doc_type
                # cannot distinguish them, so the benchmark fails closed rather
                # than inventing compliance. This is a completeness violation,
                # not a claim that the document was expired.
                out.append(_v(ViolationType.FIELD_INCOMPLETE, f"SECTION2.{d.doc_type}",
                              "expiration date missing or recorded as N/A",
                              "visible expiration date on an unexpired List A/B document",
                              TYPE_CFR[ViolationType.FIELD_INCOMPLETE],
                              "record the expiration date or obtain acceptable documentation",
                              cause=f"missing-expiration:{d.doc_type}"))
            elif d.expiration and dt.date.fromisoformat(d.expiration) < s2:
                out.append(_v(ViolationType.DOC_EXPIRED, f"SECTION2.{d.doc_type}",
                              f"expired {d.expiration}", "unexpired as of Section 2",
                              TYPE_CFR[ViolationType.DOC_EXPIRED], "obtain an unexpired document",
                              cause=f"document:{d.doc_type}"))

    hire = dt.date.fromisoformat(form.hire_date)
    deadline = _add_business_days(hire, 3)
    if s2 > deadline:
        out.append(_v(ViolationType.TIMELINESS, "SECTION2.TIMELINESS",
                      f"Section 2 on {s2}, deadline {deadline}",
                      "Section 2 within 3 business days of hire",
                      TYPE_CFR[ViolationType.TIMELINESS], "document the late completion"))

    # 8 CFR 274a.2(b)(1)(vii): an authorization that expires during employment
    # must be reverified no later than the day it expires. M-274 6.1: never for
    # citizens, noncitizen nationals or lawful permanent residents. An expiry
    # before the hire date is not a reverification matter and is not modelled.
    if form.habeasation_category in REVERIFICATION_CATEGORIES and form.work_auth_expiration:
        expiry = dt.date.fromisoformat(form.work_auth_expiration)
        audit = dt.date.fromisoformat(form.audit_date)
        if hire <= expiry < audit and not form.reverified:
            out.append(_v(ViolationType.REVERIFICATION, "SECTION3",
                          f"work authorization expired {expiry} without reverification "
                          f"as of {audit}",
                          "Supplement B reverification recorded by the expiry date",
                          TYPE_CFR[ViolationType.REVERIFICATION], "record Supplement B reverification"))

    if form.habeasation_category not in VALID_CATEGORIES:
        out.append(_v(ViolationType.CATEGORY_MISMATCH, "SECTION1.ATTESTATION",
                      f"invalid category '{form.habeasation_category}'",
                      "citizen | noncitizen_national | lpr | authorized",
                      TYPE_CFR[ViolationType.CATEGORY_MISMATCH],
                      # Legacy wire text retained verbatim: it is embedded in the
                      # frozen oracle rows the committed artifacts were scored
                      # against. Legal term: "attestation" (see schema.py).
                      "correct the habeasation"))

    if form.remote_examination:
        if not form.everify_enrolled:
            out.append(_v(ViolationType.REMOTE_EXAM_INVALID, "SECTION2.REMOTE_EXAM",
                          "remote examination used without E-Verify enrollment",
                          "employer enrolled in E-Verify in good standing",
                          TYPE_CFR[ViolationType.REMOTE_EXAM_INVALID],
                          "revert to in-person physical examination or enroll in E-Verify",
                          cause="remote:enrollment"))
        if not form.remote_copies_retained:
            out.append(_v(ViolationType.REMOTE_EXAM_INVALID, "SECTION2.REMOTE_EXAM",
                          "clear copies of remotely examined documents not retained",
                          "front/back copies retained per the alternative procedure",
                          TYPE_CFR[ViolationType.REMOTE_EXAM_INVALID],
                          "retain and store copies of the examined documents",
                          cause="remote:copies"))

    return Verdict(verdict="PASS" if not out else "FLAG", violations=out)


def verify(form: FormI9) -> Verdict:
    """Corrected oracle. Missing expiration on an expiration-bearing List A/B
    document fails closed as FIELD_INCOMPLETE."""
    return _verify_impl(form, True, exact_combination=True)


def verify_pre_round82(form: FormI9) -> Verdict:
    """The pre-round-82 oracle: round-13 missing-expiration correction with
    the lax document-combination presence test. Retained explicitly for
    byte-for-byte replay of frozen artifacts; not current contract semantics."""
    return _verify_impl(form, True, exact_combination=False)


def verify_legacy_missing_expiration(form: FormI9) -> Verdict:
    """Pre-round-13 oracle retained only to replay committed artifacts: a
    missing expiration on a List A/B document passed silently. As used for
    frozen replay it also preserves the pre-round-82 lax document-combination
    presence test; new tasks must use verify()."""
    return _verify_impl(form, False, exact_combination=False)


def types_of(verdict: Verdict) -> set[ViolationType]:
    return {v.type for v in verdict.violations}


def oracle_gate(form: FormI9, injected: set[ViolationType], verify_fn=None) -> bool:
    return types_of((verify_fn or verify)(form)) == injected