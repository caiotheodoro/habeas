# I9-IMG 3: second layout, scan-like pages, wording and size

Registered on 2026-12-19 at tag `i9img3-protocol`, before seed 5521 exists. The frozen text is `model/src/habeas_model/i9_protocol_3.py`. This page says the same thing in words.

## Why this study exists

An independent review of the I9-IMG 2R write-up listed what its result could not carry. One page layout. Clean rendered pages only. One wording per question. Readers of 8 billion parameters at most. And a scorer that counted "(Blank)" as content in an empty box. I9-IMG 3 tests each of those on a fresh seed.

## Pages

Seed 5521, 120 synthetic forms from the same generator. Each form is drawn three ways:

- **A**: the layout of the earlier studies.
- **B**: a second layout written for this study (`forge/src/habeas_forge/i9_layout_b.py`). Same labels and values, different order, geometry and headers.
- **BS**: layout B after a seeded scan-like degradation: small rotation, blur, faded ink, grey paper, noise and JPEG compression.

BS is a rendered page made to look scanned. It is not a scan of paper, and no real form is used anywhere.

## Readers

Qwen2.5-VL-7B, Qwen3-VL-8B and InternVL3.5-8B at the revisions of I9-IMG 2R, and Qwen3-VL-32B at a new pinned revision. The two small readers of I9-IMG 2R are left out: they scored at the floor and the sentence did not move them.

## Questions

Two conditions, `plain` and `empty`. `plain` is the I9-IMG question. `empty` adds one sentence to every text-field question saying what to answer when the box holds nothing, and tells the category question what to answer when no box is marked. Three wordings of the text-field question exist, each with its own EMPTY sentence. Wording 0 is asked on all 120 pages; wordings 1 and 2 on the first 60 pages of layout B.

## Reading the answers

The primary reading is the tolerant one (`i9_tolerant.py`): an answer that only says the box is empty counts as empty, and a yes/no given inside a sentence counts as that yes/no. The strict reading of I9-IMG 2 is reported beside it in every cell. The tolerant rules were written on seed-4409 records and on a 4-page rehearsal on development seed 3103. They never look at the truth.

## Template reader

RapidOCR lines read through fixed box coordinates, four ways: template A on A, template A on B, template B on B, template B on BS. Template A on B is the case a template reader meets when the form changes under it.

## What is tested

One Holm family of 24 paired tests on audit exact, two-sided sign-flip, each with a predicted sign:

| Test | Prediction | Readers |
|---|---|---|
| G1 | the EMPTY sentence raises the audit on layout B | all four |
| G3 | scan-like pages lower the audit (empty condition) | three small |
| G4 | the reader beats template A on layout B | all four |
| G5 | template B on layout B beats the reader | all four |
| G6 | 32B beats 8B (Qwen3) on layout B, plain and empty | one pair |
| G7 | across three wordings, the mean audit with the sentence beats the mean without | three small |
| G8 | correcting absent values restores more audits than correcting present values (plain) | all four |

A prediction is met when the difference has the predicted sign and the Holm-adjusted p is under 0.05.

## What the author had seen

Everything from seed 4409, including the post-hoc breakdown, and a 4-page rehearsal of this pipeline on development seed 3103 with all four readers. These predictions are informed by those results and are not blind guesses. G5 and G6 are the least certain: on the rehearsal the 32B reader got every audit right with the sentence.

## Outside the family

Field precision, recall and F1 over text boxes; filled-box, empty-box and mark match; the spread of audit exact across wordings; layout A against layout B; PASS-floor contrasts; every cell under the strict reading. These are descriptive.

## Limits fixed in advance

- Synthetic pages from one generator. Layout B was written by the same author as layout A.
- Scan-like is a simulation.
- One seed, 120 forms; the wording cells use 60.
- The 32B reader runs on layout A for 60 pages only.
- No practitioner has reviewed the oracle labels.
