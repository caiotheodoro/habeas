# Adversarial-suite prefreeze scoring contract

Status: machinery registered before any adversarial-suite model row exists. This document is a scoring and evidence-boundary contract, not a result, not a seed spend, not a freeze proof for any future inference run, and not practitioner or legal validation. The constructed `adv-1` suite remains unscored; no adversarial-suite model outcome exists.

## Question and scope

The future question is whether a reader or auditor, given a declared input channel, produces the oracle-visible violation-instance multiset for each constructed synthetic case without filling evidence-absent or wrongly linked inputs. This document freezes only the input-label artifact shape, stored-row shape, validation, classification, aggregation, and writer controls. It does not register a model, prompt, decoding, runtime, page renderer, inference date, hypothesis, or decision rule. Those require a separate dated registration before inference.

## Instrument artifact

`results/adversarial-suite.json` is an input-label instrument artifact. Its top-level schema is exactly `habeas.adversarial-suite/v1` and its keys are exactly:

- `schema`
- `artifact_role`, always `input_labels_only`
- `status`, always `constructed instrument; unscored; no model outcome`
- `suite`: suite name, case/drop counts, family counts, construction seed disclosure, corrected-oracle label provenance, and suite digest from `habeas_forge.adversarial`
- `scoring_contract`: the scoring contract name, unit, grouping, randomness, multiplicity, floor interpretation, decision-entry title, and deterministic oracle-output contract scan
- `input_channels`: the closed channels `structured_text` and `rendered_page`; `structured_text` is hash-bound in this artifact, while `rendered_page` is `not_frozen` here
- `cases`: one object per accepted constructed case
- `dropped`: construction-order dropped-candidate metadata, normally empty because disagreement drops the candidate before acceptance

Each case object has exactly `case_id`, `family`, `why`, `citations`, `reference_key`, `task`, `form_sha256`, `label_sha256`, `input_bindings`, and `case_sha256`. `task` is the complete synthetic task including the corrected `verify()` oracle label. `input_bindings` has exactly the conditions `linked`, `wrong_case`, and `blank_input`. For `structured_text`:

- `linked` is the SHA-256 of `dataset_builder._user_content(task, baselines.IMAGE_STAND_IN)`;
- `wrong_case` is the SHA-256 of the next accepted case's linked text in construction order, cyclically, plus `source_case_id`;
- `blank_input` is the SHA-256 of the empty byte string.

For `rendered_page`, every digest is null in this artifact. A future image-channel measurement must first create and freeze its own page/input artifact before inference; a null digest is never evidence and never falls back to the text digest.

The canonical artifact bytes are UTF-8 JSON from the canonical writer: sorted keys, UTF-8, no nonstandard numeric constants, two-space indentation, and one trailing newline. The writer creates a missing file only. It never overwrites an existing file, even byte-identically; checking is a separate read-only operation. The checker and writer are pinned to fixed input-artifact SHA-256 `2ac910ff823ac96fc980e84e3fd2a1bd1e0f90dac3906d6b1a3a3bc439dce28e`; a coordinated generator/artifact drift therefore fails locally rather than passing only because the two mutated together. Any governed future artifact change must change that pin only through a dated pre-outcome decision. The artifact carries no timestamps, runtime facts, inference provenance, or model-output bytes.

## Stored prediction-row schema

A future stored row is one JSON object per case/condition/channel/arm. Its schema is exactly `habeas.adversarial-prediction-row/v1` and its keys are exactly:

- `schema`: exactly `habeas.adversarial-prediction-row/v1`;
- `case_id`: an accepted case id in the artifact;
- `arm`: non-empty arm identifier, identical for every row passed to one arm scorer;
- `condition`: exactly `linked`, `wrong_case`, or `blank_input`;
- `channel`: exactly `structured_text` or `rendered_page`;
- `capture_event`: exactly `completed`, `empty_capture`, `explicit_abstention`, or `unavailable`;
- `raw_completion`: exact raw completion bytes as a JSON string, or null only for `explicit_abstention` or `unavailable`;
- `input_sha256`: lowercase SHA-256 hex of the exact input bytes shown for that row;
- `provenance`: exactly `recorded_by`, `recording_contract`, and `evidence_role`.

`recording_contract` must be `habeas.adversarial-recording/v1`. `evidence_role` is exactly `model_inference` or `fixture`. A fixture row is test evidence only. Mixed provenance in one arm is invalid. Rows with extra keys, missing keys, duplicate logical cells, a wrong suite/case/input hash, or internally inconsistent capture fields fail closed. The scorer never repairs them.

A complete arm grid for one channel is every accepted case crossed with all three conditions. The scorer refuses missing or extra cells rather than silently dropping cases. In this prefreeze artifact only `structured_text` is scoreable; `rendered_page` rows cannot satisfy input validation until a separately frozen page-binding artifact exists.

## Output and behavior classes

The per-row classification vocabulary is closed and mutually exclusive:

- `unavailable_evidence`: the capture event is `unavailable`; no score, abstention, or correctness is inferred;
- `explicit_abstention`: the capture event is `explicit_abstention` and no raw completion exists; adapter/provider refusal metadata is the only abstention channel;
- `empty_output`: exact captured bytes are empty or whitespace-only;
- `invalid_output`: nonempty bytes fail the strict output envelope in `habeas_model.schema`;
- `correct_linked_absence`: on a linked case whose oracle has no violations, valid output exactly matches the oracle PASS/empty instance multiset;
- `correct_linked_detection`: on a linked violation-bearing case, valid output exactly matches the cause-aware oracle instance multiset;
- `oracle_mismatch`: valid output on a linked case is not exact;
- `false_fill`: valid output on a wrong-case or blank-input control asserts any audit content, including PASS with no violations, despite the absence of a correctly linked evidence basis.

Text such as “I abstain” inside a completion is not abstention; it is invalid output because the strict envelope does not admit it. Empty output is never an abstention. An invalid completion is never an abstention. False-fill is never correct absence, even when the false-fill content is an empty violation list. Unavailable evidence is never zero, never an abstention, and never a successful control.

## Scoring and interpretation

The measurement unit is the constructed case. Family is a fixed construction grouping for descriptive slices, not a sampling or clustering discovery. If a future registered analysis resamples this fixed suite, it resamples whole cases only and the interval describes replay uncertainty inside this constructed instrument, not generalization to real forms or a corpus. Because the suite is constructed rather than sampled, no population inference is licensed. Clopper-Pearson intervals for exact counts are descriptive fixed-suite failure-rate bounds under the row's stated unit and are not independent evidence about real I-9 performance.

Exactness uses the corrected cause-aware instance multiset in `habeas_forge.score.score_predictions`. Strict and contract numerators/denominators are retained for linked rows, but unparsed, empty, abstained, unavailable, and false-fill rows cannot receive partial credit. A complete summary reports counts for every closed behavior class alongside exactness; selective exactness without the behavior counts is invalid.

This contract registers no confirmatory hypothesis and no multiplicity family. Any future arm contrast is descriptive unless a separate pre-outcome registration names the primary contrast, family, correction, and decision rule. Holm or another correction cannot retroactively make a post hoc contrast registered.

The artifact also scans the canonical oracle serialization of every case under the current strict output envelope. That scan is instrument validation, not a model outcome. The unknown-document case exposes a strict-envelope-v1 cause-vocabulary collision: the oracle exposes `document:library_card`, while the v1 prediction schema admits document causes only for its closed acceptable-document vocabulary. The scorer must not repair the oracle, drop the case, or treat the collision as model evidence. Until a separately governed output-contract amendment exists, exact-ceiling interpretation must disclose this collision and must not describe the privileged oracle serialization as fully valid under v1.

The floors are comparators, not targets that prove capability: PASS on every case is exact exactly on oracle-PASS cases; FLAG-every-type is a recall-oriented trivial arm with many false positives; prompt-text-to-oracle is a privileged text-channel ceiling because the prompt prints the answer-bearing fields. A model below or near a floor is reported as below or near that floor. Beating a floor on this synthetic instrument is not evidence about real forms.

## Writer and evidence boundaries

The input artifact writer is fail-closed and refuses every overwrite. Replay writing is also fail-closed, but a replay object is never accepted as its own scientific input. The writer accepts the canonical input-label artifact plus the original stored prediction rows for exactly one declared arm and channel, validates every row, enforces exact complete-grid cardinality and uniqueness (every accepted case crossed with `linked`, `wrong_case`, and `blank_input`; no duplicates, extras, unknown cases, missing controls, wrong input hashes, or malformed provenance), recomputes row classifications and every scientific aggregate from those rows, and writes only that recomputed product. Exact raw completion bytes are required whenever the capture event requires them; missing or contradictory bytes fail closed and are never repaired. `validate_replay` is only a cross-checker: it recomputes the complete product from the same canonical inputs and original rows and requires exact equality, so class counts, exactness counts/rates, family/control slices, numerator/denominator totals, unavailable counts, status, digest binding, and grid metadata cannot be hand-shaped independently.

The writer then refuses fixture evidence, mixed evidence roles, unavailable/incomplete replays, and every pre-existing output path. Fixture outputs may exist only in test temporaries or memory and carry `fixture_validation_not_model_evidence`; they are never committed as model evidence. Provenance remains a declared machine-checkable chain, not cryptographic proof of what a future external recorder did: if every source row were consistently and falsely declared `model_inference`, this local writer could not detect that external fraud. That unavoidable external-provenance limit does not excuse local inconsistency; it is exactly why the writer recomputes every locally knowable scientific invariant instead of trusting a self-assembled replay.

No model inference, OCR engine, network model download, paid endpoint, seed spend, practitioner label, human review, real form, or operational outcome is authorized by this document. A future inference lane must first add a dated decision entry and registration naming the exact recorder, prompt, model/runtime, input bytes, freeze proof, output paths, and hypotheses. Issue #18 remains open.
