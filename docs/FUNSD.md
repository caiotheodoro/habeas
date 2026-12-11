# F-KV — field reading on real scanned forms

F-KV is the one measurement in this repository whose pages were not drawn
by `habeas_forge` and whose labels were not produced by `verify()`. It asks
a narrow question: given the image of a real scanned form and the printed
label of one field, what is written in that field?

It is **not** an I-9 benchmark. The corpus holds no Form I-9, no employment
record and no legal label. It does not validate the oracle, and it does not
make any text-channel row in `docs/BENCHMARK.md` interpretable. What it
adds is a condition where the answer is not in the prompt, a human label
source, a vision-language model row, and controls that separate what the
page carries from what the label text carries.

Protocol, predictions and result: `docs/DECISIONS.md`, 2026-12-03, "Real
scanned forms". Tables: `docs/BENCHMARK.md` §1e, generated from
`results/funsd-kv-study.json`.

## Corpus, licence and what is committed

| | |
|---|---|
| Corpus | FUNSD: Jaume, Ekenel and Thiran, "FUNSD: A Dataset for Form Understanding in Noisy Scanned Documents", ICDAR-OST 2019, arXiv:1905.13538 |
| Source | `https://guillaumejaume.github.io/FUNSD/dataset.zip`, 16,838,830 bytes |
| sha256 | `c31735649e4f441bcbb4fd0f379574f7520b42286e80b01d80b445649d54761f` |
| Terms | `https://guillaumejaume.github.io/FUNSD/work/`: non-commercial research and educational use; the page images are part of RVL-CDIP |
| Labels | the dataset's published human annotations (entity boxes, entity types, key→value links). 0 labels were added, corrected or removed here |
| Splits | 149 training forms, 50 test forms, as published |

Not committed: the archive, any page image, any annotation file, any gold
answer, and the page-level OCR text. `make funsd-fetch` downloads the
archive to `forge/data/funsd/` (gitignored) and refuses a file with any
other hash; a test fails if a FUNSD file is ever tracked.

Committed under `results/`: for each scored item, the item id
(`test/<form id>/<entity id>`) and the reader's answer: the OCR rule's
string, the OCR text inside the annotators' answer box, and the model's
completion. These are short strings read off public scans. They are
derived from the corpus and inherit its terms; do not reuse them
commercially. Personal-looking names and contact-shaped strings may be
present. See [results/FUNSD-NOTICE.md](../results/FUNSD-NOTICE.md) and the
deterministic surface scan
[results/funsd-derived-privacy.json](../results/funsd-derived-privacy.json);
the scan is a tripwire and never a proof of absence.

## Items

A FUNSD `question` entity is an item when its text has at least three
letters or digits and is unique on its page (case, spacing and trailing
punctuation ignored). It is *answered* when it links to exactly one
`answer` entity of 1 to 40 characters, and that text is the gold. It is
*unlinked* when it has no link. Every other case is excluded and counted in
the study artifact (`items`).

An unlinked label is not known to be an empty field. It may be a checkbox
caption, a column header, or a link the annotators did not draw. It is used
for a false-fill rate, which is therefore an upper bound on invented
values, and for nothing else.

## Readers

| Arm | Sees | What it is |
|---|---|---|
| `always_empty` | nothing | floor |
| `train_prior_text_only` | the label text | the most frequent training answer for that label, else the most frequent training answer |
| `ocr_layout` | the page | RapidOCR 1.4.4 boxes, then: rest of the label's box, else nearest box to the right on the row, else nearest box below (`funsd_kv.ocr_layout_answer`) |
| `ocr_gold_box` | the page **and the gold answer box** | diagnostic only: what the OCR engine reads where the annotators say the answer is |
| SmolVLM-500M-Instruct | the page and a one-sentence question | `HuggingFaceTB/SmolVLM-500M-Instruct` @ `753c1752602b5e739af7a7fa6947a635051897a3`, Apache-2.0, float32, CPU, greedy, 24 new tokens, zero-shot |
| …`wrong_image` | another test form's page | control: what the label and the model's priors give without the right page |
| …`blank_image` | a white page | control: the same with no page content |

The model reads the answered items of the first 20 test forms in a seeded
order, and the controls the first 8; the reason is CPU cost, and the order
was fixed before any test page was read. Three of those 20 forms and one of
the 8 hold no answered item, so the model rows rest on fewer forms than
registered; the counts are in the tables.

## Metric and intervals

ANLS with threshold 0.5 on case-folded strings with whitespace removed
(`funsd_kv.anls`); exact match on letters and digits as a secondary.
Intervals are 95% percentile bootstrap intervals over forms (B = 2000,
seed 0). Differences are paired on the same items.

## Result

All three model records are complete and all twelve registered predictions
were met (`docs/BENCHMARK.md` §1e; `docs/DECISIONS.md`, 2026-12-03, "Real
scanned forms — result"). Read with these in mind:

- The label text alone gives almost nothing, and the model shown another
  form's page or a blank page scores zero on every control item. Its
  answers depend on the page it is shown.
- The model's paired margin over the OCR rule has an interval whose lower
  end is close to zero, on a subsample of forms. Against OCR read at the
  annotators' answer box the interval includes zero.
- Twelve predictions, no multiplicity correction. The bands were set with
  training-split figures in hand.
- One run. Greedy decoding has no seed to vary; no second machine, prompt
  or model was tried.

## Reproduce

```sh
make funsd-check        # fetch + verify the archive, rescore the committed
                        # predictions, diff against results/funsd-kv-study.json
make funsd-ocr-record   # re-run the OCR arm (locked `ocr` extra)
VLM_PY=/path/to/python make funsd-vlm-record   # re-run the model rows
```

`funsd-check` needs the network once (16.8 MB) and no model. The model
rows need a Python with `torch` and `transformers`; the versions used are
in the `.meta.json` beside each record. On a shared 8-vCPU machine without a GPU
the cost per question varied widely with contention and with whether the
page had to be encoded; the per-row timings are in the records and the
totals in those files and in the result entry of `docs/DECISIONS.md`.
`threads` in a `.meta.json` is the value of the last invocation; the
wrong-page record was written with 2 threads (see that entry).

## Limits

- **Not the domain.** These are tobacco-industry business forms from
  RVL-CDIP. Nothing here says a reader can find an I-9 violation.
- **Label noise.** FUNSD's entity links have documented inconsistencies
  (Vu and Nguyen, "Revising FUNSD dataset for key-value detection in
  document images", arXiv:2010.05322). The labels are used as published.
  Some gold answers are wrong or partial, which lowers every reader's score
  and bounds the best achievable one below 1; the `ocr_gold_box` row shows
  how far an OCR engine falls short even when told where to look.
- **Item selection.** Fields with several answers, long answers, repeated
  labels or very short labels are excluded, so the score is for
  single-valued, uniquely named fields only.
- **Training-data exposure.** The scans are public and of the same family
  as document-QA training sets. Whether SmolVLM saw them is unknown. The
  wrong-image control bounds what the label alone gives; it cannot rule out
  memory keyed on the page itself.
- **One model, one prompt, one decoding, a subsample.** No prompt was
  tuned on the test split; none was compared either.
- **OCR rule.** `ocr_layout` is one fixed rule written on the training
  split. It is a reference reader, not the best OCR pipeline.
- **Earlier contact with the test scans.** The 2026-12-03 word-recall
  calibration ran the OCR engine over the 50 test scans and kept counts
  only. No field or link was read before the protocol was committed.

## F-KV 2.0 machinery and registered result

`model/src/habeas_model/funsd_kie.py` carries the recorder/scoring surface for
the full-split extension: Donut-DocVQA, LayoutLMv3-FUNSD plus the fixed layout
rule, a train-split pilot calculator, strict registered-order record checks,
the study scorer, and the head-to-head writer. The module is torch-free on
import and during scoring; torch and transformers are imported only inside the
recording commands. The OCR layout rule accepts an optional candidate
predicate so answer-labelled lines can be used without changing its default
behaviour.

The comparator licences differ: Donut-DocVQA is MIT, while
`HYPJUDY/layoutlmv3-base-finetuned-funsd` is CC BY-NC-SA 4.0. Weights are not
vendored. The LayoutLMv3 fine-tune publishes no image preprocessor config and
its config exposes generic `LABEL_0`..`LABEL_6` names; the implementation
records the separate pinned base image-processor revision and the positional
FUNSD label order explicitly rather than silently guessing inside the
recorder. Its predictions remain non-commercial derived evidence.

The corrected registered measurement is integrated in
`results/funsd-kv2-study.json` and `results/kie-h2h.json`; the five fresh
record files and their metadata live under `results/funsd-kv2/` as opaque
evidence bytes. `make fkv2-check` hash-checks the external corpus,
deterministically rescores those committed bytes, and calls no model or OCR
engine. The train-split pilot remains variance evidence for registration only and is never
a test outcome. The dated result entry in `docs/DECISIONS.md` is the governing
reading, including exposure caveats, missed predictions, and record hashes.
