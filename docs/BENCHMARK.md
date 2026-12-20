# Habeas — Benchmark Report

_Status 2026-12-03: the reverification rule was corrected and every data
file and result regenerated (§1d); floors and a leakage harness measured; no
model row is comparable to them; the text-channel model claim has no
headroom; with the field dump removed, an OCR engine and the rules score
nearly as high as the text-channel ceiling on these rendered pages (§1d);
field reading on real scanned forms that are not I-9s is measured with an
OCR rule and one small vision-language model against text-only and
wrong-page controls (§1e)._

## Claims-table qualifiers

The README claims rows are deliberately short. This generated block carries
their qualifiers, secondary measurements and scope limits, keyed by the final
claims-row number.

<!-- claims-qualifiers:begin -->
4. the benchmark is not template-disjoint
5. the benchmark is solvable without a model or the image
7. no learned arm can beat it on the text channel
9. it memorises the generator's literals; a template-disjoint split does not catch that
10. it scored 1.000 before the scorer fix recorded in `docs/DECISIONS.md`
11. six seed pairs of one generator, not six benchmarks
12. the mutation is one hand-written rewrite, not a held-out distribution
15. the ceiling is a property of the text channel plus a parser, not of that regex
17. the earlier labels were wrong for the domain
18. same author, same reading; a differential test, not an independent label source
19. legacy coarse type/severity-set scorer and legacy oracle — randomising values removes the lookup and literal shortcuts; the prompt still prints the label, so no text-channel row is interpretable
20. legacy coarse type/severity-set scorer and legacy oracle — one OCR engine on clean synthetic renders; not a language or vision model, not real scans
21. the misses are listed in `docs/BENCHMARK.md` §1d
22. given the page image and the field's label; the most frequent training answer for the label, with no image, is the train-prior text-only floor; OCR read at the annotators' answer box scores 0.682 [0.614, 0.747]; real scanned forms and labels this repository did not write; not Form I-9, no legal label, `verify()` is not involved
23. the same model scores 0.000 [0.000, 0.000] shown another form's page (39 fields) and 0.000 [0.000, 0.000] shown a blank page (39 fields); one small model, one prompt, a subsample; whether the model saw these public scans in training is unknown
24. listed in `docs/BENCHMARK.md` §1e
25. minus the OCR rule +0.189 on all answered items (descriptive point difference; the registered OCR contrast is H1 on fresh forms); field reading on public FUNSD scans only; SmolVLM training data are unknown; not Form I-9, no legal label, and `verify()` is not involved
26. H3 is missed/not supported; Donut pre-training exposure is not removed; a bounded same-item comparator row, not a broad KIE ranking or Form I-9 evidence
27. H4 is missed/not supported; the comparator was fine-tuned on FUNSD train and is non-commercial derived evidence; not a broad KIE ranking or Form I-9 evidence
28. fresh positions 21–50 of the seeded order; field reading on public FUNSD scans only, not Form I-9 compliance evidence
29. H3 and H4 remain missed/not supported with their numbers reported in the model rows; completeness/control evidence only; raw completions are opaque replay bytes, not human-reviewed or redacted content
30. count-only pattern scan, not proof of absence or a legal/minimization decision; raw committed answer and completion strings remain available for independent replay
31. boxes and check boxes, no field dump; an open vision-language model (SmolVLM-500M-Instruct, CPU, greedy, zero-shot, one question per field) whose answers are assembled into a form and handed to `verify()`; full frozen readings: task page legacy coarse exact type/severity set 0.000 [0.000, 0.088], severity-weighted recall 0.392 [0.213, 0.576], 1.65 [1.45, 1.85] false positives per page; shown another task's page it scores legacy coarse exact type/severity set 0.025 [0.001, 0.132], severity-weighted recall 0.171 [0.059, 0.292], 1.90 [1.62, 2.15] false positives per page; shown a white page, legacy coarse exact type/severity set 0.000 [0.000, 0.088], severity-weighted recall 0.000 [0.000, 0.000], 0.00 [0.00, 0.00] false positives per page; PASS on every page scores legacy coarse exact type/severity set 0.250 [0.127, 0.412]. On filled boxes its field match is 0.748 [0.720, 0.775] with the task's page and 0.057 [0.040, 0.076] with another's (difference +0.690 [+0.656, +0.724]); on empty boxes 0.293 [0.253, 0.333]; on check-box fields 0.206 [0.125, 0.287]. Legacy coarse exact-set difference, task's page minus another's: -0.025 [-0.075, +0.000], sign-flip p 1.0000; one small model, one prompt per field; generated once after the protocol was pushed — a synthetic I-9-layout specimen, not the USCIS form; labels are the committed pre-round-13 oracle output replayed as `verify_legacy_missing_expiration()`; raw frozen-study rows use the legacy type/severity-set scorer
32. an OCR engine placed by the page's own box coordinates, with check boxes read by ink count; full frozen OCR reading: legacy coarse exact type/severity set 0.967 [0.917, 0.991], severity-weighted recall 1.000 [1.000, 1.000], 0.03 [0.00, 0.06] false positives per page. The printed field values handed to the assembler with no reader score legacy coarse exact type/severity set 1.000; the OCR reader is told where every box is and the model is not, so the difference is not a like-for-like model comparison; generated once after the protocol was pushed — a synthetic I-9-layout specimen, not the USCIS form; labels are the committed pre-round-13 oracle output replayed as `verify_legacy_missing_expiration()`; raw frozen-study rows use the legacy type/severity-set scorer
33. several predictions were of model failure, so this is not a positive model result; listed in `docs/BENCHMARK.md` §1f
34. committed raw records unchanged; missing-expiration fail-closed is a conservative synthetic-benchmark convention, not validated legal correctness; synthetic tasks only, no practitioner or legal validation
35. 8 of 120 committed tasks have a valid List A/B document with no expiration; committed raw records unchanged; missing-expiration fail-closed is a conservative synthetic-benchmark convention, not validated legal correctness; synthetic tasks only, no practitioner or legal validation
36. the correction is additive and does not change the registered prediction outcomes
37. frozen raw reader records unchanged; lower corrected values are disclosed rather than treating malformed evidence as absence
38. exactness now requires the exposed cause; coverage is explicitly lenient
39. same legacy oracle and deterministic arms, corrected scorer only; randomized-domain rows in the frozen study are legacy coarse
40. corrected breakdown: 2 binary_task_proportion, 4 count_rate, 6 weighted_ratio; frozen arm breakdown: 11 binary_task_proportion, 4 count_rate, 17 ratio_of_sums, 6 weighted_ratio; no exact Bernoulli interval is assigned to a weighted-ratio, ratio-of-sums, count-rate, or paired-difference estimand; committed raw records and frozen artifacts are unchanged; a degenerate bootstrap boundary is a resampling degeneracy, not proof of zero error; exact intervals are only for separately named binary audit events or copied binary proportions; clustering/post-hoc caveats apply; synthetic tasks only, no practitioner or legal validation
41. a replication of published work, not a new finding; differs
42. not held out; inherited ordering limitation; reviewer minutes are not measured
43. not held out; inherited ordering limitation; reviewer minutes are not measured
44. not held out; inherited ordering limitation; reviewer minutes are not measured
45. not held out; inherited ordering limitation; reviewer minutes are not measured
46. not held out; inherited ordering limitation; reviewer minutes are not measured
47. not held out; inherited ordering limitation; reviewer minutes are not measured
48. not held out; inherited ordering limitation; reviewer minutes are not measured
49. not held out; inherited ordering limitation; reviewer minutes are not measured
50. inherited ordering limitation; not a strongest-ordering pre-registered measurement
51. inherited ordering limitation; not a strongest-ordering pre-registered measurement
52. inherited ordering limitation; not a strongest-ordering pre-registered measurement
53. companion measurement artifact `results/oracle-construct-floor-study.json`; constructed, oracle-labelled synthetic cases; 1 canonical oracle serialization exposes the disclosed strict-envelope-v1 cause collision; no practitioner, legal, real-form, or model evidence
54. registered hypotheses: H1 missed, H2 met, H3 met, H4 not evaluated (no pinned auditor revision); synthetic pages from one generator; the oracle has no practitioner review
55. 22 of 25 registered family predictions met; the predictions were written after two four-page rehearsals on a development seed; five open models, none larger than 8B; the two small readers are in the artifact
56. one registered wording, not a tuned prompt; template OCR stays ahead of each reader; checkbox answers are reused from the frozen question
57. descriptive, outside the tested family; one prompt; unparseable output counts as wrong
58. 17 of 24 registered family predictions met; the predictions were written after every seed-4409 result had been read; both layouts come from one generator and one author; the strict reading is in the artifact beside the tolerant one
59. scan-like pages are rendered pages with rotation, blur, noise and compression; no paper was scanned and no real form was read
60. missing arms are not zero; frontier rows require owner, budget, credential, price, and input-modality evidence
<!-- claims-qualifiers:end -->

## 1. Floors and ceiling (no model)

Golden set, seed 777, n=1000. Scored by `habeas_forge.score`; all seven arms
score identically under the strict and the contract scorer. Generated from
`results/floors-golden-seed777.json` by `python -m habeas_model.baselines
table`; `model/tests/test_claims.py` fails if this block and that file
disagree. Regenerate with `make results`.

<!-- floors:begin -->
| Arm | Needs | Sev-weighted recall | 95% CI, 256 templates | Verdict accuracy | FP / task |
|---|---|---|---|---|---|
| Always PASS | nothing | 0.000 | constant by construction | 0.272 | 0.00 |
| Always FLAG, no violations | nothing | 0.000 | constant by construction | 0.728 | 0.00 |
| Never parses | nothing | 0.000 | constant by construction | 0.000 | 0.00 |
| Flag every type | the taxonomy | 1.000 | constant by construction | 0.728 | 9.07 |
| Train-template lookup (unseen → FLAG) | train split; no rules, no model | 0.862 | [0.819, 0.900] | 1.000 | 0.00 |
| Prompt text → regex → `verify()` | the user turn; no training data, no image | 1.000 | degenerate: same on all 256 templates | 1.000 | 0.00 |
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
  (`results/contamination-seed7-vs-777.json`: 68 template-disjoint tasks,
  0 PASS) and the arm falls back to FLAG.
- **Intervals resample templates, not tasks.** Golden has 256 distinct
  structural templates behind its 1000 tasks. For the lookup arm the 95%
  interval on recall is [0.831, 0.892] resampling tasks and
  [0.819, 0.900] resampling templates (percentile bootstrap, B=2000,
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

Fit: `train.jsonl` (seed 7, 1598 tasks) only. Sets:

- **Dev (val)** — the val split of the same seed-7 pool. 371 of its 402
  tasks share a structural template with train.
- **G0** — golden, unmutated. 932 of 1000 share a template with train.
- **G-disjoint** — the 68 golden tasks whose template is absent from train.
  All 68 are FLAG, so verdict accuracy and FP/task on this set say nothing
  about PASS cases.
- **G-M5** — every golden task with its values rewritten (dates +7 days,
  new names, valid synonyms, new literals for the violating values) and
  relabelled by `verify()`; the run aborts unless every label is unchanged.
  0 of 1000 share a template with train. Text channel only.

Arms: the lookup; the regex arm; **a trained token tree** (one decision
tree per violation type on which tokens occur in the user turn; 242
features, 38 nodes in total, no tuned hyperparameter, numpy only); the same
tree fitted on shuffled train labels; never-parses; the oracle. The last
column is the paired difference in recall against the regex arm, resampling
the same templates for both.

<!-- harness:begin -->
| Arm | Set | Tasks / templates | Sev-weighted recall | 95% CI by template | Verdict accuracy | FP / task | Parse | Recall − regex arm, 95% CI |
|---|---|---|---|---|---|---|---|---|
| Train-template lookup | Dev (val) | 402 / 176 | 0.858 | [0.803, 0.909] | 1.000 | 0.00 | 1.000 | -0.142 [-0.197, -0.091] |
| Train-template lookup | G0 golden | 1000 / 256 | 0.862 | [0.819, 0.900] | 1.000 | 0.00 | 1.000 | -0.138 [-0.181, -0.100] |
| Train-template lookup | G-disjoint | 68 / 55 | 0.000 | degenerate: same on all 55 templates | 1.000 | 0.00 | 1.000 | -1.000 [-1.000, -1.000] |
| Train-template lookup | G-M5 mutated | 1000 / 256 | 0.000 | degenerate: same on all 256 templates | 0.728 | 0.00 | 1.000 | -1.000 [-1.000, -1.000] |
| Token tree, train labels shuffled (control) | Dev (val) | 402 / 176 | 0.009 | [0.001, 0.019] | 0.294 | 0.05 | 1.000 | -0.991 [-0.999, -0.981] |
| Token tree, train labels shuffled (control) | G0 golden | 1000 / 256 | 0.000 | [0.000, 0.001] | 0.304 | 0.05 | 1.000 | -1.000 [-1.000, -0.999] |
| Token tree, train labels shuffled (control) | G-disjoint | 68 / 55 | 0.000 | degenerate: same on all 55 templates | 0.044 | 0.04 | 1.000 | -1.000 [-1.000, -1.000] |
| Token tree, train labels shuffled (control) | G-M5 mutated | 1000 / 256 | 0.000 | degenerate: same on all 256 templates | 0.272 | 0.00 | 1.000 | -1.000 [-1.000, -1.000] |
| Token tree, trained | Dev (val) | 402 / 176 | 1.000 | degenerate: same on all 176 templates | 1.000 | 0.00 | 1.000 | +0.000 [+0.000, +0.000] |
| Token tree, trained | G0 golden | 1000 / 256 | 1.000 | degenerate: same on all 256 templates | 1.000 | 0.00 | 1.000 | +0.000 [+0.000, +0.000] |
| Token tree, trained | G-disjoint | 68 / 55 | 1.000 | degenerate: same on all 55 templates | 1.000 | 0.00 | 1.000 | +0.000 [+0.000, +0.000] |
| Token tree, trained | G-M5 mutated | 1000 / 256 | 0.340 | [0.276, 0.409] | 0.728 | 0.88 | 1.000 | -0.660 [-0.724, -0.591] |
| Prompt text → regex → `verify()` | Dev (val) | 402 / 176 | 1.000 | degenerate: same on all 176 templates | 1.000 | 0.00 | 1.000 | — |
| Prompt text → regex → `verify()` | G0 golden | 1000 / 256 | 1.000 | degenerate: same on all 256 templates | 1.000 | 0.00 | 1.000 | — |
| Prompt text → regex → `verify()` | G-disjoint | 68 / 55 | 1.000 | degenerate: same on all 55 templates | 1.000 | 0.00 | 1.000 | — |
| Prompt text → regex → `verify()` | G-M5 mutated | 1000 / 256 | 1.000 | degenerate: same on all 256 templates | 1.000 | 0.00 | 1.000 | — |
| Never parses | Dev (val) | 402 / 176 | 0.000 | constant by construction | 0.000 | 0.00 | 0.000 | — |
| Never parses | G0 golden | 1000 / 256 | 0.000 | constant by construction | 0.000 | 0.00 | 0.000 | — |
| Never parses | G-disjoint | 68 / 55 | 0.000 | constant by construction | 0.000 | 0.00 | 0.000 | — |
| Never parses | G-M5 mutated | 1000 / 256 | 0.000 | constant by construction | 0.000 | 0.00 | 0.000 | — |
| Oracle (ceiling) | Dev (val) | 402 / 176 | 1.000 | constant by construction | 1.000 | 0.00 | 1.000 | — |
| Oracle (ceiling) | G0 golden | 1000 / 256 | 1.000 | constant by construction | 1.000 | 0.00 | 1.000 | — |
| Oracle (ceiling) | G-disjoint | 68 / 55 | 1.000 | constant by construction | 1.000 | 0.00 | 1.000 | — |
| Oracle (ceiling) | G-M5 mutated | 1000 / 256 | 1.000 | constant by construction | 1.000 | 0.00 | 1.000 | — |
<!-- harness:end -->

What it shows:

- **Nothing learned beats the rules arm, on any set.** The regex arm is
  1.000 everywhere, so the paired difference of every other arm is at most
  zero. A model can tie it. It cannot beat it, because the label is
  `verify()` of fields the prompt prints.
- **A template-disjoint split is not leakage-resistant.** The lookup falls
  from 0.862 to 0.000 on G-disjoint; the trained tree stays at 1.000. Its
  rules are the generator's literals, not the regulation
  (`leakage_harness.learner.rules`): `EDITION_WRONG` is the token
  `2021-10-21`, `REVERIFICATION` is `2026-11-30`, `DATA_INCONSISTENT` is
  `Jr.`, and `TIMELINESS` is the absence of the one clean Section 2 date.
- **The mutation removes that.** On G-M5 the tree is 0.340
  [0.276, 0.409] with 0.88 false positives per task; the regex arm does not
  move. A learned arm that is reported on G0 or G-disjoint alone has not
  been shown to apply a rule.
- **The control is at the floor.** With the one shuffle seed of this table
  the shuffled-label tree scores 0.009 on the dev split and less elsewhere.
  That is one draw. §1c repeats it over 20 shuffle seeds and six seed
  pairs and gives the maximum.
- **What this does not show.** One mutation, written by hand by someone who
  had read the generator. The tree is the cheapest learner, not the best
  one. The 0.340 holds only when the mutation is unseen at fit time, and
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
generator, not five benchmarks. Seed 1009 is not among them; it was
ungenerated when this was measured and was spent on 2026-12-04 (§1f).

<!-- robustness:begin -->
| Pool / eval seed | Rendered | Lookup G0 | Tree G0 | Tree G-disjoint (n) | Tree G-M5 unseen | Tree G-M5 seen | Regex G0 / G-M5 | Control, max of 20: G0 / G-disjoint / G-M5 |
|---|---|---|---|---|---|---|---|---|
| 7/777 | yes | 0.862 | 1.000 | 1.000 (68) | 0.340 | 1.000 | 1.000 / 1.000 | 0.016 / 0.023 / 0.000 |
| 101/1101 | no | 0.863 | 1.000 | 1.000 (71) | 0.291 | 1.000 | 1.000 / 1.000 | 0.015 / 0.031 / 0.000 |
| 102/1102 | no | 0.838 | 1.000 | 1.000 (81) | 0.312 | 1.000 | 1.000 / 1.000 | 0.017 / 0.033 / 0.004 |
| 103/1103 | no | 0.827 | 1.000 | 1.000 (89) | 0.315 | 1.000 | 1.000 / 1.000 | 0.015 / 0.028 / 0.000 |
| 104/1104 | no | 0.873 | 1.000 | 1.000 (70) | 0.327 | 1.000 | 1.000 / 1.000 | 0.014 / 0.018 / 0.007 |
| 105/1105 | no | 0.866 | 0.986 | 0.970 (69) | 0.321 | 1.000 | 1.000 / 1.000 | 0.015 / 0.029 / 0.003 |

| Mutation part (committed pair) | Forms changed | Tree, part alone | Tree, all but this part |
|---|---|---|---|
| dates | 1000 | 1.000 | 0.340 |
| literals | 520 | 0.499 | 0.841 |
| names | 1000 | 1.000 | 0.340 |
| synonyms | 1000 | 0.841 | 0.499 |

| Class (tree, committed pair) | Expected G0 | Recall G0 | Precision G0 | Recall G-M5 | Bonferroni interval | Precision G-M5 |
|---|---|---|---|---|---|---|
| CATEGORY_MISMATCH | 108 | 1.000 | 1.000 | 0.000 | [0.000, 0.000] | — |
| COMBINATION_INVALID | 95 | 1.000 | 1.000 | 0.000 | [0.000, 0.000] | — |
| DATA_INCONSISTENT | 88 | 1.000 | 1.000 | 0.000 | [0.000, 0.000] | — |
| DOC_EXPIRED | 98 | 1.000 | 1.000 | 0.000 | [0.000, 0.000] | — |
| DOC_INVALID | 24 | 1.000 | 1.000 | 0.000 | [0.000, 0.000] | — |
| EDITION_WRONG | 108 | 1.000 | 1.000 | 0.000 | [0.000, 0.000] | — |
| FIELD_INCOMPLETE | 94 | 1.000 | 1.000 | 1.000 | [1.000, 1.000] | 1.000 |
| REMOTE_EXAM_INVALID | 110 | 1.000 | 1.000 | 1.000 | [1.000, 1.000] | 1.000 |
| REVERIFICATION | 87 | 1.000 | 1.000 | 0.000 | [0.000, 0.000] | — |
| TIMELINESS | 117 | 1.000 | 1.000 | 1.000 | [1.000, 1.000] | 0.117 |

| Prompt rewrite | Regex → `verify()` recall (parse) | Tolerant parser | Token tree recall (FP / task) |
|---|---|---|---|
| key_rename | 0.000 (0.000) | 1.000 | 1.000 (0.00) |
| line_order | 1.000 (1.000) | 1.000 | 0.919 (0.00) |
| lower_case | 0.000 (0.000) | 1.000 | 0.689 (0.07) |
| separator | 0.000 (0.000) | 1.000 | 0.873 (0.07) |
| unchanged | 1.000 (1.000) | 1.000 | 1.000 (0.00) |
| us_dates | 0.000 (0.000) | 1.000 | 0.505 (0.88) |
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
`habeas_model.claims --write`. They are frozen legacy-coarse
`(type,severity)` set rows under the legacy missing-expiration oracle, not
the corrected primary scorer. The additive randomized-domain correction is
`results/r0-instance-corrected-analysis.json` and is tabled immediately
after the frozen study.

<!-- domain-image:begin -->
| File | Tasks | REVERIFICATION labels | On `authorized` | On any other category |
|---|---|---|---|---|
| `golden.jsonl` | 1000 | 87 | 87 | 0 |
| `r-train.jsonl` | 1592 | 163 | 163 | 0 |
| `r-val.jsonl` | 408 | 42 | 42 | 0 |
| `r0-seed2777.jsonl` | 1000 | 90 | 90 | 0 |
| `train.jsonl` | 1598 | 160 | 160 | 0 |
| `val.jsonl` | 402 | 40 | 40 | 0 |

| Second checker against `verify()` | Forms | Labels raised | Forms disagreeing |
|---|---|---|---|
| every generated form above | 6000 | 5815 | 0 |
| fuzz, seed 0 | 20000 | 65397 | 0 |

| Arm, text channel — legacy coarse scorer/oracle | Set | Legacy coarse sev-weighted recall | 95% CI by template | Verdict accuracy (exact 95%) | FP / task |
|---|---|---|---|---|---|
| Always FLAG, no violations | R0 (randomised) | 0.000 | [0.000, 0.000] | 0.738 [0.710, 0.765] | 0.00 |
| Flag every type | R0 (randomised) | 1.000 | [1.000, 1.000] | 0.738 [0.710, 0.765] | 9.04 |
| Train-template lookup | golden (fixed) | 0.862 | [0.819, 0.900] | 1.000 [0.996, 1.000] | 0.00 |
| Train-template lookup | R0 (randomised) | 0.000 | [0.000, 0.000] | 0.738 [0.710, 0.765] | 0.00 |
| Literal heuristic (fixed-domain substrings) | golden (fixed) | 1.000 | [1.000, 1.000] | 1.000 [0.996, 1.000] | 0.00 |
| Literal heuristic (fixed-domain substrings) | R0 (randomised) | 0.419 | [0.388, 0.451] | 0.675 [0.645, 0.704] | 0.51 |
| Token tree, fitted on fixed-domain train | golden (fixed) | 1.000 | [1.000, 1.000] | 1.000 [0.996, 1.000] | 0.00 |
| Token tree, fitted on fixed-domain train | R0 (randomised) | 0.372 | [0.343, 0.403] | 0.740 [0.712, 0.767] | 0.89 |
| Token tree, fitted on randomised train | R0 (randomised) | 0.589 | [0.555, 0.621] | 0.750 [0.722, 0.777] | 0.01 |
| Prompt text → regex → `verify()` | R0 (randomised) | 1.000 | [1.000, 1.000] | 1.000 [0.996, 1.000] | 0.00 |

Shuffled-label control on R0 under the legacy coarse scorer, 20 seeds: mean 0.007, max 0.012.

| Class (tree fitted on randomised train, R0) | Expected | Recall | Exact interval, Bonferroni | Precision |
|---|---|---|---|---|
| CATEGORY_MISMATCH | 103 | 0.748 | [0.611, 0.856] | 1.000 |
| COMBINATION_INVALID | 127 | 1.000 | [0.954, 1.000] | 1.000 |
| DATA_INCONSISTENT | 87 | 0.287 | [0.163, 0.440] | 1.000 |
| DOC_EXPIRED | 103 | 0.000 | [0.000, 0.057] | 0.000 |
| DOC_INVALID | 32 | 0.688 | [0.426, 0.884] | 1.000 |
| EDITION_WRONG | 102 | 1.000 | [0.943, 1.000] | 1.000 |
| FIELD_INCOMPLETE | 92 | 1.000 | [0.937, 1.000] | 1.000 |
| REMOTE_EXAM_INVALID | 112 | 1.000 | [0.948, 1.000] | 1.000 |
| REVERIFICATION | 90 | 0.000 | [0.000, 0.064] | — |
| TIMELINESS | 110 | 0.018 | [0.001, 0.089] | 0.500 |

| Arm, image only — legacy coarse scorer/oracle | Set (n / templates) | Legacy coarse sev-weighted recall | 95% CI by template | Verdict accuracy (exact 95%) | FP / task | Parse (exact 95%) | Every type right |
|---|---|---|---|---|---|---|---|
| Always FLAG, no violations | golden (fixed) (400 / 153) | 0.000 | [0.000, 0.000] | 0.735 [0.689, 0.778] | 0.00 | 1.000 [0.991, 1.000] | 0.265 |
| Flag every type | golden (fixed) (400 / 153) | 1.000 | [1.000, 1.000] | 0.735 [0.689, 0.778] | 9.07 | 1.000 [0.991, 1.000] | 0.000 |
| OCR → page parser → `verify()` | golden (fixed) (400 / 153) | 0.977 | [0.952, 0.996] | 0.990 [0.975, 0.997] | 0.01 | 0.990 [0.975, 0.997] | 0.978 |
| (text channel, same tasks) regex → `verify()` | golden (fixed) (400 / 153) | 1.000 | [1.000, 1.000] | 1.000 [0.991, 1.000] | 0.00 | 1.000 [0.991, 1.000] | 1.000 |
| Always FLAG, no violations | R0 (randomised) (400 / 400) | 0.000 | [0.000, 0.000] | 0.738 [0.691, 0.780] | 0.00 | 1.000 [0.991, 1.000] | 0.263 |
| Flag every type | R0 (randomised) (400 / 400) | 1.000 | [1.000, 1.000] | 0.738 [0.691, 0.780] | 9.03 | 1.000 [0.991, 1.000] | 0.000 |
| OCR → page parser → `verify()` | R0 (randomised) (400 / 400) | 0.986 | [0.971, 0.997] | 0.983 [0.964, 0.993] | 0.04 | 0.993 [0.978, 0.998] | 0.945 |
| (text channel, same tasks) regex → `verify()` | R0 (randomised) (400 / 400) | 1.000 | [1.000, 1.000] | 1.000 [0.991, 1.000] | 0.00 | 1.000 [0.991, 1.000] | 1.000 |

| OCR arm by render-noise tercile | Set | Noise | Tasks | Recall | 95% CI by template | Parse (exact 95%) | FP / task |
|---|---|---|---|---|---|---|---|
| high | golden (fixed) | 0.40–0.60 | 133 | 0.929 | [0.860, 0.986] | 0.970 [0.925, 0.992] | 0.03 |
| low | golden (fixed) | 0.00–0.20 | 133 | 1.000 | [1.000, 1.000] | 1.000 [0.973, 1.000] | 0.00 |
| mid | golden (fixed) | 0.20–0.40 | 134 | 1.000 | [1.000, 1.000] | 1.000 [0.973, 1.000] | 0.00 |
| high | R0 (randomised) | 0.41–0.60 | 133 | 0.958 | [0.915, 0.990] | 0.977 [0.935, 0.995] | 0.10 |
| low | R0 (randomised) | 0.00–0.19 | 133 | 1.000 | [1.000, 1.000] | 1.000 [0.973, 1.000] | 0.01 |
| mid | R0 (randomised) | 0.20–0.41 | 134 | 1.000 | [1.000, 1.000] | 1.000 [0.973, 1.000] | 0.03 |

| OCR arm, pages | Set | Unparsed | Every field right | Most often wrong (pages) |
|---|---|---|---|---|
| parsed against the rendered form | golden (fixed) | 4 | 391 | documents 1, everify_enrolled 1, name_section1 1, name_section2 2 |
| parsed against the rendered form | R0 (randomised) | 3 | 368 | documents 9, everify_enrolled 1, habeasation_category 3, name_section1 11 |

| OCR engine word recall | Pages | Words | Found | Recall |
|---|---|---|---|---|
| habeas rendered pages, golden (fixed) | 400 | 19045 | 19039 | 1.000 |
| habeas rendered pages, R0 (randomised) | 400 | 19378 | 19334 | 0.998 |
| FUNSD test scans (real scanned forms; no I-9, no label) | 50 | 7967 | 6956 | 0.873 |
<!-- domain-image:end -->

How to read it:

- **Terminology.** `habeasation_category` in the OCR table above is the
  serialized schema field name, quoted exactly as the measured artifact
  records it; it is not the legal term. Form I-9 Section 1 is the employee
  **attestation** under penalty of perjury, and prose elsewhere in the
  repository uses "attestation". The legacy field name is retained for
  byte-for-byte compatibility with the frozen evidence chain (see the note
  on `FormI9.habeasation_category` in `forge/src/habeas_forge/schema.py`).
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
  over the raw dict with its own date arithmetic. The corrected default
  comparison now includes `(type,severity,cause)` instance multiplicity;
  the frozen artifact rows in this section are explicitly legacy type-set
  replay. Zero disagreements means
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
| # | Quantity | Predicted | Observed | Met |
|---|---|---|---|---|
| 1 | REVERIFICATION labels on a non-authorized category, all files | 0 | 0 | yes |
| 2 | second checker vs verify(), forms disagreeing (generated + fuzz) | 0 | 0 | yes |
| 3 | regex -> verify(), text channel, R0 recall | 1.000 | 1.000 | yes |
| 4 | train-template lookup, R0 recall | <= 0.05 | 0.000 | yes |
| 5 | literal heuristic, golden recall | >= 0.99 | 1.000 | yes |
| 6 | literal heuristic, R0 recall | <= 0.50 | 0.419 | yes |
| 7 | token tree fitted on fixed-domain train, R0 recall | <= 0.40 | 0.372 | yes |
| 8 | token tree fitted on randomised train, R0 recall | in [0.30, 0.75] | 0.589 | yes |
| 9 | that tree, class recall on DOC_EXPIRED, TIMELINESS, REVERIFICATION | each <= 0.50 | DOC_EXPIRED 0.000; REVERIFICATION 0.000; TIMELINESS 0.018 | yes |
| 10 | that tree, class recall on FIELD_INCOMPLETE, REMOTE_EXAM_INVALID | each >= 0.90 | FIELD_INCOMPLETE 1.000; REMOTE_EXAM_INVALID 1.000 | yes |
| 11 | shuffled-label control on R0, max of 20 seeds | <= 0.10 | 0.012 | yes |
| 12 | OCR -> parser -> verify(), image only, golden-400 recall | in [0.50, 0.97] | 0.977 | **no** |
| 13 | same, R0-400 recall | in [0.40, 0.97] | 0.986 | **no** |
| 14 | same, both sets: recall in the top noise tercile below the bottom tercile | yes | R0 0.958/1.000; golden 0.929/1.000 | yes |
| 15 | same, both sets: verdict accuracy above always-FLAG | yes | R0 0.738/0.983; golden 0.735/0.990 | yes |
| 16 | same, both sets: false positives per task | >= 0.05 | R0 0.045; golden 0.010 | **no** |
<!-- domain-image-predictions:end -->

What this does not show: that the oracle matches an employment lawyer's
reading (no qualified reviewer labelled anything); anything about real
forms, handwriting or scans; any vision-language model; a held-out test
(seed 1009 was not generated for this section; §1f spent it later. R0 was drawn after its generator was
written by the same author).

## 1e. F-KV: field reading on real scanned forms (FUNSD)

Protocol and twelve predictions: `docs/DECISIONS.md`, 2026-12-03, "Real
scanned forms", committed (`b573c18`) before the FUNSD test split was read.
Corpus, licence, item rules and limits: `docs/FUNSD.md`. Artifact:
`results/funsd-kv-study.json` (`make funsd-study` writes it, `make
funsd-check` fetches the corpus, rescores the committed predictions and
diffs). The tables are generated from that file by `habeas_model.claims
--write`.

This section is not comparable to any other section of this report. The
pages are real scans, the gold is FUNSD's human annotation, the reader gets
the image and a field label, and the score is string similarity to the
annotated value. No I-9 rule, no `verify()` and no violation label is
involved.

<!-- funsd-kv:begin -->
| FUNSD test split | Count |
|---|---|
| forms | 50 |
| `question` entities | 1077 |
| excluded gold empty text | 9 |
| excluded gold long text | 66 |
| excluded label repeated on page | 187 |
| excluded label too short | 77 |
| excluded linked to non answer only | 127 |
| excluded several answers | 45 |
| answered items (scored) | 317 |
| unlinked labels (false-fill rate only) | 249 |

| Arm, all answered test items | Items | Forms | ANLS | 95% CI by form | Exact match | 95% CI by form | False-fill on unlinked |
|---|---|---|---|---|---|---|---|
| Always empty (no reader) | 317 | 45 | 0.000 | [0.000, 0.000] | 0.000 | [0.000, 0.000] | 0.000 [0.000, 0.000] |
| RapidOCR at the gold answer box (diagnostic, not a reader) | 317 | 45 | 0.682 | [0.614, 0.747] | 0.574 | [0.506, 0.638] | — |
| RapidOCR + fixed layout rule (image only) | 317 | 45 | 0.568 | [0.485, 0.650] | 0.508 | [0.427, 0.587] | 0.546 [0.431, 0.647] |
| Train prior, label text only (no image) | 317 | 45 | 0.076 | [0.037, 0.116] | 0.057 | [0.025, 0.091] | 0.996 [0.984, 1.000] |

| Arm, the 98 items of 17 forms the model answered (98 of 98 registered rows recorded, complete) | ANLS | 95% CI by form | Exact match | Model minus arm, ANLS | 95% CI by form |
|---|---|---|---|---|---|
| SmolVLM-500M-Instruct, shown the page | 0.743 | [0.622, 0.850] | 0.673 | — | — |
| Always empty (no reader) | 0.000 | [0.000, 0.000] | 0.000 | +0.743 | [0.622, 0.850] |
| RapidOCR at the gold answer box (diagnostic, not a reader) | 0.692 | [0.567, 0.836] | 0.561 | +0.051 | [-0.120, 0.212] |
| RapidOCR + fixed layout rule (image only) | 0.531 | [0.412, 0.659] | 0.449 | +0.212 | [0.025, 0.384] |
| Train prior, label text only (no image) | 0.088 | [0.010, 0.178] | 0.071 | +0.655 | [0.455, 0.828] |

| Control on the model | Items | Forms | ANLS | 95% CI by form | Shown the page, same items | Page minus control | 95% CI by form |
|---|---|---|---|---|---|---|---|
| SmolVLM-500M-Instruct, shown another test form's page | 39 | 7 | 0.000 | [0.000, 0.000] | 0.606 | +0.606 | [0.460, 0.780] |
| SmolVLM-500M-Instruct, shown a blank page | 39 | 7 | 0.000 | [0.000, 0.000] | 0.606 | +0.606 | [0.460, 0.780] |
<!-- funsd-kv:end -->

Predictions, as committed before the run, and the verdict on each (computed
by `habeas_model.funsd_protocol`, not typed):

<!-- funsd-kv-predictions:begin -->
| # | Quantity | Predicted | Observed | Verdict |
|---|---|---|---|---|
| 1 | train-prior text-only floor, ANLS on every answered test item | <= 0.15 | 0.076 | met |
| 2 | OCR + layout rule, ANLS on every answered test item | in [0.50, 0.72] | 0.568 | met |
| 3 | OCR read at the gold answer box (diagnostic), ANLS | in [0.65, 0.85] | 0.682 | met |
| 4 | OCR + layout rule minus train prior, paired by form | 95% interval above 0 | [0.413, 0.576] | met |
| 5 | OCR + layout rule, false-fill rate on unlinked labels | in [0.40, 0.75] | 0.546 | met |
| 6 | SmolVLM-500M, image condition, ANLS on its registered items | in [0.60, 0.92] | 0.743 | met |
| 7 | SmolVLM-500M minus train prior, same items, paired by form | 95% interval above 0 | [0.455, 0.828] | met |
| 8 | SmolVLM-500M minus OCR + layout rule, same items | difference > 0 | 0.212 | met |
| 9 | SmolVLM-500M shown another form's page, ANLS | <= 0.15 | 0.000 | met |
| 10 | SmolVLM-500M shown a blank page, ANLS | <= 0.10 | 0.000 | met |
| 11 | SmolVLM-500M image minus each control, same items, paired by form | both 95% intervals above 0 | [0.460, 0.780]; [0.460, 0.780] | met |
| 12 | all three SmolVLM-500M records hold every registered row | yes | yes; yes; yes | met |
<!-- funsd-kv-predictions:end -->

How to read it. The label text alone gives almost nothing, and the model
scores zero on every control item when the page is swapped or blanked, so
its answers depend on the page. Its margin over the OCR rule is positive
with an interval whose lower end is close to zero, on the forms of a
registered subsample; against OCR read at the gold answer box the interval
includes zero. All twelve predictions were met, with no multiplicity
correction and with bands set from the training split. The result entry in
`docs/DECISIONS.md` lists the recording irregularities and the observed
cost.

What this does not show: anything about Form I-9, the oracle, or a
practitioner's reading; that the model would do as well on forms it cannot
have seen in training; that the OCR rule is the best OCR pipeline; or
performance on fields with several values, long values or repeated labels,
which the item rules exclude.

### F-KV 2.0: registered full-split extension

Protocol, power arithmetic and predictions: `docs/DECISIONS.md`,
2026-12-10, "F-KV 2.0 — protocol and predictions, written before the run";
the corrected result entry is dated 2026-12-11. Artifact:
`results/funsd-kv2-study.json`; `make fkv2-check` rescores the committed
records and diffs the aggregate artifact. This table is generated from that
file by `habeas_model.claims --write`. It is field reading on public FUNSD
scans, not an I-9 compliance result; missed predictions stay in the table.

<!-- funsd-kv2:begin -->
| Arm, all answered test items | Items | Forms | ANLS | 95% CI by form | Exact match | 95% CI by form | False-fill on unlinked |
|---|---|---|---|---|---|---|---|
| Always empty (no reader) | 317 | 45 | 0.000 | [0.000, 0.000] | 0.000 | [0.000, 0.000] | 0.000 [0.000, 0.000] |
| Train-prior text-only floor (no image) | 317 | 45 | 0.076 | [0.037, 0.116] | 0.057 | [0.025, 0.091] | 0.996 [0.984, 1.000] |
| RapidOCR + fixed layout rule | 317 | 45 | 0.568 | [0.485, 0.650] | 0.508 | [0.427, 0.587] | 0.546 [0.431, 0.647] |
| RapidOCR at the gold answer box (diagnostic, not a reader) | 317 | 45 | 0.682 | [0.614, 0.747] | 0.574 | [0.506, 0.638] | — |
| SmolVLM-500M | 317 | 45 | 0.756 | [0.701, 0.813] | 0.691 | [0.631, 0.754] | — |
| Donut-DocVQA | 317 | 45 | 0.499 | [0.424, 0.582] | 0.461 | [0.391, 0.547] | — |
| LayoutLMv3-FUNSD plus the fixed layout rule | 317 | 45 | 0.530 | [0.453, 0.607] | 0.473 | [0.399, 0.547] | — |

| Registered contrast | Items | Forms | Difference, ANLS | 95% CI by form | sign-flip p | Holm p | Verdict |
|---|---|---|---|---|---|---|---|
| H1: SmolVLM minus OCR rule, fresh forms | 219 | 28 | +0.179 | [0.103, 0.268] | 0.0003 | — | met |
| H2: smolvlm500m minus train_prior_text_only | 317 | 45 | +0.680 | [0.612, 0.750] | 0.0001 | 0.0004 | met |
| H3: donut_docvqa minus ocr_layout | 317 | 45 | -0.069 | [-0.156, 0.034] | 0.2159 | 0.2159 | **missed** |
| H4: layoutlmv3_funsd_rule minus ocr_layout | 317 | 45 | -0.037 | [-0.078, 0.008] | 0.1007 | 0.2014 | **missed** |
| H5: smolvlm500m minus donut_docvqa | 317 | 45 | +0.258 | [0.183, 0.333] | 0.0001 | 0.0004 | met |

| Image-model control | Items | Forms | ANLS | 95% CI by form | Complete |
|---|---|---|---|---|---|
| SmolVLM-500M, shown another form's page | 39 | 7 | 0.000 | [0.000, 0.000] | true |
| SmolVLM-500M, shown a blank page | 39 | 7 | 0.000 | [0.000, 0.000] | true |
| Donut-DocVQA, shown another form's page | 39 | 7 | 0.000 | [0.000, 0.000] | true |
| Donut-DocVQA, shown a blank page | 39 | 7 | 0.000 | [0.000, 0.000] | true |

| Descriptive check | Result |
|---|---|
| SmolVLM completions byte-identical to the committed earlier record on shared items | 98 of 98 |
| ANLS on forms replicated in train (descriptive only) | Donut-DocVQA 0.821 [0.750, 0.964] on 6 items across 2 forms; LayoutLMv3-FUNSD plus the fixed layout rule 0.167 [0.000, 0.250] on 6 items across 2 forms; SmolVLM-500M 0.821 [0.750, 0.964] on 6 items across 2 forms |
| ANLS on forms not replicated in train (descriptive only) | Donut-DocVQA 0.492 [0.409, 0.581] on 311 items across 43 forms; LayoutLMv3-FUNSD plus the fixed layout rule 0.537 [0.463, 0.620] on 311 items across 43 forms; SmolVLM-500M 0.755 [0.699, 0.812] on 311 items across 43 forms |

| Training-exposure caveat carried with the rows |
|---|
| Donut's pre-training corpus is IIT-CDIP; FUNSD test pages may have been seen. |
| LayoutLMv3-FUNSD was fine-tuned on FUNSD train, and some test forms repeat train templates. |
| SmolVLM's training data is not known. |
<!-- funsd-kv2:end -->

## 1f. I9-IMG: readers of an I-9-layout page, scored through `verify()`

Protocol and six predictions: `docs/DECISIONS.md`, 2026-12-04, committed
and pushed (`f2af0c6`) before seed 1009 was generated. This is the one
held-out measurement in this file: seed 1009 was reserved on 2026-12-01
and generated once, for this table. What the page is and is not:
`docs/I9-IMAGE.md`. Everything comes from `results/i9-image-study.json`;
`make i9-image-check` re-renders the 120 pages against their committed
sha256, rescores the committed OCR tokens and model completions, and calls
no model.

Each reader gets the page image only. Its answers are assembled into a
`FormI9`, the legacy missing-expiration oracle runs on that form, and the
legacy coarse type/severity-set scorer compares the result with the frozen
oracle output. "Exact violation set" was the registered primary measure of
this historical frozen study; it is not the current corrected primary
scorer. Corrected cause-aware instance-multiset results are additive below,
and exactness requires the exposed cause. A page whose required dates could not be read has
no prediction and is a miss everywhere.

<!-- i9-image:begin -->
Seed 1009, 120 tasks, domain `v2`; 85 FLAG. Model pages: the first 40 (30 FLAG). 95% percentile bootstrap intervals, 2000 resamples of tasks, except exact-proportion cells displayed with exact Clopper-Pearson intervals. Frozen historical replay: legacy missing-expiration oracle and legacy coarse type/severity-set scorer (corrected primary results are reported separately in the round-13 additive analysis).

| Reader | Pages | Legacy coarse exact type/severity set | Severity-weighted recall | False positives per page | Verdict accuracy | Pages parsed |
|---|---|---|---|---|---|---|
| `fields(form)` through `assemble` (no reader) | 120 | 1.000 [0.970, 1.000] | 1.000 [1.000, 1.000] | 0.00 [0.00, 0.00] | 1.000 [1.000, 1.000] | 1.000 |
| RapidOCR tokens + the page's box coordinates | 120 | 0.967 [0.917, 0.991] | 1.000 [1.000, 1.000] | 0.03 [0.00, 0.06] | 0.983 [0.958, 1.000] | 0.992 |
| PASS on every page | 120 | 0.292 [0.212, 0.382] | 0.000 [0.000, 0.000] | 0.00 [0.00, 0.00] | 0.292 [0.217, 0.375] | 1.000 |
| RapidOCR tokens + box coordinates, the model's pages | 40 | 0.925 [0.796, 0.984] | 1.000 [1.000, 1.000] | 0.05 [0.00, 0.12] | 0.975 [0.925, 1.000] | 0.975 |
| PASS on every page, the model's pages | 40 | 0.250 [0.127, 0.412] | 0.000 [0.000, 0.000] | 0.00 [0.00, 0.00] | 0.250 [0.125, 0.375] | 1.000 |
| SmolVLM-500M, the task's page | 40 | 0.000 [0.000, 0.088] | 0.392 [0.213, 0.576] | 1.65 [1.45, 1.85] | 0.725 [0.575, 0.850] | 1.000 |
| SmolVLM-500M, another task's page | 40 | 0.025 [0.001, 0.132] | 0.171 [0.059, 0.292] | 1.90 [1.62, 2.15] | 0.725 [0.575, 0.850] | 1.000 |
| SmolVLM-500M, a white page | 40 | 0.000 [0.000, 0.088] | 0.000 [0.000, 0.000] | 0.00 [0.00, 0.00] | 0.000 [0.000, 0.000] | 0.000 |

| Reader | Pages | Field match, all 24 | Filled boxes | Empty boxes | Check-box fields |
|---|---|---|---|---|---|
| RapidOCR tokens + the page's box coordinates | 120 | 0.992 [0.988, 0.996] | 0.987 [0.981, 0.993] | 1.000 [1.000, 1.000] | 1.000 [1.000, 1.000] |
| RapidOCR tokens + box coordinates, the model's pages | 40 | 0.995 [0.991, 0.999] | 0.991 [0.984, 0.998] | 1.000 [1.000, 1.000] | 1.000 [1.000, 1.000] |
| SmolVLM-500M, the task's page | 40 | 0.551 [0.528, 0.573] | 0.748 [0.720, 0.775] | 0.293 [0.253, 0.333] | 0.206 [0.125, 0.287] |
| SmolVLM-500M, another task's page | 40 | 0.129 [0.106, 0.154] | 0.057 [0.040, 0.076] | 0.280 [0.238, 0.320] | 0.175 [0.100, 0.256] |
| SmolVLM-500M, a white page | 40 | 0.087 [0.077, 0.098] | 0.000 [0.000, 0.000] | 0.169 [0.156, 0.182] | 0.287 [0.231, 0.344] |

| Contrast (same pages) | Measure | Difference | 95% interval | Sign-flip p |
|---|---|---|---|---|
| model: task's page minus another's | legacy coarse exact type/severity set | -0.025 | [-0.075, +0.000] | 1.0000 |
| model: task's page minus another's | severity weighted recall | +0.220 | [+0.043, +0.401] | 0.0336 |
| model: task's page minus another's | false positives per task | -0.250 | [-0.575, +0.075] | 0.1763 |
| model: task's page minus another's | field match filled | +0.690 | [+0.656, +0.724] | 0.0001 |
| model: task's page minus another's | field match marks | +0.031 | [-0.044, +0.106] | 0.5278 |
| model: task's page minus white page | legacy coarse exact type/severity set | +0.000 | degenerate paired bootstrap [+0.000, +0.000] | 1.0000 |
| model: task's page minus white page | severity weighted recall | +0.392 | [+0.213, +0.576] | 0.0002 |
| model: task's page minus white page | false positives per task | +1.650 | [+1.450, +1.850] | 0.0001 |
| model: task's page minus white page | field match filled | +0.748 | [+0.720, +0.775] | 0.0001 |
| model: task's page minus white page | field match marks | -0.081 | [-0.188, +0.025] | 0.1836 |
| model minus PASS on every page | legacy coarse exact type/severity set | -0.250 | [-0.375, -0.125] | 0.0023 |
| model minus PASS on every page | severity weighted recall | +0.392 | [+0.213, +0.576] | 0.0002 |
| model minus PASS on every page | false positives per task | +1.650 | [+1.450, +1.850] | 0.0001 |
| OCR template minus model | legacy coarse exact type/severity set | +0.925 | [+0.825, +1.000] | 0.0001 |
| OCR template minus model | severity weighted recall | +0.608 | [+0.424, +0.787] | 0.0001 |
| OCR template minus model | false positives per task | -1.600 | [-1.850, -1.375] | 0.0001 |
| OCR template minus model | field match filled | +0.243 | [+0.216, +0.272] | 0.0001 |
| OCR template minus model | field match marks | +0.794 | [+0.713, +0.875] | 0.0001 |
<!-- i9-image:end -->

<!-- corrected-analysis:begin -->
Round-13 additive corrected analysis (`results/i9-image-corrected-analysis.json`). Rows use the corrected fail-closed oracle (a conservative synthetic-benchmark convention, not validated legal correctness) and cause-aware instance-multiset scorer; the unit is the task. Exact instance-multiset intervals are Clopper-Pearson boundary intervals (independent-trial intervals shown for boundary communication; tasks can cluster).

| Measure | Corrected value |
|---|---|
| Held-out tasks with duplicate `(type,severity)` oracle instances | 6 of 120 |
| Held-out tasks coverable by generic no-cause remote rows, but not exact | 7 of 120 |
| Tasks with a valid List A/B document missing expiration | 8 of 120 |
| Tasks whose verdict changes under fail-closed semantics | 4 of 120 |
| Tasks whose violation type set changes under fail-closed semantics | 7 of 120 |
| Tasks whose instance-multiset oracle label or verdict changes | 8 of 120 |
| Committed reader field sets with strict/legacy assembler difference | 14 of 161 |
| Raw committed optional-date reader evidence classed malformed | 22 of 805 observations |
| SmolVLM parse-rate delta from raw-evidence correction | 0.650 (Δ -0.350) |
| Wrong-page exact instance-multiset delta from raw-evidence correction | 0.000 (Δ -0.025; k 1→0) |
| Dev-rehearsal tasks with duplicate instances (excluded from held-out claims) | 3 of 60 |
| Holm-corrected contrast/metric tests (post hoc) | 36 |

| Corrected reader arm | Pages | Exact instance multiset | Severity-weighted recall | FP/page |
|---|---:|---:|---:|---:|
| `truth_fields` | 120 | 1.000 [0.970, 1.000] | 1.000 | 0.00 |
| `ocr_template` | 120 | 0.967 [0.917, 0.991] | 1.000 | 0.03 |
| `pass_always` | 120 | 0.258 [0.183, 0.346] | 0.000 | 0.00 |
| `ocr_template_vlm_pages` | 40 | 0.925 [0.796, 0.984] | 1.000 | 0.05 |
| `pass_always_vlm_pages` | 40 | 0.200 [0.090, 0.356] | 0.000 | 0.00 |
| `vlm` | 40 | 0.000 [0.000, 0.088] | 0.300 | 1.57 |
| `vlm_wrong_page` | 40 | 0.000 [0.000, 0.088] | 0.115 | 1.80 |
| `vlm_blank_page` | 40 | 0.000 [0.000, 0.088] | 0.000 | 0.00 |

| Multiplicity-corrected frozen-primary contrast | Raw sign-flip p | Holm p | Source | Unit |
|---|---:|---:|---|---|
| `ocr_minus_vlm` / legacy coarse exact set | 0.0001 | 0.0036 | `results/i9-image-study.json` | task |
| `vlm_minus_blank_page` / legacy coarse exact set | 1.0000 | 1.0000 | `results/i9-image-study.json` | task |
| `vlm_minus_pass_always` / legacy coarse exact set | 0.0023 | 0.0308 | `results/i9-image-study.json` | task |
| `vlm_minus_wrong_page` / legacy coarse exact set | 1.0000 | 1.0000 | `results/i9-image-study.json` | task |

| Duplicate-scoring task | Cause rows in oracle | Coarse exact if one cause reported | Instance exact if one cause reported |
|---|---|---:|---:|
| `i9-1009-929378335` | remote examination used without E-Verify enrollment; clear copies of remotely examined documents not retained | 1.000 | 0.000 |
| `i9-1009-407999075` | remote examination used without E-Verify enrollment; clear copies of remotely examined documents not retained | 1.000 | 0.000 |
| `i9-1009-759613179` | remote examination used without E-Verify enrollment; clear copies of remotely examined documents not retained | 1.000 | 0.000 |
| `i9-1009-544171262` | remote examination used without E-Verify enrollment; clear copies of remotely examined documents not retained | 1.000 | 0.000 |
| `i9-1009-899639652` | remote examination used without E-Verify enrollment; clear copies of remotely examined documents not retained | 1.000 | 0.000 |
| `i9-1009-240919191` | remote examination used without E-Verify enrollment; clear copies of remotely examined documents not retained | 1.000 | 0.000 |
<!-- corrected-analysis:end -->

<!-- r0-corrected-analysis:begin -->
Round-13 additive R0 corrected-scorer analysis (`results/r0-instance-corrected-analysis.json`). Rows replay the same no-model/text-channel arms and the committed OCR record with the legacy oracle unchanged, changing only the scorer to the cause-aware instance multiset. Legacy coarse recall is shown only as a named comparison. Exact instance-multiset intervals are Clopper-Pearson independent-trial intervals; tasks can cluster.

| Measure | Count |
|---|---:|
| R0 tasks with duplicate `(type,severity)` oracle instances | 30 of 1000 |
| Fixed-domain golden/train/val tasks with duplicate instances | 0 |
| Randomized train/val tasks with duplicate instances | 51 / 18 |
| R0 forms where second checker disagrees on instance/cause multiset | 0 of 1000 |
| R0 tasks with valid List A/B document missing expiration (context) | 75 of 1000 |
| R0 labels that would change under the corrected oracle (context) | 75 of 1000 |

| Arm / R0 replay | Legacy coarse recall | Corrected instance recall | Δ corrected−legacy | Exact instance multiset |
|---|---:|---:|---:|---:|
| Flag every type | 1.000 | 0.961 | -0.039 | 0.000 [0.000, 0.004] |
| Literal heuristic | 0.419 | 0.403 | -0.016 | 0.189 [0.165, 0.215] |
| Token tree, randomized train | 0.589 | 0.566 | -0.023 | 0.470 [0.439, 0.501] |
| Token tree, fixed train | 0.372 | 0.358 | -0.015 | 0.063 [0.049, 0.080] |
| Prompt text → regex → legacy oracle | 1.000 | 1.000 | +0.000 | 1.000 [0.996, 1.000] |
| OCR → parser → legacy oracle, first 400 | 0.986 | 0.983 | -0.003 | 0.945 [0.918, 0.965] |
<!-- r0-corrected-analysis:end -->

The six registered predictions:

<!-- i9-image-predictions:begin -->
| | Registered before seed 1009 was generated | Observed | Held |
|---|---|---|---|
| P1 | The model reads filled boxes off the page it is shown: on boxes whose truth is not empty, field match with the task's page minus field match with another task's page is at least +0.30 and the 95% interval's lower bound is above 0. | +0.690 [+0.656, +0.724] | yes |
| P2 | The model does not report an empty box as empty: field match on boxes whose truth is empty is at most 0.40. | 0.293 | yes |
| P3 | The model does not read check boxes: match on the four mark fields with the task's page minus match with another task's page has a 95% interval that includes 0. | +0.031 [-0.044, +0.106] | yes |
| P4 | Model-read pages do not reach the oracle's verdict: the model arm's exact-set rate is at most 0.25. | 0.000 | yes |
| P5 | The page itself is readable: the OCR template reader's exact-set rate on all 120 pages is at least 0.85. | 0.967 | yes |
| P6 | On the same 40 pages the OCR template reader's exact-set rate exceeds the model arm's by at least 0.50 and the 95% interval's lower bound is above 0. | +0.925 [+0.825, +1.000] | yes |
<!-- i9-image-predictions:end -->

Read the prediction count with the predictions themselves: their exact-set
references are the frozen legacy coarse type/severity-set measure, not the
corrected primary scorer. P4, P5 and P6
predicted the model's audit failure and the OCR comparator's margin, so six
of six holding is not a positive model result. The substantive outcome is
mixed and mostly negative for the model. It reads filled boxes from the
page it is shown (+0.690 over the wrong-page control), but it does not read
empty boxes as empty or check boxes better than the control, and the oracle
therefore flags values the model itself supplied. On exact violation sets
the model is 0.000, does not beat the wrong-page control, and is below PASS
on every page (0.250 on these pages) because a false-positive-free refusal
matches the clean pages. The positive result belongs to the instrument
chain: the layout loses nothing in the truth-fields arm, and a reader given
the template coordinates reaches 0.967 legacy coarse exact-set on all 120 pages
(0.967 corrected exact instance multiset in the additive corrected analysis).

## 2. Model rows — historical, not reproducible, not comparable to §1

Two runs were made. Neither can be regenerated or re-scored from this tree,
neither was scored on G-disjoint or G-M5, and neither has a seed. They are
kept as a record of what was measured, not as evidence about the model. The
bounded F-KV comparator rows in §1e are field-reading evidence on non-I-9
scans; they are not comparators for these historical I-9 audit rows. No
I9-IMG, large-model or frontier-model head-to-head audit outcome exists.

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
   scorer gives recall 0.788 and 0.29 FP/task where the contract scorer
   gives 1.000 and 0.000 (`results/floors-golden-seed777.json`,
   `scorer_probe`). How much of 0.614 is that effect is unknown without the
   predictions.
4. **Below the floors.** Recall 0.614 is under the train-template lookup's
   0.862 (lower interval bound 0.819) and under the 1.000 of prompt text →
   `verify()`. This is a comparison of a constant with an interval, not a
   paired test.
5. **Scored on labels since corrected.** The row was scored before
   2026-12-03, when 55 of the 93 golden `REVERIFICATION` labels sat on
   citizens (§1d). The floors above are on the regenerated labels, so the
   comparison in item 4 is across two label sets as well.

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
seed-7 train/val split; `make bench` prints section 1. Those targets use the
explicitly legacy oracle and legacy with-replacement injection mode because
they reproduce frozen artifacts. New `habeas_forge.cli pilot` runs default to
the corrected exact-combination oracle and distinct without-replacement
injection. A model is scored with `python -m habeas_model.eval_cli` against
`forge/data/golden.jsonl`; its summary carries both scorers and an
`output_hygiene` block; malformed
model output fails closed as an unparsed prediction rather than being repaired.

Contamination: exact-signature overlap train/golden = 0; structural-template
overlap = 932 of 1000 (`results/contamination-seed7-vs-777.json`). Seed 777
is a development set (`docs/DECISIONS.md`, 2026-12-01). Any export or
downstream dataset use inherits that overlap and seed status: legacy labels
are retained only for frozen replay, corrected `verify()` labels are the
current semantics, and neither label family makes the exported rows fresh
held-out or leakage-resistant evidence.
