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
      "correction": "obtain an unexpired List A document"
    }
  ]
}
```

## 2. Violation taxonomy + severity weights

| Class | id | Severity | Weight |
|---|---|---|---|
| No acceptable document combination (needs List A OR List B+List C) | `COMBINATION_INVALID` | HIGH | 1.0 |
| Document not on the acceptable lists / wrong list for type | `DOC_INVALID` | HIGH | 1.0 |
| List A/B document expired | `DOC_EXPIRED` | HIGH | 1.0 |
| Work authorization expired without Supplement B reverification | `REVERIFICATION` | HIGH | 1.0 |
| Section 2 completed after the 3-business-day deadline | `TIMELINESS` | MEDIUM | 0.6 |
| Required Section 1/2 field incomplete | `FIELD_INCOMPLETE` | MEDIUM | 0.6 |
| Wrong form edition | `EDITION_WRONG` | MEDIUM | 0.6 |
| Habeasation category inconsistent with documents | `CATEGORY_MISMATCH` | MEDIUM | 0.6 |
| Minor data-entry inconsistency (name/DOB across sections) | `DATA_INCONSISTENT` | LOW | 0.3 |
| Remote examination without E-Verify enrollment or without retained copies | `REMOTE_EXAM_INVALID` | HIGH | 1.0 |

Severity-weighted recall `R_w = Σ w·caught / Σ w` over violation-bearing
tasks; caught iff type matches (HIGH classes also match severity). Precision =
caught / emitted (unmatched = false positive). Unparseable = parse miss.
An unparsed prediction misses every expected violation of its task and its
weight stays in `Σ w` (enforced from 2026-12-02; before that the code dropped
it, see `docs/DECISIONS.md`).

**Two scorers, reported side by side (amended 2026-12-01, see
`docs/DECISIONS.md`).** The paragraph above is the *contract* scorer,
`score.score_contract`. The code that produced every number published before
2026-12-01 is the *strict* scorer, `score.score_predictions`: type and
severity must both match for every class, so a right type with a wrong
severity is one miss plus one false positive. `benchmark_eval.run_eval`
reports both and labels each; a number quoted without its scorer is not a
valid citation of this contract. Conversions that repair a malformed
completion (verdict coerced to FLAG, unknown violations dropped, duplicates)
are counted in `output_hygiene`, not hidden.

Intervals resample structural templates
(`contamination.structural_signature`), not tasks: `score.bootstrap_ci`.

## 3. Oracle (verifier-as-oracle)

`habeas_forge.verify` implements M-274 Handbook + 8 CFR 274a.2:

- **Edition**: Section 1 must use the 2023-08-01 or 2025-01-20 edition.
- **Combination**: exactly one List A document, OR one List B + one List C.
- **Document validity**: passport → List A; EAD/parole → List A; driver's
  license → List B; state ID → List B; SSN card / birth certificate → List C.
  A doc's declared list must match its type (DOC_INVALID).
- **Expiry**: List A and List B documents must be unexpired as of the
  Section 2 date (DOC_EXPIRED).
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
- **Category**: the Section 1 habeasation category must be consistent with the
  presented documents (CATEGORY_MISMATCH). **Not implemented as written
  (noted 2026-12-01):** `verify` only checks that the category is one of the
  four valid values; it never compares the category with the documents.
- **Remote examination**: the alternative procedure requires E-Verify
  enrollment and retained copies (REMOTE_EXAM_INVALID).
- **Completeness**: required Section 1/2 fields present (FIELD_INCOMPLETE);
  cross-section name/DOB consistency (DATA_INCONSISTENT).

Generator builds a valid I-9 packet then injects N violations; self-check
gate requires oracle == injected set; regenerate on mismatch.

## 4. Data & splits

- **Train/val** stratified by (difficulty decile × violation class), seed 7;
  signature-disjoint; build refuses on overlap > 0. **Not implemented as
  written (noted 2026-12-01):** `cli.split` bins on (violation count ×
  violation class set); difficulty is not a stratification key.
- **Benchmark**: ~1,000 tasks, seed 777, zero *exact-signature* overlap.
  It is not template-disjoint (916 of 1000 tasks share a structural template
  with train, `results/contamination-seed7-vs-777.json`) and it is a
  **development set**: prompts have been selected on it. A test seed is
  reserved and not yet generated (`docs/DECISIONS.md`, 2026-12-01).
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