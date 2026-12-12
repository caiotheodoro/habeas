# Oracle review instrument (pre-practitioner machinery, not a measurement)

**Status: instrument machinery only; no practitioner-review result exists.**
`model/src/habeas_model/oracle_review.py` can construct a deterministic
synthetic review packet, regeneration-check its input bytes, validate a returned
sheet, and rescore that sheet. Nothing in this repository has been reviewed by
a practitioner through this instrument. No reviewer has been contacted. There
is deliberately no `results/oracle-review.json`, no returned sheet, no reviewer
metadata, no mock human evidence, and no agreement claim. Issue #14 Part B
remains open.

The governing ordering rule is the pair of dated 2026-12-12 decision entries
“issue-14 Part B oracle-review instrument governance” and “issue-14 Part B
oracle-review packet v2 governance” in `docs/DECISIONS.md`. The first entry
honestly quarantined the inherited pre-governance draft, but independent
verification correctly rejected the later same-commit correction because the
inherited draft ordering could not be retroactively purified, the reviewer page
renderer was wrong, and the documented CSV canonicality boundary was not
enforced. The second, governance-only entry therefore permanently superseded
the inherited/v1 family and fixed a new `oracle_review_packet/v2` family before
any v2 implementation bytes. This document describes only that v2 family. The
quarantined draft is not a valid collection packet and must not be revived as
evidence. A score can become evidence only after the owner freezes a v2 packet,
a real qualified reviewer returns that frozen sheet without assistance from
oracle linkage, and the returned bytes plus categorical metadata pass validation
and are committed unchanged. None of those steps has happened.

## Why this exists

Every synthetic I-9 label is currently produced by `verify()` or replayed
through a same-author second encoding. Agreement between those encodings is an
implementation-consistency check, not independent legal or practitioner ground
truth. This instrument prepares the missing independent-label measurement
without changing the oracle, claims, results, renderer, frozen protocols, or
any stakes outcome.

## Seed and sampling protocol

`REVIEW_SEED` is defined in `model/src/habeas_model/oracle_review_packet.py`.
Its value is fixed in the v2 governance entry and is not copied here. Its
selection is deterministic: take the first eight hexadecimal digits of SHA-256
over the exact UTF-8 text `habeas-oracle-review/seed/v2` and interpret them as
a base-16 integer. The seed must remain disjoint from development seed 777,
spent seed 1009, development seeds 3101–3103, the future issue-18 test seed,
the quarantined v1 review seed, and every other seed use in the tree. A test
scans the tree for the literal integer and permits only the implementation and
the governance entry that had to fix it before implementation.

The generation pool is exactly:

```python
make_tasks(REVIEW_SEED, 2000, False, "v2")
```

with the current corrected `verify()` and distinct injection. Selection is
deterministic and exact:

1. For each `ViolationType` in enum declaration order, take the first eight
   pool forms containing that type that were not already selected. Forms used
   for an earlier type are excluded from later type quotas.
2. Take the first twenty PASS pool forms not already selected by any type
   quota.
3. Append the ten fixed synthetic boundary forms in
   `oracle_review_packet.boundary_forms()`. Boundary forms are outside the
   generated type and PASS quotas.
4. Shuffle the selected forms deterministically and expose only opaque
   `R0001`-style review IDs to the reviewer.

The packet is exactly **110 synthetic forms**: 80 generated type-coverage rows,
20 generated PASS rows, and 10 boundary rows. The issue text also contains a
“100 forms in all” sentence. The dated governance entry resolves that internal
ambiguity in favor of the additive “Add 10 hand-built boundary forms”
instruction; 110 still exceeds the issue's stated 97-form power floor. This is
an instrument construction rule, not a claim that practitioner agreement has
been measured.

Every selected form, including every boundary form, is labelled only by the
current corrected `verify()`. The sampler compares each task's stored label
with `verify(task.form)` and compares normalized `(type, severity, cause)` rows
with `second_checker.check_rows()`. Any disagreement hard-fails sampling. That
same-author consistency check is not practitioner validation.

## Boundary forms

The boundary forms cover the business-day timeliness boundary on both sides;
List A/B document expiry before, on, and after Section 2; work-authorization
expiry at and before audit; fail-closed missing expiration; under- and
over/mis-columned exact combinations; the remote-enrollment/retained-copies
failure matrix plus a valid remote control; an old edition; an invalid
category; and a Section 1/Section 2 suffix inconsistency. Because the packet is
capped at ten boundary forms, some forms deliberately combine several
independent boundaries rather than being clean one-violation teaching cases.
That density is a limitation the owner may revise only by a dated pre-collection
decision.

## Packet layout and artifact custody

The sampler command requires an empty caller-specified directory:

```sh
cd model
PYTHONPATH=src:../forge/src uv run --frozen --extra dev --project ../forge \
  python -m habeas_model.oracle_review sample --out DIR
```

It writes these synthetic input artifacts:

- `DIR/reviewer/pages/R0001.png` and one deterministic I9-layout PNG per row;
- `DIR/reviewer/pages.json`, a canonical sha256 page/render manifest;
- `DIR/reviewer/review-sheet.blank.csv`, the wide blank response sheet;
- `DIR/reviewer/README.txt`, reviewer-facing filling instructions;
- `DIR/internal/sample.tasks.jsonl`, canonical selected-task input rows;
- `DIR/internal/input-manifest.json`, row hashes, exact counts, exclusions,
  seed-selection rule, and relevant source-byte hashes;
- `DIR/internal/oracle-linkage.csv`, the internal ID/oracle-count linkage;
- `DIR/internal/sampling-metadata.json`, generation and blinding metadata;
- `DIR/internal/packet-manifest.json`, sha256 and byte counts for every packet
  file except the self-referential manifest itself.

All CSV/JSON inputs are canonical UTF-8 with LF line endings. Canonical CSV
is byte-exact minimal Python `csv` serialization: no BOM, no carriage returns,
a terminal LF, comma separators, double-quote escaping, and quote-minimal
fields. Validation parses strictly, reserializes the complete logical table in
that form, and compares every input byte. Quote-all output, unnecessary quotes,
padding, or other bytes that merely parse to the same logical table are
therefore rejected as noncanonical while the exact logical schema is still
validated. CSV headers are exact. Linkage review IDs must be exactly `R0001`
through `R0110` in canonical order. Input JSON must not contain duplicate keys
or hidden fields. Writes use new files in an empty output directory; the
sampler does not overwrite an existing packet.

**Rendered PNG binaries are not committed.** That is a deliberate repository
choice: page bytes can depend on platform/font details, while this repository's
evidence convention favors deterministic regeneration or committed text/jsonl
evidence rather than generated binary artifacts. In this pre-collection lane no
large generated page artifact is a tracked input or result; the exact custody
substitute is deterministic regeneration plus byte comparison. If the owner
later authorizes collection, the freeze procedure must decide and document
which platform-specific bytes are given to the reviewer before any sheet is
sent. Custody here is therefore exact regeneration plus byte comparison:

```sh
PYTHONPATH=src:../forge/src uv run --frozen --extra dev --project ../forge \
  python -m habeas_model.oracle_review verify-packet --packet DIR
```

The command regenerates the governed packet in a temporary directory and fails
on any missing, extra, hidden, symlinked, nonregular, reordered, or byte-different
input file. Passing this command is input-custody evidence only; it is not
reviewer evidence. If a real collection is later authorized, the packet bytes
and their freeze commit must be governed before the sheet is sent.

## Blinding limitation

The reviewer sheet contains only `review_id`, form-level `verdict`, `minutes`,
and count/class columns for the ten violation types. It contains no task IDs,
seed, oracle labels, citations, form hashes, or internal linkage values. It is
blank: every response cell is empty. This deliberately departs from the issue's
illustrative pre-filled `oracle_types` column, because pre-filled oracle labels
would be answers in the sheet and would compromise independent review.

Nevertheless, the generation process and artifacts are deterministic. Anyone
with repository access can regenerate or inspect the internal linkage. This is
**presentation-blinded, honor-system blinding only**, not cryptographic or
procedural blinding. A real freeze would need owner-controlled handling of the
internal directory and an explicit reviewer instruction not to inspect oracle
artifacts.

Pages are rendered exactly with `habeas_model.i9_image.render(task)`. This
is the I9-layout representation documented in `docs/I9-IMAGE.md`: boxes, check
boxes, document columns, Supplement B, and the explicit synthetic-page
departures. It is not the structured `habeas_forge.generate.render_form` field
dump, and it does not print oracle conveniences such as `Complete: ...`,
`Reverified: ...`, or the internal nonstandard category label. Generated forms
keep their generated `ocr_noise_level`; fixed boundary forms have noise level
zero. Consequently the future measurement is agreement about this noisy,
simplified page representation, not about a real USCIS form or a noiseless
scan. The page's separate employer-file-note block is a disclosed layout
departure needed because the oracle reads inspection/enrollment/copies values;
it is not an oracle answer. Any label distinction the layout omits, obscures,
or degrades is a representation limitation, not evidence that the oracle's
legal reading is right. Linux and macOS page bytes may differ; a frozen
collection must record its platform and must not pretend cross-platform byte
identity.

## Returned sheet and metadata rules

The sheet header is fixed exactly. Each row is one review ID. Controlled
values are:

- `verdict`: `PASS` or `FLAG`;
- each `<TYPE>_count`: a nonnegative integer;
- each `<TYPE>_class`: blank when the count is zero, otherwise exactly
  `technical`, `substantive`, or `uncertain`;
- `minutes`: a nonnegative number. Blank minutes are invalid in this instrument;
  the CLI flag for blank minutes exists only for a future explicitly approved
  partial pilot response.

`PASS` requires every type count to be zero. `FLAG` requires at least one
positive count. Validation rejects absent, blank, symlinked, hardlinked,
nonregular, malformed, noncanonical, extra-column, missing-column, hidden-field,
wrong-schema, duplicate-ID, unknown-ID, missing-ID, hash-mismatched,
count/verdict-inconsistent, negative, nonnumeric, uncommitted, or otherwise
custody-ambiguous input. After semantic validation, both the returned sheet and
its categorical metadata must be tracked files whose working-tree bytes exactly
equal their `HEAD` blobs in a local git repository; this is byte custody only,
not evidence that any real reviewer exists. Returned rows may be in any order,
but the exact review-ID set must match. Any email-shaped string anywhere in the
sheet or metadata is rejected.

Metadata is a separate one-row CSV with exactly these fields:
`reviewer_index`, `qualification_category`, `relationship_to_owner_category`,
`blank_sheet_sha256`, and `returned_sheet_sha256`. The controlled qualification
categories are `attorney`, `paralegal`, `hr_practitioner`, and
`other_qualified`; the controlled relationship-to-owner categories are
`independent`, `employee`, `contractor`, and `other`. These categories are only
validation vocabulary. No actual qualification, independence, or reviewer fact
is asserted here.

A future reviewer must be an immigration or employment-law attorney, or a
person with documented Form I-9 compliance practice, who is not the author. The
owner cannot produce the review alone. The instrument records qualification and
relationship categories but never a name, email address, employer, signature,
free-text identifier, or other personal data. All forms remain synthetic; the
instrument is not a collection vehicle for real I-9 data.

## Scoring

`validate-sheet` strictly validates a returned sheet and metadata. `score`
then recomputes agreement without any model, OCR, network, or legal-authority
call. Before scoring it requires exact deterministic regeneration of the whole
packet, validates complete packet custody, and refuses silent recomputation if
the current `verify.py` source hash differs from the hash bound into the input
manifest. The output schema is
`habeas.oracle-review-score/v2` and reports:

- exact type-set agreement with a Clopper-Pearson interval;
- exact whole-form count-vector agreement with a Clopper-Pearson interval;
- exact count agreement over every form×type cell, and separately over
  oracle-positive form×type cells;
- the all-PASS floor for exact type-set agreement against reviewer labels;
- Cohen's κ over form×type binary cells;
- a deterministic form-cluster bootstrap interval for κ (B = 2000, seed 0);
- reviewer minutes summary, including median and interquartile range;
- per-type false-positive, false-negative, and positive-count mismatch counts;
- row-level type-set disagreements by opaque review ID;
- categorical reviewer metadata, sheet sha256, blank-sheet sha256, packet
  manifest sha256, and verify-source sha256;
- optionally, second-reviewer κ over the same binary cells and the second sheet
  sha256, only when the two metadata files carry distinct reviewer indexes.

The output is pre-fix agreement only. It never edits the oracle, claims,
results, or any protocol. Clopper-Pearson intervals are the requested binomial
agreement intervals; the cell-level versions do not model within-form
clustering, which is why κ uses the form-cluster bootstrap. Agreement with one
practitioner would not be legal validation, and disagreement would not by
itself prove whether the oracle or the reviewer is wrong. Every disagreement
would require owner-controlled review and a dated decision before any oracle
change.

## Freeze trigger, anonymity, and privacy boundary

This machinery is not yet a collection freeze. A freeze may occur only after
the owner approves the resolved 110-row construction, boundary density,
controlled categories, reviewer qualification and conflict-handling rules,
platform/custody procedure, and handling of internal linkage. The current
schema deliberately has no free-text rule or notes field and no `cannot_tell`
response: free text is a privacy and schema risk, while the scoring treatment
of uncertain forms is not governed. If the owner wants uncertainty or citation
capture, both the field vocabulary and its denominator/decision-rule semantics
must be fixed by a dated pre-collection decision. Any protocol change after
freeze is a dated decision entry, never an edit to frozen bytes. No outward
upload, release, review solicitation, or collection of real practitioner data
is authorized by this document.

The privacy rule is categorical metadata only. A reviewer must not be asked
for a name, email address, employer, signature, or free-text identity field.
The synthetic forms must never be replaced with real forms, packets, employee
or employer data, customer traces, or secrets. The review, if it ever occurs,
is not legal advice.
