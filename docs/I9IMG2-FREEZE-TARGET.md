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
3. frozen dependency bytes for `model/src/habeas_model/i9_protocol.py` and
   `model/src/habeas_model/funsd_protocol_2.py` exactly matching the governed
   digests bound by the implementation.
4. `model/src/habeas_model/i9_protocol_2.py` whose immutable tagged bytes
   statically declare `PROTOCOL_STATUS = "registered"`, keep `TEST_SEED` at
   4409 outside `USED_SEEDS`, keep `TEST_N = 240`, `VLM_N = 40`, and preserve
   the registered statistical constants. Draft, missing, unparsesable, or
   contradicting bytes refuse generation.
5. controlled working-tree `i9_protocol_2.py` bytes identical to the tagged
   protocol bytes unless a future dated governance amendment explicitly names
   an allowed post-freeze difference. No such allowance exists in this
   contract.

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
row cardinality, capture/evidence role, measurement bundle and custody. These
checks can prove schema consistency and exact bindings; they cannot prove that
an external recorder honestly executed inference or OCR.

## Head-to-head admission

Registered arm pins must be governed constants or exact hash-bound governed
artifacts, not input self-certification. Correctness bits require exact
scorer/metric identity/version/hash, oracle-label digest, raw-completion
digest, capture/provenance, and measurement-bundle binding for every item.
Provider class is part of the governed pin, so a frontier arm cannot evade
owner/budget/credential evidence by renaming itself local. Floor correctness
must be deterministically recomputed from canonical task data by the checker;
caller-supplied floor bits are inadmissible. The `--data` option must perform
that derivation or the surface must not exist.
