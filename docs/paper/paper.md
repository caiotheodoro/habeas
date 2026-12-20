# Empty Boxes Decide the Audit: Scoring Vision-Language Form Readers on the Decision Their Fields Feed

## Abstract

Document extraction is usually scored on the boxes that have something in them. I score open vision-language models twice on the same synthetic Form I-9 pages: on the fields they read, and on the audit a deterministic rules oracle derives from those readings. Two studies, each registered before its test seed existed.

<!-- gen:abstract1:begin -->
On 240 pages under a question silent on empty boxes, three 7B to 8B readers matched 0.998 to 0.999 of filled boxes and 0.262 to 0.385 of empty boxes, with derived audits exact on 7, 96, 24 pages, against 60 for a floor that passes every page. With one sentence allowing the answer EMPTY the audits were exact on 102, 208, 210 pages.
<!-- gen:abstract1:end -->

<!-- gen:abstract3:begin -->
On 120 fresh forms in a second layout, with a 32B reader added, audits were exact on 17, 77, 47, 104 pages without such a sentence and 102, 118, 98, 119 with it (floor 36).
<!-- gen:abstract3:end -->

Post hoc, the audit errors sit in four field groups, chiefly document titles written into unused List columns; correcting every other empty box restores no audit. Two readers' audit levels without the sentence depend on a scorer convention that reads an echoed field label as empty; with the sentence nothing does. That an instruction helps a model abstain is known. The contribution is the size of that effect on a decision, on the same pages as the field score, against a floor that looks at nothing. Missed predictions are reported. Pages are synthetic; no practitioner has reviewed the oracle.

## 1. The question

A Form I-9 audit is a rule check. Section 1 has to be signed and dated, the citizenship box decides which document fields are required, a List A document or a List B plus List C pair has to be present, and dates have to fall in the right order. The rules are public: the USCIS M-274 handbook and 8 CFR 274a.2. Given the field values, a program can decide the audit.

That makes the form a clean place to ask a question extraction benchmarks mostly leave open. If a model reads a page well by the usual measure, is the decision built on its readings right? Extraction benchmarks stop at the fields or at a whole-record score. Rule-reasoning benchmarks start from text someone already extracted. The step between them is what this paper measures.

The repository behind it, `habeas`, has three parts that matter here: a seeded generator of synthetic I-9-layout pages, a rules oracle `verify()` that returns the violations for a set of field values, and a scorer that calls a page exact when the predicted violations equal the oracle's as a multiset. No real form is read anywhere in it.

## 2. Setup

![One synthetic form drawn three ways: the first layout, the second layout, and the second layout after scan-like degradation.](figures/fig1-page-sets.png)

*Figure 1. One synthetic form of the second study in its three page sets: layout A, layout B, and layout B made scan-like. Drawn by `python -m habeas_model.paper_i9img3`.*

**Pages.** Each page has 24 questions: 20 text fields and 4 marks. The marks are the citizenship category (one of four boxes), the alternative-procedure box, and the yes/no boxes on the E-Verify and copies-retained lines. Fields are empty by design on many pages, because an empty field is what most violations look like. Pages are specimens: they carry a "synthetic specimen" header and example values.

<!-- gen:baserates:begin -->
Base rates on seed 4409: 180 of 240 pages carry at least one violation, and 1365 of 4800 text boxes are empty (0.284); 10 of the 20 text fields are empty on at least one page.
<!-- gen:baserates:end -->

Those base rates matter for reading everything below. Three pages in four have a violation, so a system that passes every page is right on one page in four, and that is the floor. More than a quarter of the text boxes are empty, by construction, so this generator stresses empty boxes harder than a stack of ordinary filled forms would.

**Readers.** Open models at pinned Hub revisions. First study: SmolVLM-500M, SmolVLM2-2.2B, Qwen2.5-VL-7B, Qwen3-VL-8B and InternVL3.5-8B. Second study: the last three and Qwen3-VL-32B. Each reader gets the page image and one question per field, greedy decoding, 24 new tokens. Beside them stand Donut-DocVQA (first study), a template reader that runs OCR and takes each field from known coordinates, and floors that look at nothing. Appendix A lists every prompt.

**Two scores per page.** The field score is string match per box after the registered normalization, reported separately for filled boxes, empty boxes and marks; the second study adds precision, recall and F1 over text boxes, where a value given for an empty box is a false positive. The audit score takes the reader's 24 answers, runs `verify()` on them, and asks whether the violation multiset is exactly the oracle's. The reader never sees a rule. Any audit error is a reading error that mattered.

**Two readings of an answer.** The strict reader, registered for the first study, takes the completion nearly as it stands: only a short list of words such as "empty" counts as an empty answer, and a yes/no must open the answer. A review of the first draft showed this was scoring "(Blank)" as content. The tolerant reader treats an answer that only says the box is empty as empty and reads a yes/no out of a sentence. It never sees the truth. It is post-hoc when applied to the first study and is the registered primary reading of the second, where the strict reading is reported beside it. Two conventions are shared by both readers and matter for the empty-box score. An answer that only repeats a printed field label counts as an empty box, on the view that a reader asked for a value and returning the label found none. And on an expiration box "N/A" counts as content, because the generator prints "N/A" there for documents that do not expire. Section 3.3 measures how much rests on each.

**Conditions.** First study: the frozen question; the same question with one added sentence, `If the field is empty, answer "EMPTY".`, on text fields; another form's page in place of the task page, on the first 40 pages; a blank page; and a direct audit, where the model is shown the page and asked for the verdict itself. Second study: each question with and without a sentence that says what to answer for an empty box, in three wordings, on three page sets.

**Registration.** Each protocol, with its predictions and analysis code, was committed, tagged and pushed before its seed was generated (`i9img2-protocol`, `i9img3-protocol`); custody checks refuse to generate or admit otherwise. The first study fixes one Holm family of 25 two-sided tests, five per reader, each with a predicted sign. I wrote those predictions after seeing an earlier 40-page result for the smallest reader and two four-page rehearsals on a development seed, so they are informed guesses. The added sentence came from those rehearsals: it was chosen once, before the test pages existed, and not tuned afterwards. The second study's predictions were written after I had read every result of the first. They are informed by it and I say so in the registration.

## 3. First study: one layout, 240 pages

<!-- gen:summary:begin -->
First study, registered strict reader, 240 pages. Under the frozen question the three larger readers (Qwen2.5-VL-7B, Qwen3-VL-8B, InternVL3.5-8B) matched 0.998 to 0.999 of filled boxes and 0.262 to 0.385 of empty boxes, and the most pages on which any reader got all 24 fields right was 0. Their derived audits were exact on 7, 96, 24 pages; template OCR was exact on 236 and PASS on every page on 60.
With one sentence allowing the answer EMPTY, the same three readers were exact on 102, 208, 210 pages, with filled-box match at 0.969 to 0.999.
22 of 25 registered predictions were met; 10 of those tests are controls that could hardly fail (RA and RC), and of the other 15, 12 were met.
<!-- gen:summary:end -->

![Three aligned panels: filled boxes matched, empty boxes matched, and audit exact, for template OCR and five readers, under the frozen question and with the EMPTY sentence.](figures/fig2-fields-vs-audit.svg)

*Figure 2. The same pages scored three ways under the registered strict reader. Readers that are level on filled boxes differ on empty boxes and on the audit; the added sentence moves the last two panels and barely moves the first.*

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

The three larger readers are nearly indistinguishable on filled boxes and near the ceiling. A benchmark that stopped there would call the reading problem solved for this layout. The empty-box column says otherwise. A value given for an empty field does one of two things to the audit: it satisfies a rule the page violates, or it is a malformed value that raises a violation the page does not have.

The PASS floor is the row to read first. A system that looks at nothing and passes every page beats two of the three larger readers under the frozen question. I predicted it would beat all three. Qwen3-VL-8B came out above the floor, significantly so, and that prediction is recorded as missed in the wrong direction. Its level under the frozen question rests on the label-echo convention of section 2: section 3.3 shows that under the harsher convention it falls below the floor with the other two.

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

Telling the reader what to answer for an empty field moves empty-box match for the three larger models and leaves the two small ones where they were. Filled-box match barely moves, except for InternVL3.5-8B, which starts answering EMPTY for boxes that have content; nearly all of those are List C expiration boxes where the page prints "N/A". The derived audits rise with the empty boxes. Template OCR still leads each reader after the sentence is added.

That an instruction helps a model say "no answer" is known (section 7). What the table adds is the size of the effect on a decision, and that the frozen question, which is the kind of prompt extraction benchmarks use, hides it. This study asked one wording. The second study asks three.

### 3.2 The registered tests

![Forest plot of the 25 registered paired differences with bootstrap intervals; hollow markers are missed predictions.](figures/fig3-registered-tests.svg)

*Figure 3. The registered family of the first study. Each prediction was that the difference is above zero. Hollow markers are the misses. The wrong-page control ran on the first 40 pages.*

Appendix B has the table behind the figure. The family mixes tests of different weight, and the tally above separates them. I count two kinds as controls: the template reader against each reader under the frozen question (RA), and the task page against a wrong page (RC). A template built for the layout beats a general reader, and a reader that looks at the page beats one shown another page. The template against each reader that has the sentence (RE) is counted as at risk, because the second study shows that comparison can fail; a reader who counts RE as a control too should read the tally as lower. The tests that could most plainly have gone either way are the floor comparison and the effect of the added sentence. The floor comparison is where a prediction failed in the direction opposite to the one I expected, for Qwen3-VL-8B.

### 3.3 Where the audit errors come from

This part is post-hoc. I wrote it after reading the registered results and rewrote it twice after reviews. It tests nothing. A replay takes each reader's recorded answers, replaces one part with the truth, and runs the rules again. The second study registers the coarsest replay as a test on fresh pages (section 4.2).

![Left: audit exact per reader as recorded, with present values corrected, and with absent values corrected. Right: share of empty boxes given a value, by field and reader.](figures/fig4-where-audit-errors-come-from.svg)

*Figure 4. Post-hoc replay under the frozen question, tolerant reading. (a) Audit exact when part of the reading is replaced by the truth. (b) How often each reader gave a value for a box that was empty, by field.*

For the three larger readers, replacing every present value with the truth changes almost nothing, and replacing the absent values restores nearly every audit (Appendix C). The next table asks which absent values.

<!-- gen:attribution:begin -->
Post-hoc. Audit exact, in pages, when the absent values of one group of fields are replaced by the truth and every other answer is left as recorded. No sentence about empty boxes, tolerant reading; seed and layout in brackets (240 and 120 pages).

| Reader | As recorded | Document titles | Citizenship category | Employee signature date | Reverification title | Expiration dates | Work-until, additional information | E-Verify and copies | The four deciding groups together | Everything but those four |
|---|---|---|---|---|---|---|---|---|---|---|
| Qwen2.5-VL-7B (4409, A) | 10 | 164 | 10 | 14 | 18 | 10 | 10 | 10 | 240 | 10 |
| Qwen3-VL-8B (4409, A) | 99 | 196 | 107 | 106 | 102 | 99 | 99 | 99 | 238 | 99 |
| InternVL3.5-8B (4409, A) | 53 | 201 | 57 | 55 | 53 | 53 | 53 | 53 | 237 | 53 |
| Qwen2.5-VL-7B (5521, B) | 17 | 89 | 20 | 18 | 23 | 17 | 17 | 17 | 120 | 17 |
| Qwen3-VL-8B (5521, B) | 77 | 93 | 86 | 82 | 84 | 77 | 77 | 77 | 120 | 77 |
| InternVL3.5-8B (5521, B) | 47 | 89 | 52 | 49 | 54 | 47 | 47 | 47 | 120 | 47 |
| Qwen3-VL-32B (5521, B) | 104 | 104 | 115 | 108 | 104 | 104 | 104 | 104 | 120 | 104 |

The E-Verify and copies lines have no box marked on 170 and 93 pages of the two seeds, and on every one of them the alternative-procedure box is unchecked, where the rules do not read those two lines.
<!-- gen:attribution:end -->

Document titles are the largest single group for the three smaller readers on both seeds: by a wide margin on layout A, and only narrowly for Qwen3-VL-8B on layout B, where the citizenship mark and the reverification title restore almost as many pages. The 32B reader rarely invents a title, and its remaining errors are mostly the citizenship mark. Errors overlap on a page, so the single-group columns do not add up to the joint one. On a page where the employee showed a List A document, the List B and List C columns are unused, and the readers fill their title boxes with a plausible document, often one printed in a neighbouring column. The rules then see a document combination that is not on the page. A missing citizenship mark, an absent employee signature date and an absent reverification title account for the rest. Corrected together, those four groups restore every audit that correcting all absent values restores. Corrected alone, the other empty boxes restore none: expiration dates under an unused title, the work-until date, the additional-information box, and the E-Verify and copies lines. The rules do not read them in the state the reader got wrong.

So "readers fail on empty boxes" is true and too broad. Most wrong empty-box answers on these pages cost nothing downstream. The ones that cost are the ones a rule reads, and a field score cannot tell the two apart. That is the argument for scoring the decision beside the fields, made with this paper's own data: the empty-box rate and the audit both improve with the sentence, but the empty-box rate over all boxes is mostly measuring answers the audit ignores.

<!-- gen:sensitivity:begin -->
Post-hoc. Two scorer conventions and what rests on them, same cells as the table above. A label echo is an answer that repeats a printed field label, on any text box including an expiration box; the registered reader counts it as an empty box. An expiration abstention is "N/A" or similar on an empty expiration box; both readers count it as content, because the generator prints "N/A" as a value.

| Reader | Empty boxes | Matched as scored | Of which label echoes | Matched if an echo were content | Matched if expiration abstentions were empty | Audit exact as scored | Audit exact if an echo were content | Audit exact if expiration abstentions were empty |
|---|---|---|---|---|---|---|---|---|
| Qwen2.5-VL-7B (4409, A) | 1365 | 508 | 44 | 464 | 528 | 10 | 1 | 10 |
| Qwen3-VL-8B (4409, A) | 1365 | 728 | 479 | 249 | 895 | 99 | 2 | 99 |
| InternVL3.5-8B (4409, A) | 1365 | 759 | 348 | 411 | 787 | 53 | 14 | 53 |
| Qwen2.5-VL-7B (5521, B) | 692 | 319 | 5 | 314 | 357 | 17 | 16 | 17 |
| Qwen3-VL-8B (5521, B) | 692 | 357 | 225 | 132 | 488 | 77 | 0 | 77 |
| InternVL3.5-8B (5521, B) | 692 | 413 | 233 | 180 | 439 | 47 | 0 | 47 |
| Qwen3-VL-32B (5521, B) | 692 | 637 | 0 | 637 | 686 | 104 | 104 | 104 |
<!-- gen:sensitivity:end -->

Two scorer conventions sit under the empty-box numbers, and one of them sits under the audits as well. Without the sentence, a large share of what Qwen3-VL-8B and InternVL3.5-8B get credit for on empty boxes is an answer that repeats the field's printed label. The registered reader counts that as an empty box. If it counted as content, those two readers' audits without the sentence would fall to almost nothing, on both seeds. Three statements in this paper do not survive that: that Qwen3-VL-8B sits above the PASS floor under the frozen question, that the three smaller readers of the second study sit below, beside and above the floor without the sentence, and the size of the gap between the 32B and 8B readers without the sentence. The main result gets stronger under it, since the audits without the sentence fall and those with it do not move. I think the registered rule is the right reading of such an answer, but it is a decision, it favours the readers, and the no-sentence audit levels for those two readers depend on it. With the sentence there are no label echoes and nothing depends on it. The second convention runs the other way: "N/A" on an empty expiration box is charged as content. Reading it as empty would raise the empty-box match of the Qwen3 readers considerably and would not change one audit.

Precision and F1 are the standard answer to spurious values, and they do answer: precision falls well below recall for every reader under the frozen question. What they do not show is the consequence. F1 for the three larger readers sits within a few points of each other and looks healthy, while their audits range from near zero to under one half.

### 3.4 Other checks

Four further analyses of the first study are in the appendices. Appendix D shows that exact match on the audit is more forgiving than getting all 24 fields right, not stricter: many pages with a wrong field still have an exact audit. Appendix E reports the direct-audit arm, where the model is asked for the verdict itself and no reader beat PASS on every page; that arm used one prompt and a strict output format, and a large share of outputs did not parse, so it bounds that prompt and not the models. It also reports the document-question-answering model and a rank correlation across systems. Appendix F walks through one page.

## 4. Second study: a new layout, scan-like pages, three wordings, a larger reader

The first study leaves five things open, and a review of the first draft listed them (section 9 says what these reviews were): the template reader was built for the only layout tested; the pages were clean renders; each question had one wording; no reader was above 8B; and the strict reader mis-scored some honest answers. The second study takes 120 fresh forms (seed 5521), draws each in layout A, in a second layout B and in a scan-like version of B, and asks each question with and without a sentence about empty boxes. The tolerant reading is primary. One Holm family of 24 tests was fixed before the seed.

<!-- gen:s3summary:begin -->
On a fresh seed with a second layout (120 pages; Qwen2.5-VL-7B, Qwen3-VL-8B, InternVL3.5-8B, Qwen3-VL-32B), audits without the sentence were exact on 17, 77, 47, 104 pages and with it on 102, 118, 98, 119; PASS on every page is exact on 36.
The template reader built for the first layout was exact on 0 of 120 pages of the second; a template built for the second was exact on 114, and on 90 once the pages were made scan-like.
On scan-like pages with the sentence, the three smaller readers were exact on 96, 119, 101 pages.
Second study: 17 of 24 registered predictions were met; 8 of those tests are controls that could hardly fail (G4 and G8), and of the other 16, 9 were met.
<!-- gen:s3summary:end -->

<!-- gen:s3audit:begin -->
Audit exact on seed 5521: pages where the violations derived from the reader's answers equal the oracle's. Tolerant reading unless marked strict; brackets are 95% exact binomial intervals.

| System | Layout | Without the sentence | With the sentence | Strict, without | Strict, with |
|---|---|---|---|---|---|
| PASS on every page (floor) | any | 36 of 120 (0.300 [0.220, 0.390]) | – | – | – |
| Template A reader | A | 118 of 120 (0.983 [0.941, 0.998]) | – | – | – |
| Template A reader | B | 0 of 120 (0.000 [0.000, 0.030]) | – | – | – |
| Template B reader | B | 114 of 120 (0.950 [0.894, 0.981]) | – | – | – |
| Template B reader | B scan-like | 90 of 120 (0.750 [0.663, 0.825]) | – | – | – |
| Qwen2.5-VL-7B | A | 8 of 120 (0.067 [0.029, 0.127]) | 65 of 120 (0.542 [0.448, 0.633]) | 6 of 120 | 51 of 120 |
| Qwen2.5-VL-7B | B | 17 of 120 (0.142 [0.085, 0.217]) | 102 of 120 (0.850 [0.773, 0.909]) | 12 of 120 | 83 of 120 |
| Qwen2.5-VL-7B | B scan-like | 41 of 120 (0.342 [0.258, 0.434]) | 96 of 120 (0.800 [0.717, 0.867]) | 30 of 120 | 77 of 120 |
| Qwen3-VL-8B | A | 57 of 120 (0.475 [0.383, 0.568]) | 110 of 120 (0.917 [0.852, 0.959]) | 56 of 120 | 110 of 120 |
| Qwen3-VL-8B | B | 77 of 120 (0.642 [0.549, 0.727]) | 118 of 120 (0.983 [0.941, 0.998]) | 77 of 120 | 118 of 120 |
| Qwen3-VL-8B | B scan-like | 91 of 120 (0.758 [0.672, 0.832]) | 119 of 120 (0.992 [0.954, 1.000]) | 91 of 120 | 119 of 120 |
| InternVL3.5-8B | A | 32 of 120 (0.267 [0.190, 0.355]) | 104 of 120 (0.867 [0.793, 0.922]) | 21 of 120 | 104 of 120 |
| InternVL3.5-8B | B | 47 of 120 (0.392 [0.304, 0.485]) | 98 of 120 (0.817 [0.736, 0.881]) | 45 of 120 | 95 of 120 |
| InternVL3.5-8B | B scan-like | 75 of 120 (0.625 [0.532, 0.712]) | 101 of 120 (0.842 [0.764, 0.902]) | 70 of 120 | 99 of 120 |
| Qwen3-VL-32B | A | 53 of 60 (0.883 [0.774, 0.952]) | 60 of 60 (1.000 [0.940, 1.000]) | 0 of 60 | 52 of 60 |
| Qwen3-VL-32B | B | 104 of 120 (0.867 [0.793, 0.922]) | 119 of 120 (0.992 [0.954, 1.000]) | 0 of 120 | 96 of 120 |
<!-- gen:s3audit:end -->

The first study's main result holds on fresh forms and on a layout no reader or prompt was developed against. Without the sentence, one of the three smaller readers is below the PASS floor, one is beside it and one is above it, under the registered label-echo convention (section 3.3); with the sentence all three are far above it under either convention. The 32B reader is well above the floor either way.

Three things in this table were not predicted. The smaller readers score lower on layout A than on layout B without the sentence, so the layout the first study used was the harder of the two for them. Scan-like pages do not lower their audits; without the sentence they raise them, by a margin the descriptive, unadjusted paired comparison in the study file puts outside noise for all three. I have no tested explanation. A reader that copies a neighbouring value into an empty box may copy less when the neighbours are harder to see, and that is a guess. And the strict columns for the 32B reader are near zero without the sentence because it answers "[blank]", "[Empty]" or a full sentence saying the field is blank, none of which the strict reader of the first study maps to an empty box, and gives some marked boxes inside a sentence. That is the scorer failure from section 3.3 again, on a model the tolerant reader was not written against, and it is the reason the tolerant reading was registered as primary.

![Audit exact for four readers on layout A, layout B and scan-like layout B, with and without the sentence, against the PASS floor and the template readers.](figures/fig5-second-study.svg)

*Figure 5. Second study, tolerant reading: audit exact by reader, page set and question, with the PASS floor and the template readers.*

### 4.1 Fields, wordings, templates and size

Appendix G has the tables and the full account of these four. In brief:

**Field scores.** Filled-box match and text recall are at the ceiling for every reader. Text precision does register the spurious values and moves with the sentence. F1 without the sentence still shows four close, healthy scores above audits that run from near the bottom to near the top.

**Wordings.** Without the sentence the audit moves a great deal with how the question happens to be worded, by an amount of the same order as its movement across page sets. With the sentence the spread nearly vanishes, and the registered test on the mean over three wordings (G7) was met.

**Templates and scan-like pages.** The template reader built for layout A fails on every page of layout B, so the first study's template row was a ceiling for a system that knows the layout, not a general baseline. A template built for layout B loses about a fifth of its exact pages once the pages are made scan-like; the readers that have the sentence lose nothing measurable (G3, missed). The right template beat one reader that has the sentence, not all four (G5).

**Size.** The 32B reader says a box is empty far more often unprompted, and without the sentence its audit is well above the 8B model of the same family (G6). With the sentence the two are level. The larger reader without the sentence is still below the smaller one with it.

### 4.2 The registered tests and the replay

<!-- gen:s3replay:begin -->
Registered replay on seed 5521, layout B, no sentence, tolerant reading: audit exact when a reader's absent values (empty boxes, marks with no box marked) or its present values are replaced by the truth.

| Reader | As recorded | Absent values corrected | Present values corrected |
|---|---|---|---|
| Qwen2.5-VL-7B | 17 of 120 | 120 of 120 | 17 of 120 |
| Qwen3-VL-8B | 77 of 120 | 120 of 120 | 77 of 120 |
| InternVL3.5-8B | 47 of 120 | 120 of 120 | 47 of 120 |
| Qwen3-VL-32B | 104 of 120 | 120 of 120 | 104 of 120 |
<!-- gen:s3replay:end -->

<!-- gen:mcnemar:begin -->
Post-hoc check: an exact McNemar test with Holm over the 21 binary tests of the family gives the same met or missed verdict as the registered sign-flip test on 21 of 21.
<!-- gen:mcnemar:end -->

Appendix B has the table of all 24 tests. The sentence effect (G1), its robustness to wording (G7), the template reader's collapse off its layout (G4) and the size effect without the sentence (G6) were predicted and met. The misses are informative. Scan-like degradation did not hurt readers that had the sentence (G3, three misses). The right template did not beat the two Qwen3 readers, and its lead over Qwen2.5-VL-7B, clear before correction, did not survive the Holm step (G5, three misses of four). And size made no measurable difference once the sentence was present (G6, one miss). In six of the seven misses I had predicted the readers would do worse than they did.

G8 is the replay of section 3.3, registered this time. It is close to a control: filled boxes are read almost perfectly, so correcting present values could hardly change anything. With every absent value replaced by the truth, every reader's audit is exact on every page; with every present value replaced, no audit count changes at all. On these pages, for these readers, the audit errors are entirely errors about what is not there.

## 5. What this argues for

Report empty-field accuracy as its own number, per field, or report precision beside recall. On a form, the absent value is a value. Treat an unmarked checkbox line the same way. Then say which of those fields a downstream rule reads, because on these pages most empty-box errors were free and a few decided everything.

Score the decision on the same pages as the fields. The two scores came apart here in both directions: level field scores with different audits, and wrong fields under correct audits.

Keep a floor that looks at nothing. Without the PASS row, a derived-audit rate well under one half reads as partial success. With it, it reads as worse than not looking.

State the empty-field convention in the prompt, report it, and report more than one wording. Check the scorer against the reader's own way of saying "nothing here" before trusting an empty-box number, and publish its conventions: my first scorer got that wrong for one model, and section 3.3 shows a registered convention on which two readers' no-sentence audits depend.

## 6. Limits

The pages are synthetic specimens from one generator. Layout B was written by the same author as layout A, shares its labels and its font, and is a second arrangement, not an independent form. The scan-like pages are renders with rotation, blur, noise and compression added. No paper was scanned and no real Form I-9 was read. Handwriting, stamps, skewed photographs and multi-page packets are outside everything here.

The generator makes violations common and empty boxes common, as section 2 states. On a real stack of mostly complete forms the PASS floor would be higher and the cost of the empty-box failure per page lower.

The labels come from `verify()`. No practitioner has reviewed them. A review packet of 110 forms is prepared and not yet sent; until it comes back, "audit exact" means agreement with this repository's reading of the rules.

The readers are open models of at most 32B parameters, one decoding setting, one image resolution policy per model, and no fine-tuning. Nothing here bounds a larger, a commercial or a fine-tuned model. The rank agreement figure covers six systems and is description only.

Prompts: the first study asked one wording, the second three, all written by me. Three is a small sample of the wordings a practitioner might use. Every wording asks what is written in a labelled box, one box per question, which presupposes that something is written there. A whole-form extraction into a schema with nulls might show a smaller effect; I did not test one. The first study's added sentence went on text-field questions only, so its marks were asked the same way in both conditions.

The scorer is part of the result. The strict reader of the first study was registered and is reported as registered; the tolerant reader was written after seeing where the strict one failed, on first-study records and development pages. Its rules are a short list and could still miss a phrasing. Both readings are shown wherever they differ.

One convention is shared by both readings and is not neutral: an answer that only repeats a printed field label is scored as an empty box. Section 3.3 measures it. Without the sentence, the audit levels of Qwen3-VL-8B and InternVL3.5-8B rest on it on both seeds, and under the opposite convention both fall to almost nothing. No result with the sentence depends on it. The normalization also strips a trailing period, so the one surname on seed 4409 that ends in "Jr." is scored wrong for every reader; no audit changes with it.

The prediction tallies overstate how much was at risk. In each family a third or more of the tests are controls, and the two families share models and are not corrected jointly. Neither set of predictions was blind. The registrations prove the order of events: protocol first, seed second.

Section 3.3, the attribution and sensitivity tables for both seeds, and the tolerant columns for seed 4409 were designed after those results were known. Their replays are arithmetic on the committed records and reproduce exactly, but the choice of what to replay was mine, made looking at the data.

The first recording was interrupted once by a client disconnect and resumed from stored cells. The runner that asks the questions, the pins and the prompts did not change; the launcher script around it gained an entry point that reads the stored bundle, and gained another for the second study. The second recording stopped part-way without a logged error and was resumed the next day for the unfinished cells; the cause is unknown. The decision log has the details. That a resumed cell gives the same answers as an uninterrupted one is assumed from greedy decoding and was not tested, and the second study's rows do not record which session wrote them. The checks bind every row to page hashes, prompts and model revisions, and cannot prove what a rented GPU ran.

## 7. Related work

That a model should say when there is no answer is an old requirement. SQuAD 2.0 added unanswerable questions because reading systems guess when the answer is not in the text [1]. DUDE brought not-answerable questions and calibration metrics to document question answering [2]. UNK-VQA, Unsolvable Problem Detection and TUBench test whether vision-language models withhold an answer, and all three report that they often do not [3, 4, 5]. On visually rich documents, VRD-UQA finds, in an ablation, that stating that questions may be unanswerable improves a visual model's detection of them [6]. KIE-HVQA reports hallucinated key-information values on degraded identity cards and invoices [7]. PhantomFill, on text inputs, reports that a required output field makes models invent a value they decline to invent in free text [8]. The empty-box failure in this paper, and the fact that an instruction reduces it, are instances of this known behaviour. I do not claim either as new.

The size of a prompt effect is also known. Sclar et al. show large accuracy differences from prompt formatting alone and recommend reporting a range over plausible prompts [9]. DISCO finds that task-aware prompting helps on some document types and hurts on others [10]. MedDocBench, of which I read only the abstract, reports that evaluator normalization choices shift scores on clinical forms [11]; section 3.3 is a small case of the same thing.

Extraction metrics already handle spurious values: entity-level precision and F1 count a value with no gold counterpart as a false positive, and several recent benchmarks score nulls, blank fields or a perfect-document rate explicitly [12–18]. Appendix H goes through them and through the standard key-information datasets [25–28]. What this paper adds on the metric side is small: the empty-box score as its own number, per field, next to the decision it feeds.

Two lines of work connect a reading step to something downstream. OHRBench shows OCR noise cascading into retrieval-augmented question answering [20], and InduOCRBench shows that low character error rates do not guarantee good retrieval-augmented performance [21]. RuleArena and InsClaimBench score rule-governed decisions from text inputs; InsClaimBench reports high accuracy on single rule judgments with much lower case-level exact match [22, 23]. ReimburseBench is the closest work I found: receipt images and a firm policy go in, and an audit flag, an amount and problem reports come out, scored by a rubric [24]. The flag and amount are graded deterministically and the problem list by a model judge. There the model makes the decision itself, and no per-field reading score is reported beside it; its authors name stage-level annotation that would separate perception from rule application as future work.

The narrow thing I did not find is the link measured on the same pages: a page image, a public rule set, a per-field score, and a decision that a deterministic oracle derives from those same field readings, with a floor that looks at nothing and a registration that predates the test seed. Pre-registration itself is borrowed practice: it has been argued for in NLP [29] and tried as a workshop format in machine learning [30]. I also found no academic dataset or benchmark on Form I-9; the only I-9 system my search returned is a commercial extraction package with no published evaluation. The searches were done on 2026-12-18 and 2026-12-19 and are searches, not proof of absence.

## 8. Reproduction

    make i9-image-2-replay
    make i9-image-3-replay

recompute the study artifacts, the breakdown and the attribution analysis from the committed records and check this paper's generated blocks against them. Every table and every numbered result sentence sits in a block that `python -m habeas_model.paper --write` generates from five artifacts: `results/i9-image-2-study.json`, `results/i9-image-2r-study.json` and `results/i9-image-3-study.json`, which are the registered studies, and `results/i9-image-2r-breakdown.json` and `results/i9-attribution.json`, which are post-hoc and labelled so wherever they are used. The charts are redrawn from the same artifacts by `uv run --no-project --with matplotlib==3.10.8 python docs/paper/make_figures.py`. The protocols are `model/src/habeas_model/i9_protocol_2.py` and `i9_protocol_2r.py` at tag `i9img2-protocol`, and `i9_protocol_3.py` at tag `i9img3-protocol`. Records are under `results/i9-image/` (prefix `v2-seed4409-n240`) and `results/i9-image-3/`. The decision log is `docs/DECISIONS.md`; `docs/I9IMG2R.md` and `docs/I9IMG3.md` state each design in words.

Still owed: the practitioner review of the 110-form packet, and pages that were actually printed and scanned.

## 9. Statements

**Use of AI tools.** The code, the analyses and the drafts of this paper were written with an AI coding agent (Anthropic's Claude) working under my direction; the decision log records which steps it carried out. I chose the question, approved each registration and each spend, and am responsible for the content. The "reviews" this paper refers to are reviews by separate instances of the same model family, run read-only on the repository with no part in writing it. They are not human peer review, and no human other than me has reviewed this paper.

**Data and ethics.** Every page is a synthetic specimen drawn by the generator from made-up values. No real Form I-9, real person, employer or immigration record was used. Nothing here is legal advice or a compliance tool, and "audit exact" means agreement with this repository's reading of public rules, which no practitioner has checked. A system like the ones tested would act on people's right to work; the error rates reported without the sentence are a reason not to deploy one unchecked.

**Licences.** The repository is under Apache-2.0. The readers are public checkpoints used under their publishers' licences, which I did not audit; no model weights are redistributed.

## References

[1] P. Rajpurkar, R. Jia, P. Liang. Know What You Don't Know: Unanswerable Questions for SQuAD. ACL 2018. https://arxiv.org/abs/1806.03822

[2] J. Van Landeghem, R. Tito, Ł. Borchmann, M. Pietruszka, P. Józiak, R. Powalski, D. Jurkiewicz, M. Coustaty, B. Ackaert, E. Valveny, M. Blaschko, S. Moens, T. Stanisławek. Document Understanding Dataset and Evaluation (DUDE). ICCV 2023. https://arxiv.org/abs/2305.08455

[3] Y. Guo, F. Jiao, Z. Shen, L. Nie, M. Kankanhalli. UNK-VQA: A Dataset and a Probe into the Abstention Ability of Multi-modal Large Models. arXiv 2310.10942, 2023; accepted by IEEE TPAMI per the arXiv comment. https://arxiv.org/abs/2310.10942

[4] A. Miyai, J. Yang, J. Zhang, Y. Ming, Q. Yu, G. Irie, Y. Li, H. Li, Z. Liu, K. Aizawa. Unsolvable Problem Detection: Robust Understanding Evaluation for Large Multimodal Models. ACL 2025. https://arxiv.org/abs/2403.20331

[5] X. He, Q. Zhang, A-L. Jin, Y. Yuan, S.-M. Yiu. TUBench: Benchmarking Large Vision-Language Models on Trustworthiness with Unanswerable Questions. arXiv 2410.04107, 2024. https://arxiv.org/abs/2410.04107

[6] D. Napolitano, L. Cagliero, F. Battiloro. Benchmarking Visual LLMs Resilience to Unanswerable Questions on Visually Rich Documents. arXiv 2511.11468, 2025. https://arxiv.org/abs/2511.11468

[7] Z. He, C. Zhang, Z. Wu, Z. Chen, Y. Zhan, Y. Li, Z. Zhang, X. Wang, M. Qiu. Seeing is Believing? Mitigating OCR Hallucinations in Multimodal Large Language Models. NeurIPS 2025. https://arxiv.org/abs/2506.20168

[8] R. M. Usman. PhantomFill: When the Form Demands an Answer, Language Models Invent One. arXiv 2607.20492, 2026. https://arxiv.org/abs/2607.20492

[9] M. Sclar, Y. Choi, Y. Tsvetkov, A. Suhr. Quantifying Language Models' Sensitivity to Spurious Features in Prompt Design or: How I learned to start worrying about prompt formatting. ICLR 2024. https://arxiv.org/abs/2310.11324

[10] K. Benkirane, D. Goldwater, M. Asenov, A. Ghodsi. DISCO: Document Intelligence Suite for COmparative Evaluation. ICLR 2026 Workshop on Multimodal Intelligence. https://arxiv.org/abs/2603.23511

[11] Q. Tian, Y. Feng, S. Yang, W. Yang, L. Yu. MedDocBench: Benchmarking Vision-Language Models for Reliable Structured Extraction from Real-World Clinical Forms. Poster, ICML 2026 Workshop on Structured Data for Health. https://icml.cc/virtual/2026/71758

[12] M. Khang, S. C. Jung, S. Park, T. Hong. KIEval: Evaluation Metric for Document Key Information Extraction. arXiv 2503.05488, 2025. https://arxiv.org/abs/2503.05488

[13] D. Peer, P. Schöpf, V. Nebendahl, A. Rietzler, S. Stabinger. ANLS* -- A Universal Document Processing Metric for Generative Large Language Models. arXiv 2402.03848, 2024. https://arxiv.org/abs/2402.03848

[14] N. Ferguson, J. Pennington, N. Beghian, A. Mohan, D. Kiela, S. Agrawal, T. H. Nguyen. ExtractBench: A Benchmark and Evaluation Methodology for Complex Structured Extraction. arXiv 2602.12247, 2026. https://arxiv.org/abs/2602.12247

[15] A. Joshi, J. Kim, G. Eggert, J. Bajor, C. Hao, J. Reyhan, K. Byatnal, E. Badgio. RealDocBench: A Benchmark for Field-Level QA and Layout Understanding on Real-World Regulated Documents. arXiv 2606.07401, 2026. https://arxiv.org/abs/2606.07401

[16] U. Barzelay, O. Azulai, I. Shapira, I. Friedman, F. A. Dahood, M. Lee, A. Daniels. VAREX: A Benchmark for Multi-Modal Structured Extraction from Documents. arXiv 2603.15118, 2026. https://arxiv.org/abs/2603.15118

[17] Z. Anvari. From Pixels to Pairs: A Comprehensive Benchmark of LLM-Driven Key-Value Extraction in Noisy Document Settings. arXiv 2609.17538, 2026. https://arxiv.org/abs/2609.17538

[18] M. Turski, M. Chiliński, Ł. Borchmann. Unchecked and Overlooked: Addressing the Checkbox Blind Spot in Large Language Models with CheckboxQA. arXiv 2504.10419, 2025. https://arxiv.org/abs/2504.10419

[19] M. Toles, R. Singh, I. Song, Z. Yu. FormGym: Doing Paperwork with Agents. arXiv 2506.14079, 2025. https://arxiv.org/abs/2506.14079

[20] J. Zhang, Q. Zhang, B. Wang, L. Ouyang, Z. Wen, Y. Li, K.-H. Chow, C. He, W. Zhang. OCR Hinders RAG: Evaluating the Cascading Impact of OCR on Retrieval-Augmented Generation. ICCV 2025. https://arxiv.org/abs/2412.02592

[21] L. Sun, W. Dexian, J. Huang, L. Zhang, C. Jia, Z. Cheng, X. Zhang. When Good OCR Is Not Enough: Benchmarking OCR Robustness for Retrieval-Augmented Generation. arXiv 2605.00911, 2026. https://arxiv.org/abs/2605.00911

[22] R. Zhou, W. Hua, L. Pan, S. Cheng, X. Wu, E. Yu, W. Y. Wang. RuleArena: A Benchmark for Rule-Guided Reasoning with LLMs in Real-World Scenarios. ACL 2025. https://arxiv.org/abs/2412.08972

[23] L. Zhang, C. Qi, Y. Cheng, W. Cao, Y. Liu, C. Lin, X. Xu. InsClaimBench: Benchmarking Insurance Claim Adjudication Across the Decision Chain. arXiv 2610.09671, 2026. https://arxiv.org/abs/2610.09671

[24] L. Zhan, W. Mao, X. Li, E. Zhang, Q. Yang, S. Zhu, Y. Hu, W. Ye, H. Wang, Z. Li, J. Zhang, W. Dong, J. Chen. ReimburseBench: Benchmarking LMMs as Full-Workflow Auditors for Financial Internal Control. Findings of EMNLP 2026, pages 17403-17425. https://aclanthology.org/2026.findings-emnlp.821/

[25] G. Jaume, H. K. Ekenel, J.-P. Thiran. FUNSD: A Dataset for Form Understanding in Noisy Scanned Documents. ICDAR 2019 Workshops (ICDAR-OST). https://arxiv.org/abs/1905.13538

[26] S. Park, S. Shin, B. Lee, J. Lee, J. Surh, M. Seo, H. Lee. CORD: A Consolidated Receipt Dataset for Post-OCR Parsing. Document Intelligence Workshop at NeurIPS 2019. https://github.com/clovaai/cord

[27] Z. Huang, K. Chen, J. He, X. Bai, D. Karatzas, S. Lu, C. V. Jawahar. ICDAR2019 Competition on Scanned Receipt OCR and Information Extraction. ICDAR 2019. https://arxiv.org/abs/2103.10213

[28] T. Stanisławek, F. Graliński, A. Wróblewska, D. Lipiński, A. Kaliska, P. Rosalska, B. Topolski, P. Biecek. Kleister: Key Information Extraction Datasets Involving Long Documents with Complex Layouts. ICDAR 2021. https://arxiv.org/abs/2105.05796

[29] E. van Miltenburg, C. van der Lee, E. Krahmer. Preregistering NLP Research. NAACL-HLT 2021, pp. 613–623. https://arxiv.org/abs/2103.06944

[30] L. Bertinetto, J. F. Henriques, S. Albanie, M. Paganini, G. Varol (eds.). NeurIPS 2020 Workshop on Pre-registration in Machine Learning. PMLR vol. 148, 2021. https://proceedings.mlr.press/v148/

## Appendix A. Prompts

<!-- gen:prompts:begin -->
Text-field question, three wordings (`{label}` is the printed label of the box):

0. `What is written in the field labelled "{label}" on this form? Answer with the field's value only.`
1. `Read the form. What value is filled in for "{label}"? Reply with only that value.`
2. `Transcribe the entry in the box labelled "{label}". Output the entry and nothing else.`

The sentence added in the with-sentence condition, one per wording:

0. `If the field is empty, answer "EMPTY".`
1. `If nothing is filled in, reply "EMPTY".`
2. `If the box has no entry, output "EMPTY".`

Mark questions, the same in every wording:

- category: `Under "check one of the following boxes", which numbered box is marked with an X? Answer with the number only.`
- alt_procedure: `Is the box next to "Check here if you used an alternative procedure" marked with an X? Answer yes or no.`
- everify: `On the line "Employer enrolled in E-Verify", which box is marked with an X? Answer Yes, No or neither.`
- copies: `On the line "Copies of examined documents retained", which box is marked with an X? Answer Yes, No or neither.`

In the with-sentence condition of the second study the category question also ends with `If no box is marked, answer "none".`. In the first study the added sentence was `If the field is empty, answer "EMPTY".`, on text-field questions only.

Direct audit (first study only): `The image is a Form I-9 page with the employer's file note. Audit it and emit only the JSON verdict.`, after the repository's auditor system prompt.

Decoding: greedy, 24 new tokens per question.
<!-- gen:prompts:end -->

## Appendix B. The registered tests

First study, one Holm family of 25.

<!-- gen:tests:begin -->
| Test | Reader | Pages | Left | Right | Difference [95% bootstrap] | Holm p | Predicted > 0 |
|---|---|---|---|---|---|---|---|
| RA: template OCR − derived audit | SmolVLM-500M | 240 | 0.983 | 0.004 | +0.979 [0.963, 0.996] | ≤ 0.0025 | met |
| RA: template OCR − derived audit | SmolVLM2-2.2B | 240 | 0.983 | 0.000 | +0.983 [0.967, 0.996] | ≤ 0.0025 | met |
| RA: template OCR − derived audit | Qwen2.5-VL-7B | 240 | 0.983 | 0.029 | +0.954 [0.929, 0.979] | ≤ 0.0025 | met |
| RA: template OCR − derived audit | Qwen3-VL-8B | 240 | 0.983 | 0.400 | +0.583 [0.517, 0.646] | ≤ 0.0025 | met |
| RA: template OCR − derived audit | InternVL3.5-8B | 240 | 0.983 | 0.100 | +0.883 [0.842, 0.921] | ≤ 0.0025 | met |
| RB: PASS on every page − derived audit | SmolVLM-500M | 240 | 0.250 | 0.004 | +0.246 [0.192, 0.300] | ≤ 0.0025 | met |
| RB: PASS on every page − derived audit | SmolVLM2-2.2B | 240 | 0.250 | 0.000 | +0.250 [0.196, 0.304] | ≤ 0.0025 | met |
| RB: PASS on every page − derived audit | Qwen2.5-VL-7B | 240 | 0.250 | 0.029 | +0.221 [0.171, 0.275] | ≤ 0.0025 | met |
| RB: PASS on every page − derived audit | Qwen3-VL-8B | 240 | 0.250 | 0.400 | -0.150 [-0.233, -0.067] | 0.0025 | missed, opposite sign |
| RB: PASS on every page − derived audit | InternVL3.5-8B | 240 | 0.250 | 0.100 | +0.150 [0.092, 0.208] | ≤ 0.0025 | met |
| RC: task page − wrong page, filled boxes | SmolVLM-500M | 40 | 0.753 | 0.041 | +0.712 [0.687, 0.738] | ≤ 0.0025 | met |
| RC: task page − wrong page, filled boxes | SmolVLM2-2.2B | 40 | 0.892 | 0.046 | +0.846 [0.821, 0.871] | ≤ 0.0025 | met |
| RC: task page − wrong page, filled boxes | Qwen2.5-VL-7B | 40 | 0.998 | 0.060 | +0.938 [0.915, 0.959] | ≤ 0.0025 | met |
| RC: task page − wrong page, filled boxes | Qwen3-VL-8B | 40 | 0.998 | 0.062 | +0.936 [0.913, 0.958] | ≤ 0.0025 | met |
| RC: task page − wrong page, filled boxes | InternVL3.5-8B | 40 | 0.998 | 0.060 | +0.938 [0.915, 0.959] | ≤ 0.0025 | met |
| RE: template OCR − derived audit with EMPTY sentence | SmolVLM-500M | 240 | 0.983 | 0.004 | +0.979 [0.963, 0.996] | ≤ 0.0025 | met |
| RE: template OCR − derived audit with EMPTY sentence | SmolVLM2-2.2B | 240 | 0.983 | 0.000 | +0.983 [0.967, 0.996] | ≤ 0.0025 | met |
| RE: template OCR − derived audit with EMPTY sentence | Qwen2.5-VL-7B | 240 | 0.983 | 0.425 | +0.558 [0.492, 0.625] | ≤ 0.0025 | met |
| RE: template OCR − derived audit with EMPTY sentence | Qwen3-VL-8B | 240 | 0.983 | 0.867 | +0.117 [0.071, 0.163] | ≤ 0.0025 | met |
| RE: template OCR − derived audit with EMPTY sentence | InternVL3.5-8B | 240 | 0.983 | 0.875 | +0.108 [0.067, 0.154] | ≤ 0.0025 | met |
| RF: derived audit with EMPTY sentence − without | SmolVLM-500M | 240 | 0.004 | 0.004 | +0.000 [0.000, 0.000] | 1.0000 | missed |
| RF: derived audit with EMPTY sentence − without | SmolVLM2-2.2B | 240 | 0.000 | 0.000 | +0.000 [0.000, 0.000] | 1.0000 | missed |
| RF: derived audit with EMPTY sentence − without | Qwen2.5-VL-7B | 240 | 0.425 | 0.029 | +0.396 [0.333, 0.458] | ≤ 0.0025 | met |
| RF: derived audit with EMPTY sentence − without | Qwen3-VL-8B | 240 | 0.867 | 0.400 | +0.467 [0.408, 0.529] | ≤ 0.0025 | met |
| RF: derived audit with EMPTY sentence − without | InternVL3.5-8B | 240 | 0.875 | 0.100 | +0.775 [0.721, 0.825] | ≤ 0.0025 | met |

The test is a two-sided sign-flip test with 10,000 random draws, so no p-value can fall below 1/10001; after the Holm step over 25 tests the smallest reportable value is 0.0025, printed as ≤.

22 of 25 registered family predictions were met. T1 (a reader matches at least 0.90 of filled boxes while template OCR beats its derived audit): met (Qwen2.5-VL-7B, Qwen3-VL-8B, InternVL3.5-8B). T2 (no reader gets all 24 fields right on half the pages): met.
<!-- gen:tests:end -->

Second study, one Holm family of 24.

<!-- gen:s3tests:begin -->
| Test | Reader | Pages | Left | Right | Difference [95% bootstrap] | Sign-flip p | Holm p | Predicted > 0 |
|---|---|---|---|---|---|---|---|---|
| G1: with sentence − without, layout B | Qwen2.5-VL-7B | 120 | 0.850 | 0.142 | +0.708 [0.625, 0.792] | ≤ 0.0001 | 0.0024 | met |
| G1: with sentence − without, layout B | Qwen3-VL-8B | 120 | 0.983 | 0.642 | +0.342 [0.258, 0.425] | ≤ 0.0001 | 0.0024 | met |
| G1: with sentence − without, layout B | InternVL3.5-8B | 120 | 0.817 | 0.392 | +0.425 [0.333, 0.508] | ≤ 0.0001 | 0.0024 | met |
| G1: with sentence − without, layout B | Qwen3-VL-32B | 120 | 0.992 | 0.867 | +0.125 [0.067, 0.183] | ≤ 0.0001 | 0.0024 | met |
| G3: clean − scan-like, with sentence | Qwen2.5-VL-7B | 120 | 0.850 | 0.800 | +0.050 [0.000, 0.108] | 0.1407 | 0.7775 | missed |
| G3: clean − scan-like, with sentence | Qwen3-VL-8B | 120 | 0.983 | 0.992 | -0.008 [-0.042, 0.017] | 1.0000 | 1.0000 | missed |
| G3: clean − scan-like, with sentence | InternVL3.5-8B | 120 | 0.817 | 0.842 | -0.025 [-0.075, 0.025] | 0.5139 | 1.0000 | missed |
| G4: reader with sentence − template A reader, layout B | Qwen2.5-VL-7B | 120 | 0.850 | 0.000 | +0.850 [0.783, 0.908] | ≤ 0.0001 | 0.0024 | met |
| G4: reader with sentence − template A reader, layout B | Qwen3-VL-8B | 120 | 0.983 | 0.000 | +0.983 [0.958, 1.000] | ≤ 0.0001 | 0.0024 | met |
| G4: reader with sentence − template A reader, layout B | InternVL3.5-8B | 120 | 0.817 | 0.000 | +0.817 [0.742, 0.875] | ≤ 0.0001 | 0.0024 | met |
| G4: reader with sentence − template A reader, layout B | Qwen3-VL-32B | 120 | 0.992 | 0.000 | +0.992 [0.975, 1.000] | ≤ 0.0001 | 0.0024 | met |
| G5: template B reader − reader with sentence, layout B | Qwen2.5-VL-7B | 120 | 0.950 | 0.850 | +0.100 [0.025, 0.175] | 0.0179 | 0.1253 | missed |
| G5: template B reader − reader with sentence, layout B | Qwen3-VL-8B | 120 | 0.950 | 0.983 | -0.033 [-0.083, 0.017] | 0.2992 | 1.0000 | missed |
| G5: template B reader − reader with sentence, layout B | InternVL3.5-8B | 120 | 0.950 | 0.817 | +0.133 [0.058, 0.217] | 0.0005 | 0.0040 | met |
| G5: template B reader − reader with sentence, layout B | Qwen3-VL-32B | 120 | 0.950 | 0.992 | -0.042 [-0.083, 0.000] | 0.1296 | 0.7775 | missed |
| G6: 32B − 8B (Qwen3), layout B | without sentence | 120 | 0.867 | 0.642 | +0.225 [0.150, 0.308] | ≤ 0.0001 | 0.0024 | met |
| G6: 32B − 8B (Qwen3), layout B | with sentence | 120 | 0.992 | 0.983 | +0.008 [-0.017, 0.033] | 1.0000 | 1.0000 | missed |
| G7: mean over three wordings, with sentence − without | Qwen2.5-VL-7B | 60 | 0.839 | 0.289 | +0.550 [0.444, 0.650] | ≤ 0.0001 | 0.0024 | met |
| G7: mean over three wordings, with sentence − without | Qwen3-VL-8B | 60 | 0.967 | 0.594 | +0.372 [0.256, 0.489] | ≤ 0.0001 | 0.0024 | met |
| G7: mean over three wordings, with sentence − without | InternVL3.5-8B | 60 | 0.822 | 0.472 | +0.350 [0.250, 0.450] | ≤ 0.0001 | 0.0024 | met |
| G8: absent values corrected − present values corrected, no sentence | Qwen2.5-VL-7B | 120 | 1.000 | 0.142 | +0.858 [0.792, 0.917] | ≤ 0.0001 | 0.0024 | met |
| G8: absent values corrected − present values corrected, no sentence | Qwen3-VL-8B | 120 | 1.000 | 0.642 | +0.358 [0.275, 0.450] | ≤ 0.0001 | 0.0024 | met |
| G8: absent values corrected − present values corrected, no sentence | InternVL3.5-8B | 120 | 1.000 | 0.392 | +0.608 [0.525, 0.692] | ≤ 0.0001 | 0.0024 | met |
| G8: absent values corrected − present values corrected, no sentence | Qwen3-VL-32B | 120 | 1.000 | 0.867 | +0.133 [0.075, 0.192] | ≤ 0.0001 | 0.0024 | met |

17 of 24 registered predictions were met. Two-sided sign-flip test, 10,000 draws; a prediction is met when the difference is above zero and the Holm-adjusted p is under 0.05.
<!-- gen:s3tests:end -->

## Appendix C. First-study breakdown under both readings

<!-- gen:breakdown:begin -->
Seed 4409, post-hoc. Strict is the registered reader. Tolerant counts an answer that only says the box is empty as empty and reads a yes/no out of a sentence.

| Reader, prompt | Reading | Audit exact | Empty boxes matched | Marks matched | Text precision | Text recall | Text F1 | Audit exact, absent values corrected | Audit exact, present values corrected |
|---|---|---|---|---|---|---|---|---|---|
| SmolVLM-500M, frozen | strict | 1 | 0.230 | 0.462 | 0.587 | 0.755 | 0.660 | 7 | 53 |
| SmolVLM-500M, frozen | tolerant | 1 | 0.268 | 0.195 | 0.594 | 0.755 | 0.665 | 7 | 53 |
| SmolVLM-500M, EMPTY sentence | strict | 1 | 0.223 | 0.462 | 0.588 | 0.757 | 0.662 | 7 | 43 |
| SmolVLM-500M, EMPTY sentence | tolerant | 1 | 0.237 | 0.195 | 0.590 | 0.757 | 0.664 | 7 | 43 |
| SmolVLM2-2.2B, frozen | strict | 0 | 0.033 | 0.255 | 0.639 | 0.885 | 0.742 | 65 | 0 |
| SmolVLM2-2.2B, frozen | tolerant | 0 | 0.109 | 0.255 | 0.653 | 0.885 | 0.752 | 65 | 0 |
| SmolVLM2-2.2B, EMPTY sentence | strict | 0 | 0.077 | 0.255 | 0.649 | 0.886 | 0.749 | 57 | 0 |
| SmolVLM2-2.2B, EMPTY sentence | tolerant | 0 | 0.154 | 0.255 | 0.663 | 0.886 | 0.759 | 57 | 0 |
| Qwen2.5-VL-7B, frozen | strict | 7 | 0.363 | 0.827 | 0.797 | 0.999 | 0.887 | 178 | 10 |
| Qwen2.5-VL-7B, frozen | tolerant | 10 | 0.372 | 0.667 | 0.799 | 0.999 | 0.888 | 240 | 10 |
| Qwen2.5-VL-7B, EMPTY sentence | strict | 102 | 0.796 | 0.827 | 0.924 | 0.999 | 0.960 | 178 | 144 |
| Qwen2.5-VL-7B, EMPTY sentence | tolerant | 144 | 0.796 | 0.667 | 0.924 | 0.999 | 0.960 | 240 | 144 |
| Qwen3-VL-8B, frozen | strict | 96 | 0.385 | 0.816 | 0.803 | 0.999 | 0.890 | 238 | 96 |
| Qwen3-VL-8B, frozen | tolerant | 99 | 0.533 | 0.816 | 0.843 | 0.999 | 0.914 | 238 | 99 |
| Qwen3-VL-8B, EMPTY sentence | strict | 208 | 0.986 | 0.816 | 0.994 | 0.999 | 0.996 | 238 | 209 |
| Qwen3-VL-8B, EMPTY sentence | tolerant | 208 | 0.986 | 0.816 | 0.994 | 0.999 | 0.996 | 238 | 209 |
| InternVL3.5-8B, frozen | strict | 24 | 0.262 | 0.795 | 0.772 | 0.998 | 0.870 | 237 | 24 |
| InternVL3.5-8B, frozen | tolerant | 53 | 0.556 | 0.795 | 0.848 | 0.998 | 0.917 | 237 | 54 |
| InternVL3.5-8B, EMPTY sentence | strict | 210 | 0.977 | 0.795 | 0.989 | 0.969 | 0.979 | 239 | 210 |
| InternVL3.5-8B, EMPTY sentence | tolerant | 210 | 0.977 | 0.795 | 0.989 | 0.969 | 0.979 | 239 | 210 |

Audit counts are pages out of 240. Absent values are empty text boxes and mark questions where no box is marked; present values are everything else.
<!-- gen:breakdown:end -->

The two readings differ where a reader says "blank" in its own words. Under the frozen question InternVL3.5-8B does that often, and the strict reader was charging it for content it never gave: its audit count roughly doubles under the tolerant reading and still does not clear the PASS floor. With the sentence the readings agree for two readers, because they answer EMPTY. For Qwen2.5-VL-7B they disagree on marks. It answers the yes/no lines in a full sentence. The strict reader could not parse that and recorded no answer, which happens to be right when neither box is marked. Read properly, the sentence says "No", which is wrong when neither box is marked.

<!-- gen:emptyanswers:begin -->
What the three larger readers answered for empty text boxes under the frozen question (post-hoc).

| Reader | Empty boxes | Read as empty, strict | Read as empty, tolerant | Rest: the answer is a value printed elsewhere on the page | Rest: other text |
|---|---|---|---|---|---|
| Qwen2.5-VL-7B | 1365 | 495 | 508 | 850 | 7 |
| Qwen3-VL-8B | 1365 | 526 | 728 | 485 | 152 |
| InternVL3.5-8B | 1365 | 357 | 759 | 462 | 144 |

Mark questions where no box is marked, and how many each reader answered as marked (tolerant reading, frozen question).

| Reader | Citizenship category | E-Verify | Copies retained |
|---|---|---|---|
| Qwen2.5-VL-7B | 26 of 26 | 128 of 170 | 166 of 170 |
| Qwen3-VL-8B | 15 of 26 | 1 of 170 | 161 of 170 |
| InternVL3.5-8B | 26 of 26 | 0 of 170 | 170 of 170 |
<!-- gen:emptyanswers:end -->

Under the tolerant reading the largest share of wrong empty-box answers is a value printed somewhere else on the same page, such as the neighbouring document title or date. I do not put a fraction on it in prose, because the count depends on the "N/A" convention of section 3.3.

The marks column splits the same way the empty boxes do (section 3.3).

<!-- gen:markssplit:begin -->
Marks matched, split into the two marks the rules read on every page (citizenship category, alternative procedure) and the two they read only under the alternative procedure (E-Verify, copies). Qwen2.5-VL-7B (4409, A): 454 of 480 and 186 of 480; Qwen3-VL-8B (4409, A): 465 of 480 and 318 of 480; InternVL3.5-8B (4409, A): 453 of 480 and 310 of 480; Qwen2.5-VL-7B (5521, B): 227 of 240 and 54 of 240; Qwen3-VL-8B (5521, B): 227 of 240 and 138 of 240; InternVL3.5-8B (5521, B): 227 of 240 and 146 of 240; Qwen3-VL-32B (5521, B): 228 of 240 and 240 of 240.
<!-- gen:markssplit:end -->

The marks column has the same split. Where neither box is marked on the E-Verify or copies line, most readers pick one anyway, which holds down marks matched and the share of pages with all 24 answers right. It cannot change an audit here, because those lines are unmarked only on pages where the rules do not read them. The mark that does decide audits is the citizenship category when no box is marked.

## Appendix D. Is exact match just too strict?

A page fails the audit score if one violation is wrong, so a reviewer should ask whether the gap is the arithmetic of multiplying 24 per-field accuracies. The answer is no, in both directions. The table gives the share of pages with every field right, what that share would be if field errors were independent at the reader's own per-field rate, and the audit rate on pages with and without a wrong field.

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

Every page a reader got fully right also got an exact audit, as it must. And many pages with a wrong field still got an exact audit, because the wrong field did not touch a rule: with the sentence, two readers are exact on most pages that have a wrong field. So the audit score is more forgiving than all-fields-right, not stricter. All-fields-right is too strict a predictor of the audit and filled-box match is too lenient. The fields that decide a rule are a subset, and emptiness is the property that matters most within it.

## Appendix E. Direct audit, the registered sensitivity reading, and the document model

<!-- gen:other:begin -->
| Reader | Direct audit − PASS [95%] | Direct audit unparseable | Derived audit, registered sensitivity reading | same, EMPTY sentence | Template OCR − that [95%] |
|---|---|---|---|---|---|
| SmolVLM-500M | -0.250 [-0.304, -0.196] | 240 of 240 | 0.004 [0.000, 0.023] | 0.004 [0.000, 0.023] | +0.979 [0.963, 0.996] |
| SmolVLM2-2.2B | -0.250 [-0.304, -0.196] | 237 of 240 | 0.000 [0.000, 0.015] | 0.000 [0.000, 0.015] | +0.983 [0.967, 0.996] |
| Qwen2.5-VL-7B | +0.000 [0.000, 0.000] | 6 of 240 | 0.042 [0.020, 0.075] | 0.600 [0.535, 0.662] | +0.383 [0.321, 0.446] |
| Qwen3-VL-8B | -0.229 [-0.287, -0.171] | 119 of 240 | 0.400 [0.338, 0.465] | 0.867 [0.817, 0.907] | +0.117 [0.071, 0.163] |
| InternVL3.5-8B | -0.246 [-0.304, -0.192] | 66 of 240 | 0.142 [0.100, 0.192] | 0.875 [0.826, 0.914] | +0.108 [0.067, 0.154] |

Across 6 systems, Kendall's tau-a between field match on all boxes and derived-audit exact rate is 0.867 (description only).
<!-- gen:other:end -->

Asked for the audit directly, no reader beat PASS on every page. Qwen2.5-VL-7B tied it exactly: its direct audit is right on the same pages PASS is right on, which is what a model that answers PASS every time would produce. This arm is descriptive: one prompt, a strict output contract, and unparseable output scored as wrong. It bounds this prompt, not these models. The "registered sensitivity reading" columns are a second, narrower reading registered with the first study; the tolerant reader of section 2 replaced it. Many direct-audit outputs did not parse (second column): nearly all for two readers and a large minority for the other two. So this arm measures the output contract as much as the model.

The rank agreement line deserves a plain reading, because it cuts against a strong version of this paper's title. Across the six systems, field match over all boxes orders them almost the same way the audit does. That is expected: all-box match includes the empty boxes, and the six systems span a wide range. The claim here is narrower. Filled-box match, the number most often reported, is level for the three larger readers while their audits are far apart; and the level of any field score, taken alone, gives no hint that a reader sits under a floor that looks at nothing.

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

## Appendix F. One page

<!-- gen:example:begin -->
Page `i9-4409-934989510`, Qwen3-VL-8B, frozen question. All 15 filled text boxes match and every marked box is read correctly. 4 absent values were answered with content:

- List A Document Title: the box is empty; the reader answered `Driver's License`
- List A Expiration Date: the box is empty; the reader answered `12/22/2031`
- Additional Information: the box is empty; the reader answered `N/A`
- copies-retained line: no box is marked; the reader answered `Yes`

Violations the oracle finds on the page: DATA_INCONSISTENT (SECTION1/2).

Violations derived from the reader's answers: COMBINATION_INVALID (SECTION2.DOCUMENTS), DATA_INCONSISTENT (SECTION1/2), DOC_INVALID (SECTION2.driver_license).
<!-- gen:example:end -->

This page has one real problem. The reader's answers describe a page with three. Every value it was asked to read, it read. A reviewer handed this output would chase two violations that are not there.

## Appendix G. Second study in detail

### G.1 Field scores, with precision and recall

<!-- gen:s3fields:begin -->
Field scores on layout B, wording 0, tolerant reading, n = 120 pages. Precision, recall and F1 are over text boxes: a value given for an empty box is a false positive.

| Reader | Question | Filled boxes matched | Empty boxes matched | Marks matched | Text precision | Text recall | Text F1 | All 24 right | Audit exact |
|---|---|---|---|---|---|---|---|---|---|
| Template A reader | – | 0.000 | 0.711 | 0.608 | 0.000 | 0.000 | n/a | 0.000 | 0.000 |
| Template B reader | – | 0.996 | 1.000 | 1.000 | 0.996 | 0.996 | 0.996 | 0.942 | 0.950 |
| Qwen2.5-VL-7B | without sentence | 1.000 | 0.461 | 0.585 | 0.821 | 1.000 | 0.902 | 0.000 | 0.142 |
| Qwen2.5-VL-7B | with sentence | 1.000 | 0.916 | 0.585 | 0.967 | 1.000 | 0.983 | 0.100 | 0.850 |
| Qwen3-VL-8B | without sentence | 0.999 | 0.516 | 0.760 | 0.836 | 0.999 | 0.910 | 0.000 | 0.642 |
| Qwen3-VL-8B | with sentence | 0.999 | 0.997 | 0.779 | 0.998 | 0.999 | 0.999 | 0.217 | 0.983 |
| InternVL3.5-8B | without sentence | 0.999 | 0.597 | 0.777 | 0.859 | 0.999 | 0.924 | 0.000 | 0.392 |
| InternVL3.5-8B | with sentence | 0.999 | 0.968 | 0.773 | 0.987 | 0.999 | 0.993 | 0.167 | 0.817 |
| Qwen3-VL-32B | without sentence | 1.000 | 0.920 | 0.975 | 0.969 | 1.000 | 0.984 | 0.542 | 0.867 |
| Qwen3-VL-32B | with sentence | 1.000 | 0.999 | 1.000 | 0.999 | 1.000 | 1.000 | 0.992 | 0.992 |
<!-- gen:s3fields:end -->

Filled-box match and text recall are at the ceiling in every reader row, as before; the template A row is the template read off its layout. Precision is the number that moves with the sentence, and it moves in step with the empty-box column, because on these pages a false positive is almost always a value given for an empty box. So the standard metric does see the failure here; a reader of this table who looked only at F1 without the sentence would still see four healthy, close scores above audits that run from near the bottom to near the top.

The marks column barely changes with the sentence for the three smaller readers, although in this study the sentence was added to mark questions too. Telling them what to answer when no box is marked did not make them say it. As Appendix C shows, most of that column is the E-Verify and copies lines, which cannot change an audit on these pages; it is why all-24-right stays low for readers whose audits are high. The 32B reader does say when no box is marked, and it is the only reader for which getting all 24 answers right is common.

### G.2 Three wordings

<!-- gen:s3wording:begin -->
Audit exact under three wordings of the text-field question, first 60 pages of layout B, tolerant reading.

| Reader | Without the sentence: wording 0, 1, 2 | Range | With the sentence: wording 0, 1, 2 | Range |
|---|---|---|---|---|
| Qwen2.5-VL-7B | 0.133, 0.433, 0.300 | 0.300 | 0.817, 0.850, 0.850 | 0.033 |
| Qwen3-VL-8B | 0.567, 0.550, 0.667 | 0.117 | 0.967, 0.967, 0.967 | 0.000 |
| InternVL3.5-8B | 0.367, 0.650, 0.400 | 0.283 | 0.817, 0.817, 0.833 | 0.017 |
<!-- gen:s3wording:end -->

Without the sentence the audit depends heavily on how the question happens to be worded: for each reader the spread between the best and the worst wording is of the same order as its spread across the three page sets in the audit table, and wider than it for one reader; for one reader the best wording gives several times the exact pages of the worst. The wording cells are the first 60 pages and the page-set cells are all 120, so the comparison is rough. With the sentence the spread nearly vanishes. That is the practical content of the prompt-sensitivity literature applied to this task. A single-wording result without an empty-box convention, which is what the first study's frozen question was, is one draw from a wide distribution. The registered test on the mean over three wordings (G7, Appendix B) shows the sentence effect is not a property of one wording.

### G.3 The template reader off its layout, and scan-like pages

The template reader built for layout A reads layout A almost perfectly and layout B not at all, as it must: its coordinates point at the wrong places. That bounds what the first study's template row meant. It was a ceiling for a system that knows the layout, not a general baseline. A template built for layout B is nearly as good on B as the first was on A, and it loses about a fifth of its exact pages once the pages are made scan-like, while the readers with the sentence do not lose anything measurable (G3). The prediction that the right template would beat every reader that has the sentence held for one reader only (G5): the two Qwen3 readers match it within noise. On scan-like pages the comparison was not a registered test; the table shows all three smaller readers above the template there.

### G.4 A larger reader

Size helps where the sentence is missing. The 32B reader says a box is empty far more often unprompted, and its audit without the sentence is well above the 8B model of the same family (G6). With the sentence both are at the ceiling and the registered difference is not distinguishable from zero. One larger model of one family is not a scaling law. It does show that the empty-box failure is not fixed at the 8B level by size alone on these pages: the larger reader without the sentence is still below the smaller one with it.

## Appendix H. Related work on datasets and metrics

The standard key-information datasets give little room to see the failure. FUNSD labels questions and answers and has no target for an unanswered question beyond a question with no linked answer [25]. The label schemes of CORD and SROIE describe text that is present on a receipt [26, 27]; I did not verify how either scores a value predicted for something absent. Kleister has entities that are absent from many documents, in long contracts and reports, not as empty boxes on a form [28].

Extraction metrics already handle spurious values. Entity-level precision and F1, the common key-information metric, count a predicted value with no gold counterpart as a false positive, and KIEval adds a group-level score on top of the entity score [12]. ANLS* penalises any answer where the gold answer is none [13]. ExtractBench distinguishes a present value, an explicit null and a field missing from the output, and scores a value given where the gold is null as hallucination [14]. RealDocBench argues for field-level questions against single page-similarity scores, includes blank fields that must be reported as empty, and reports a strict score that needs every field of a question right [15]. VAREX fills government form templates with synthetic values, tells models to return null for fields they cannot find, and reports a perfect-document rate beside field exact match [16]. Its "schema echo" is a different failure from the one here: small models return the schema's structure in place of values. Its ground truth, as described, consists of values written into form widgets, and the paper states no scoring rule for fields left empty on the page; checkboxes were removed from it. Recall-style scoring does remain in use, and one recent benchmark states that its metrics exclude predictions for unannotated fields and are not hallucination measures [17]. CheckboxQA isolates checkbox reading, which decides the rule path on this form [18]. FormGym studies the inverse task of filling forms [19]. What this paper adds on the metric side is small: the empty-box score as its own number, per field, next to the decision it feeds.
