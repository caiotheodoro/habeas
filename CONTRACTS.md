# Habeas — Benchmark & Scoring Contracts (FIXED)

Changes require a DECISIONS.md entry with evidence. Generator, verifier,
scorer, contamination monitor, and eval all conform.

## 1. Task definition

One task = a Form I-9 (Sections 1, 2, 3, Supplement A/B) + presented
documents (scans), plus structured ground truth for oracle tracing.

Model emits audit report JSON:

```json
{
  "verdict": "PASS" | "FLAG",
  "violations": [
    {
      "type": "VIOLATION_TYPE",
      "severity": "HIGH" | "MEDIUM" | "LOW",
      "field": "SECTION2.DOCUMENT",
      "observed": "List A passport expired 2025-06-01",
      "expected": "unexpired List A document",
      "cfr": "8 CFR 274a.2(b)(1)(v)(A)",
      "correction": "obtain an unexpired List A document",
      "cause": "document:passport"
    }
  ]
}
```

`cause` is a closed machine-readable vocabulary, not free text: the fixed
tokens `remote:enrollment`, `remote:copies`, and `section1`;
`document:<doc_type>` for a synthetic document type; or
`missing-expiration:<doc_type>` for a List A/B-capable document type. Empty
or omitted means underspecified or no oracle-exposed discriminator. Output outside this
vocabulary is invalid model JSON. SFT targets carry the oracle's canonical
cause, and teacher distillation is filtered on the same `(type, severity,
cause)` instance multiset used for exactness.

The raw completion must be exactly one JSON value, and that value must be a
top-level object. JSON-grammar whitespace around the object is permitted;
brace extraction is not. A top-level array (even one containing the required
object), markdown fence, prose prefix or suffix, trailing second JSON value,
truncated or malformed JSON, or duplicate object member name is invalid. The
top-level shape is closed: exactly `verdict` and `violations`, both required,
with no extra or missing key. In every violation row, `type`, `severity`,
`field`, `observed`, `expected`, `cfr`, and `correction` are required
non-empty strings; `cause` is the only optional row field, and no other row
key is permitted. Model output fails closed as a whole: an invalid verdict, an
invented violation type or severity, a missing/empty/wrong-typed required
field, an invalid cause, an undeclared key, a missing or non-list `violations`
field, a wrong top-level type, embedded extraction, trailing content, or
unparseable output is an unparsed prediction with no partial credit for any
well-formed row smuggled inside it. Duplicate violation rows are not malformed;
they are retained, counted in diagnostics, and scored as instances.

## 2. Violation taxonomy + severity weights

| Class | id | Severity | Weight |
|---|---|---|---|
| No exact acceptable document combination (exactly one List A, OR exactly one List B + exactly one List C) | `COMBINATION_INVALID` | HIGH | 1.0 |
| Document not on the acceptable lists / wrong list for type | `DOC_INVALID` | HIGH | 1.0 |
| List A/B document expired | `DOC_EXPIRED` | HIGH | 1.0 |
| Work authorization expired without Supplement B reverification | `REVERIFICATION` | HIGH | 1.0 |
| Section 2 completed after the 3-business-day deadline | `TIMELINESS` | MEDIUM | 0.6 |
| Required Section 1/2 field incomplete | `FIELD_INCOMPLETE` | MEDIUM | 0.6 |
| Wrong form edition | `EDITION_WRONG` | MEDIUM | 0.6 |
| Attestation category outside the controlled synthetic category set | `CATEGORY_MISMATCH` | MEDIUM | 0.6 |
| Minor data-entry inconsistency (name/DOB across sections) | `DATA_INCONSISTENT` | LOW | 0.3 |
| Remote examination without E-Verify enrollment or without retained copies | `REMOTE_EXAM_INVALID` | HIGH | 1.0 |

Severity-weighted recall `R_w = Σ w·caught / Σ w` over violation-bearing
tasks. From the round-13 correctness amendment, `caught` and false positives
are computed over a **cause-aware violation-instance multiset**: two oracle
rows with the same `(type,severity)` are two instances, distinct causes are
matched one-to-one where the oracle exposes a cause (for example E-Verify
enrollment versus retained copies), and one predicted row can catch at most
one expected instance. Recall coverage is deliberately lenient: an
underspecified no-cause row may cover one compatible instance. Exact
instance-multiset equality is not lenient: when the oracle exposes a cause,
the prediction must state the same cause in the explicit `cause` field.
Prediction free text (`field`, `observed`, `expected`, or `correction`) is
evidence/provenance only and cannot manufacture cause identity. The
deterministic oracle-visible fallback is exclusively for canonicalizing
frozen pre-round-13 oracle rows on load/replay. Type and severity must match under the strict scorer;
under the contract scorer a non-HIGH type matches at any severity. Precision =
caught / emitted (unmatched = false positive). Unparseable = parse miss.
An unparsed prediction misses every expected violation of its task and its
weight stays in `Σ w` (enforced from 2026-12-02; before that the code dropped
it, see `docs/DECISIONS.md`). The pre-round-13 `(type,severity)` set scorer
is retained only as the explicitly named legacy replay scorer
`score_type_severity_coarse`; no new claim may use it without that name.

**Two scorers, reported side by side (amended 2026-12-01 and round 13, see
`docs/DECISIONS.md`).** The paragraph above is the *contract* scorer,
`score.score_contract`. The strict scorer, `score.score_predictions`, requires
type and severity for every class and uses the cause-aware instance multiset
described above. Historical artifacts committed before round 13 were produced
with the legacy `(type,severity)` set collapse; they are replayed only through
`score_type_severity_coarse` and labelled as historical/coarse in generated
corrected analyses. `benchmark_eval.run_eval` reports strict and contract and
labels each; a number quoted without its scorer is not a valid citation of
this contract. The raw-output converter fails closed as stated in §1; it does
not coerce an invalid verdict to FLAG, drop an invented violation row, or fill
in a missing required field and then score the surviving fragment. The
`output_hygiene` counters preserve the failure classes (`coerced_verdict` and
`dropped_violations` are historical names for what the pre-round-82 converter
would have done), alongside `malformed_violations`, `malformed_output`,
`duplicate_violations`, and per-task `tasks_fail_closed`. A checkpoint row
whose diagnostics carry any of those failure classes is scored as unparsed
even when a repaired-looking prediction is stored beside it; a pre-diagnostics
checkpoint row or one whose diagnostics predate the round-82 required-field
keys is not trusted to bypass the contract.

Checkpoint trust is versioned exactly. Every newly written benchmark checkpoint
row carries `output_contract` with the strict-envelope name, the explicit
version `strict-envelope-v1`, and a behavioural digest of the current parser's
closed shapes, vocabularies, and fixed adversarial probe outcomes. The version
must be bumped for every intentional strict-parsing semantics change; the
digest also changes when a probe outcome or closed vocabulary changes. Resume
trusts a stored prediction and its diagnostics only when all three fields match
the running scorer exactly, with no missing or additional metadata keys. A row
with a missing, older, mismatched, or unknown contract never reuses that stored
credit. If the row carries exact
`raw_completion` bytes, those bytes alone are deterministically rescored under
the current strict parser; the old prediction and diagnostics remain untrusted.
If exact bytes are absent, the row is scored as an unparsed failure, the
provider is not silently called, and `output_hygiene` reports the missing or
mismatched contract plus `checkpoint_rows_incompatible_fail_closed`. A fresh
model recomputation requires deliberately removing or replacing the
incompatible checkpoint row; it is never an implicit side effect of resume.
Legacy and frozen artifact replay remains confined to the explicitly named
legacy replay modes and byte-compatible paths documented for those artifacts;
no legacy output-extraction mode exists in strict current benchmarking.
Duplicate rows are
valid output, retained, counted, and can score as instance-level false positives. A rendering failure is likewise an explicit
per-task diagnostic and an unparsed evaluation failure, never an empty-image
text-only evaluation.

Intervals resample structural templates
(`contamination.structural_signature`), not tasks: `score.bootstrap_ci`.
Where a task-level Bernoulli exactness cell is at 0/n or n/n, generated
reports print the exact Clopper-Pearson boundary interval rather than a
zero-width bootstrap display. The statistical unit and source artifact must
be printed with the interval; multi-contrast families either designate a
registered primary contrast before outcomes are read or carry a multiplicity
correction labelled post hoc.

## 3. Oracle (verifier-as-oracle)

`habeas_forge.verify` implements M-274 Handbook + 8 CFR 274a.2:

- **Edition**: Section 1 must use the 2023-08-01 or 2025-01-20 edition.
- **Combination**: exactly one List A document and no other acceptable-list
  document, OR exactly one List B document plus exactly one List C document and
  no List A document. The count is over the document types' regulatory lists;
  writing a document in the wrong Section 2 column is `DOC_INVALID` and does
  not collapse into this class. Unknown/unlisted document types do not count
  toward an acceptable combination. Thus A+B+C, duplicate A, duplicate B or C,
  and any extra acceptable-list document are `COMBINATION_INVALID`, while a
  single otherwise acceptable document written under the wrong list is
  `DOC_INVALID` without a combination cascade. The pre-round-82 lax presence
  test is retained only inside the explicitly legacy replay oracle.
- **Document validity**: passport → List A; EAD/parole → List A; driver's
  license → List B; state ID → List B; SSN card / birth certificate → List C.
  A doc's declared list must match its type (DOC_INVALID).
- **Expiry**: List A and List B documents must be unexpired as of the
  Section 2 date (DOC_EXPIRED). From the round-13 correctness amendment, a
  valid List A/B document whose expiration date is blank or recorded as N/A
  fails closed as FIELD_INCOMPLETE: the packet does not establish that the
  document was unexpired. This is a conservative synthetic-benchmark convention,
  not a validated statement of legal correctness for any real document. Some
  document variants are non-expiring and the synthetic schema cannot yet
  distinguish expiration-bearing from non-expiring instances; the rule is not
  a claim that the document was expired or that recording an expiration is
  legally possible for every variant. A document presented under the wrong
  list remains DOC_INVALID only. In the page-reader assembler, blank/N-A is
  represented as absent; arbitrary non-date text is malformed evidence and
  makes the page unparsed rather than being conflated with absence. Strict
  reader replay therefore preserves visible malformed or truncated optional-date
  text into assembly; only a clean complete date, explicit empty/N-A wording,
  or complete printed-label-only noise may be normalized as a date or absence.
  The frozen pre-correction reader normalization remains only for byte-for-byte
  replay of frozen artifacts. In strict replay, Additional Information overflow
  entries are anchored, delimited, and total once document-entry evidence is
  present; the complete `Second List <letter> document` marker is evidence even
  when truncation omitted its colon or remainder. Punctuation-
  led malformed text, `n/a`-ish or `none`-ish text, a missing expiration, or
  a blank expiration after document evidence makes the page unparsed rather
  than dropping the document or canonicalizing it as absent. OCR overflow
  canonicalization may normalize complete valid entries, but malformed or
  truncated marker evidence must survive in a form strict assembly rejects.
  Malformed expiration text in an otherwise empty document column is malformed
  orphan evidence and unparsed; a well-formed orphan date is non-document
  reader noise. Non-document noise in that large box is not overflow-document evidence. A
  document-specific expiration-required/non-expiring representation remains
  unresolved.
- **Timeliness**: Section 2 must be completed ≤ 3 business days after hire
  (TIMELINESS).
- **Reverification**: only for the `authorized` category (a noncitizen
  authorized to work until a date). When that date falls on or after the
  hire date and before the `audit_date`, Supplement B must record a
  reverification (REVERIFICATION). Citizens, noncitizen nationals and lawful
  permanent residents are never reverified, whatever dates the form
  carries. 8 CFR 274a.2(b)(1)(vii). **Changed 2026-12-03** (`docs/DECISIONS.md`):
  the earlier rule had no category gate and compared the date with the
  Section 2 date, so it labelled citizens. **Not modelled:** an
  authorization already expired on the hire date, automatic extensions of
  employment authorization documents, and receipts.
- **Category**: `CATEGORY_MISMATCH` means only that the Section 1 attestation
  category value is outside the controlled synthetic category set
  (`citizen`, `noncitizen_national`, `lpr`, `authorized`). This
  controlled-vocabulary failure is a synthetic-benchmark data-quality
  convention, not a validated legal violation in a real packet.
  Attestation/category-document consistency is out of scope pending independent
  qualified domain review; `verify` does not implement or measure it.
- **Remote examination**: the alternative procedure requires E-Verify
  enrollment and retained copies (REMOTE_EXAM_INVALID).
- **Completeness**: required Section 1/2 fields present (FIELD_INCOMPLETE);
  cross-section name/DOB consistency (DATA_INCONSISTENT).

Generator builds a valid I-9 packet then injects N distinct violation types,
sampled without replacement; self-check gate requires oracle == injected set;
regenerate on mismatch. N greater than the taxonomy size is invalid. The
pre-round-82 generator sampled with replacement, so duplicate draws could
collapse and realize fewer than N distinct violations; that mode is retained
only as the explicitly named legacy generation mode for byte-for-byte replay
of frozen artifacts and is not valid for a new benchmark.

## 4. Data & splits

- **Train/val** stratified by (difficulty decile × violation class), seed 7;
  signature-disjoint; build refuses on overlap > 0. **Not implemented as
  written (noted 2026-12-01):** `cli.split` bins on (violation count ×
  violation class set); difficulty is not a stratification key.
- **Benchmark**: ~1,000 tasks, seed 777, zero *exact-signature* overlap.
  It is not template-disjoint (932 of 1000 tasks share a structural template
  with train, `results/contamination-seed7-vs-777.json`) and it is a
  **development set**: prompts have been selected on it. Test seed 1009 was
  reserved on 2026-12-01, generated once for the registered I-9-layout image
  study on 2026-12-04, and is spent (`docs/DECISIONS.md`); it must not be
  described as ungenerated or reused as a fresh held-out seed.
- **Difficulty** 0–1: near-miss documents (expiring soon, similar doc types),
  OCR noise, subtle data-entry inconsistencies. **Not implemented as written
  (noted 2026-12-01):** difficulty sets image noise only; there are no
  near-miss documents or graded inconsistencies.

## 5. Contamination monitor

Task signature = SHA-256 over sorted (field, value) pairs of the packet's
ground truth (PII placeholders only — fully synthetic). Leak probe fires 1.0
on leaked sets, 0.0 on clean.

The exact signature includes the random names and document numbers, so it is
blind to structural repeats. `contamination.structural_signature` drops the
document numbers and reduces the two names to whether they are equal;
`leakprobe --structural` reports overlap on it. Report-only: the build does
not refuse on structural overlap (a template-disjoint golden set from the
current generator would contain no PASS task).

## 6. Benchmark rules

Same system prompt for every model; non-thinking verdict output; frontier
scored with identical inputs + scoring code; unparseable = miss; concurrent
eval with JSONL checkpointing.

## 7. Judge calibration (residual prose only)

Pairwise, position-swapped, temp 0, majority ≥3, bootstrap CIs, kappa ≥ 0.85
vs golden-100. Never for core verdicts.