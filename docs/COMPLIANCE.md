# Compliance boundaries

Habeas generates synthetic Form I-9 packets, scores oracle-labelled
violations, and measures models against them. Nothing in this repository is
a compliance product, and every output of it is research output. Even so,
the domain — employment-eligibility document evaluation — carries legal
obligations that a downstream user could violate by misreading what the
software is. This file is the explicit boundary list. It is enforced, not
just stated:

- `forge/src/habeas_forge/safety.py` is the single source of truth for the
  statements below; each section quotes its canonical text verbatim.
- The `habeas-forge` CLI prints a one-line notice on **stderr** on every
  command, and `habeas-forge boundaries` prints the machine-readable
  compliance block on stdout. `habeas_model.eval_cli` prints the same
  notice, because scoring verdict output is the most decision-adjacent
  surface in the tree.
- `forge/tests/test_safety.py` fails if any boundary disappears from the
  module, the CLI, this file, or the README, or if machine-readable output
  (stdout JSON, written JSONL/JSON artifacts) is cluttered with the notice
  or the statements.

## 1. No legal advice

> Habeas output is not legal advice and is not a compliance determination; the oracle has not been reviewed by an immigration or employment-law practitioner.

The oracle encodes a subset of M-274 / 8 CFR 274a.2 as read on the dates in
`docs/DECISIONS.md`; two of its rules have already been found wrong and
corrected. A PASS is a measurement artifact, never a determination.

## 2. No automated final eligibility decision

> Habeas output must not be used as the sole or automated final basis for any employment-eligibility decision, hiring decision, or adverse employment action.

The machine-readable compliance block carries
`automated_final_eligibility_decision_prohibited: true`. There is no code
path in this repository that signs off on anything.

## 3. Qualified human review

> Every output, whether PASS or FLAG, requires review and sign-off by a qualified human before any action is taken on it.

The intended process in the README ends in "human signs off"; that step is
not optional and not implemented here. The compliance block carries
`qualified_human_review_required: true`.

## 4. Anti-discrimination

> Document evaluation must not be used to demand more or different documents than required, to reject documents that reasonably appear genuine, or to treat anyone differently because of citizenship status or national origin; those are unfair immigration-related employment practices under 8 U.S.C. 1324b, which this software does not detect.

The oracle does not model over-documentation or document abuse. The
compliance block says so in machine-readable form:
`anti_discrimination_8usc1324b_detection: false`.

## 5. Data minimization

> Only the minimum personal data needed for an evaluation may be collected or processed; Form I-9 data is heavy PII and this code is not fit to receive a real I-9 as it stands.

Every I-9 in this tree is synthetic. The one real-scan study (F-KV,
`docs/FUNSD.md`) uses public records that are not I-9s, fetches rather than
commits them, and writes only short per-item prediction strings to
`results/`.

## 6. Retention and deletion

> This software implements no encryption, access control, retention schedule, or deletion; a deployment must implement Form I-9 retention and deletion before receiving real data.

The compliance block carries `retention_and_deletion_implemented: false` —
the honest value. USCIS retention rules (the later of three years from
hire or one year after termination) are a deployment obligation this
repository does not and cannot meet.

## 7. Contestability

> An employee or applicant must be able to see, contest, and correct any output that affects them; no output is final or unreviewable.

Scored violations carry `observed`, `expected`, `cfr` and `correction`
fields precisely so a reviewer — and the person the form is about — can
check each one against the document. The compliance block carries
`output_contestability_required: true`.
