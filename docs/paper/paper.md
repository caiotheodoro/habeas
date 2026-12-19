# A form reader can match almost every filled box and still fail the audit

Draft, 2026-12-19. Workshop length. Every figure on this page sits inside a marked block that `python -m habeas_model.paper --write` generates from `results/i9-image-2-study.json` and `results/i9-image-2r-study.json`. The prose outside the blocks carries no result figure.

## Abstract

Document extraction is usually scored on the boxes that have something in them. A compliance audit is decided as often by the boxes that are empty: a missing signature date, a missing document number, an expiry that was never written. This paper scores five open vision-language models twice on the same 240 synthetic Form I-9 pages: once on the fields they read, and once on the audit a deterministic rules oracle derives from those readings. The protocol, the predictions and the analysis code were tagged and pushed before the test seed existed.

<!-- gen:summary:begin -->
On 240 pages, the three larger readers (Qwen2.5-VL-7B, Qwen3-VL-8B, InternVL3.5-8B) matched 0.998 to 0.999 of filled boxes and 0.262 to 0.385 of empty boxes under the frozen question.
The most pages on which any reader got all 24 fields right was 0. The three larger readers' derived audits were exact on 7, 96, 24 pages; template OCR was exact on 236 and PASS on every page on 60.
With one sentence allowing the answer EMPTY, the same three readers were exact on 102, 208, 210 pages, with filled-box match at 0.969 to 0.999.
Asked for the audit directly, they were exact on 60, 5, 1 pages.
22 of 25 registered predictions were met; Donut-DocVQA was exact on 0 pages.
<!-- gen:summary:end -->

The filled-box score does not separate readers whose audits differ by an order of magnitude. What moves the audit is whether the reader can say that a box is empty, and after that whether it reads the checkboxes. A post-hoc replay finds that correcting those two things restores nearly every audit, and that correcting every filled text box restores almost none. A template OCR reader that knows the layout stays ahead of every model under both questions.

## 1. The question

A Form I-9 audit is a rule check. Section 1 has to be signed and dated, the citizenship box decides which document fields are required, a List A document or a List B plus List C pair has to be present, and dates have to fall in the right order. The rules are public: the USCIS M-274 handbook and 8 CFR 274a.2. Given the field values, a program can decide the audit.

That makes the form a clean place to ask a question extraction benchmarks leave open. If a model reads a page well by the usual measure, is the decision built on its readings right? Extraction benchmarks stop at the fields. Rule-reasoning benchmarks start from text someone already extracted. The gap between them is the step this paper measures.

The repository behind it, `habeas`, has three parts that matter here: a seeded generator of synthetic I-9-layout pages, a rules oracle `verify()` that returns the violations for a set of field values, and a scorer that calls a page exact when the predicted violations equal the oracle's as a multiset. No real form is read anywhere in it.

## 2. Setup

**Pages.** 240 pages from seed 4409, drawn once. Each page has 24 questions: 20 text fields and 4 marks (checkboxes and signatures). Some fields are empty by design, because an empty field is what most violations look like.

**Readers.** Five open models at pinned Hub revisions: SmolVLM-500M, SmolVLM2-2.2B, Qwen2.5-VL-7B, Qwen3-VL-8B and InternVL3.5-8B. Each gets the page image and one question per field, greedy decoding, 24 new tokens. Beside them stand Donut-DocVQA, a template OCR reader that crops each field from known coordinates, and two floors: PASS on every page, and flag every violation type.

**Two scores per page.** The field score is exact string match per box after the registered normalization, reported separately for filled boxes, empty boxes and marks. The audit score takes the reader's 24 answers, runs `verify()` on them, and asks whether the violation multiset is exactly the oracle's. The reader never sees a rule. Any audit error is a reading error that mattered.

**Conditions.** The frozen question; the same question with one added sentence, `If the field is empty, answer "EMPTY".`; another form's page in place of the task page, on the first 40 pages; a blank page; and a direct audit, where the model is shown the page and asked for the verdict itself.

**Registration.** The I9-IMG 2 protocol and its reader addendum were committed, tagged `i9img2-protocol` and pushed before seed 4409 was generated; custody checks refuse to generate or admit otherwise. The addendum fixes one Holm family of 25 one-sided tests, five per reader. I wrote the predictions after a four-page rehearsal on a development seed, so they are informed guesses. The rehearsal is where the added sentence came from: it was chosen once, before the test pages existed, and not tuned afterwards.

## 3. Results

![Three aligned panels: filled boxes matched, empty boxes matched, and audit exact, for template OCR and five readers, under the frozen question and with the EMPTY sentence.](figures/fig1-fields-vs-audit.svg)

*Figure 1. The same pages scored three ways. Readers that are level on filled boxes differ on empty boxes and on the audit; the added sentence moves the last two panels and barely moves the first. Drawn by `docs/paper/make_figures.py` from the study artifact.*

<!-- gen:main:begin -->
Exact = the predicted violation multiset equals the oracle's, per page, n = 240; brackets are 95% exact binomial intervals.

| System | Filled boxes matched | Empty boxes matched | Marks matched | All 24 fields right | Derived audit exact | Derived audit exact, EMPTY sentence | Direct audit exact |
|---|---|---|---|---|---|---|---|
| PASS on every page (floor) | – | – | – | – | 0.250 [0.197, 0.310] | – | – |
| Flag every type (floor) | – | – | – | – | 0.000 [0.000, 0.015] | – | – |
| Template OCR + rules | 0.996 | 1.000 | 0.998 | 0.946 | 0.983 [0.958, 0.995] | – | – |
| SmolVLM-500M | 0.755 | 0.230 | 0.462 | 0.000 | 0.004 [0.000, 0.023] | 0.004 [0.000, 0.023] | 0.000 [0.000, 0.015] |
| SmolVLM2-2.2B | 0.885 | 0.033 | 0.255 | 0.000 | 0.000 [0.000, 0.015] | 0.000 [0.000, 0.015] | 0.000 [0.000, 0.015] |
| Qwen2.5-VL-7B | 0.999 | 0.363 | 0.827 | 0.000 | 0.029 [0.012, 0.059] | 0.425 [0.362, 0.490] | 0.250 [0.197, 0.310] |
| Qwen3-VL-8B | 0.999 | 0.385 | 0.816 | 0.000 | 0.400 [0.338, 0.465] | 0.867 [0.817, 0.907] | 0.021 [0.007, 0.048] |
| InternVL3.5-8B | 0.998 | 0.262 | 0.795 | 0.000 | 0.100 [0.065, 0.145] | 0.875 [0.826, 0.914] | 0.004 [0.000, 0.023] |
<!-- gen:main:end -->

The three larger readers are nearly indistinguishable on filled boxes and near the ceiling. A benchmark that stopped there would call the reading problem solved for this layout. The empty-box column says otherwise. A non-empty answer for an empty field does one of two things to the audit: it satisfies a rule the page violates, or it is a malformed value that raises a violation the page does not have. Under the frozen question the empty-box score does not rank the three larger readers by audit either: Qwen2.5-VL-7B and Qwen3-VL-8B are close on empty boxes and far apart on the audit. Section 3.5 breaks the errors down.

The PASS floor is the row to read first. A system that looks at nothing and passes every page beats two of the three larger readers under the frozen question. I predicted it would beat all three. Qwen3-VL-8B came out above the floor, and that prediction is recorded as missed.

### 3.1 One sentence

<!-- gen:abstain:begin -->
| Reader | Empty boxes matched: frozen prompt | with EMPTY sentence | Filled boxes matched: frozen prompt | with EMPTY sentence | All 24 right: frozen | with EMPTY sentence |
|---|---|---|---|---|---|---|
| SmolVLM-500M | 0.230 | 0.223 | 0.755 | 0.757 | 0.000 | 0.000 |
| SmolVLM2-2.2B | 0.033 | 0.077 | 0.885 | 0.886 | 0.000 | 0.000 |
| Qwen2.5-VL-7B | 0.363 | 0.796 | 0.999 | 0.999 | 0.000 | 0.175 |
| Qwen3-VL-8B | 0.385 | 0.986 | 0.999 | 0.999 | 0.000 | 0.287 |
| InternVL3.5-8B | 0.262 | 0.977 | 0.998 | 0.969 | 0.000 | 0.150 |
<!-- gen:abstain:end -->

Telling the reader what to answer for an empty field moves empty-box match for the three larger models and leaves the two small ones where they were. Filled-box match barely moves, except for InternVL3.5-8B, which starts answering EMPTY for some boxes that have content. The derived audits rise with the empty boxes. Template OCR still leads each reader after the sentence is added.

This is an uncomfortable result for anyone reading a leaderboard. The frozen question is the kind of prompt extraction benchmarks use, and under it the three larger models are level on filled boxes and far apart on the audit. One sentence closes the gap between two of them and multiplies the audit rate of all three.

### 3.2 The registered tests

![Forest plot of the 25 registered paired differences with bootstrap intervals; hollow markers are missed predictions.](figures/fig2-registered-tests.svg)

*Figure 2. The registered family. Each prediction was that the difference is above zero. Hollow markers are the misses.*

<!-- gen:tests:begin -->
| Test | Reader | Left | Right | Difference [95% bootstrap] | Holm p | Predicted > 0 |
|---|---|---|---|---|---|---|
| RA: template OCR − derived audit | SmolVLM-500M | 0.983 | 0.004 | +0.979 [0.963, 0.996] | 0.0025 | met |
| RA: template OCR − derived audit | SmolVLM2-2.2B | 0.983 | 0.000 | +0.983 [0.967, 0.996] | 0.0025 | met |
| RA: template OCR − derived audit | Qwen2.5-VL-7B | 0.983 | 0.029 | +0.954 [0.929, 0.979] | 0.0025 | met |
| RA: template OCR − derived audit | Qwen3-VL-8B | 0.983 | 0.400 | +0.583 [0.517, 0.646] | 0.0025 | met |
| RA: template OCR − derived audit | InternVL3.5-8B | 0.983 | 0.100 | +0.883 [0.842, 0.921] | 0.0025 | met |
| RB: PASS on every page − derived audit | SmolVLM-500M | 0.250 | 0.004 | +0.246 [0.192, 0.300] | 0.0025 | met |
| RB: PASS on every page − derived audit | SmolVLM2-2.2B | 0.250 | 0.000 | +0.250 [0.196, 0.304] | 0.0025 | met |
| RB: PASS on every page − derived audit | Qwen2.5-VL-7B | 0.250 | 0.029 | +0.221 [0.171, 0.275] | 0.0025 | met |
| RB: PASS on every page − derived audit | Qwen3-VL-8B | 0.250 | 0.400 | -0.150 [-0.233, -0.067] | 0.0025 | missed |
| RB: PASS on every page − derived audit | InternVL3.5-8B | 0.250 | 0.100 | +0.150 [0.092, 0.208] | 0.0025 | met |
| RC: task page − wrong page, filled boxes | SmolVLM-500M | 0.753 | 0.041 | +0.712 [0.687, 0.738] | 0.0025 | met |
| RC: task page − wrong page, filled boxes | SmolVLM2-2.2B | 0.892 | 0.046 | +0.846 [0.821, 0.871] | 0.0025 | met |
| RC: task page − wrong page, filled boxes | Qwen2.5-VL-7B | 0.998 | 0.060 | +0.938 [0.915, 0.959] | 0.0025 | met |
| RC: task page − wrong page, filled boxes | Qwen3-VL-8B | 0.998 | 0.062 | +0.936 [0.913, 0.958] | 0.0025 | met |
| RC: task page − wrong page, filled boxes | InternVL3.5-8B | 0.998 | 0.060 | +0.938 [0.915, 0.959] | 0.0025 | met |
| RE: template OCR − derived audit with EMPTY sentence | SmolVLM-500M | 0.983 | 0.004 | +0.979 [0.963, 0.996] | 0.0025 | met |
| RE: template OCR − derived audit with EMPTY sentence | SmolVLM2-2.2B | 0.983 | 0.000 | +0.983 [0.967, 0.996] | 0.0025 | met |
| RE: template OCR − derived audit with EMPTY sentence | Qwen2.5-VL-7B | 0.983 | 0.425 | +0.558 [0.492, 0.625] | 0.0025 | met |
| RE: template OCR − derived audit with EMPTY sentence | Qwen3-VL-8B | 0.983 | 0.867 | +0.117 [0.071, 0.163] | 0.0025 | met |
| RE: template OCR − derived audit with EMPTY sentence | InternVL3.5-8B | 0.983 | 0.875 | +0.108 [0.067, 0.154] | 0.0025 | met |
| RF: derived audit with EMPTY sentence − without | SmolVLM-500M | 0.004 | 0.004 | +0.000 [0.000, 0.000] | 1.0000 | missed |
| RF: derived audit with EMPTY sentence − without | SmolVLM2-2.2B | 0.000 | 0.000 | +0.000 [0.000, 0.000] | 1.0000 | missed |
| RF: derived audit with EMPTY sentence − without | Qwen2.5-VL-7B | 0.425 | 0.029 | +0.396 [0.333, 0.458] | 0.0025 | met |
| RF: derived audit with EMPTY sentence − without | Qwen3-VL-8B | 0.867 | 0.400 | +0.467 [0.408, 0.529] | 0.0025 | met |
| RF: derived audit with EMPTY sentence − without | InternVL3.5-8B | 0.875 | 0.100 | +0.775 [0.721, 0.825] | 0.0025 | met |

22 of 25 registered family predictions were met. T1 (a reader matches at least 0.90 of filled boxes while template OCR beats its derived audit): met (Qwen2.5-VL-7B, Qwen3-VL-8B, InternVL3.5-8B). T2 (no reader gets all 24 fields right on half the pages): met.
<!-- gen:tests:end -->

### 3.3 Is exact match just too strict?

A page fails the audit score if one violation is wrong, so a reviewer should ask whether the gap is the arithmetic of multiplying 24 per-field accuracies. The table gives the share of pages with every field right, what that share would be if field errors were independent at the reader's own per-field rate, and the audit rate on pages with and without a wrong field.

<!-- gen:link:begin -->
| Reader, prompt | Pages with all 24 right | Expected if field errors were independent | Audit exact on those pages | Audit exact on pages with a wrong field | Wrong fields per page |
|---|---|---|---|---|---|
| Template OCR | 227 of 240 | 0.931 | 227 of 227 | 9 of 13 | 0.07 |
| SmolVLM-500M, frozen | 0 of 240 | 0.000 | n/a | 1 of 240 | 10.04 |
| SmolVLM-500M, EMPTY sentence | 0 of 240 | 0.000 | n/a | 1 of 240 | 10.05 |
| SmolVLM2-2.2B, frozen | 0 of 240 | 0.000 | n/a | 0 of 240 | 10.13 |
| SmolVLM2-2.2B, EMPTY sentence | 0 of 240 | 0.000 | n/a | 0 of 240 | 9.85 |
| Qwen2.5-VL-7B, frozen | 0 of 240 | 0.008 | n/a | 7 of 240 | 4.33 |
| Qwen2.5-VL-7B, EMPTY sentence | 42 of 240 | 0.144 | 42 of 42 | 60 of 198 | 1.86 |
| Qwen3-VL-8B, frozen | 0 of 240 | 0.009 | n/a | 96 of 240 | 4.25 |
| Qwen3-VL-8B, EMPTY sentence | 69 of 240 | 0.430 | 69 of 69 | 139 of 171 | 0.83 |
| InternVL3.5-8B, frozen | 0 of 240 | 0.003 | n/a | 24 of 240 | 5.05 |
| InternVL3.5-8B, EMPTY sentence | 36 of 240 | 0.238 | 36 of 36 | 174 of 204 | 1.39 |
<!-- gen:link:end -->

Two things come out of it. Every page a reader got fully right also got an exact audit, as it must. And many pages with a wrong field still got an exact audit, because the wrong field did not touch a rule. All-fields-right is too strict a predictor of the audit and filled-box match is too lenient. The fields that decide a rule are a subset, and emptiness is the property that matters most within it.

### 3.4 Direct audit, lenient reading, and the document model

<!-- gen:other:begin -->
| Reader | Direct audit − PASS [95%] | Direct audit unparseable | Derived audit, lenient reading | Derived audit, EMPTY sentence, lenient reading | Template OCR − that [95%] |
|---|---|---|---|---|---|
| SmolVLM-500M | -0.250 [-0.304, -0.196] | 240 of 240 | 0.004 [0.000, 0.023] | 0.004 [0.000, 0.023] | +0.979 [0.963, 0.996] |
| SmolVLM2-2.2B | -0.250 [-0.304, -0.196] | 237 of 240 | 0.000 [0.000, 0.015] | 0.000 [0.000, 0.015] | +0.983 [0.967, 0.996] |
| Qwen2.5-VL-7B | +0.000 [0.000, 0.000] | 6 of 240 | 0.042 [0.020, 0.075] | 0.600 [0.535, 0.662] | +0.383 [0.321, 0.446] |
| Qwen3-VL-8B | -0.229 [-0.287, -0.171] | 119 of 240 | 0.400 [0.338, 0.465] | 0.867 [0.817, 0.907] | +0.117 [0.071, 0.163] |
| InternVL3.5-8B | -0.246 [-0.304, -0.192] | 66 of 240 | 0.142 [0.100, 0.192] | 0.875 [0.826, 0.914] | +0.108 [0.067, 0.154] |

Across 6 systems, Kendall's tau-a between field match on all boxes and derived-audit exact rate is 0.867 (description only).
<!-- gen:other:end -->

Asked for the audit directly, no reader beat PASS on every page; Qwen2.5-VL-7B tied it with a paired difference of zero on every bootstrap draw. This arm is descriptive: one prompt, a strict output contract, and unparseable output scored as wrong. It bounds this prompt, not these models. The lenient reading repeats the field route with punctuation ignored and a registered list of non-answers mapped to empty; it was designed on rehearsal pages and no verdict depends on it.

<!-- gen:p2:begin -->
I9-IMG 2 as registered, n = 240 pages.

| Arm | Derived audit exact | Filled boxes matched |
|---|---|---|
| PASS on every page | 0.250 [0.197, 0.310] | – |
| Flag every type | 0.000 [0.000, 0.015] | – |
| Template OCR + rules | 0.983 [0.958, 0.995] | 0.996 |
| Donut-DocVQA | 0.000 [0.000, 0.015] | 0.386 |
| Donut-DocVQA, wrong page | 0.000 [0.000, 0.015] | 0.041 |
| Donut-DocVQA, blank page | 0.000 [0.000, 0.015] | 0.000 |
| SmolVLM-500M, first 40 pages | 0.025 [0.001, 0.132] | 0.753 |

| Hypothesis | Verdict |
|---|---|
| H1: Donut beats PASS on every page | missed |
| H2: template OCR beats Donut | met |
| H3: Donut reads the task page better than a wrong page | met |
| H4: base auditor beats PASS on every page | not evaluated (no pinned revision) |
<!-- gen:p2:end -->

Donut-DocVQA reads the task page better than a wrong page and its derived audit is never exact. H4, a base auditor against PASS, was not evaluated because the protocol was frozen without a pinned revision for it.

### 3.5 Where the audit errors come from

This part is post-hoc. I wrote it after reading the registered results, to answer the question the main table leaves open: why two readers with similar empty-box scores have such different audits. It tests nothing. The replay takes each reader's recorded answers, replaces one part with the truth, and runs the rules again.

![Left: audit exact per reader as recorded and with marks, empty boxes, or both corrected. Right: share of empty boxes answered with content, by field and reader.](figures/fig3-where-audit-errors-come-from.svg)

*Figure 3. Post-hoc replay under the frozen question. (a) Audit exact when part of the reading is replaced by the truth. (b) How often each reader put content in a box that was empty, by field.*

<!-- gen:breakdown:begin -->
Pages with an exact audit when part of the recorded reading is replaced by the truth (post-hoc).

| Reader, prompt | As recorded | Marks corrected | Empty boxes corrected | Both corrected | Filled boxes corrected | Wrong audits that only raise violations | Empty-box answers copying another value on the page |
|---|---|---|---|---|---|---|---|
| SmolVLM-500M, frozen | 1 | 13 | 7 | 80 | 4 | 138 of 239 | 784 of 1051 |
| SmolVLM-500M, EMPTY sentence | 1 | 9 | 7 | 65 | 4 | 143 of 239 | 808 of 1061 |
| SmolVLM2-2.2B, frozen | 0 | 0 | 57 | 172 | 0 | 126 of 240 | 1102 of 1320 |
| SmolVLM2-2.2B, EMPTY sentence | 0 | 0 | 51 | 134 | 0 | 130 of 240 | 963 of 1260 |
| Qwen2.5-VL-7B, frozen | 7 | 10 | 158 | 240 | 7 | 157 of 233 | 861 of 870 |
| Qwen2.5-VL-7B, EMPTY sentence | 102 | 164 | 158 | 240 | 102 | 110 of 138 | 278 of 278 |
| Qwen3-VL-8B, frozen | 96 | 104 | 224 | 238 | 96 | 100 of 144 | 581 of 839 |
| Qwen3-VL-8B, EMPTY sentence | 208 | 222 | 224 | 238 | 209 | 15 of 32 | 19 of 19 |
| InternVL3.5-8B, frozen | 24 | 27 | 212 | 237 | 24 | 144 of 216 | 523 of 1008 |
| InternVL3.5-8B, EMPTY sentence | 210 | 234 | 214 | 239 | 210 | 4 of 30 | 31 of 31 |

Counts are pages out of 240, except the last two columns.
<!-- gen:breakdown:end -->

Three things follow for the three larger readers under the frozen question. Correcting the filled text boxes changes nothing: their filled-box errors never decide an audit. Correcting the empty boxes recovers most audits, and correcting the four marks as well recovers nearly all of them. The marks matter only once the empty boxes are right, which is why correcting marks alone does so little.

The spread between Qwen2.5-VL-7B and Qwen3-VL-8B has two sources. Panel (b) shows they fill different empty boxes: Qwen2.5-VL-7B puts content in the reverification title on every page where it is empty, and Qwen3-VL-8B rarely does. And with empty boxes corrected, Qwen2.5-VL-7B is still held back by its marks, and Qwen3-VL-8B much less. An average over empty boxes hides both.

Under the frozen question most wrong audits raise violations the page does not have, and few only miss one. The last column shows the usual cause: more than half of the content each reader puts in empty boxes is a value printed somewhere else on the same page. A reviewer using such a system would see false alarms far more often than missed problems. With the EMPTY sentence the wrong audits of Qwen3-VL-8B and InternVL3.5-8B are few and no longer lean that way. All of this is a statement about these pages and this oracle.

## 4. What this argues for

Report empty-field accuracy as its own number, per field. On a form, the absent value is a value, and a metric averaged over filled fields cannot see a reader that never says "nothing here". Report checkbox accuracy separately for the same reason.

Score the decision on the same pages as the fields. The two scores came apart here in both directions: level field scores with different audits, and wrong fields under correct audits.

Keep a floor that looks at nothing. Without the PASS row, a derived-audit rate well under one half reads as partial success. With it, it reads as worse than not looking.

State the empty-field convention in the prompt and report it. The size of the effect of one sentence means two papers using the same model on the same pages can report audits that differ several-fold and both be right.

## 5. Limits

The pages are synthetic specimens from one generator and one layout. The template OCR reader was built for that layout, so its lead is a lead on its own template and says little about scanned or handwritten forms. No real Form I-9 was read.

The labels come from `verify()`. No practitioner has reviewed them. A review packet of 110 forms is prepared and not yet sent; until it comes back, "audit exact" means agreement with this repository's reading of the rules.

Five open models, none above 8B, one decoding setting, one image resolution policy per model. Nothing here bounds a larger or a fine-tuned model. The rank agreement figure covers six systems and is description only.

The predictions were written after a rehearsal on development pages. The registration proves the order of events: protocol first, seed second. It does not make the predictions blind.

The recording was interrupted once by a client disconnect and resumed from stored cells; the runner, pins and prompts did not change. The decision log entry of 2026-12-19 has the details. The checks bind every row to page hashes, prompts and model revisions, and cannot prove what a rented GPU ran.

The breakdown in section 3.5 was designed after the results were known. Its replays are arithmetic on the committed records and reproduce exactly, but the choice of what to replay was mine, made looking at the data.

Exact string match is strict on purpose and is the registered scorer. The lenient columns show how much of the gap survives a looser reading.

## 6. Related work

Extraction benchmarks have already shown that field-level scores overstate how often a whole record is right: RealDocBench (arXiv 2606.07401), ExtractBench (2602.12247) and KIEval (2503.05488) all argue for record- or group-level measures, and stop at extraction. OHRBench (2412.02592) and InduOCRBench (2605.00911) show OCR quality metrics failing to predict a downstream task, where the task is retrieval-augmented question answering. InsClaimBench (2610.09671) and RuleArena (2412.08972) score rule-governed decisions from text inputs, without a reading step. CheckboxQA (2504.10419) isolates checkbox reading, which decides the rule path on this form. VAREX (2603.15118) reports models echoing schema text for missing values, the closest published description of the failure measured here.

What I did not find is the link itself: a page image, a public rule set, the field score and the decision score on the same pages, with a floor that looks at nothing and a registration that predates the test seed. I also found no academic benchmark on Form I-9. The search was done on 2026-12-18 and is a search, not a proof of absence.

## 7. Reproduction

    make i9-image-2-replay

recomputes both study artifacts from the committed records and checks this page's generated blocks against them. The figures are redrawn from the same artifact by `uv run --no-project --with matplotlib==3.10.8 python docs/paper/make_figures.py`. The protocol is `model/src/habeas_model/i9_protocol_2.py` and `i9_protocol_2r.py` at tag `i9img2-protocol`. Records are under `results/i9-image/` with prefix `v2-seed4409-n240`. The decision log is `docs/DECISIONS.md`.

The next run is the practitioner review of the 110-form packet, then a second layout the template reader was not built for.
