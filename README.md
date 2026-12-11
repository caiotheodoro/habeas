<h1 align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/assets/mark-dark.svg">
    <img src="docs/assets/mark-light.svg" alt="" width="72" height="72" align="absmiddle">
  </picture>
  &nbsp;habeas
</h1>

<p align="center"><strong>A seeded Form I-9 packet generator, an M-274 / 8 CFR 274a.2 rules oracle and a scorer.</strong><br>
On the text channel a regex plus the oracle scores 1.000 on every evaluation set, and no learned arm can score above it. The fine-tune is unfinished.</p>

<!-- headline:begin -->
**Headline (registered before the run):** on 317 human-annotated fields of the 50 FUNSD test scans, SmolVLM-500M reads ANLS 0.756 [0.701, 0.813] against the text-only floor's 0.076 [0.037, 0.116] (difference +0.680 [0.612, 0.750]); on the 28 forms it had not answered before, its margin over a fixed OCR layout rule is +0.179 [0.103, 0.268] — H1 met. This is field reading on real scans, not an I-9 compliance result.
<!-- headline:end -->

<p align="center">
  <a href="https://github.com/caiotheodoro/habeas/actions/workflows/ci.yml"><img src="https://img.shields.io/github/actions/workflow/status/caiotheodoro/habeas/ci.yml?branch=main&style=flat-square&label=ci&labelColor=111111" alt="ci status"></a>
  <img src="https://img.shields.io/badge/python-3.11-666660?style=flat-square&labelColor=111111" alt="Python 3.11">
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-Apache--2.0-666660?style=flat-square&labelColor=111111" alt="License: Apache-2.0"></a>
</p>

<p align="center"><a href="#what-is-and-is-not-measured"><strong>Measured</strong></a> · <a href="#targets-not-met-seed-777-is-a-development-set">Targets (not met)</a> · <a href="#reproduce">Reproduce</a> · <a href="#scope-and-limits">Limits</a> · <a href="#risks-honest">Risks</a></p>

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/assets/hero-dark.svg">
    <img src="docs/assets/hero-light.svg" alt="Three Form I-9 fields in a row: hire date, document title, expiration date. The expiration date field sits off its corner brackets with a blue edge. A thin rule under the row ends in the words cited to 8 CFR 274a.2." width="880">
  </picture>
</p>

**A seeded Form I-9 packet generator, a deterministic M-274 / 8 CFR 274a.2
rules oracle, and a scorer — plus an unfinished attempt to fine-tune a
multimodal Qwen3.8-27B against them.**

**Current status.** The generator, oracle and scorer are reproducible
and tested. Until 2026-12-03 the oracle's reverification rule was wrong for
the domain: it labelled citizens. It is corrected, and every data file and
result was regenerated. The model claim is not established and, on the
text channel, cannot be: the labels are the oracle applied to fields the
prompt prints, so a regex plus the oracle scores 1.000 on every evaluation
set, including a template-disjoint one, a label-preserving mutated one and
one drawn from randomised value domains, and no learned arm can score above
it. The smallest trained classifier ties it until the generator's literal
values are changed, then falls to 0.340 — on three of ten classes, and only
while the change is unseen at fit time. The regex itself is tied to one
prompt format.

Held-out seed 1009 has now been spent once on the registered I-9-layout
image study (`docs/I9-IMAGE.md`). A small open vision-language model read
filled boxes from the page shown, but its assembled forms reproduced the
oracle's legacy coarse exact type/severity set at 0.000 on its 40 pages, whereas PASS on
every page scored 0.250 on those pages; the model is below that trivial
arm, in part because it emits false-positive violations. The synthetic
layout itself is readable: OCR tokens placed by the page's box coordinates
scored a legacy coarse exact-set rate of 0.967 on 120 pages. Those frozen
rows are not the corrected primary scorer: the corrected cause-aware
instance-multiset analysis is additive (`results/i9-image-corrected-analysis.json`),
and the randomized-domain legacy-scorer correction is separate
(`results/r0-instance-corrected-analysis.json`). The additive construct note
(`docs/EVIDENCE-FIDELITY.md`) names that instance-multiset cell as identity
exactness over `(type,severity,cause)`, not correct audit-report prose; its
narrow field-localization helper is not yet a benchmark row. That is a synthetic
specimen with `verify()` labels, not the USCIS form, a scan or handwriting.
One measurement leaves the generator and the oracle behind: on the public
FUNSD scans, with human-annotated fields as gold and only the page image
and a field label as input, an OCR rule and a small open vision-language
model were scored against text-only and wrong-page controls under a
protocol committed before the test split was read (`docs/FUNSD.md`). That
is evidence about reading fields off real scans. It is not an I-9
result. The zero-shot open-model row recorded on 2026-12-02 was scored
against the old prompt and labels and is kept only under
`results/superseded/`. No frontier model has a row. The one published
fine-tune row cannot be re-scored from this tree; it had no comparator when it
was recorded (`docs/BENCHMARK.md`). Read the claims table below before quoting
anything from this repository.

Form I-9 + presented identity/employment-authorization documents (scans) go
in → a report is meant to come out: every field problem, document
acceptability issue, timeliness violation, and reverification gap, each cited
to the M-274 Handbook / 8 CFR 274a.2. That is the intent. What exists is the
generator, the oracle and the measurements in the table below; no report
produced here has been checked against a real form or by a practitioner.

Fourth of four parallel repos (`specula`, `suture`, `plumb`,
`habeas`) on one shared methodology (`docs/methodology.md`). Independent and
operable in parallel.

## What is and is not measured

<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)" srcset="docs/assets/fig-floors-dark.svg">
    <img src="docs/assets/fig-floors-light.svg" alt="Severity-weighted recall of three arms on golden, its template-disjoint tasks and the mutated set. The regex arm scores 1.000 on all three." width="880">
  </picture>
</p>

Severity-weighted recall of three arms that call no language or vision model, on golden, on its template-disjoint tasks and on the mutated set (`results/floors-golden-seed777.json`). The regex arm scores 1.000 on all three. Regenerate: `python3 scripts/make_readme_figure.py`. The exact rows are in the table below.

Every number in this table is read from a committed file under `results/`.
The synthetic-generator rows are regenerated by `make results` and checked by
`make results-check`; the FUNSD rows by `make funsd-check`, the I9-IMG rows by
`make i9-image-check`, the prior-benchmark-overlap rows by
`make prior-overlap-check`, and the stakes rows by `make stakes-check`.
`model/tests/test_claims.py` checks the generated claims block.

<!-- claims:begin -->
| Claim | Status | Evidence |
|---|---|---|
| The golden set (seed 777) regenerates byte-for-byte: 1000 tasks, 728 FLAG | measured | `results/data-manifest.json` |
| The seed-7 pool of 2000 splits into 1598 train and 402 val tasks | measured | `results/data-manifest.json` |
| Exact-signature overlap between train and golden is 0 | measured | `results/contamination-seed7-vs-777.json` |
| Golden has 256 distinct structural templates; 932 of its 1000 tasks share one with train | measured — the benchmark is not template-disjoint | `results/contamination-seed7-vs-777.json` |
| Parsing the prompt text and calling the repo's own `verify()` scores recall 1.000, verdict accuracy 1.000 | measured — the benchmark is solvable without a model or the image | `results/floors-golden-seed777.json` |
| A lookup table over train templates, with no rules and no model, scores recall 0.862 | measured | `results/floors-golden-seed777.json` |
| On golden, its 68 template-disjoint tasks, and all 1000 tasks under a label-preserving mutation, the same regex arm scores recall 1.000 | measured, post hoc — no learned arm can beat it on the text channel | `results/floors-golden-seed777.json` |
| The lookup scores 0.000 on the template-disjoint and on the mutated set | measured, post hoc | `results/floors-golden-seed777.json` |
| A token decision tree (38 nodes, fitted on 1598 train tasks) scores 1.000 on golden and on the template-disjoint set, and 0.340 on the mutated set | measured, post hoc — it memorises the generator's literals; a template-disjoint split does not catch that | `results/floors-golden-seed777.json` |
| An arm that never emits a parseable answer scores recall 0.000 | measured — it scored 1.000 before the scorer fix recorded in `docs/DECISIONS.md` | `results/floors-golden-seed777.json` |
| Over 6 pool/eval seed pairs (5 of them generated without rendering), the tree scores 0.291 to 0.340 on the mutated set (mean 0.318, sd 0.016), the lookup 0.827 to 0.873 on the unmutated set, and the regex arm 1.000 on every set | measured, post hoc — six seed pairs of one generator, not six benchmarks | `results/robustness-study.json` |
| The tree's fall depends on the mutation being unseen: fitted on mutated train tasks it scores at least 1.000 on the mutated set on every pair | measured, post hoc — the mutation is one hand-written rewrite, not a held-out distribution | `results/robustness-study.json` |
| Changing only the generator's literal values leaves the tree at 0.499; changing only the document-type synonyms leaves it at 0.841; names and dates alone leave it at 1.000. Under the full mutation it has non-zero recall on 3 of 10 classes | measured, post hoc | `results/robustness-study.json` |
| The shuffled-label control, over 20 shuffle seeds and 6 seed pairs, scores at most 0.017 on the unmutated set and at most 0.033 on any set | measured, post hoc | `results/robustness-study.json` |
| The regex arm is tied to one prompt format: under 4 of 5 label-preserving prompt rewrites it parses nothing and scores 0.000; a parser written after seeing the rewrites scores 1.000 on all of them | measured, post hoc — the ceiling is a property of the text channel plus a parser, not of that regex | `results/robustness-study.json` |
| A zero-shot open model on the text channel | **not run** to completion — no row is reported | `docs/DECISIONS.md` |
| After the reverification fix, 0 of 582 REVERIFICATION labels in 6 data files sit on a category other than `authorized`; before it, 55 of 93 golden labels sat on citizens | measured — the earlier labels were wrong for the domain | `results/domain-image-study.json` |
| A second implementation of the rules disagrees with `verify()` on 0 of 6000 generated forms and 0 of 20000 fuzzed forms | measured — same author, same reading; a differential test, not an independent label source | `results/domain-image-study.json` |
| On the randomised value domain (R0, 1000 tasks) the lookup scores 0.000, a literal substring heuristic that scores 1.000 on golden scores 0.419, a token tree fitted on randomised train scores 0.589, and the regex arm still scores 1.000 | measured, post hoc, legacy coarse type/severity-set scorer and legacy oracle — randomising values removes the lookup and literal shortcuts; the prompt still prints the label, so no text-channel row is interpretable | `results/domain-image-study.json` |
| With no field in the prompt, an off-the-shelf OCR engine, a page parser and `verify()` score recall 0.977 [0.952, 0.996] (parse 0.990, 0.01 false positives per task) on the first 400 golden pages and 0.986 [0.971, 0.997] (parse 0.993, 0.04 false positives per task) on the first 400 R0 pages | measured, post hoc, legacy coarse type/severity-set scorer and legacy oracle — one OCR engine on clean synthetic renders; not a language or vision model, not real scans | `results/domain-image-study.json` |
| 13 of the 16 predictions written before that study were met | measured — the misses are listed in `docs/BENCHMARK.md` §1d | `results/domain-image-study.json` |
| On 317 human-annotated fields of the 50 FUNSD test scans, given the page image and the field's label, an OCR engine with one fixed layout rule scores ANLS 0.568 [0.485, 0.650]; the most frequent training answer for the label, with no image, scores 0.076 [0.037, 0.116]; OCR read at the annotators' answer box scores 0.682 [0.614, 0.747] | measured, protocol registered before the test split was read — real scanned forms and labels this repository did not write; not Form I-9, no legal label, `verify()` is not involved | `results/funsd-kv-study.json` |
| An open vision-language model (SmolVLM-500M-Instruct, CPU, greedy, zero-shot) scores ANLS 0.743 [0.622, 0.850] on 98 of those fields (17 forms in a seeded order); the OCR rule scores 0.531 [0.412, 0.659] on the same fields, a difference of +0.212 [0.025, 0.384]; the same model scores 0.000 [0.000, 0.000] shown another form's page (39 fields) and 0.000 [0.000, 0.000] shown a blank page (39 fields) | measured, protocol registered before the test split was read — one small model, one prompt, a subsample; whether the model saw these public scans in training is unknown | `results/funsd-kv-study.json` |
| 12 of the 12 predictions written before that study were met, 0 missed, 0 not evaluated | measured — listed in `docs/BENCHMARK.md` §1e | `results/funsd-kv-study.json` |
| SmolVLM-500M scores ANLS 0.756 [0.701, 0.813] on 317 answered items across 45 forms; minus the OCR rule +0.189 on all answered items (descriptive point difference; the registered OCR contrast is H1 on fresh forms); minus the train-prior text-only floor +0.680 [0.612, 0.750] (registered H2, met; Holm p 0.0004); minus Donut-DocVQA +0.258 [0.183, 0.333] (registered H5, met; Holm p 0.0004) | measured, protocol and execution governance written before outcomes — field reading on public FUNSD scans only; SmolVLM training data are unknown; not Form I-9, no legal label, and `verify()` is not involved | `results/funsd-kv2-study.json` |
| Donut-DocVQA scores ANLS 0.499 [0.424, 0.582] on 317 answered items across 45 forms; minus the OCR rule -0.069 [-0.156, 0.034] (registered H3, missed; Holm p 0.2159); minus the train-prior text-only floor +0.423 (descriptive point difference, no registered interval) | measured, protocol and execution governance written before outcomes — H3 is missed/not supported; Donut pre-training exposure is not removed; a bounded same-item comparator row, not a broad KIE ranking or Form I-9 evidence | `results/funsd-kv2-study.json` |
| LayoutLMv3-FUNSD plus the fixed layout rule scores ANLS 0.530 [0.453, 0.607] on 317 answered items across 45 forms; minus the OCR rule -0.037 [-0.078, 0.008] (registered H4, missed; Holm p 0.2014); minus the train-prior text-only floor +0.454 (descriptive point difference, no registered interval) | measured, protocol and execution governance written before outcomes — H4 is missed/not supported; the comparator was fine-tuned on FUNSD train and is non-commercial derived evidence; not a broad KIE ranking or Form I-9 evidence | `results/funsd-kv2-study.json` |
| H1: on 219 answered fields across 28 fresh-order FUNSD test forms, SmolVLM-500M minus the fixed OCR layout rule is +0.179 [0.103, 0.268] ANLS (sign-flip p 0.0003); the registered verdict is met | measured, protocol and execution governance written before outcomes — fresh positions 21–50 of the seeded order; field reading on public FUNSD scans only, not Form I-9 compliance evidence | `results/funsd-kv2-study.json` |
| 6 of the 8 registered F-KV 2.0 predictions were met, 2 missed, 0 not evaluated; wrong-image and blank-image controls score ANLS 0.000 for both image models, and all 5 fresh registered records are complete | measured — H3 and H4 remain missed/not supported with their numbers reported in the model rows; completeness/control evidence only; raw completions are opaque replay bytes, not human-reviewed or redacted content | `results/funsd-kv2-study.json` |
| The committed FUNSD-derived privacy surface covers 9 files and 1059 JSONL rows, scans 1059 payload strings without republishing any matched string, and counts 0 email-like, 0 URL-like, 59 phone/fax-like, and 18 long-digit-sequence matches | measured disclosure and drift-control artifact — count-only pattern scan, not proof of absence or a legal/minimization decision; raw committed answer and completion strings remain available for independent replay | `results/funsd-derived-privacy.json` |
| On 40 I-9-layout pages (boxes and check boxes, no field dump), an open vision-language model (SmolVLM-500M-Instruct, CPU, greedy, zero-shot, one question per field) whose answers are assembled into a form and handed to `verify()` scores legacy coarse exact type/severity set 0.000 [0.000, 0.088], severity-weighted recall 0.392 [0.213, 0.576], 1.65 [1.45, 1.85] false positives per page; shown another task's page it scores legacy coarse exact type/severity set 0.025 [0.001, 0.132], severity-weighted recall 0.171 [0.059, 0.292], 1.90 [1.62, 2.15] false positives per page; shown a white page, legacy coarse exact type/severity set 0.000 [0.000, 0.088], severity-weighted recall 0.000 [0.000, 0.000], 0.00 [0.00, 0.00] false positives per page; PASS on every page scores legacy coarse exact type/severity set 0.250 [0.127, 0.412]. On filled boxes its field match is 0.748 [0.720, 0.775] with the task's page and 0.057 [0.040, 0.076] with another's (difference +0.690 [+0.656, +0.724]); on empty boxes 0.293 [0.253, 0.333]; on check-box fields 0.206 [0.125, 0.287]. Legacy coarse exact-set difference, task's page minus another's: -0.025 [-0.075, +0.000], sign-flip p 1.0000 | measured on held-out seed 1009, generated once after the protocol was pushed — a synthetic I-9-layout specimen, not the USCIS form; labels are the committed pre-round-13 oracle output replayed as `verify_legacy_missing_expiration()`; raw frozen-study rows use the legacy type/severity-set scorer; one small model, one prompt per field | `results/i9-image-study.json` |
| On all 120 pages of that seed an OCR engine placed by the page's own box coordinates, with check boxes read by ink count, scores legacy coarse exact type/severity set 0.967 [0.917, 0.991], severity-weighted recall 1.000 [1.000, 1.000], 0.03 [0.00, 0.06] false positives per page; on the model's 40 pages its legacy coarse exact-set rate exceeds the model's by +0.925 [+0.825, +1.000]. The printed field values handed to the assembler with no reader score legacy coarse exact type/severity set 1.000 | measured on held-out seed 1009, generated once after the protocol was pushed — a synthetic I-9-layout specimen, not the USCIS form; labels are the committed pre-round-13 oracle output replayed as `verify_legacy_missing_expiration()`; raw frozen-study rows use the legacy type/severity-set scorer; the OCR reader is told where every box is and the model is not, so the difference is not a like-for-like model comparison | `results/i9-image-study.json` |
| 6 of the 6 predictions written before seed 1009 was generated held, 0 did not | measured — several predictions were of model failure, so this is not a positive model result; listed in `docs/BENCHMARK.md` §1f | `results/i9-image-study.json` |
| On the committed held-out I9-IMG tasks, 6 of 120 carry duplicate `(type,severity)` oracle instances; on each, reporting one of the two causes is exact under the legacy coarse set and not exact under the corrected instance multiset | measured, post hoc additive correction — committed raw records unchanged; missing-expiration fail-closed is a conservative synthetic-benchmark convention, not validated legal correctness; synthetic tasks only, no practitioner or legal validation | `results/i9-image-corrected-analysis.json` |
| Under fail-closed missing-expiration semantics, 8 of 120 committed tasks have a valid List A/B document with no expiration; the correction changes 4 of 120 verdicts, 7 of 120 violation type sets, and 8 of 120 instance-multiset oracle labels or verdicts; the corrected SmolVLM exact instance-multiset rate is 0.000 [0.000, 0.088], and the corrected template-OCR rate is 0.967 [0.917, 0.991] | measured, post hoc additive correction — committed raw records unchanged; missing-expiration fail-closed is a conservative synthetic-benchmark convention, not validated legal correctness; synthetic tasks only, no practitioner or legal validation | `results/i9-image-corrected-analysis.json` |
| The committed I9-IMG contrast family is reported with Holm multiplicity correction over 36 contrast/metric tests, preserving task as the statistical unit | measured, post hoc — the correction is additive and does not change the registered prediction outcomes | `results/i9-image-corrected-analysis.json` |
| Raw committed I9-IMG reader evidence contains 22 malformed optional-date observations; strict-evidence replay makes 14 reader field sets strict-unparsed/legacy-parsed, moves SmolVLM parse rate from 1.000 to 0.650 and severity-weighted recall from 0.412 to 0.300, and moves wrong-page exact instance-multiset from 0.025 to 0.000 | measured, post hoc additive correction — frozen raw reader records unchanged; lower corrected values are disclosed rather than treating malformed evidence as absence | `results/i9-image-corrected-analysis.json` |
| Exactly 7 of 120 committed I9-IMG tasks are coverable entirely by generic no-cause remote-examination rows; those rows still count as coverage in recall but none is exact under cause-aware instance-multiset equality | measured, post hoc — exactness now requires the exposed cause; coverage is explicitly lenient | `results/i9-image-corrected-analysis.json` |
| On randomized R0, 30 of 1000 tasks carry duplicate `(type,severity)` oracle instances; changing only the scorer moves flag-every-type recall from 1.000 legacy coarse to 0.961 corrected, the randomized-tree row to 0.566, and OCR on the first 400 pages to 0.983; fixed-domain golden/train/val have 0 duplicate-exposed tasks | measured, post hoc additive correction — same legacy oracle and deterministic arms, corrected scorer only; randomized-domain rows in the frozen study are legacy coarse | `results/r0-instance-corrected-analysis.json` |
| Post hoc boundary replay labels 12 corrected zero-width bootstrap boundary-degenerate cells (2 binary_task_proportion, 4 count_rate, 6 weighted_ratio); the immutable frozen-study scan labels 38 arm cells (11 binary_task_proportion, 4 count_rate, 17 ratio_of_sums, 6 weighted_ratio) and 4 paired-contrast zero-width cells, of which 1 is boundary-degenerate; no exact Bernoulli interval is assigned to a weighted-ratio, ratio-of-sums, count-rate, or paired-difference estimand | measured, post hoc additive statistical correction — committed raw records and frozen artifacts are unchanged; a degenerate bootstrap boundary is a resampling degeneracy, not proof of zero error; exact intervals are only for separately named binary audit events or copied binary proportions; clustering/post-hoc caveats apply; synthetic tasks only, no practitioner or legal validation | `results/i9-image-boundary-analysis.json` |
| 0 of 50 FUNSD test forms repeat a train form's printed label set (0.000 [0.000, 0.071]); Laatiri et al. 2023 report 0.16 | measured — a replication of published work, not a new finding; differs | `results/prior-benchmark-overlap.json` |
| On spent-seed I9-IMG, ocr_template minus reading every form is -$235.79 to -$235.79 per 100 forms under R2 at an assumed 15 minutes | descriptive, assumed inputs — not held out; reviewer minutes are not measured | `results/stakes.json` |
| On spent-seed I9-IMG, ocr_template_vlm_pages minus reading every form is -$182.55 to -$182.55 per 100 forms under R2 at an assumed 15 minutes | descriptive, assumed inputs — not held out; reviewer minutes are not measured | `results/stakes.json` |
| On spent-seed I9-IMG, pass_always minus reading every form is $20,447.25 to $211,278.08 per 100 forms under R2 at an assumed 15 minutes | descriptive, assumed inputs — not held out; reviewer minutes are not measured | `results/stakes.json` |
| On spent-seed I9-IMG, pass_always_vlm_pages minus reading every form is $22,127.25 to $227,967.25 per 100 forms under R2 at an assumed 15 minutes | descriptive, assumed inputs — not held out; reviewer minutes are not measured | `results/stakes.json` |
| On spent-seed I9-IMG, truth_fields minus reading every form is -$235.79 to -$235.79 per 100 forms under R2 at an assumed 15 minutes | descriptive, assumed inputs — not held out; reviewer minutes are not measured | `results/stakes.json` |
| On spent-seed I9-IMG, vlm minus reading every form is $10,090.54 to $103,240.54 per 100 forms under R2 at an assumed 15 minutes | descriptive, assumed inputs — not held out; reviewer minutes are not measured | `results/stakes.json` |
| On spent-seed I9-IMG, vlm_blank_page minus reading every form is $22,127.25 to $227,967.25 per 100 forms under R2 at an assumed 15 minutes | descriptive, assumed inputs — not held out; reviewer minutes are not measured | `results/stakes.json` |
| On spent-seed I9-IMG, vlm_wrong_page minus reading every form is $11,105.54 to $113,348.04 per 100 forms under R2 at an assumed 15 minutes | descriptive, assumed inputs — not held out; reviewer minutes are not measured | `results/stakes.json` |
| S1: ocr_template costs less than always_flag on I9-IMG under R2 at m=15 | supported — descriptive, assumed inputs | `results/stakes.json` |
| S2: vlm costs more than always_flag on I9-IMG under R2 at m=15 | supported — descriptive, assumed inputs | `results/stakes.json` |
| S3: train_template_lookup costs more than always_flag on golden under R1 at m=15 | supported — descriptive, assumed inputs | `results/stakes.json` |
| The fine-tuned model outperforms frontier models | **not run** — no comparator row exists | `docs/BENCHMARK.md` |
| The fine-tuned model's published row | **not reproducible** from this tree; below the lookup floor on recall; not comparable to any arm above | `docs/BENCHMARK.md` |
| A language or vision model reads a real Form I-9 (the USCIS form, a scan or a photograph of one) and finds its violations | **not tested** — the I-9-layout rows above are on a synthetic specimen this repository drew, with its own labels; no real I-9 has been read by anything here | — |
| The oracle agrees with an employment lawyer, or with real Form I-9 packets | **not tested** — every label is `verify()`; the second checker has the same author | `CONTRACTS.md` |
| RLVR improves on SFT | **not run** — blocked | `docs/HANDOFF.md` |
<!-- claims:end -->

## Targets (not met; seed 777 is a development set)

Exact-signature overlap between train and golden is 0, but 932 of 1000
golden tasks share a structural template with train
(`results/contamination-seed7-vs-777.json`), and seed 777 has been used to
choose prompts (`docs/DECISIONS.md`, 2026-12-01). These targets were written
before either fact was measured. None has been met by a model.

| Metric | Target |
|---|---|
| Oracle agreement on adversarial suite | **100%** |
| Severity-weighted violation recall | **> 0.95** |
| Citation (M-274 / 8 CFR) exact-match | **> 95%** |
| Timeliness / reverification flags | **100%** |
| Parse rate | 100% |

Planned head-to-head vs Qwen3.8-2.4T-A95B, DeepSeek v4-flash, base
Qwen3.8-27B: not run. The "adversarial suite" in the first row does not
exist yet.

## Reproduce

```sh
make sync            # CPython 3.11 + locked packages (forge/.python-version, forge/uv.lock)
make validate        # both test suites
make results-check   # regenerate the data (~8 CPU-minutes) and diff against results/

make funsd-check     # fetch FUNSD (16.8 MB, sha256-checked, not committed), rescore
                     # the committed predictions, diff against results/funsd-kv-study.json
```

`make bench` prints the floors table; `make results` rewrites `results/`.
CI (`.github/workflows/ci.yml`) runs all of the above on pull requests and on
pushes to `main`. `make funsd-check` calls no model; re-recording the OCR
and vision-language rows is described in `docs/FUNSD.md`.

The two research packages can also be built and installed as local wheels;
their console scripts, explicit module entry points and minimal extension
example are documented in `docs/PACKAGING.md`.

## Scope and limits

- **Not legal advice.** Nothing here is a compliance determination, and the
  oracle has not been reviewed by an immigration or employment-law
  practitioner. The compliance boundaries are explicit and enforced:
  no automated final eligibility decision, mandatory qualified human
  review, anti-discrimination limits under 8 U.S.C. 1324b, data
  minimization, retention/deletion duties, and contestability —
  `docs/COMPLIANCE.md` states each one, the CLI prints the notice on
  stderr, `habeas-forge boundaries` prints the machine-readable block,
  and `forge/tests/test_safety.py` fails if any of that disappears.
- **Rules the oracle does not model:** federal holidays in the
  3-business-day count; consistency between the Section 1 category and the
  documents presented (only the category value is checked); receipts;
  an authorization already expired on the hire date; automatic extensions
  of employment authorization documents;
  List C document validity; Section 2 dated before hire; and
  over-documentation — asking for more or different documents than required
  can itself be an unfair immigration-related employment practice under
  8 U.S.C. 1324b, which this validator does not detect.
- **Synthetic only, for every I-9 result.** The one exception to
  "synthetic" is F-KV (`docs/FUNSD.md`), which uses real scans that are not
  I-9s and says nothing about the rules. In the golden and train files one hire date, one date
  of birth and three document types occur; difficulty changes image noise
  only. The randomised domain (`--domain randomized`, `docs/BENCHMARK.md`
  §1d) draws dates, names, categories and ten document types per task. It
  is still a generator written by the author of the oracle, and its pages
  are clean renders in one font.

## Risks (honest)

- **Heavy PII.** Every I-9 form in this tree is synthetic; no real I-9
  was ever used. The FUNSD scans are public records, are fetched and not
  committed, and the short strings read off them under `results/funsd-kv-*`
  can include names that appear in those public records. Nothing here implements encryption, access control or
  retention, so the code is not fit to receive a real I-9 as it stands.
- **Tamper / physical-document fraud** out of scope (validator, not
  authenticator).
- **The rules change.** The remote-examination procedure is recent
  rulemaking; an oracle frozen on the dates in `docs/DECISIONS.md` goes
  stale when the rule does.

## Phases

P0 scaffold → P1 rules engine + hand-verified cases → P2 generator + golden
set → P3 dataset + SFT (one run, see `docs/BENCHMARK.md`) → **P4 RLVR
(current; blocked, see `docs/HANDOFF.md`)** → P5 self-play/judges → P6
head-to-head + writeup.

## Why this niche

- **One written rule set.** One jurisdiction, one form, two editions
  (2023-08-01, 2025-01-20), one rule set (M-274 + 8 CFR 274a.2). The rules
  do change: the oracle encodes a subset as read on the dates in
  `docs/DECISIONS.md`, one of its citations was wrong until 2026-12-02, and
  its reverification rule labelled citizens until 2026-12-03 (the counts
  are in the claims table above).
  Every check it does make is deterministic given the inputs.
- **Vision input — partially tested, mostly negative.** The intent is a
  model that reads the presented documents. The original benchmark's user
  turn prints every form field as text beside the rendered page, so its
  rows cannot show that anything was read from the image. I9-IMG removes
  the field dump on a synthetic I-9-layout page: one small vision-language
  model read filled boxes from the page shown but failed every exact
  violation set, while a template-aware OCR comparator almost always
  succeeded (`docs/BENCHMARK.md` §1f). No real Form I-9, scan, handwriting,
  larger model or second prompt has been tested. Separately, a small open
  vision-language model and an OCR rule were scored on field reading over
  real scanned forms that are not I-9s (`docs/BENCHMARK.md` §1e,
  `docs/FUNSD.md`).
- **Penalties are per form.** The user is the employer's I-9 reviewer,
  who signs off on every flag (`docs/COMPLIANCE.md` §3).

<!-- stakes:begin -->
- User: the employer's I-9 reviewer, who accepts, corrects or escalates each flag before sign-off.
- Assumed review time is 15 minutes per form in the central sweep row; it is not measured.
- A missed form carries an upper-bound paperwork exposure of $288 to $2,861 per individual; a false flag acted on carries $236 to $2,364 per individual.
- Break-even at 15 minutes is 31.55 unreviewed forms per missed form at the lowest paperwork penalty.
- S1: supported; S2: supported; S3: supported (descriptive, not held out).
<!-- stakes:end -->
- **Existing products — not surveyed.** LawLogix, I-9 Advantage and Tracker
  sell I-9 workflow software. No comparison with any of them was made and
  none is claimed.


## Related work

Closest prior work is mapped in `docs/RELATED-WORK.md`: document-layout generalisation, shortcut floors, rules-as-code and public KIE benchmarks all predate this repository. The narrower additions are form-paired controls, a mutated-literal memorisation test and audit-level violation-instance scoring, each tied there to a committed artifact. A FUNSD printed-label-set replication of Laatiri et al. is generated in the claims table; it is a replication attempt, not a new finding. SROIE is not run because no lawful local corpus was supplied. Commercial I-9 workflow products remain not surveyed.

## Benchmark contracts

See `CONTRACTS.md` — fixed violation taxonomy + severity weights, scoring,
contamination, benchmark rules.

## More detail

<details>
<summary><strong>The intended process (not built end to end)</strong></summary>

1. Ingest employee Section 1 + Section 2 + Supplement A/B data, plus scans of
   presented documents.
2. Validate every field; classify documents against the fixed List A/B/C
   acceptability table; check category-code/expiry/attestation consistency.
3. Enforce timeliness (Section 2 ≤ 3 business days from hire) and
   reverification (Supplement B when work authorization expires); apply the
   remote-examination (E-Verify) branch.
4. Emit audit report JSON: `PASS | FLAG` + `{type, severity, field, observed,
   expected, cfr, correction, cause}`. Human signs off.

</details>

<details>
<summary><strong>Directory layout</strong></summary>

```
forge/      seeded I-9/document generator + M-274/8 CFR oracle + contamination
            monitor + golden benchmark (pkg habeas_forge)
model/      multimodal dataset builder, QLoRA SFT, GRPO RLVR, benchmark eval
cloud/      Modal app + Dockerfile + GCP spot scripts
eval/       deterministic golden harness
docs/       DECISIONS.md, BENCHMARK.md, FUNSD.md, HANDOFF.md, methodology.md
```

</details>

<details>
<summary><strong>Training stack &amp; cloud</strong></summary>

Shared stack (`docs/methodology.md`): QLoRA 4-bit SFT → GRPO/Dr.GRPO
(DAPO-style) RLVR against the I-9 oracle → ReST-EM → s1 curation → benchmark.
The training plan named Modal first; the completed runs used GCP
(`docs/HANDOFF.md`: L4 for the smoke gate, A100 for full-scale runs), and
Modal was not used for any result. Smoke LoRA first (DeltaNet gate).

</details>

## License

Apache-2.0. See [LICENSE](LICENSE).
