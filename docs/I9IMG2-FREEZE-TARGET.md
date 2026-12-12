# I9-IMG 2 future freeze-target contract

Status: **prefreeze governance only**. This file is not a freeze, not owner
authorization, not a tag, not a pushed object, and not measurement evidence.
It is the exact machine-checkable target contract that a future owner-
authorized `i9img2-protocol` annotated or signed tag must satisfy before seed
4409 generation. It exists before the correction implementation bytes.

## Immutable tagged-tree inspection

Generation custody must read the tag object's target commit tree as immutable
git object bytes. Every object read used for admission must either disable
replacement refs or first reject any replacement ref; ambiguity is refusal.
A mutable working-tree self-description is never sufficient. The target commit
must strictly precede the clean generation checkout HEAD, and the same tag
object must be visible at `origin`.

The tagged tree must contain all of the following:

1. `docs/I9IMG2-FREEZE-TARGET.md` with exactly the bytes of this governance
   file. The implementation binds the SHA-256 digest of those bytes after
   this governance commit; no future commit hash is invented here.
2. `docs/DECISIONS.md` containing the exact decision-entry headings for the
   initial I9-IMG 2 registration-draft machinery, the power/model-pin
   limitation, and this freeze-target correction. Their presence is necessary
   but not proof of owner authorization.
3. frozen dependency bytes for `model/src/habeas_model/i9_protocol.py`,
   `model/src/habeas_model/funsd_protocol_2.py`, and the governed scorer
   `forge/src/habeas_forge/score.py` exactly matching the governed digests
   bound by the implementation.
4. `model/src/habeas_model/i9_protocol_2.py` whose immutable tagged bytes
   statically declare `PROTOCOL_STATUS = "registered"`, keep `TEST_SEED` at
   4409 outside `USED_SEEDS`, keep `TEST_N = 240`, `VLM_N = 40`, and preserve
   the registered statistical constants. The only permitted difference from
   the prefreeze draft bytes bound by the implementation is the single
   top-level assignment line changing from
   `PROTOCOL_STATUS = "prefreeze_draft_not_registered"` to
   `PROTOCOL_STATUS = "registered"`. Draft, missing, unparsesable,
   duplicated, or otherwise altered controlled bytes refuse generation.
5. controlled working-tree `i9_protocol_2.py` bytes identical to the tagged
   protocol bytes unless a future dated governance amendment explicitly names
   an allowed post-freeze difference. No such post-freeze allowance exists in
   this contract.

Git ancestry and object-shape checks are custody evidence only. They cannot by
themselves prove owner intent, tag-signing custody, push-time ordering, or
universal absence of seed use outside the scanned roots.

## Filesystem custody

Record scans and output admission fail closed on symlink components,
symlinked directories, broken symlinks, nonregular paths, hardlinked regular
files under custody-sensitive record/output roots, permission errors, and
realpaths outside the intended checkout. A scan skip is never a negative
result; it is custody ambiguity.

## Reader provenance

SmolVLM rows must be exact complete-grid objects with page/input hashes,
registered question/prompt hashes, exact model and revision, recorder identity
and version, package/environment metadata, capture/evidence role, token
accounting, measurement-bundle and custody hashes. OCR rows must likewise be
complete ordered rows bound to their page/input hashes and must be admitted
only together with a strict `.meta.json` provenance surface binding engine,
configuration, model-file hashes, package versions, recorder identity/version,
row cardinality, capture/evidence role, measurement bundle and custody. Row
accounting must agree with the meta accounting where both surfaces exist, and
empty captures may not carry nonempty output bytes or positive output/token
accounting. These checks can prove schema consistency and exact bindings;
they cannot prove that an external recorder honestly executed inference or OCR.

## Head-to-head admission

Registered arm pins must be governed constants or exact hash-bound governed
artifacts, not input self-certification. Correctness bits require exact
scorer/metric identity/version/hash, oracle-label digest, raw-completion
digest, capture/provenance, and measurement-bundle binding for every item.
Provider class is part of the governed pin, so a frontier arm cannot evade
owner/budget/credential evidence by renaming itself local. Floor correctness
must be deterministically recomputed from canonical task data by the checker;
caller-supplied floor bits or caller-supplied governed-pin exceptions are
inadmissible. The `--data` option must perform that derivation or the surface
must not exist.

Canonical task-data custody is component-wise and fail closed. Every component
of the data-directory path, including parent and ancestor components, must be
stattable without following symlinks and must not be a symlink. Dangling,
unreadable, unstattable, nonregular, realpath-inconsistent, or otherwise
ambiguous components refuse admission. The dataset file must be a single-link
regular file. Canonical task JSONL is byte-exact input, not merely parseable
JSON: each line must equal the deterministic legacy `Task` serialization
encoded as UTF-8, duplicate object keys are forbidden, hidden or ignored extra
fields are forbidden at every object level, and whitespace, key order, numeric
format, escaping, or line-ending differences are noncanonical. The file must
use exactly one LF terminator per record including a terminal LF. Bytes that a
parser or model would ignore are never canonical input.

## Exact correction-schema constants

The correction uses recording contract `habeas.i9img2-recording/v2`. The
registered logical SmolVLM prompt bytes are exactly `<image>`, newline, the
question text, and a final newline (`"<image>\n{question}\n"`); row prompt
hashes bind those bytes for the registered field question. OCR row/meta schema
names are `habeas.i9img2-ocr-row/v2` and `habeas.i9img2-ocr-meta/v2`; SmolVLM
rows are `habeas.i9img2-vlm-row/v2`.

Head-to-head input schema is `habeas.h2h-input/v2` and arm rows are
`habeas.h2h-arm-record/v2`. Correctness evidence is metric
`exact_instance_multiset` under scorer `habeas_forge.score.score_predictions`,
version `corrected-instance-multiset/v1`, scorer source SHA-256
`593e56982ad88e4f59e100f8950c2f6c6ff1746763cf6fd2a72db233439dfe22`.
Canonical pin/input/oracle digests use deterministic JSON with sorted keys,
compact separators, UTF-8 encoding, and no nonfinite numbers. Canonical input
format is `habeas-task-jsonl/v1`.
