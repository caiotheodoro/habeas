# habeas write-up — evidence-only draft

**Draft for owner review. This document is not published, released, archived,
or assigned a DOI. It is written only from generated documentation blocks and
committed `results/` artifacts already in this repository.**

## What was built

habeas is a seeded synthetic Form I-9 generator, a deterministic rules oracle,
scorers, replayable evidence artifacts, and image-reading evaluation machinery.
Every I-9 row is synthetic. The repository states that it is not legal advice
and that its oracle has not been reviewed by an immigration or employment-law
practitioner.

The evaluation evidence separates three things that are easy to conflate:
text-channel tasks whose prompt serializes the form, synthetic rendered pages,
and the narrower FUNSD field-reading corpus, which is not Form I-9 evidence.
The generated claims table in `README.md` and the generated benchmark blocks in
`docs/BENCHMARK.md` are the governing short surfaces.

## What the floors show

The text-channel floors are in `results/floors-golden-seed777.json` and rendered
into the generated `floors` and `harness` blocks of `docs/BENCHMARK.md`. The
important limitation is structural rather than rhetorical: while the prompt
text carries enough information for a regex-plus-`verify()` program to solve
the channel, a model row on that channel cannot by itself show page reading.
Template overlap is measured in `results/contamination-seed7-vs-777.json`; the
leakage harness and mutation controls are in the same floors artifact.

## F-KV headline

The F-KV evidence is real-scanned-form field reading, not I-9 compliance
evidence. Its registered result is committed in `results/funsd-kv-study.json`,
and the F-KV 2.0 extension is committed in `results/funsd-kv2-study.json` with
the head-to-head artifact `results/kie-h2h.json`. Those artifacts, rather than
this prose, are the source for every numeric claim. FUNSD is non-commercial
research/education material; its rows and LayoutLMv3-FUNSD predictions are not
part of the proposed synthetic I-9 dataset export.

## I9-IMG and I9-IMG 2

The synthetic I-9-layout page study is committed in `results/i9-image-study.json`.
The corrected instance-level reading is in
`results/i9-image-corrected-analysis.json`, with boundary analysis in
`results/i9-image-boundary-analysis.json`. The study's seed-1009 task bytes and
page hash manifests are committed under `results/i9-image/`; the local export
machinery re-renders pages and refuses the export if they do not match those
manifests. A seed-4409 split is absent from this draft because its governing
result entry and committed evidence do not exist in this base.

## Model rows

This base does not contain the rescored adapter artifact required for a model
card or model export. `results/model/` contains prompt evidence only. The
model publication half therefore remains blocked on the model-core lane and on
owner review of the base model licence. No adapter, weights, model repository,
or upload is claimed here.

## Limits

- All I-9 labels are program labels from `verify()` or the explicitly legacy
  oracle replay path, not practitioner labels.
- Seed 777 is a development set; seed 1009 is spent.
- The synthetic page is not the USCIS form and has the layout departures
  documented in `docs/I9-IMAGE.md`.
- FUNSD evidence is not Form I-9 evidence and carries separate licence
  restrictions.
- This draft does not establish external use, practitioner agreement, legal
  validity, publication, a release, a DOI, or a working auditor.

## Evidence index

The numeric and evidentiary basis for this draft is limited to the committed
artifacts named above, the generated blocks in `README.md` and
`docs/BENCHMARK.md`, `results/data-manifest.json`, `results/evidence-matrix.json`,
and the committed files under `results/i9-image/`.
