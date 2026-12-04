# I9-IMG: readers of an I-9-layout page, scored through `verify()`

**Status: protocol frozen, test seed unspent.** The protocol and six
predictions are `docs/DECISIONS.md`, 2026-12-04, and
`model/src/habeas_model/i9_protocol.py`. This file is rewritten with the
result after the run.

## What is measured

A page image goes in. A reader answers 24 questions about it. The answers
are assembled into a `FormI9` (`i9_layout.assemble`), `verify()` runs on
that form, and the strict scorer compares the result with `verify()` of the
form that was drawn. No arm sees a field dump, a JSON form or a label.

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

## Reproduce

```
make i9-image-check        # re-render pages, compare sha256, rescore committed rows; no model
make i9-image-dev          # rewrite the dev rehearsal artifact (seed 3101)
make i9-image-ocr-record   # re-record the OCR comparator (locked `ocr` extra)
VLM_PY=/path/to/python make i9-image-vlm-record   # needs torch 2.5.1 and transformers 4.49.0
```

## Dev rehearsal (seed 3101, not a result)

`results/i9-image/dev-study.json`: 60 pages through the OCR reader, the
first 6 through the model. It exists so the pipeline could be exercised
and the thresholds set without touching seed 1009.
