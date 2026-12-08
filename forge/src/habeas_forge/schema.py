"""Habeas canonical model. Mirrors CONTRACTS.md §1–§2.

A task is a FormI9 packet (Sections 1-3 + Supplement A/B) + presented
documents. The oracle applies M-274 / 8 CFR 274a.2 rules; the generator
builds a valid packet then injects N violations and runs the self-check gate.
All data is synthetic — no real PII ever.
"""

from __future__ import annotations

import datetime as dt
from enum import Enum

from pydantic import BaseModel, Field, field_validator


class Severity(str, Enum):
    HIGH = "HIGH"
    MEDIUM = "MEDIUM"
    LOW = "LOW"


SEVERITY_WEIGHTS: dict[Severity, float] = {
    Severity.HIGH: 1.0,
    Severity.MEDIUM: 0.6,
    Severity.LOW: 0.3,
}


class ViolationType(str, Enum):
    COMBINATION_INVALID = "COMBINATION_INVALID"
    DOC_INVALID = "DOC_INVALID"
    DOC_EXPIRED = "DOC_EXPIRED"
    REVERIFICATION = "REVERIFICATION"
    TIMELINESS = "TIMELINESS"
    FIELD_INCOMPLETE = "FIELD_INCOMPLETE"
    EDITION_WRONG = "EDITION_WRONG"
    CATEGORY_MISMATCH = "CATEGORY_MISMATCH"
    DATA_INCONSISTENT = "DATA_INCONSISTENT"
    REMOTE_EXAM_INVALID = "REMOTE_EXAM_INVALID"


VIOLATION_WEIGHTS: dict[ViolationType, float] = {
    ViolationType.COMBINATION_INVALID: 1.0,
    ViolationType.DOC_INVALID: 1.0,
    ViolationType.DOC_EXPIRED: 1.0,
    ViolationType.REVERIFICATION: 1.0,
    ViolationType.TIMELINESS: 0.6,
    ViolationType.FIELD_INCOMPLETE: 0.6,
    ViolationType.EDITION_WRONG: 0.6,
    ViolationType.CATEGORY_MISMATCH: 0.6,
    ViolationType.DATA_INCONSISTENT: 0.3,
    ViolationType.REMOTE_EXAM_INVALID: 1.0,
}


def _iso_date(value: str | None) -> str | None:
    """Dates are ISO `YYYY-MM-DD` strings. Anything else is rejected where the
    form is built, so `verify()` never meets a date it cannot read."""
    if value is None:
        return None
    if not isinstance(value, str) or len(value) != 10:
        raise ValueError(f"not an ISO YYYY-MM-DD date: {value!r}")
    try:
        dt.date.fromisoformat(value)
    except ValueError:
        raise ValueError(f"not an ISO YYYY-MM-DD date: {value!r}") from None
    return value


class PresentedDoc(BaseModel):
    doc_type: str          # passport | green_card | ead | driver_license | ...
    list_type: str         # "A" | "B" | "C" (as presented in Section 2)
    number: str
    expiration: str | None  # ISO date or None (no expiration)

    _check_dates = field_validator("expiration")(_iso_date)


class FormI9(BaseModel):
    edition: str                 # "2023-08-01" | "2025-01-20"
    hire_date: str               # ISO
    section2_date: str           # ISO (when Section 2 was completed)
    section1_complete: bool
    # Serialized field name retained verbatim: every frozen dataset, committed
    # results artifact, rendered page, prompt serialization and oracle verdict in
    # the evidence chain keys on `habeasation_category`, and `make results-check`
    # byte-compares regenerated output against those artifacts. The correct legal
    # term is "attestation" (Form I-9 Section 1 is the employee attestation, made
    # under penalty of perjury; 8 CFR 274a.2(a)(3)); the violation record already
    # uses the legal field label SECTION1.ATTESTATION. Renaming the identifier
    # would silently break byte-for-byte reproducibility of the committed
    # evidence, so the legacy name stays and prose uses "attestation".
    habeasation_category: str    # citizen | noncitizen_national | lpr | authorized
    documents: list[PresentedDoc] = Field(default_factory=list)
    reverified: bool
    work_auth_expiration: str | None
    name_section1: str
    name_section2: str
    dob_section1: str
    dob_section2: str
    remote_examination: bool = False    # DHS alternative procedure (eff. 2023-08-01)
    everify_enrolled: bool = False      # employer E-Verify enrollment, good standing
    remote_copies_retained: bool = True  # clear copies of remotely-examined docs retained
    # The date the packet is inspected. Reverification is judged as of this
    # date (docs/DECISIONS.md, 2026-12-03); nothing else reads it.
    audit_date: str

    _check_dates = field_validator(
        "hire_date", "section2_date", "work_auth_expiration", "audit_date",
        "dob_section1", "dob_section2")(_iso_date)


class Violation(BaseModel):
    type: ViolationType
    severity: Severity
    field: str
    observed: str
    expected: str
    cfr: str
    correction: str
    # Oracle-visible discriminator for instances sharing (type,severity),
    # for example `remote:enrollment` versus `remote:copies`. It is optional
    # only so pre-round-13 artifacts remain parseable; those rows are
    # interpreted through the deterministic fallback in score._cause.
    cause: str = ""


class Verdict(BaseModel):
    verdict: str  # "PASS" | "FLAG"
    violations: list[Violation] = Field(default_factory=list)


class Task(BaseModel):
    task_id: str
    seed: int
    form: FormI9
    image_form_sha256: str
    expected: Verdict
    signature: str
    ocr_noise_level: float = 0.0  # rendering-layer only; excluded from signature

# Frozen task JSONL files predate the explicit cause field. Keep generation
# byte-compatible by serializing task expectations without that optional
# field; the deterministic fallback in score._cause reconstructs the same
# oracle-visible causes on load. Model-output JSON may carry cause explicitly.
TASK_LEGACY_EXCLUDE = {"expected": {"violations": {"__all__": {"cause"}}}}


def task_dump_legacy(task: Task) -> dict:
    return task.model_dump(mode="json", exclude=TASK_LEGACY_EXCLUDE)


def task_dump_legacy_json(task: Task) -> str:
    return task.model_dump_json(exclude=TASK_LEGACY_EXCLUDE)
