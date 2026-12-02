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
- **The control is at the floor.** Shuffled train labels give at most 0.028
  on any set.
- **What this does not show.** One mutation, written by hand by someone who
  had read the generator. One seed pair. The tree is the cheapest learner,
  not the best one. It says nothing about the image channel: no arm here
  reads pixels.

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
