# I9-IMG 2 prefreeze machinery contract

Status: **draft registration machinery only**. This document is not a freeze,
not owner authorization, not a pushed signed or annotated tag, not seed
custody evidence, and not a measurement. It exists before implementation bytes
for issue #18 machinery so later code cannot quietly choose semantics after
seeing outcomes.

## Boundary

No lane acting under this contract may generate seed 4409, render or commit
seed-4409 pages, download a model, invoke OCR/model/API inference, train,
measure, inspect outcomes, use a credential, or close issue #18. The future
freeze proof requires all of the following, in order:

1. an owner-authorized commit containing the protocol module and this
   decision history;
2. an owner-authorized signed or annotated tag named `i9img2-protocol` whose
   target is that commit;
3. an owner-authorized push making that tag public;
4. a clean generation checkout whose `HEAD` strictly descends from that tag;
5. no prior seed-4409 task/page/result path, and a repository-wide seed scan
   showing seed 4409 was not otherwise used as a generation seed;
6. a single explicit `--spend-test-seed` generation invocation.

A draft module, this document, a local unsigned tag, a missing tag, a tag on
the wrong commit, a dirty tree, an existing output file, an ambiguous custody
state, or any prior seed use is a fail-closed refusal. Commands must not
repair or infer custody. The 2026-12-12 freeze-target correction additionally
requires immutable tagged-tree inspection under `docs/I9IMG2-FREEZE-TARGET.md`:
the target must carry the exact governed contract/dependency bytes, required
decision entries, and statically registered protocol bytes; replacement refs,
draft bytes, or controlled working-tree/tagged-tree disagreement refuse.
Symlinked, hardlinked, nonregular, unreadable, or realpath-escaping record and
output custody is ambiguous and refuses rather than being skipped.

## Registered draft values

The future protocol module is `model/src/habeas_model/i9_protocol_2.py`.
Draft constants fixed for machinery validation are:

- `TEST_SEED = 4409`; `TEST_N = 240`; `VLM_N = 40`; `DOMAIN = "v2"`.
- `USED_SEEDS = {0, 6, 7, 777, 1009, 2025, 2777, 3101, 3102, 3103,
  20261203, 20261204, 20261205}`; 4409 must not be a member.
- `DELTA = 0.15`; `ALPHA = 0.05`; McNemar planning power 0.80; bootstrap
  B = 2000, seed 0; unit is page.
- PASS exact-rate input from the committed corrected analysis: k = 31,
  n = 120, point 0.258333, upper 0.3462. Worst-case discordance is
  psi = 0.666667; paired-proportion arithmetic gives n = 230.19, rounded to
  231 and then to the registered multiple of 40, n = 240.
- `QUESTIONS` are imported verbatim from frozen `i9_protocol.py`; the Donut
  reader wraps each question in its DocVQA prompt. The audit prompt is:
  “The image is a Form I-9 page with the employer's file note. Audit it and
  emit only the JSON verdict.”
- Donut is `naver-clova-ix/donut-base-finetuned-docvqa` at revision
  `b19d2e332684b0e2d35d9144ce34047767335cf8`, matching F-KV 2.0.
- Base Qwen is `Qwen/Qwen3.8-27B`; no base revision is honestly known in
  this checkout, so the auditor draft must fail closed rather than invent
  one.
- Hypotheses: H1 Donut minus PASS exact instance-multiset > 0 by exact
  McNemar p < 0.05 and lower page-bootstrap bound > 0. H2 OCR template minus
  Donut > 0. H3 Donut task-page minus wrong-page field match on filled boxes
  > 0. H4 base Qwen page-only auditor minus PASS > 0. H2-H4 use sign-flip
  p-values in fixed hypothesis order, then Holm within that family.

## Records and scoring

The future writer paths are under `results/i9-image/` using the tag
`v2-seed4409-n240`, with distinct Donut wrong-page and seed-specific blank
paths. Donut rows must be exact JSON objects carrying at least `index`,
`task_id`, `field`, `page_sha256`, `completion`, token counts, provenance,
input digest, model, revision, prompt digest, schema, and condition. SmolVLM
rows additionally carry exact recorder identity/version, package/environment
metadata, capture/evidence role, token accounting, measurement-bundle digest,
and custody digest. OCR rows are admitted only with their strict `.meta.json`
surface binding engine/configuration, engine model-file hashes, package
versions, recorder identity/version, row cardinality, capture/evidence role,
measurement bundle, custody, and the manifest page-hash grid. A row
with missing keys, extra keys, invalid JSON, a duplicate `(condition, task,
field)`, an out-of-order/incomplete grid, an unregistered extra row, a wrong
page hash, or an input/prompt/model/provenance mismatch refuses the record.
Unparseable completions are empty predictions; bytes are never repaired.

Pages are labelled only by corrected `verify()`. The wrong-page control is
`wrong_page_perm(240, WRONG_PAGE_SEED)` from frozen I9-IMG and must be a
derangement disjoint from the linked page. Blank rows must bind to the
registered blank input digest, not to a real page. Statistical scoring uses
corrected cause-aware exact instance-multiset, Clopper-Pearson intervals,
page bootstrap B = 2000 seed 0, exact McNemar for H1, sign-flip/Holm for
H2-H4, and complete/missing/unavailable accounting. Unavailable rows are
reported separately and are not failures. `--check` without a complete real
artifact refuses cleanly; it never fabricates zeroes or outcomes.

## Head-to-head and API boundary

Head-to-head machinery is an admission and comparison harness only. A row is
admissible only from recorded rows with exact governed model, revision,
prompt, system-prompt and provider-class pins; input hashes, complete grids,
scorer/metric/version/hash, oracle-label digests, raw-completion digests,
capture evidence, measurement-bundle digests, custody digests, and provenance.
Pin objects are inadmissible unless their canonical digest is governed outside
the input artifact. Missing arms are `not run` with an entry date, never zero.
Floor bits are recomputed deterministically by the checker from canonical task
JSONL; caller-supplied floor bits are inadmissible, and `--data` is the
required derivation input rather than a compatibility no-op. Floors are
printed beside every comparison table. Frontier rows are absent unless real
provider evidence, owner/budget/credential approval, price-page records, and
input-modality documentation exist; a frontier-named row cannot evade that
requirement by declaring a non-frontier provider kind. `api_provider.py` is
interface/configuration machinery only: construction without those explicit
evidences fails closed before any network object or secret use. These machine
checks prove schema consistency and exact local bindings, not honest external
recorder execution.
