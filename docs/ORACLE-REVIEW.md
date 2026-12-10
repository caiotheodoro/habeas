# Oracle review instrument (draft, not a measurement)

**Status: prefreeze instrument only; no practitioner-review result exists.**
`model/src/habeas_model/oracle_review.py` can build a deterministic review
packet, validate a returned sheet, and rescore that sheet. Nothing in this
repository has been reviewed by a practitioner through this instrument. A
score becomes evidence only after the owner freezes a sample, a real qualified
reviewer returns that frozen sheet without assistance from the oracle linkage,
and the returned bytes plus categorical metadata pass validation. The test
suite writes packets only to temporary directories. There is deliberately no
`results/oracle-review.json` and no mock human evidence.

## Why this exists

Every synthetic I-9 label is currently produced by `verify()` or replayed
through a same-author second encoding. Agreement between those encodings is an
implementation-consistency check, not independent legal or practitioner ground
truth. This instrument prepares the missing independent-label measurement
without changing the oracle, claims, results, renderer, or frozen protocols.

## Draft sampling protocol

The draft constant is `DRAFT_REVIEW_SEED` in `oracle_review.py`. It is not a
frozen test seed and no held-out seed is spent. The generation pool is exactly:

```python
make_tasks(seed, 2000, False, "v2")
```

with current corrected `verify()` and distinct injection. Selection is
deterministic:

1. For each `ViolationType` in enum declaration order, take the first eight
   forms containing that type that were not already selected.
2. Take the first twenty PASS forms.
3. Append the ten fixed boundary forms in `oracle_review.boundary_forms()`.
4. Shuffle the selected forms deterministically and expose only opaque
   `R0001`-style review IDs to the reviewer.

At these constants the literal packet has 110 rows. **The final n is
unresolved.** The owner-supplied wording says both “8 per type + 20 PASS =
100” and “add 10 hand-built boundary forms”; the literal arithmetic is
80 + 20 + 10 = 110. The instrument exposes the quotas and the literal row
count but does not declare a final sample size. The owner/maintainer must
resolve this inconsistency before any sample freeze.

The boundary forms cover the business-day timeliness boundary on both sides;
List A/B document expiry before, on, and after Section 2; work-authorization
expiry at and before audit; fail-closed missing expiration; under- and
over/mis-columned exact combinations; the remote-enrollment/retained-copies
failure matrix plus a valid remote control; an old edition; an invalid
category; and a Section 1/Section 2 suffix inconsistency. Because the packet
is capped at ten boundary forms, the missing-expiration and combination forms
deliberately combine several independent boundaries rather than being clean
one-violation teaching cases. That density is a limitation the owner may
revise before freeze.

Every selected form, including every boundary form, is labelled only by the
current `verify()`. The sampler compares the normalized `(type, severity,
cause)` rows with `second_checker.check_rows()` and hard-fails on any
disagreement. Agreement is not treated as practitioner validation; disagreement
is an implementation-consistency defect and stops sampling.

## Packet layout

The sampler command requires an empty caller-specified directory:

```sh
cd model
PYTHONPATH=src:../forge/src uv run --frozen --extra dev --project ../forge \
  python -m habeas_model.oracle_review sample --out DIR
```

It writes:

- `DIR/reviewer/pages/R0001.png` and one clean deterministic PNG per row;
- `DIR/reviewer/page-manifest.csv` binding each review ID to its page sha256;
- `DIR/reviewer/review-sheet.blank.csv`, the wide blank sheet;
- `DIR/reviewer/README.txt`, reviewer-facing filling instructions;
- `DIR/internal/oracle-linkage.csv`, the internal ID/oracle-count linkage;
- `DIR/internal/sampling-metadata.json`, machine-readable generation, quota,
  selection, hash, and blinding metadata.

Pages are rendered without rendering noise for reviewer legibility. Page bytes
are deterministic, but the instrument does not add layout or font diversity:
the same one-page synthetic layout and font limitations documented for I9-IMG
apply.

Because the reviewer sees the rendered synthetic page rather than the underlying
field dump, the measurement is agreement about that representation. Any label
distinction the layout omits or degrades is a representation limitation, not
silent evidence that the oracle's legal reading is right.

## Blinding limitation

The reviewer sheet contains only `review_id`, form-level `verdict`, `minutes`,
and count/class columns for the ten violation types. It contains no task IDs,
seed, oracle labels, citations, form hashes, or internal linkage values.
Nevertheless, the generation process and public artifacts are deterministic.
Anyone with repository access can regenerate or inspect the internal linkage.
This is therefore **presentation-blinded, honor-system blinding only**, not
cryptographic or procedural blinding. A freeze would need owner-controlled
handling of the internal directory and an explicit reviewer instruction not to
inspect oracle artifacts.

## Returned sheet and metadata rules

The sheet header is fixed exactly. Each row is one review ID. Controlled
values are:

- `verdict`: `PASS` or `FLAG`;
- each `<TYPE>_count`: a nonnegative integer;
- each `<TYPE>_class`: blank when the count is zero, otherwise exactly
  `technical`, `substantive`, or `uncertain`;
- `minutes`: a nonnegative number. Blank minutes are invalid in this draft;
  the CLI flag for blank minutes exists only for a future explicitly approved
  partial pilot response.

`PASS` requires every type count to be zero. `FLAG` requires at least one
positive count. Validation rejects a blank sheet; unknown, duplicate, or
missing review IDs; extra or missing columns; bad controlled values; count or
verdict inconsistencies; negative or nonnumeric counts/minutes; and any
email-shaped string anywhere in the sheet or metadata.

Metadata is a separate one-row CSV with exactly these fields:
`reviewer_index`, `qualification_category`, `relationship_to_owner_category`,
`blank_sheet_sha256`, and `returned_sheet_sha256`. The controlled qualification
categories are `attorney`, `paralegal`, `hr_practitioner`, and
`other_qualified`; the controlled relationship-to-owner categories are
`independent`, `employee`, `contractor`, and `other`. Names, email addresses,
employer names, free-text identifiers, and any real personal data are
forbidden. All forms remain synthetic; the instrument is not a collection
vehicle for real I-9 data.

## Scoring

`validate-sheet` strictly validates the returned sheet and metadata. `score`
then recomputes agreement without any model, OCR, network, or legal-authority
call. It reports:

- exact type-set agreement with a Clopper-Pearson interval;
- exact whole-form count-vector agreement with a Clopper-Pearson interval;
- exact count agreement over every form×type cell, and separately over
  oracle-positive form×type cells;
- the all-PASS floor for exact type-set agreement against the reviewer labels
  (the share of forms the reviewer calls PASS);
- Cohen's κ over form×type binary cells;
- a deterministic form-cluster bootstrap interval for κ (B = 2000, seed 0);
- reviewer minutes;
- per-type false-positive, false-negative, and positive-count mismatch counts;
- optionally, second-reviewer κ over the same binary cells, only when the two
  metadata files carry distinct reviewer indexes.

The output is pre-fix agreement only. It never edits the oracle, claims,
results, or any protocol. Clopper-Pearson intervals are the requested binomial
agreement intervals; the cell-level versions do not model within-form
clustering, which is why κ uses the form-cluster bootstrap. Agreement with one
practitioner is not legal validation, and disagreement does not by itself
prove whether the oracle or the reviewer is wrong; it identifies cases
requiring owner-controlled legal review and a dated decision before any oracle
change.

## Freeze trigger and privacy boundary

This draft may freeze only after the owner resolves the sample-size ambiguity,
approves the boundary forms and controlled categories, states reviewer
qualification and conflict-handling rules, and fixes the handling of internal
linkage. Any protocol change after freeze is a dated decision entry, never an
edit to frozen bytes. No outward upload, release, review solicitation, or
collection of real practitioner data is authorized by this document.

The privacy rule is categorical metadata only. A reviewer must not be asked
for a name, email address, employer, signature, or free-text identity field.
The synthetic forms must never be replaced with real forms, packets, employee
or employer data, customer traces, or secrets.
