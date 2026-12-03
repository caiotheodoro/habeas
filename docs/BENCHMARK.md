# Habeas — Benchmark Report

_Status 2026-12-02: floors and a leakage harness measured; no model row is
comparable to them; the text-channel model claim has no headroom._

## 1. Floors and ceiling (no model)

Golden set, seed 777, n=1000. Scored by `habeas_forge.score`; all seven arms
score identically under the strict and the contract scorer. Generated from
`results/floors-golden-seed777.json` by `python -m habeas_model.baselines
table`; `model/tests/test_claims.py` fails if this block and that file
disagree. Regenerate with `make results`.

<!-- floors:begin -->
| Arm | Needs | Sev-weighted recall | 95% CI, 273 templates | Verdict accuracy | FP / task |
|---|---|---|---|---|---|
| Always PASS | nothing | 0.000 | constant by construction | 0.272 | 0.00 |
| Always FLAG, no violations | nothing | 0.000 | constant by construction | 0.728 | 0.00 |
| Never parses | nothing | 0.000 | constant by construction | 0.000 | 0.00 |
| Flag every type | the taxonomy | 1.000 | constant by construction | 0.728 | 9.07 |
| Train-template lookup (unseen → FLAG) | train split; no rules, no model | 0.828 | [0.778, 0.873] | 1.000 | 0.00 |
| Prompt text → regex → `verify()` | the user turn; no training data, no image | 1.000 | degenerate: same on all 273 templates | 1.000 | 0.00 |
| Oracle (ceiling) | ground truth | 1.000 | constant by construction | 1.000 | 0.00 |
<!-- floors:end -->

How to read it:

- **Prompt text → regex → `verify()` is 1.000.** The user turn
  (`model/src/habeas_model/dataset_builder.py::_user_content`) prints every
  form field. A regex over that text, handed to the repo's own oracle,
  answers every task. No image, no training data, no model.
  `model/tests/test_baselines.py::test_benchmark_is_solvable_from_prompt_text`
  pins this as a known limitation, and
  `test_regex_arm_parses_the_exact_user_turn_a_model_receives` checks the
  parse against user turns built from rendered pages.
- **The lookup floor is a memorisation measurement.** It maps each train
  task's structural template to its label. Its verdict accuracy is exact
  only because every golden task with an unseen template happens to be FLAG
  (`results/contamination-seed7-vs-777.json`: 84 template-disjoint tasks,
  0 PASS) and the arm falls back to FLAG.
- **Intervals resample templates, not tasks.** Golden has 273 distinct
  structural templates behind its 1000 tasks. For the lookup arm the 95%
  interval on recall is [0.793, 0.862] resampling tasks and
  [0.778, 0.873] resampling templates (percentile bootstrap, B=2000,
  seed 0). An arm that returns one answer, or the truth, has no sampling
  interval and the column says so. "Degenerate" means the arm made no
  error on any template, so the bootstrap has nothing to resample; it is
  not a statement that the error rate is zero.
- **A 0.00 in the FP column rests on 16 templates.** Golden has 16 distinct
  PASS templates. Zero errors on 16 independent templates is compatible
  with a per-template error rate of up to 0.171 at the 95% level
  (`leakage_harness.sets.G0` in the results file).
- **Never parses is 0.000.** Before 2026-12-02 an unparsed prediction was
  dropped from the recall denominator, so this arm scored 1.000 and any
  row with a parse rate below 1.000 was flattered
  (`docs/DECISIONS.md`, 2026-12-02).

## 1b. Leakage harness

**Post hoc.** The sets, the mutation and the learner were designed after
reading the generator, and seed 777 is a development set. The protocol and
its predictions were committed before the code
(`docs/DECISIONS.md`, 2026-12-02, two entries). Nothing here is a held-out
result.

Fit: `train.jsonl` (seed 7, 1597 tasks) only. Sets:

- **Dev (val)** — the val split of the same seed-7 pool. 370 of its 403
  tasks share a structural template with train.
- **G0** — golden, unmutated. 916 of 1000 share a template with train.
- **G-disjoint** — the 84 golden tasks whose template is absent from train.
  All 84 are FLAG, so verdict accuracy and FP/task on this set say nothing
  about PASS cases.
- **G-M5** — every golden task with its values rewritten (dates +7 days,
  new names, valid synonyms, new literals for the violating values) and
  relabelled by `verify()`; the run aborts unless every label is unchanged.
  0 of 1000 share a template with train. Text channel only.

Arms: the lookup; the regex arm; **a trained token tree** (one decision
tree per violation type on which tokens occur in the user turn; 237
features, 38 nodes in total, no tuned hyperparameter, numpy only); the same
tree fitted on shuffled train labels; never-parses; the oracle. The last
column is the paired difference in recall against the regex arm, resampling
the same templates for both.

<!-- harness:begin -->
| Arm | Set | Tasks / templates | Sev-weighted recall | 95% CI by template | Verdict accuracy | FP / task | Parse | Recall − regex arm, 95% CI |
|---|---|---|---|---|---|---|---|---|
| Train-template lookup | Dev (val) | 403 / 170 | 0.839 | [0.782, 0.892] | 1.000 | 0.00 | 1.000 | -0.161 [-0.218, -0.108] |
| Train-template lookup | G0 golden | 1000 / 273 | 0.828 | [0.778, 0.873] | 1.000 | 0.00 | 1.000 | -0.172 [-0.222, -0.127] |
| Train-template lookup | G-disjoint | 84 / 67 | 0.000 | degenerate: same on all 67 templates | 1.000 | 0.00 | 1.000 | -1.000 [-1.000, -1.000] |
| Train-template lookup | G-M5 mutated | 1000 / 273 | 0.000 | degenerate: same on all 273 templates | 0.728 | 0.00 | 1.000 | -1.000 [-1.000, -1.000] |
| Token tree, train labels shuffled (control) | Dev (val) | 403 / 170 | 0.007 | [0.000, 0.017] | 0.280 | 0.04 | 1.000 | -0.993 [-1.000, -0.983] |
| Token tree, train labels shuffled (control) | G0 golden | 1000 / 273 | 0.018 | [0.009, 0.029] | 0.320 | 0.04 | 1.000 | -0.982 [-0.991, -0.971] |
| Token tree, train labels shuffled (control) | G-disjoint | 84 / 67 | 0.028 | [0.005, 0.055] | 0.071 | 0.01 | 1.000 | -0.972 [-0.995, -0.945] |
| Token tree, train labels shuffled (control) | G-M5 mutated | 1000 / 273 | 0.000 | degenerate: same on all 273 templates | 0.272 | 0.00 | 1.000 | -1.000 [-1.000, -1.000] |
| Token tree, trained | Dev (val) | 403 / 170 | 1.000 | degenerate: same on all 170 templates | 1.000 | 0.00 | 1.000 | +0.000 [+0.000, +0.000] |
| Token tree, trained | G0 golden | 1000 / 273 | 1.000 | degenerate: same on all 273 templates | 1.000 | 0.00 | 1.000 | +0.000 [+0.000, +0.000] |
| Token tree, trained | G-disjoint | 84 / 67 | 1.000 | degenerate: same on all 67 templates | 1.000 | 0.00 | 1.000 | +0.000 [+0.000, +0.000] |
| Token tree, trained | G-M5 mutated | 1000 / 273 | 0.338 | [0.273, 0.409] | 0.728 | 0.88 | 1.000 | -0.662 [-0.727, -0.591] |
| Prompt text → regex → `verify()` | Dev (val) | 403 / 170 | 1.000 | degenerate: same on all 170 templates | 1.000 | 0.00 | 1.000 | — |
| Prompt text → regex → `verify()` | G0 golden | 1000 / 273 | 1.000 | degenerate: same on all 273 templates | 1.000 | 0.00 | 1.000 | — |
| Prompt text → regex → `verify()` | G-disjoint | 84 / 67 | 1.000 | degenerate: same on all 67 templates | 1.000 | 0.00 | 1.000 | — |
| Prompt text → regex → `verify()` | G-M5 mutated | 1000 / 273 | 1.000 | degenerate: same on all 273 templates | 1.000 | 0.00 | 1.000 | — |
| Never parses | Dev (val) | 403 / 170 | 0.000 | constant by construction | 0.000 | 0.00 | 0.000 | — |
| Never parses | G0 golden | 1000 / 273 | 0.000 | constant by construction | 0.000 | 0.00 | 0.000 | — |
| Never parses | G-disjoint | 84 / 67 | 0.000 | constant by construction | 0.000 | 0.00 | 0.000 | — |
| Never parses | G-M5 mutated | 1000 / 273 | 0.000 | constant by construction | 0.000 | 0.00 | 0.000 | — |
| Oracle (ceiling) | Dev (val) | 403 / 170 | 1.000 | constant by construction | 1.000 | 0.00 | 1.000 | — |
| Oracle (ceiling) | G0 golden | 1000 / 273 | 1.000 | constant by construction | 1.000 | 0.00 | 1.000 | — |
| Oracle (ceiling) | G-disjoint | 84 / 67 | 1.000 | constant by construction | 1.000 | 0.00 | 1.000 | — |
| Oracle (ceiling) | G-M5 mutated | 1000 / 273 | 1.000 | constant by construction | 1.000 | 0.00 | 1.000 | — |
<!-- harness:end -->

What it shows:

- **Nothing learned beats the rules arm, on any set.** The regex arm is
  1.000 everywhere, so the paired difference of every other arm is at most
  zero. A model can tie it. It cannot beat it, because the label is
  `verify()` of fields the prompt prints.
- **A template-disjoint split is not leakage-resistant.** The lookup falls
  from 0.828 to 0.000 on G-disjoint; the trained tree stays at 1.000. Its
  rules are the generator's literals, not the regulation
  (`leakage_harness.learner.rules`): `EDITION_WRONG` is the token
  `2021-10-21`, `REVERIFICATION` is `2025-06-01`, `DATA_INCONSISTENT` is
  `Jr.`, and `TIMELINESS` is the absence of the one clean Section 2 date.
- **The mutation removes that.** On G-M5 the tree is 0.338
  [0.273, 0.409] with 0.88 false positives per task; the regex arm does not
  move. A learned arm that is reported on G0 or G-disjoint alone has not
  been shown to apply a rule.
- **The control is at the floor.** With the one shuffle seed of this table
  the shuffled-label tree scores 0.028 on G-disjoint and less elsewhere.
  That is one draw. §1c repeats it over 20 shuffle seeds and six seed
  pairs and gives the maximum.
- **What this does not show.** One mutation, written by hand by someone who
  had read the generator. The tree is the cheapest learner, not the best
  one. The 0.338 holds only when the mutation is unseen at fit time, and
  it is carried by three of ten classes (§1c). It says nothing about the
  image channel: no arm here reads pixels.

## 1c. Robustness study (post hoc)

Protocol and predictions were committed before this was run
(`docs/DECISIONS.md`, 2026-12-02, "Robustness study and first open-model
row"). Everything here is post hoc with respect to §1 and §1b, uses the
text channel only, and comes from `results/robustness-study.json`
(`make results`; `make results-check` recomputes it). Seed pair 7/777 is
the committed data. The five other pairs are generated in memory without
rendering the page, so their task lists are not the ones the rendering
generator gives for those seeds; they are five more draws from the same
generator, not five benchmarks. Seed 1009 is not among them and is still
ungenerated.

<!-- robustness:begin -->
| Pool / eval seed | Rendered | Lookup G0 | Tree G0 | Tree G-disjoint (n) | Tree G-M5 unseen | Tree G-M5 seen | Regex G0 / G-M5 | Control, max of 20: G0 / G-disjoint / G-M5 |
|---|---|---|---|---|---|---|---|---|
| 7/777 | yes | 0.828 | 1.000 | 1.000 (84) | 0.338 | 1.000 | 1.000 / 1.000 | 0.019 / 0.050 / 0.001 |
| 101/1101 | no | 0.826 | 1.000 | 1.000 (91) | 0.287 | 1.000 | 1.000 / 1.000 | 0.018 / 0.070 / 0.003 |
| 102/1102 | no | 0.828 | 1.000 | 1.000 (88) | 0.312 | 1.000 | 1.000 / 1.000 | 0.018 / 0.029 / 0.003 |
| 103/1103 | no | 0.811 | 1.000 | 1.000 (96) | 0.308 | 1.000 | 1.000 / 1.000 | 0.019 / 0.035 / 0.000 |
| 104/1104 | no | 0.845 | 1.000 | 1.000 (84) | 0.318 | 1.000 | 1.000 / 1.000 | 0.009 / 0.023 / 0.001 |
| 105/1105 | no | 0.842 | 0.988 | 0.974 (80) | 0.324 | 1.000 | 1.000 / 1.000 | 0.012 / 0.034 / 0.001 |

| Mutation part (committed pair) | Forms changed | Tree, part alone | Tree, all but this part |
|---|---|---|---|
| dates | 1000 | 1.000 | 0.338 |
| literals | 520 | 0.500 | 0.838 |
| names | 1000 | 1.000 | 0.338 |
| synonyms | 1000 | 0.838 | 0.500 |

| Class (tree, committed pair) | Expected G0 | Recall G0 | Precision G0 | Recall G-M5 | Bonferroni interval | Precision G-M5 |
|---|---|---|---|---|---|---|
| CATEGORY_MISMATCH | 117 | 1.000 | 1.000 | 0.000 | [0.000, 0.000] | — |
| COMBINATION_INVALID | 96 | 1.000 | 1.000 | 0.000 | [0.000, 0.000] | — |
| DATA_INCONSISTENT | 87 | 1.000 | 1.000 | 0.000 | [0.000, 0.000] | — |
| DOC_EXPIRED | 94 | 1.000 | 1.000 | 0.000 | [0.000, 0.000] | — |
| DOC_INVALID | 24 | 1.000 | 1.000 | 0.000 | [0.000, 0.000] | — |
| EDITION_WRONG | 99 | 1.000 | 1.000 | 0.000 | [0.000, 0.000] | — |
| FIELD_INCOMPLETE | 91 | 1.000 | 1.000 | 1.000 | [1.000, 1.000] | 1.000 |
| REMOTE_EXAM_INVALID | 111 | 1.000 | 1.000 | 1.000 | [1.000, 1.000] | 1.000 |
| REVERIFICATION | 93 | 1.000 | 1.000 | 0.000 | [0.000, 0.000] | — |
| TIMELINESS | 118 | 1.000 | 1.000 | 1.000 | [1.000, 1.000] | 0.118 |

| Prompt rewrite | Regex → `verify()` recall (parse) | Tolerant parser | Token tree recall (FP / task) |
|---|---|---|---|
| key_rename | 0.000 (0.000) | 1.000 | 1.000 (0.00) |
| line_order | 1.000 (1.000) | 1.000 | 0.922 (0.00) |
| lower_case | 0.000 (0.000) | 1.000 | 0.691 (0.06) |
| separator | 0.000 (0.000) | 1.000 | 0.865 (0.06) |
| unchanged | 1.000 (1.000) | 1.000 | 1.000 (0.00) |
| us_dates | 0.000 (0.000) | 1.000 | 0.510 (0.88) |

| Arm, first 60 golden tasks (47 templates) | Sev-weighted recall | 95% CI by template | Verdict accuracy | FP / task | Parse |
|---|---|---|---|---|---|
| qwen2.5-1.5b-instruct-q4_k_m.gguf, zero-shot | 0.047 | [0.007, 0.099] | 0.517 | 0.52 | 0.783 |
| Always PASS | 0.000 | [0.000, 0.000] | 0.183 | 0.00 | 1.000 |
| Flag every type | 1.000 | [1.000, 1.000] | 0.817 | 8.93 | 1.000 |
| Train-template lookup | 0.807 | [0.670, 0.926] | 1.000 | 0.00 | 1.000 |
| Token tree, trained | 1.000 | [1.000, 1.000] | 1.000 | 0.00 | 1.000 |
| Prompt text → regex → `verify()` | 1.000 | [1.000, 1.000] | 1.000 | 0.00 | 1.000 |
<!-- robustness:end -->

How to read it:

- **Seed pairs.** The three findings of §1b repeat on every pair: the regex
  arm is at the ceiling, the lookup falls to zero off its templates, and the
  tree holds on the template-disjoint set and falls under the mutation. The
  spread over six pairs is in `across_seed_pairs` (min, max, mean, sample
  sd). Six points do not support an interval and none is given.
- **Seen condition.** A tree fitted on mutated train tasks recovers on the
  mutated set. The mutation measures dependence on literals a learner has
  seen; it is not a distribution a learner cannot adapt to.
- **Ablation.** "Part alone" applies one of the mutation's four parts;
  "all but" applies the other three. Names and dates alone change nothing
  for the tree; the fall comes from the literal values and the
  document-type synonyms.
- **Per class.** Recall and precision per violation type, with a
  template-bootstrap interval at the Bonferroni level for ten classes
  (1 − 0.05/10). "—" is a class the arm never predicted. Under the
  mutation the tree keeps the classes whose tokens the mutation does not
  touch and predicts `TIMELINESS` on nearly every task.
- **Prompt rewrites.** Five rewrites of the user turn that leave the form
  and its label unchanged. The regex arm parses the committed format and
  nothing else: any rewrite that touches a key, a date or a separator
  leaves it unparsed, which scores zero. The tolerant parser was written
  after the rewrites and with them in view; it shows the fields are still
  recoverable, and is not a held-out result. So "regex → `verify()` =
  1.000" is a statement about this prompt format. The ceiling it
  demonstrates — the label is a function of printed fields — does not
  depend on the format.
- **Open model.** The last table, when present, is one small quantised open
  model, zero-shot, on the first 60 golden tasks, with every floor rescored
  on the same 60. Its raw completions are committed beside the results
  file and are replayed, not regenerated, by `make results`. It is the
  only model row in this repository that can be re-scored. It is not a
  frontier comparison, it does not read the image, and 60 tasks give wide
  intervals.

Predictions, as committed before the run, and whether each was met
(computed by `habeas_model.robustness`, not typed):

<!-- robustness-predictions:begin -->
| Quantity | Predicted | Met |
|---|---|---|
| regex -> verify(), G0, all pairs | 1.000 | yes |
| regex -> verify(), G_disjoint, all pairs | 1.000 | yes |
| regex -> verify(), G_M5, all pairs | 1.000 | yes |
| lookup, G0, each pair | in [0.75, 0.90] | yes |
| lookup, G_disjoint, each pair | 0.000 | yes |
| lookup, G_M5, each pair | 0.000 | yes |
| tree, G0, each pair | >= 0.98 | yes |
| tree, G-disjoint, each pair with a non-empty set | >= 0.90 | yes |
| tree, G-M5 unseen, each pair | <= 0.45 | yes |
| tree, G-M5, seen condition, each pair | >= 0.95 | yes |
| control, max over 20 shuffle seeds, G0, each pair | <= 0.10 | yes |
| ablation, committed pair: literals alone | in [0.40, 0.60] | yes |
| ablation, committed pair: synonyms alone | in [0.75, 0.90] | yes |
| regex under key_rename | 0.000 (unparsed) | yes |
| regex under us_dates | 0.000 (unparsed) | yes |
| regex under lower_case | 0.000 (unparsed) | yes |
| regex under separator | 0.000 (unparsed) | yes |
| regex under line_order | 1.000 | yes |
| tolerant parser, all five rewrites | 1.000 | yes |
| Qwen2.5-1.5B zero-shot, 60 tasks | recall < 0.50 and below the lookup on the same tasks; parse rate >= 0.90 | **no** |
<!-- robustness-predictions:end -->

What this does not show: anything about the image channel; any learner
stronger than a depth-4 token tree; any mutation or rewrite written by
someone who had not read the generator; any real form.

## 1d. Reverification fix, randomised value domain, image-only reader (post hoc)

Protocol and sixteen predictions: `docs/DECISIONS.md`, 2026-12-03, committed
before the run. Everything here was designed after the audits of 2026-12-02
and on the development seeds; it is post hoc. Artifact:
`results/domain-image-study.json` (`make results` writes it, `make
results-check` recomputes it). The tables are generated from that file by
`habeas_model.claims --write`.

<!-- domain-image:begin -->
<!-- domain-image:end -->

How to read it:

- **Labels.** Until 2026-12-03 `verify()` raised `REVERIFICATION` for any
  form with a recorded work-authorization date earlier than the Section 2
  date, whatever the attested category. The first table counts what that
  did to the committed data (citizens carried most of those labels) and
  what the regenerated files contain. The rule now fires only for the
  `authorized` category, when the date falls between hire and the audit
  date and no reverification is recorded (`CONTRACTS.md` §3). Every
  number in §1 to §1c was recomputed on the regenerated data. The model
  rows in §2 were scored on the old labels and are not comparable to
  anything here.
- **Second checker.** `habeas_forge.second_checker` restates the ten rules
  over the raw dict with its own date arithmetic. Zero disagreements means
  the two programs implement the same reading. Both were written by the
  same author from the same decision entry, so this catches slips of
  implementation and not a wrong reading of the regulation. The earlier
  reverification rule would have passed such a test.
- **Randomised domain (R0).** Seed 2777, values drawn per task: hire dates,
  Section 2 offsets, expiry dates either side of their reference date,
  ten document types, five invalid categories, three superseded editions,
  five shapes of name or birth-date mismatch, and distractors that look
  like violations and are not (a lapse that was reverified; a permanent
  resident with a lapsed date). The lookup and the literal heuristic lose
  what they had on the fixed domain. A token tree fitted on randomised
  train keeps the classes that are a single token and loses the classes
  that need a date comparison.
- **The text channel still prints the label.** The regex arm is 1.000 on
  R0. Randomising values removes two shortcuts. It does not make any
  text-channel row interpretable, and it is not evidence that a model
  applies a rule.
- **Image only.** The user turn carries no field
  (`habeas_model.page_ocr.IMAGE_ONLY_USER_TURN`). The arm is an
  off-the-shelf OCR engine (`rapidocr-onnxruntime`, the models bundled in
  its wheel, CPU), a page parser written on train pages only and committed
  before the engine read an eval page, and `verify()`. A page the parser
  cannot read is an empty prediction. The engine's text for every page is
  committed (`results/ocr-rapidocr-*.jsonl`), so the rows replay without
  the engine. Field-level diagnostics compare the parse with the task's
  form; names are compared with whitespace removed, because the engine
  drops spaces.
- **What the image-only rows are.** One reader on clean synthetic renders
  of a twelve-line page in one font. They show that the condition can be
  scored, and where this reader fails. They are not a language-model or
  vision-model result, they say nothing about real Form I-9 scans, and a
  model given the same pages may do better or worse.

Predictions, as committed before the run, and whether each was met
(computed by `habeas_model.domain_study`, not typed):

<!-- domain-image-predictions:begin -->
<!-- domain-image-predictions:end -->

What this does not show: that the oracle matches an employment lawyer's
reading (no qualified reviewer labelled anything); anything about real
forms, handwriting or scans; any vision-language model; a held-out test
(seed 1009 is still not generated, and R0 was drawn after its generator was
written by the same author).

## 2. Model rows — historical, not reproducible, not comparable to §1

Two runs were made. Neither can be regenerated or re-scored from this tree,
neither was scored on G-disjoint or G-M5, and neither has a seed. They are
kept as a record of what was measured, not as evidence about the model.

| Model | Severity-w. recall | Verdict accuracy | Citation exact | FP/task | Parse |
|---|---|---|---|---|---|
| **Habeas SFT-only (Qwen3.8-27B QLoRA, pre-RLVR)** | 0.614 | 0.931 | 0.915 | 0.251 | 1.000 |
| **Habeas (teacher-distilled SFT, 399/1597 records)** | 0.398 | 0.780 | — | 0.740 | 0.960 |

No RLVR run, base-model run or frontier-model run was ever made. No
statement that this model beats, matches or trails any other model, or any
arm in §1, is supported beyond the plain reading that 0.614 is below both
floors.

Caveats on the SFT-only row (2026-08-22, `docs/DECISIONS.md` "Citation
exact-match metric + definitive full-golden eval"). They are not footnotes:

1. **Not re-scorable.** The per-task predictions and the adapter are not in
   the tree (`data/`, `*.jsonl` and `checkpoints/` are gitignored), so the
   row cannot be regenerated, re-scored under the contract scorer, given
   an interval, or paired against any arm in §1.
2. **Superseded prompt.** It was measured before the rules-reference prompt
   change of 2026-08-22; `SYSTEM_PROMPT` at HEAD is not the prompt that
   produced it.
3. **Strict scorer.** A right type with a wrong severity counts as a miss
   and a false positive. On one fixed prediction set with the three severity
   inversions the decision log attributes to this checkpoint, the strict
   scorer gives recall 0.784 and 0.295 FP/task where the contract scorer
   gives 1.000 and 0.000 (`results/floors-golden-seed777.json`,
   `scorer_probe`). How much of 0.614 is that effect is unknown without the
   predictions.
4. **Below the floors.** Recall 0.614 is under the train-template lookup's
   0.828 (lower interval bound 0.778) and under the 1.000 of prompt text →
   `verify()`. This is a comparison of a constant with an interval, not a
   paired test.

Teacher-distilled row is a **negative result, confounded** (~4x less
data/fewer training steps than the oracle-only row, not a clean
technique comparison, and only measured on a 150-task subsample — see
docs/DECISIONS.md's "Teacher distillation attempted" entry). Its parse
rate is 0.960, so its recall was computed with the unparsed tasks' weight
left out of the denominator (the scorer defect fixed on 2026-12-02); the
corrected value is no higher, by an amount that cannot be recovered
without the predictions. Not promoted.

**When a model row would mean something.** All of: the regex arm scores
below 0.995 on the evaluation file, upper interval bound included; labels
on a stated sample are confirmed by a source other than `verify()`; the
row is reported on an unmutated and a label-preserving mutated set, with a
shuffled-label control and a paired template-clustered interval against the
best arm in §1. The current generator meets none of these.

## 3. Run book

`make data` writes `forge/data/golden.jsonl` (seed 777, n=1000) and the
seed-7 train/val split; `make bench` prints section 1. A model is scored
with `python -m habeas_model.eval_cli` against `forge/data/golden.jsonl`;
its summary carries both scorers and an `output_hygiene` block.

Contamination: exact-signature overlap train/golden = 0; structural-template
overlap = 916 of 1000 (`results/contamination-seed7-vs-777.json`). Seed 777
is a development set (`docs/DECISIONS.md`, 2026-12-01).
