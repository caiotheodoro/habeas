# Evidence and construct fidelity

Status: round-85 additive construct correction and **pre-freeze design text only**. This document does not freeze anything, does not amend a frozen protocol, does not create a registered measurement, and reports no new model outcome. It concerns only synthetic Habeas audit reports. It is not legal advice.

## What the existing exactness cell means

The frozen scorer key `exact_instance_multiset` is **identity exactness** over `(type, severity, cause)`, compared as a one-to-one instance multiset. It is not correct audit-report text and not full semantic evidence fidelity. The four narrative evidence fields (`field`, `observed`, `expected`, `correction`) remain evidence/provenance in the frozen contract: they can make a row auditable, but they cannot manufacture type/severity/cause identity and are not inspected by that exactness cell.

The honest name used by the additive helper in `forge/src/habeas_forge/evidence_fidelity.py` is therefore `identity_exact_multiset`. The frozen key is not renamed and the frozen scorer output shape is not extended; committed replay bytes and claims surfaces remain untouched.

This distinction applies to the **direct audit-report channel**, where a model emits violation rows. In the I9-IMG reader pipeline, the model emits field readings and `verify()` assembles oracle violation rows; the narrative evidence fields in those rows are oracle-generated. Applying direct-audit evidence fidelity there would mostly measure the assembler rather than the reader. Reader fidelity is a different construct and is partly measured by the reader's field-match metrics.

## Implemented narrow construct: field-localization fidelity

The only scoring addition in this lane is deliberately narrow: normalized exact equality of the controlled `field` locator among matched violation instances. It is machine-checkable without free-text similarity, oracle-template imitation, or an LLM/model judge.

For one expected/predicted pair:

1. Match instances with the existing cause-aware violation-instance semantic objective. The strict label uses strict severity matching; the contract label uses the existing lenient-non-HIGH coverage rule. Correct localization is only a final tie-break among otherwise semantically equal assignments, so the result does not depend on row order; it cannot change compatibility, recall coverage, matched cardinality, or the false-positive count.
2. Consider only matched expected/predicted instance pairs. A missed expected row has no predicted locator. An unmatched predicted row has no expected locator and remains a false positive in the main scorer, not a negative localization denominator here.
3. Normalize each `field` string only by stripping leading/trailing whitespace and applying `str.upper()`. There is no synonym table, punctuation rewriting, substring rule, token overlap, path inference, or prose canonicalization.
4. Credit the pair only when both normalized paths are non-empty and exactly equal.
5. Report counts. `field_localization_accuracy` is correct localized pairs divided by matched pairs, and is null when that denominator is empty. Empty denominators are never reported as perfect.

No free-text similarity is used. Copying oracle `observed`, `expected`, and `correction` prose verbatim receives no localization credit if `field` is wrong. Conversely, literal-`x` narrative text does not change identity exactness because identity remains `(type,severity,cause)`; it does produce zero localization when `field` itself is `x`.

This metric is **not full semantic evidence fidelity**. A correct locator can accompany wrong observed/expected/correction content, and an empty or broad locator cannot be rescued by prose. The construct measures only whether a covered violation was localized to the same controlled path.

## Additive helper API

`habeas_forge.evidence_fidelity` exposes:

- `identity_exact_multiset(expected, predicted)` — the honest name for the existing identity construct, fail-closed to 0.0 when no valid prediction exists;
- `field_localization_row(expected, predicted, scorer="strict")` — per-task identity and localization counts under the explicit strict/contract matcher label, with a null ratio on an empty denominator;
- `summarize_field_localization(rows, scorer=None)` — pooled counts and ratios, with null ratios on empty denominators and an explicit `strict` or `contract` label when requested.

There is intentionally no integration in the default benchmark summary in this lane: no current direct-audit completions are being measured, the frozen/default scorer shape must remain unchanged, and any future wrapper/flag belongs in a serialized integrator or registered experiment rather than being implicit.

## Pre-freeze structured-evidence design

True observed/expected/correction fidelity requires machine-readable evidence atoms. The design below is a drafting package for a future structured-evidence output contract; it is not a registration, not a protocol freeze, and not implemented scoring semantics. It must define underspecification, contradiction handling, multiplicity matching, and interaction with lenient recall coverage before outcomes are inspected. Before any outcomes under such a contract are inspected, the maintainer-controlled registration must copy these clauses into the frozen protocol or explicitly amend them with dated decision entries.

### Contract boundary

A future contract must be a separately versioned sibling, for example `strict-envelope-v2`, with a new behavioural digest. It must not weaken `strict-envelope-v1`: complete-single-object JSON, no markdown/prose wrapper, closed top-level shape, no duplicate keys, closed type/severity vocabularies, explicit cause vocabulary, and fail-closed malformed-output handling remain required. Existing v1 checkpoints remain replayable only under v1 rules; v2 rows must identify v2.

Every violation row in v2 carries an additional required `evidence_atoms` object whose required keys depend on `type`. Unknown keys are malformed. Values are closed primitive types, ISO dates, controlled paths, explicit enums, or the explicit underspecified marker described below; no free-text atom is evidence. A structurally missing or wrong-typed atom makes the row malformed under v2.

### Candidate atom requirements by violation type

The future oracle must emit the same atoms from structured packet state. The table is the candidate minimum, not a claim that this list is frozen:

| Violation type | Candidate machine-checkable evidence atoms |
|---|---|
| `COMBINATION_INVALID` | Regulatory-list counts `list_a_count`, `list_b_count`, `list_c_count`; acceptable-combination branch actually violated; document instance ordinals contributing to each count. |
| `DOC_INVALID` | Document instance ordinal, document type, presented list, required regulatory list. |
| `DOC_EXPIRED` | Document instance ordinal, document type, expiration date, Section 2 date. |
| `REVERIFICATION` | Work-authorization expiration date, audit date, reverification-recorded boolean. |
| `TIMELINESS` | Hire date, Section 2 date, computed business-day deadline. |
| `FIELD_INCOMPLETE` | Controlled missing-field path; for document-expiration cases, document instance ordinal and missing subfield enum; for Section 1, the controlled incomplete-section atom. |
| `EDITION_WRONG` | Observed edition string as a controlled synthetic-render value, not a prose paraphrase. |
| `CATEGORY_MISMATCH` | Observed attestation category token. |
| `DATA_INCONSISTENT` | Inconsistent pair enum (`name`, `dob`, or `name_and_dob`), not the synthetic person strings themselves. |
| `REMOTE_EXAM_INVALID` | Failure branch enum (`enrollment` or `copies`) exactly aligned with the explicit cause token. |

The oracle-side atom writer, exact schema, closed enums, multiplicity representation, and digest must exist before outcomes are inspected. Document-instance ordinals are zero-based positions in the synthetic `FormI9.documents` serialization order, with the renderer and prompt required to expose that same order; if a future presentation cannot expose the order unambiguously, document-instance atom fidelity is unmeasurable rather than inferred. If a type cannot be represented this way, the protocol must say that type has no structured-evidence score rather than falling back to prose similarity.

### Underspecification, contradiction, and multiplicity

These clauses must be fixed before outcome inspection:

- **Underspecification.** An omitted required atom key is malformed under the strict contract. The design default is that the exact string `unknown` may replace any atom value, including a list-valued atom. That marker is syntactically valid but scores zero for that atom, makes exact structured-evidence equality false, and can never match even an absent oracle value. It does not erase the underlying violation row for recall coverage. Oracle atoms must be total for every scored type; if the oracle cannot emit an atom, that atom family has no denominator rather than a fake `unknown` match.
- **Contradiction.** Internally contradictory machine fields receive no benefit-of-the-doubt repair. The design default is fail-closed malformed output under v2, because the strict envelope does not repair incoherent rows. Contradiction classes must be enumerated in the frozen schema/validator before outcomes and may include a `REMOTE_EXAM_INVALID` branch enum inconsistent with `cause`, a document atom whose instance/type is inconsistent with the controlled `field` path under the frozen alignment rules, impossible list/count combinations, or mutually exclusive branch atoms asserted in one row. Adding or reclassifying a contradiction class after outputs are seen is a dated post hoc deviation. Factual disagreement with the oracle is not a contradiction to repair: a coherent but wrong date, count, enum, path, or ordinal is simply wrong evidence.
- **Multiplicity matching.** Atoms are evaluated only after the existing one-to-one violation-instance assignment. One predicted row can annotate at most one matched expected instance. Duplicate instances do not collapse. Count-valued atoms compare as exact integers, date atoms as exact ISO dates, enum atoms as exact tokens, and document-instance atoms by the zero-based serialization-order rule above. Extra predicted instances remain false positives in the main scorer and have no evidence-fidelity denominator.
- **Interaction with lenient recall coverage.** Lenient recall coverage remains recall coverage only. An underspecified/no-cause row that covers an instance under the existing matcher may enter the localization/atom denominator, but coverage does not make its identity exact and does not make missing atoms correct. Under the contract label, a non-HIGH severity mismatch can contribute to the matched denominator; identity exactness still includes severity and remains zero. The primary scorer label and primary evidence denominator must be designated before outcomes.
- **Empty denominators.** Atom fidelity ratios are null when no matched instance carries that atom family. A clean-PASS corpus, an unparsed prediction, a corpus with no relevant violation type, or a run with no matched instances never prints perfect evidence fidelity.

### Required registration fields for the future experiment

The future registration must additionally state: the exact question; arms and cheap floors; data split and seed-spend status; statistical and clustering units; whether strict or contract matching is primary; the primary evidence metric and all secondary metrics; parse-failure handling; interval method and multiplicity family; sample-size arithmetic; exact support/refute/inconclusive decision rule; the exact negative README sentence; and deviation handling. It must also state that synthetic evidence atoms measure construct fidelity inside the synthetic benchmark, not practitioner/legal validation and not performance on real forms.

## Kill-criteria decision for this lane

The scoring portion does **not** hit the round-85 kill criteria because field localization is limited to exact equality of a controlled machine path after explicit minimal normalization. It uses no free-text similarity, no oracle-template imitation score, no LLM or model judge, no rewrite of frozen replay bytes, and no weakening of `strict-envelope-v1`. The remainder of evidence fidelity is explicitly left as limitation plus the pre-freeze structured-evidence design above.
