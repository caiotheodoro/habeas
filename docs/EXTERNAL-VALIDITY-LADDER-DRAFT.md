# Synthetic robustness-ladder draft registration

Status: **draft only**. This document is a pre-freeze measurement-design package. It is not a registration, not a protocol freeze, not a seed spend, not evidence, and not a result. No maintainer freeze proof exists yet. No test seed has been generated or spent for this design in this lane. No model output has been recorded for it. It uses only synthetic Habeas I-9 specimens and never uses a real USCIS form, real packet, real scan, photograph, handwriting, practitioner label, customer trace, or personal data. It is not legal advice.

The word “external” in the file name is a legacy planning label for the lane, not a claim about the evidence type. The study below is a **bounded synthetic robustness ladder**. Even a perfect result would be synthetic stress evidence only. It must never be described as real-world external validity, physical-world evidence, practitioner validation, legal validation, or performance on real forms.

## Question

Exact question: for the same frozen synthetic tasks, does the open-weight visual field-reading arm preserve oracle-derived audit correctness when the canonical synthetic I-9-layout page is subjected to the registered ladder of bounded placement, imaging, and compression stresses, after blank-page and wrong-page controls are accounted for?

The comparison that could change the README is the paired within-task contrast between the clean rung `L0-clean` and each stressed rung `L1-placement`, `L2-imaging-mild`, `L3-combined-moderate`, and `L4-combined-high` for the field-reading arm's task-level identity-exact audit rate. A positive result would justify only a narrow sentence about robustness within this synthetic ladder. A negative or inconclusive result requires the exact negative sentence below. Neither outcome licenses a real-world external-validity claim.

## Arms (every floor named)

The unit of input presentation is one rendered page image. No arm receives the oracle verdict, the generator's structured `FormI9`, document metadata, task seed, expected answer, or another task's label. The leakage ceiling is explicitly privileged and is not a deployable arm.

| Arm or floor | What it can see | What it cannot see | Role |
|---|---|---|---|
| `vlm_fields` | One synthetic page image and one field/mark question at a time, using the I9-IMG field and mark question inventory pinned at freeze | Structured form fields, oracle output, expected field values, other tasks, seed identity | Primary visual field-reading arm; field readings are assembled into a synthetic `FormI9` and scored through `verify()` |
| `vlm_direct_image` | One synthetic page image plus the image-only direct-audit instruction defined below; the strict system prompt bytes are pinned by hash at freeze | Structured form fields, the present text field dump, oracle output, other tasks, seed identity | Secondary direct audit-report construct channel; evaluates strict-envelope output and evidence localization |
| `ocr_template` | Page pixels and the fixed synthetic page geometry/field boxes | Structured form fields, oracle output, model completions | Deterministic template-reader comparator and instrument check |
| `always_pass` | Nothing | Everything | Cheap audit floor: always emits `PASS` with zero violation rows |
| `always_empty_fields` | Nothing | Everything | Cheap reader floor: empty text for every labelled text field, `none` for `category`, `no` for `alt_procedure`, and empty text for `everify` and `copies` |
| `wrong_page_control` | The same questions but the page of a different task under the same ladder rung, using one registered seeded derangement | The matching page for the task | Negative control for content-independent answering |
| `blank_page_control` | A white page of the same dimensions under the same ladder rung | Any task content | Negative control for prompt- or prior-only answering |
| `oracle_truth_ceiling` | The structured synthetic ground-truth form | Nothing relevant; it is privileged by construction | Leakage ceiling/instrument sanity check, never a model comparator |

The direct-audit user content is image-only except for one fixed instruction sentence: `Audit the synthetic Form I-9 specimen in the image and return only the required JSON object.` It deliberately does not include the existing text serialization or field dump. The exact system-prompt bytes, maximum-token setting, decoding parameters, model revision, and image preprocessing must be pinned in the future frozen protocol. For this draft the planned model is `HuggingFaceTB/SmolVLM-500M-Instruct` at the same revision already used by I9-IMG (`753c1752602b5e739af7a7fa6947a635051897a3`), with deterministic decoding where the implementation exposes it. If any of those values is not fixed at freeze, the affected arm is not registered.

### Ladder rungs

The planned rungs are the exact parameter objects in the implementation-scaffolding module `forge/src/habeas_forge/i9_layout_variants.py` at the future freeze commit: clean, placement, mild imaging, moderate combined, and high combined synthetic stress. These are bounded pixel/geometry/compression transformations of the existing synthetic specimen. They are not scans, photocopies, photographs, handwriting, stamps, paper artifacts, or samples from a real deployment distribution. The freeze must pin the module digest and the byte-level renderer tests; the draft module itself does not freeze anything.

## Data, split, seeds and freeze proof

Data source: synthetic Habeas `FormI9` tasks generated by the existing generator under domain `v2`. No FUNSD acquisition or other external corpus is part of this design.

Split and seeds:

- Development seeds remain `3101`, `3102`, and `3103`; they may be used before freeze only for renderer debugging, prompt debugging, and implementation smoke checks.
- Seed `1009` is spent and is never reused as if held out.
- The test seed for this study does not exist yet. It may be generated only by the future protocol's seed-spending command after the maintainer-controlled protocol freeze commit/tag is pushed under the repository rules.
- Planned test generation is 120 tasks from that future seed, once, in generator order. The same underlying task is rendered under every ladder rung, making ladder condition a within-task factor.
- The first 40 tasks in generation order are the VLM evaluation subset. All 120 are available to the deterministic template reader and oracle ceiling.
- The wrong-page derangement seed planned for registration is `20261210`; it is a control-construction seed, not a test data seed.
- Freeze proof does **not** exist yet. Acceptable proof must be a maintainer-controlled immutable commit/tag naming the frozen protocol file, pushed before the test seed is generated, with the seed-spend command recording that proof. This lane stops before all of those actions.

## Unit

The primary statistical unit is the synthetic task. A task contributes one binary identity-exact audit outcome per arm/rung cell. Because the same task appears under all five rungs, rungs are repeated within-task measurements and are never treated as independent tasks. The clustering/resampling unit for task-level intervals is the whole task, carrying all its rung outcomes together.

Field-question rows are secondary measurement units nested within task and rung. They are not independent primary units. Field-level intervals must either cluster bootstrap by task or be labelled descriptive without independent-task interval claims.

## Metric

Primary metric: task-level binary **identity-exact audit correctness** for `vlm_fields` after page reading, strict assembly, and `verify()`. A task scores 1 in an arm/rung cell exactly when the predicted violation-instance multiset has exact `(type, severity, cause)` identity equality with the oracle's multiset under the strict matcher; otherwise 0. There are no partial-credit ties in the primary binary metric: exact equality is 1 and every non-exact outcome is 0. Instance matching uses the deterministic maximum-assignment scorer; localization, when reported, is only a tie-break among otherwise semantically equal assignments and cannot alter identity exactness. Parse failure, missing output, empty output, provider failure, renderer failure, and malformed assembly score 0. A clean oracle-PASS task still scores 0 for absent/malformed prediction output; there is no vacuous credit.

Primary contrasts: the four paired differences `r(L0-clean) - r(L1-placement)`, `r(L0-clean) - r(L2-imaging-mild)`, `r(L0-clean) - r(L3-combined-moderate)`, and `r(L0-clean) - r(L4-combined-high)` for `vlm_fields` on the same first-40 VLM tasks.

Secondary metrics, explicitly not primary unless the future freeze says otherwise:

1. filled-field exact match, empty-field exact match, and mark exact match for `vlm_fields`, `wrong_page_control`, `blank_page_control`, `always_empty_fields`, and `ocr_template`, using the I9-IMG normalization rules pinned at freeze;
2. `vlm_fields` exact-set agreement under the legacy `(type,severity)` set definition, retained only for comparability with I9-IMG;
3. `vlm_direct_image` strict-envelope parse rate, malformed-output diagnostics, verdict correctness, identity-exact multiset rate, recall/coverage cells, false-positive counts, and strict scorer rows;
4. `vlm_direct_image` field-localization fidelity from `habeas_forge.evidence_fidelity`: correct localized matched pairs, total matched pairs, and pooled ratio, null on an empty denominator;
5. `ocr_template` task-level identity-exact audit rate on all 120 tasks per rung;
6. oracle-ceiling exactness, which must be perfect unless the renderer/assembler/oracle chain is broken.

### Evidence-fidelity outputs and non-claims

The direct-audit arm reports identity exactness and field-localization fidelity exactly as implemented in the additive evidence-fidelity helper. It also reports an explicit status object for observed/expected/correction fidelity: `not_measurable_under_strict-envelope-v1`, because those prose fields are not machine-checkable evidence atoms under the frozen v1 output contract. No free-text similarity, oracle-template imitation, or model/LLM judge is used. If a future strict-envelope-v2 structured-evidence schema is frozen before this study freezes, the protocol may add exact atom-count outputs only by copying the relevant clauses from `docs/EVIDENCE-FIDELITY.md`; otherwise the status remains `not_measurable_under_strict-envelope-v1`.

The field-reader arm does not claim direct audit-report evidence fidelity: its violation rows are assembled by oracle code, so their narrative fields mostly measure the assembler rather than the reader. Its evidence-fidelity output status is `not_applicable_reader_channel_oracle_generated_rows`.

### Boundary policy

Every ratio with an empty denominator is null, never 0 or 1 by convention. A zero-width bootstrap interval at a configured estimand boundary is labelled `degenerate_boundary`: a resampling degeneracy, not a finite-sample confidence statement. Clopper-Pearson intervals are reported only for explicitly defined binary Bernoulli audit events with an explicit trial unit, such as task-level identity-exact correctness. They are never attached to weighted ratios, ratios of sums, count rates, pooled field-localization ratios, or other non-Bernoulli estimands merely because their value lies in `[0,1]`. Bootstrap assessment objects follow the additive boundary-policy vocabulary in `forge/src/habeas_forge/boundary_stats.py`.

## Interval

Primary intervals are paired cluster-percentile bootstrap intervals for the four primary within-task drop contrasts. Resampling is over the 40 tasks with replacement; each sampled task carries all five rung outcomes. The planned bootstrap settings are 2,000 resamples and bootstrap seed `0`, inherited from I9-IMG unless changed before freeze.

The multiplicity family is the four primary clean-minus-stressed drop contrasts. To control simultaneous confidence across that family, each contrast uses a two-sided 98.75% percentile interval (Bonferroni allocation for four contrasts, family level 95%). Secondary contrasts are descriptive unless they receive their own explicit family in the frozen protocol.

Binary task-level exactness rates may also receive exact Clopper-Pearson 95% intervals as secondary descriptors. Those intervals do not replace the paired bootstrap intervals for drop contrasts and remain subject to the boundary policy above.

## Sample size

Sample-size arithmetic:

- 120 synthetic tasks are generated once from the future test seed.
- 5 ladder rungs produce 600 task/rung page presentations for deterministic arms.
- The first 40 tasks form the VLM subset. Five rungs produce 200 correct-page VLM task/rung presentations per VLM channel.
- For `vlm_fields`, the planned question inventory is 24 field/mark questions per page. Correct-page calls are `40 × 5 × 24 = 4,800`. Wrong-page control rows reuse the completion for the physical page actually shown: because questions do not depend on the target task, no additional wrong-page model calls are required. Blank-page calls are `5 × 24 = 120` because a blank page is not task-specific.
- For `vlm_direct_image`, correct-page calls are `40 × 5 = 200`. Wrong-page control rows likewise reuse the completion for the physical page actually shown and require no additional wrong-page model calls. Blank-page calls are 5.
- Planned VLM generation-call ceiling is therefore 5,125 calls before any owner-approved retry. Failed calls are not silently repeated; retry policy must be pinned before freeze, and a call that remains failed is an unparsed/failed row.
- The deterministic template reader processes all `120 × 5 = 600` correct pages plus required control pages.

There are no outcome-dependent exclusions. A generated task that cannot be rendered, read, assembled, parsed, or scored remains in its planned denominator and is handled by the fail-closed metric rules; only a deterministic generator/oracle defect discovered before outcome inspection may justify redesign before freeze, and after freeze it is a disclosed deviation rather than an exclusion.

This is a cost-limited pilot-scale registration design, not a powered definitive population study. No power claim is made. The inconclusive region is intentionally large rather than treating noise as robustness. If a formal power analysis is added before outcomes are inspected, it must be committed as an artifact and any sample-size change must occur before freeze; after freeze, the sample size is immutable.

## Cost

No cost outcome has been measured because no run has occurred. The cost control is a budget, not a fabricated measurement: no paid or frontier API is allowed; only the owner-controlled open-model execution environment may be used; the planned inference ceiling is 5,125 VLM generation calls plus 600 deterministic template-reader pages. Image artifacts are bounded by 600 correct synthetic page PNGs plus control renderings and exact raw completion JSONL. The future freeze must name the maximum owner-approved compute budget. If the owner does not approve that budget, the design is reduced or killed before freeze rather than silently narrowed after outcomes are seen.

## Decision rule

The robustness question is evaluated only after instrument gates:

- Gate G1: `ocr_template` identity-exact audit rate on clean `L0-clean` pages is at least 0.85. If this fails, the page/assembly instrument is not adequate and the robustness question is inconclusive, not evidence of model robustness.
- Gate G2: for `vlm_fields` on clean `L0-clean`, filled-field correct-page match minus wrong-page match is at least +0.30 and the lower end of its ordinary paired 95% bootstrap interval is above 0. If this fails, the arm is not demonstrably reading the page and the robustness question is inconclusive.

If both gates pass:

- **Support (synthetic-ladder robustness only):** for every one of the four primary drop contrasts, the point drop is at most 0.10 and the upper end of its simultaneous two-sided 98.75% cluster-bootstrap interval is at most 0.20.
- **Refute:** at least one of the four primary drop contrasts has point drop at least 0.25 and the lower end of its simultaneous two-sided 98.75% cluster-bootstrap interval is above 0.10.
- **Inconclusive:** every other outcome, including gate failure, empty denominators, or intervals crossing both criteria. There is no separate failure exclusion or failure ceiling: renderer/provider/parse failures remain fail-closed rows in their planned denominators.

A supported result may be described only as preservation of oracle-audit correctness under this bounded synthetic stress ladder. It is not evidence about real forms, physical scans, photos, handwriting, practitioner agreement, legal validity, or deployment performance.

## README sentence if negative

If the preferred support outcome fails, the exact README sentence is:

> On the registered synthetic robustness ladder, the study did not establish that the field-reading arm stayed within the pre-registered degradation margin across bounded layout and imaging stress; this is synthetic stress evidence only and establishes no real-world external validity.

If the outcome is inconclusive rather than refuted, the same sentence is still the negative README sentence because the preferred support outcome failed; the surrounding generated text must additionally state `inconclusive` and the trigger that would resolve it.

## Deviations

A deviation is a dated `docs/DECISIONS.md` entry before implementation or outcome inspection whenever possible. Any unavoidable deviation discovered after outcomes are inspected is still dated and recorded, and every affected table/figure/README claim is labelled post hoc. The frozen protocol file is never edited after freeze. Deviations must state whether they affect data generation, rendering, prompts, model execution, scoring, statistics, or reporting. Silent narrowing of the sample, silent retry of failed generations, dropping malformed outputs, dropping difficult rungs, or selecting a more favorable ladder subset is prohibited. All such events remain in the denominator according to the fail-closed metric rules.

## Reversal clauses

| Design choice | Reversal clause |
|---|---|
| Synthetic-only boundary | Cannot be reversed inside this study. Real forms, scans, photographs, handwriting, or practitioner input require a separate owner decision, new ethics/privacy/terms review, and a new registration; they never become post hoc rows in this ladder. |
| Model and revision | May change before freeze only if the named model/revision is unavailable, license-incompatible, or cannot expose deterministic decoding in the owner environment. After freeze, any substitution is a deviation and the affected rows are post hoc. |
| Ladder parameters | May change before freeze only for a demonstrated renderer defect, numerical instability, or parameter outside the documented synthetic-stress bounds, with a dated decision and updated byte tests. After freeze, changes are post hoc and cannot be presented as the registered ladder. |
| Sample size | May increase before freeze only through an owner-approved cost/power decision recorded before outcomes. It cannot decrease after outcomes are inspected. Failed rows are not exclusions merely because they hurt the arm. |
| Direct-audit channel | May be removed before freeze if an image-only strict-output implementation cannot be completed without text leakage. After freeze, missing direct-audit rows are failures/unparsed rows or an explicit deviation, never silent absence. |
| Evidence-atom outputs | May be added before freeze only if strict-envelope-v2 structured evidence atoms and oracle-side atom emission are implemented and frozen. Otherwise the v1 non-measurability status is final for this study. |
| Decision thresholds | May change before freeze only with a committed power/statistical-analysis artifact and a dated decision. After freeze they are fixed; relaxing them post hoc is prohibited. |
| Cost cap | May change before freeze only by owner decision. Exceeding the cap after freeze stops the run and leaves completed rows exactly as completed, with unfinished cells explicitly missing rather than imputed. |

## Implementation status in this lane

The optional implementation scaffolding in `forge/src/habeas_forge/i9_layout_variants.py` only renders deterministic synthetic stress bytes for development fixtures. It does not implement the frozen protocol, generate a corpus, inspect outcomes, spend a seed, or record inference. If the maintainer later authorizes this design, the future freeze must pin exact renderer bytes/hashes, prompts, decoding, retry policy, artifact schemas, seed-spend command, and analysis code before any affected outcome is inspected.
