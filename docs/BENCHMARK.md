# Habeas — Benchmark Report

_Status 2026-12-01: floors measured, one unreproducible model row, no
comparator run._

## 1. Floors and ceiling (no model)

Golden set, seed 777, n=1000. Scored by `habeas_forge.score`; all six arms
score identically under the strict and the contract scorer. Generated from
`results/floors-golden-seed777.json` by `python -m habeas_model.baselines
table`; `model/tests/test_claims.py` fails if this block and that file
disagree. Regenerate with `make results`.

<!-- floors:begin -->
| Arm | Needs | Sev-weighted recall | 95% CI, 273 templates | Verdict accuracy | FP / task |
|---|---|---|---|---|---|
| Always PASS | nothing | 0.000 | [0.000, 0.000] | 0.272 | 0.00 |
| Always FLAG, no violations | nothing | 0.000 | [0.000, 0.000] | 0.728 | 0.00 |
| Flag every type | the taxonomy | 1.000 | [1.000, 1.000] | 0.728 | 9.07 |
| Train-template lookup (unseen → FLAG) | train split; no rules, no model | 0.828 | [0.778, 0.873] | 1.000 | 0.00 |
| Prompt text → regex → `verify()` | the user turn; no training data, no image | 1.000 | [1.000, 1.000] | 1.000 | 0.00 |
| Oracle (ceiling) | ground truth | 1.000 | [1.000, 1.000] | 1.000 | 0.00 |
<!-- floors:end -->

How to read it:

- **Prompt text → regex → `verify()` is 1.000.** The user turn
  (`model/src/habeas_model/dataset_builder.py::_user_content`) prints every
  form field. A regex over that text, handed to the repo's own oracle,
  answers every task. No image, no training data, no model. Until the field
  dump leaves the prompt, no model row on this benchmark is evidence of
  document reading, and a rules engine is the method to beat.
  `model/tests/test_baselines.py::test_benchmark_is_solvable_from_prompt_text`
  pins this as a known limitation.
- **The lookup floor is a memorisation measurement.** It maps each train
  task's structural template to its label. Its verdict accuracy is exact
  only because every golden task with an unseen template happens to be FLAG
  (`results/contamination-seed7-vs-777.json`: 84 template-disjoint tasks,
  0 PASS) and the arm falls back to FLAG.
- **Intervals resample templates, not tasks.** Golden has 273 distinct
  structural templates behind its 1000 tasks. For the lookup arm the 95%
  interval on recall is [0.793, 0.862] resampling tasks and
  [0.778, 0.873] resampling templates (percentile bootstrap, B=2000,
  seed 0).

## 2. Model rows

| Model | Severity-w. recall | Verdict accuracy | Citation exact | FP/task | Parse |
|---|---|---|---|---|---|
| **Habeas SFT-only (Qwen3.8-27B QLoRA, pre-RLVR)** | 0.614 | 0.931 | 0.915 | 0.251 | 1.000 |
| **Habeas (teacher-distilled SFT, 399/1597 records)** | 0.398 | 0.780 | — | 0.740 | 0.960 |
| **Habeas (Qwen3.8-27B QLoRA + RLVR)** | — | — | — | — | — |
| Qwen3.8-2.4T-A95B (frontier) | — | — | — | — | — |
| DeepSeek v4-flash (frontier) | — | — | — | — | — |
| Base Qwen3.8-27B (zero-shot) | — | — | — | — | — |

Caveats on the SFT-only row (2026-08-22, `docs/DECISIONS.md` "Citation
exact-match metric + definitive full-golden eval"). They are not footnotes:

1. **Not re-scorable.** The per-task predictions and the adapter are not in
   the tree (`data/`, `*.jsonl` and `checkpoints/` are gitignored), so the
   row cannot be regenerated, re-scored under the contract scorer, or given
   an interval.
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
   `verify()`.

The dashes are runs that were never made. No statement that this model
beats, matches or trails any other model is supported.

Teacher-distilled row is a **negative result, confounded** (~4x less
data/fewer training steps than the oracle-only row, not a clean
technique comparison, and only measured on a 150-task subsample — see
docs/DECISIONS.md's "Teacher distillation attempted" entry). Not
promoted.

## 3. Run book

`make data` writes `forge/data/golden.jsonl` (seed 777, n=1000) and the
seed-7 train/val split; `make bench` prints section 1. A model is scored
with `python -m habeas_model.eval_cli` against `forge/data/golden.jsonl`;
its summary carries both scorers and an `output_hygiene` block.

Contamination: exact-signature overlap train/golden = 0; structural-template
overlap = 916 of 1000 (`results/contamination-seed7-vs-777.json`). Seed 777
is a development set (`docs/DECISIONS.md`, 2026-12-01).
