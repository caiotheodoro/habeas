# I9-IMG: readers of an I-9-layout page, scored through `verify()`

**Status: run once on held-out seed 1009; the seed is spent.** The protocol
and six predictions are `docs/DECISIONS.md`, 2026-12-04, and
`model/src/habeas_model/i9_protocol.py`. The outcome entry is
`docs/DECISIONS.md`, 2026-12-05. The result artifact is
`results/i9-image-study.json`; every figure below is in it.

## What is measured

A page image goes in. A reader answers 24 questions about it. The answers
are assembled into a `FormI9` (`i9_layout.assemble`), `verify()` runs on
that form, and the frozen study compares the result with `verify()` of the
form that was drawn through the explicitly legacy coarse type/severity-set
scorer. No arm sees a field dump, a JSON form or a label. That frozen exact
violation-set equality was the registered primary measure of the historical
study. The current scorer is the corrected cause-aware violation-instance
multiset; additive corrected results are in
`results/i9-image-corrected-analysis.json`, and exactness requires the
explicit exposed `cause` token in prediction output; cause-like prose is not
identity. Generic no-cause rows may contribute recall coverage but are not
exact cause-aware matches. In corrected replay, strict-evidence reader
normalization preserves malformed or truncated optional-date text into strict
assembly rather than silently converting it to an empty box; malformed
overflow-document evidence in Additional Information is likewise unparsed
rather than dropped or read as deliberate absence. The frozen study replay
keeps the explicitly legacy reader normalization needed to reproduce its
committed measurements.

## I9-IMG 2: prefreeze machinery only

`model/src/habeas_model/i9_protocol_2.py` and
`model/src/habeas_model/i9_image_2.py` are draft machinery for the future
fresh-seed study specified in `docs/I9IMG2-PREFREEZE.md`. They are not the
freeze: no owner-authorized pushed `i9img2-protocol` tag exists in this
tree, seed 4409 is unspent, no seed-4409 pages are generated, and no Donut,
SmolVLM, auditor, frontier, or head-to-head measurement row exists. The
machinery's draft grid is 240 corrected-`verify()` pages with the SmolVLM
slice fixed at the first 40, but those values are registration constants,
not outcomes.

The offline guards fail closed on a missing or wrong tag, wrong HEAD
ancestry, a dirty or ambiguous custody tree, an existing seed-4409 path,
or seed-reuse evidence. Record replay refuses incomplete, extra, reordered,
duplicated, wrong-input-hash, fixture-as-measurement, or schema-laundered
rows. Unavailable auditor evidence is accounted separately and is never
scored as a wrong answer. `make i9-image-2-check` and `make h2h-check` are
offline admission/replay surfaces and intentionally fail while the real
artifacts are absent.

## What the page is, and is not

`habeas_forge.i9_layout` draws one 1275 × 1650 page per form. It is a
synthetic page in the order of Form I-9's Sections 1 and 2 and Supplement
B. It is not the USCIS form. The departures (`i9_layout.DEPARTURES`):

1. Every box carries its own label; the paper form labels document rows once, at the left.
2. List B and List C have one document slot and List A has one; a second document under the same list is written in the Additional Information box.
3. Supplement B repeats the date of birth from Section 1; the paper form repeats the name only.
4. The employer file note (inspection date, E-Verify enrolment, retained copies) is not part of Form I-9. The oracle reads those three values, so the page carries them in a separate, labelled block.
5. An attestation the oracle does not accept is drawn as no box checked; which invalid word the generator drew is not on the page.
6. An incomplete Section 1 is always the same omission: no employee signature and no signature date.
7. Address, signatures, issuing authority and document numbers are filler the oracle never reads.
8. One page, one font, typed values. No handwriting, stamps or instructions pages.

## Result, in one paragraph

On seed 1009 (`v2`, 120 pages, 85 FLAG, 119 expected violations), the OCR
comparator — RapidOCR tokens placed by the page's own box coordinates —
reproduced the oracle's legacy coarse exact violation set on 116 of 120 pages (0.967,
exact Clopper-Pearson interval [0.917, 0.991]; the frozen table's bootstrap
preamble does not describe this exact-proportion cell). SmolVLM-500M-Instruct reproduced it on
0 of the first 40 pages. It read many filled boxes (field match 0.748,
against 0.057 when the same answers came from another task's page), but it
reported values in empty boxes (empty-box match 0.293), did not separate
check boxes from the wrong-page control (+0.031 [-0.044, +0.106]), and
emitted 1.65 false-positive violations per page. PASS on every page scored
0.250 legacy coarse exact-set on those 40 pages, so the model's 0.000 is below even that
trivial verdict arm on the historical registered primary measure. All six registered predictions
held; several of them predicted this model failure rather than success.

## Table

`docs/BENCHMARK.md` §1f prints the generated arm, field and contrast
tables. The committed tasks file has sha256
`46802236785be3752d67bfb5f57fa65d6e697ffc4fadfef8e9a30b193b7401c4`; the page
manifest has sha256 `eb28e856858ee42f574da64fb7d8ddfee1de99125357fcd294d0be2f04a64a0a`.
The records replayed by the study are:

| Record | sha256 |
|---|---|
| `results/i9-image/v2-seed1009-n120.ocr-template.jsonl` | `46e7f2953d7bd365ac6d509e790e1ab12b5f3a4283f60c95d6e1e2ca1bdc07b9` |
| `results/i9-image/v2-seed1009-n120.smolvlm500m.jsonl` | `7b77b043c71b293b52fac3bdbdbb2d9b95299b0f79e2f3ffaa4bd108db991cfd` |
| `results/i9-image/blank.smolvlm500m.jsonl` | `1d9bb6103f45a179a614b62198a1764d347e31e075765690c6941c5f236779dd` |

## What this does and does not show

It shows that the synthetic page is readable when the reader is given the
template coordinates: the truth-fields arm is lossless and the OCR
comparator misses four exact sets, three of them through a spurious
`DATA_INCONSISTENT` and one because the page did not parse. It shows that
this 500M model's text answers are page-dependent for filled boxes. It does
not show that the model can audit a page: on the historical registered primary measure
it never did, and its legacy coarse exact-set rate does not exceed the wrong-page arm.

It is not evidence about a real Form I-9, handwriting, a scan of the USCIS
form, a larger model, a different prompt, or a reader not told the layout.
Every violation label is still `verify()`'s own reading of the rules. The
oracle's known reverification-document-expiry gap is inside every label
here; no practitioner has checked the rule table.

## Effort recorded by the measurement files

CPU only, no GPU, no paid API, 0 USD, no new human labels. RapidOCR:
120 rows, 5,706.6 CPU-seconds and 1,173.4 wall-seconds summed over pages.
Model pages: 960 rows (40 pages × 24 questions), 9,354.7 CPU-seconds and
3,485.3 wall-seconds, 1,115,000 prompt tokens and 8,189 completion tokens.
Blank page: 24 rows, 724.9 CPU-seconds and 554.9 wall-seconds, 27,875
prompt tokens and 171 completion tokens. The page-generation CPU time was
not recorded by the original process; its UTC time and package versions are
in the page manifest. These figures are from the committed `.meta.json`
files, not recomputed here.

## Reproduce

```
make i9-image-check        # re-render pages, compare sha256, rescore committed rows; no model
make i9-image-dev          # rewrite the dev rehearsal artifact (seed 3101)
make i9-image-ocr-record   # re-record the OCR comparator (locked `ocr` extra)
VLM_PY=/path/to/python make i9-image-vlm-record   # needs torch 2.5.1 and transformers 4.49.0
```

The first command regenerates the tasks from the seed, re-renders all 120
pages byte-for-byte, compares their sha256 with the manifest, rescores the
committed OCR tokens and model completions through `verify()`, and compares
the protocol, arms, contrasts, classes, fields, predictions and record
hashes with `results/i9-image-study.json`. It calls neither the OCR engine
nor the model.

## Dev rehearsal (seed 3101, not a result)

`results/i9-image/dev-study.json`: 60 pages through the OCR reader, the
first 6 through the model. It exists so the pipeline could be exercised
and the thresholds set without touching seed 1009.
