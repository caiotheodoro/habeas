"""Domain-safety and compliance boundaries for employment-eligibility
document evaluation (docs/COMPLIANCE.md).

This module is the single source of truth for the boundary statements. The
CLI prints NOTICE to stderr on every command; `habeas-forge boundaries`
emits the machine-readable compliance block on stdout; docs/COMPLIANCE.md
quotes every statement verbatim; forge/tests/test_safety.py fails if any of
those surfaces silently drops a boundary.

Nothing in this module is a measurement input: it is not imported by the
generator, the oracle, the scorers, or any artifact regeneration path.
"""

from __future__ import annotations

import sys
from typing import TextIO

# (id, statement). The statement text is canonical: docs/COMPLIANCE.md quotes
# it verbatim and the tests hold it there. Changing a statement is a
# compliance-surface change and belongs in docs/DECISIONS.md.
BOUNDARIES: tuple[tuple[str, str], ...] = (
    ("no-legal-advice",
     "Habeas output is not legal advice and is not a compliance "
     "determination; the oracle has not been reviewed by an immigration or "
     "employment-law practitioner."),
    ("no-automated-final-eligibility-decision",
     "Habeas output must not be used as the sole or automated final basis "
     "for any employment-eligibility decision, hiring decision, or adverse "
     "employment action."),
    ("qualified-human-review",
     "Every output, whether PASS or FLAG, requires review and sign-off by a "
     "qualified human before any action is taken on it."),
    ("anti-discrimination",
     "Document evaluation must not be used to demand more or different "
     "documents than required, to reject documents that reasonably appear "
     "genuine, or to treat anyone differently because of citizenship status "
     "or national origin; those are unfair immigration-related employment "
     "practices under 8 U.S.C. 1324b, which this software does not detect."),
    ("data-minimization",
     "Only the minimum personal data needed for an evaluation may be "
     "collected or processed; Form I-9 data is heavy PII and this code is "
     "not fit to receive a real I-9 as it stands."),
    ("retention-deletion",
     "This software implements no encryption, access control, retention "
     "schedule, or deletion; a deployment must implement Form I-9 retention "
     "and deletion before receiving real data."),
    ("contestability",
     "An employee or applicant must be able to see, contest, and correct "
     "any output that affects them; no output is final or unreviewable."),
)

BOUNDARY_IDS: tuple[str, ...] = tuple(bid for bid, _ in BOUNDARIES)

NOTICE = (
    "habeas: research software, not legal advice; output requires qualified "
    "human review, is never an automated final eligibility decision, and "
    "must be contestable (docs/COMPLIANCE.md; `habeas-forge boundaries` "
    "for the machine-readable form)."
)


def compliance_block() -> dict:
    """The machine-readable compliance envelope. Every value is a factual
    statement about this software, not a claim that a deployment is
    compliant: the restrictive values are the enforced ones, and the
    protection the code does not implement says so."""
    return {
        "schema": "habeas-compliance/1",
        "not_legal_advice": True,
        "automated_final_eligibility_decision_prohibited": True,
        "qualified_human_review_required": True,
        "anti_discrimination_8usc1324b_detection": False,
        "data_minimization_required": True,
        "retention_and_deletion_implemented": False,
        "output_contestability_required": True,
        "boundaries": {bid: statement for bid, statement in BOUNDARIES},
    }


def emit_notice(file: TextIO | None = None) -> None:
    """The one-line stderr notice every CLI entry point prints. Never write
    this to stdout or into a machine-readable artifact: consumers parse
    those, and forge/tests/test_safety.py holds that separation."""
    print(NOTICE, file=file or sys.stderr)
