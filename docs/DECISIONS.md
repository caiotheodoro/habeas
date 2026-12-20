# Habeas — Decision Log

Append entries as decisions are made. Contract defaults are fixed; revise
only with measured evidence.

<!-- decisions-index:begin -->
| Date | Entry | Decision | Supersedes |
|---|---|---|---|
| 2026-08-17 | P0 — Base model + cloud | Choose Qwen3.8-27B with QLoRA 4-bit, primarily on Modal L4 with a GCP spot fallback. |  |
| 2026-08-17 | P0 — Oracle: M-274 / 8 CFR 274a.2 rules engine | Implement the deterministic M-274 and 8 CFR oracle and require generated packets to pass an oracle self-check. |  |
| 2026-08-17 | P0 — Synthetic-only data | Use only procedurally generated synthetic packets and never real PII, real forms, or real document imagery. |  |
| 2026-08-17 | P4 — Modal SFT/RLVR wiring + shared train_cli | Extract training into a shared train_cli path so Modal and GCP cannot silently train different data. |  |
| 2026-08-17 | P4 — dataset_builder teacher-trace source + RLVR prompts | Add verifier-filtered teacher traces as an optional SFT target and emit structurally distinct RLVR prompts. |  |
| 2026-08-18 | P4 — real full run: batch_size=1 wasted A100 headroom | Expose batch-size and accumulation settings and use the A100 headroom with a larger effective batch. |  |
| 2026-08-18 | P4 — gcp_spot.sh MODE replaces SMOKE/VALIDATE (bit twice) | Replace the error-prone smoke/validate booleans with one required smoke, validate, or real mode. |  |
| 2026-08-18 | P4 — Checkpoint-resume before the real full run | Add periodic checkpoints and idempotent resume before spending the real training run. |  |
| 2026-08-18 | P4 — REAL CONFIG VALIDATED ON A100 ✓ | Accept the full training configuration as fitting an A100 after the successful validation run. |  |
| 2026-08-18 | P4 — A100 VALIDATE attempt: 100GB boot disk was the real culprit | Treat the A100 validation failure as insufficient boot-disk space rather than a network or memory failure. |  |
| 2026-08-18 | P4 — VALIDATE run: real config does NOT reliably fit an L4 | Reject the L4 as unreliable for the full training configuration after the validation OOM. |  |
| 2026-08-18 | P4 — gcp_spot.sh VALIDATE mode + a SMOKE/VALIDATE footgun | Add a validation mode that exercises the real configuration before the real run. |  |
| 2026-08-18 | P4 Stage 0 — SMOKE-LORA GATE CLEARED ✓ | Allow progression beyond the smoke gate after the live GCP smoke LoRA run succeeds. |  |
| 2026-08-18 | P4 Stage 0 — L4 VRAM fit: liger-kernel fused loss | Use the fused-loss kernel to make the smoke training step fit the L4 memory envelope. |  |
| 2026-08-18 | P4 Stage 0 — gcp_spot.sh had no GPU driver at all | Install the GPU driver in the GCP startup path before attempting training. |  |
| 2026-08-18 | P4 Stage 0 — Smoke-LoRA gate: torchvision + SFTConfig API bugs | Fix the torchvision and SFTConfig integration defects found by the smoke gate. |  |
| 2026-08-18 | P4 Stage 0 — Smoke-LoRA gate: quantization API bug found + fixed | Fix four-bit quantization construction in the shared training path. |  |
| 2026-08-18 | P4 Stage 0 — Modal local-client instability -> GCP pivot | Pivot the working training path to GCP after repeated Modal client build instability. |  |
| 2026-08-17 | P4 Stage 2 — Verdict-consistency scoring fix + RLVR reward() | Score verdict correctness in addition to violation matching and use that signal in the RLVR reward. |  |
| 2026-08-17 | P4 Stage 1 — Scale up training corpus (seed 7, n=2000) | Regenerate and split the seed-7 corpus at two thousand tasks for training. |  |
| 2026-08-17 | P3 — Dataset builder + benchmark_eval provider adapter | Build chat-format SFT records and a resumable provider evaluation adapter around forge tasks. |  |
| 2026-08-17 | P2 — Golden benchmark (seed 777) + generator entropy fix | Freeze the seed-777 golden benchmark and randomize the zero-entropy fallback that caused cross-seed overlap. |  |
| 2026-08-17 | P1 — Citation verification: 8 CFR 274a.2 / M-274 | Verify oracle citations against the sources and correct the wrong or imprecise citations. |  |
| 2026-08-17 | P1 — Remote-examination (E-Verify) branch | Model remote examination and flag its use without E-Verify enrollment or retained copies. |  |
| 2026-08-17 | P1 — OCR-noise augmentation | Apply rendering-only OCR noise after the oracle gate so ground truth remains untouched. |  |
| 2026-08-20 | P4 — Real SFT run COMPLETE ✓ | Record the completed A100 SFT run and preserve its adapter outside git as an uncommitted checkpoint. |  |
| 2026-08-20 | P4 — Eval pipeline (2 live bugs) + first SFT eval numbers | Build the local evaluation pipeline, fix its live defects, and record the first SFT evaluation numbers. |  |
| 2026-08-20 | P4 — RLVR research pass + 2 live bugs on first smoke run | Research the RLVR path and record the smoke-run defects before further GPU spend. |  |
| 2026-08-21 | P4 — Teacher distillation attempted: negative result | Pause RLVR, try teacher distillation, and record the attempt as a negative result. |  |
| 2026-08-22 | P4 — Citation exact-match metric + definitive full-golden eval | Add citation exactness to scoring and run the definitive full-golden evaluation. |  |
| 2026-08-22 | P4 — Root-cause analysis + rules-reference prompt fix (Phase 0/0b) | Move the rules reference into the training prompt and rebuild the corpus for the next phase. |  |
| 2026-12-01 | Audit — Floors, two scorers, structural contamination, dev-set declaration | Declare golden a development set and publish the regex, lookup, scorer, and contamination floors. |  |
| 2026-12-02 | Leakage harness — protocol and predictions, written before the run | Freeze the leakage-harness protocol and predictions before implementing or running it. |  |
| 2026-12-02 | Leakage harness — result | Record that no learned arm beats the regex arm and narrow the benchmark claims accordingly. |  |
| 2026-12-02 | Robustness study and first open-model row — protocol and predictions, written before the run | Freeze the robustness study and first open-model protocol and predictions before the run. |  |
| 2026-12-02 | Robustness study and first open-model row — result | Record the robustness and first open-model measurements under the frozen protocol. |  |
| 2026-12-02 | Robustness study — addendum to the result entry | Qualify the robustness result without rewriting the original result entry. |  |
| 2026-12-02 | Open-model row completed by the verification lane; prediction missed | Complete the open-model row through the verification lane and record that its prediction missed. | Robustness study — addendum to the result entry |
| 2026-12-03 | Reverification rule, value domains and the image channel — protocol and predictions, written before the run | Freeze the reverification, randomized-domain, and image-channel protocol and predictions. |  |
| 2026-12-03 | Reverification rule, value domains and the image channel — result | Record the reverification, randomized-domain, and image-channel measurements under that protocol. |  |
| 2026-12-03 | Open-model row not re-recorded; the row is absent | Leave the open-model row absent rather than re-recording it outside the frozen protocol. |  |
| 2026-12-03 | Real scanned forms — protocol and predictions, written before the run | Freeze the FUNSD scanned-forms protocol and predictions before running it. |  |
| 2026-12-03 | Real scanned forms — result | Record the FUNSD scanned-forms result under the frozen protocol. |  |
| 2026-12-04 | I-9-layout image study — protocol and predictions, written before the run | Freeze the I9-IMG protocol, registered arms, and predictions before spending its seed. |  |
| 2026-12-05 | I9-IMG outcome: the page is readable; the 500M model did not audit it | Record that OCR can read the synthetic page while the 500M model does not audit it successfully. |  |
| 2026-12-05 | round-13 correctness amendment: instance scoring, fail-closed expiration, render diagnostics, interval/multiplicity communication | Correct instance scoring, missing-expiration handling, diagnostics, and zero-denominator communication without editing raw records. |  |
| 2026-12-05 | round-13 corrective amendment: exact cause, order-independent matching, R0 multiplicity audit | Make exact matching cause-aware and order-independent while preserving frozen task bytes. |  |
| 2026-12-05 | round-13 corrective-2 amendment: explicit prediction cause, cause-aware distillation, total overflow parsing | Require explicit prediction causes, filter distillation by the exact multiset, and preserve overflow evidence. |  |
| 2026-12-05 | round-13 corrective-3 amendment: raw reader evidence reaches strict assembly | Preserve malformed raw reader evidence into strict assembly instead of normalizing it away. |  |
| 2026-12-08 | round-75 corrective amendment: provider-failure diagnostic rows, zero-denominator ratios undefined | Convert provider failures into diagnostic misses and report zero-denominator ratios as undefined. |  |
| 2026-12-08 | round-76 packaging amendment: installable research surfaces, console scripts, additive extension registries | Reverse the packaging prohibition for controlled installable packages, console scripts, and additive registries. | Audit — Floors, two scorers, structural contamination, dev-set declaration |
| 2026-12-09 | round-82 contract correction: fail-closed model output, exact combinations, distinct injection | Make malformed model output fail closed and tighten exact-combination and injection semantics. |  |
| 2026-12-09 | round-82 strict-envelope amendment: exact raw completion parsing, closed object shapes | Require exactly one closed JSON object as the strict model-output envelope. | round-82 contract correction: fail-closed model output, exact combinations, distinct injection |
| 2026-12-09 | round-82 checkpoint-contract amendment: versioned resume trust, exact raw rescore, fail-closed incompatibility | Version checkpointed parser contracts and fail closed when a resumed row is incompatible. | round-82 strict-envelope amendment: exact raw completion parsing, closed object shapes |
| 2026-12-09 | engineering correction: canonical PNG deflate bytes for seeded replay | Canonicalize PNG deflate container bytes without changing pixels, oracle semantics, or frozen evidence. |  |
| 2026-12-09 | issue-13 SROIE non-acquisition in the autonomous CPU lane | Do not acquire SROIE in the autonomous CPU lane; keep the replication arm not run absent a lawful local corpus and terms decision. |  |
| 2026-12-10 | round-85 statistical-boundary amendment: additive boundary-aware replay, no fabricated ratio intervals | Label degenerate bootstrap boundaries and restrict exact intervals to explicit binary estimands without rewriting frozen evidence. |  |
| 2026-12-10 | round-85 FUNSD derived-data privacy disclosure: notice and count-only surface, no autonomous redaction | Publish count-only FUNSD privacy/provenance disclosure while deferring redaction and minimization policy. |  |
| 2026-12-10 | round-85 evidence-construct correction: identity exactness named, narrow field-localization helper | Name identity exactness honestly and add only controlled-path localization with null empty denominators. |  |
| 2026-12-10 | F-KV 2.0 — protocol and predictions, written before the run | Register the full-split FUNSD field-reading protocol and predictions before any F-KV 2.0 test record. |  |
| 2026-12-10 | F-KV 2.0 execution governance, written before any test row | Require fresh full recordings, exact runtime/commands/output binding, fail-closed resume, offline CPU execution, and pre-outcome documentation of harness corrections. |  |
| 2026-12-10 | F-KV 2.0 pre-execution harness addendum: study loader fail-closed payload validation | Apply the strict structural validator in the study loader so missing or malformed payloads invalidate records instead of becoming empty predictions. |  |
| 2026-12-10 | F-KV 2.0 pre-execution harness addendum: upfront runtime, provenance and input binding | Fail before inference unless runtime versions, tag provenance, model identity, threads and the LayoutLM OCR input hash exactly match the execution decision. |  |
| 2026-12-10 | F-KV 2.0 pre-execution harness addendum: record meta completeness and stale-meta refusal | Require exact protocol-commit meta for required records and refuse stale or inconsistent meta state before resume or scoring. |  |
| 2026-12-10 | F-KV 2.0 pre-execution correction: canonical output binding, invocation-time input bytes, offline enforcement | Require canonical repository results paths, invocation-time byte-exact FUNSD/OCR input binding, and offline environment enforcement before registered inference. |  |
| 2026-12-10 | F-KV 2.0 pre-execution correction: hermetic tag-provenance tests and annotated-tag enforcement | Test tag provenance hermetically, reject lightweight provenance refs, and keep validation independent of checkout tag fetching. |  |
| 2026-12-10 | F-KV 2.0 failed invocation adjudication: pre-outcome module-resolution setup failure | Classify the preserved module-import failure as pre-outcome setup failure and authorize only exact module-resolution correction plus independent preflight reverification. |  |
| 2026-12-11 | F-KV 2.0 corrected registered measurement result | Integrate the corrected registered measurement: H1, H2, H5 and controls/completeness met; H3 and H4 missed and reported without methodology changes. |  |
| 2026-12-11 | F-KV 2.0 result-entry determinism clarification | Record the 98-of-98 determinism count and narrow the replay-check wording without altering the result. |  |
| 2026-12-11 | F-KV 2.0 h2h replay-scope correction | State that h2h checking compares the complete parsed object rather than raw bytes, with byte identity separately hash-bound. |  |
| 2026-12-11 | issue-14 Part A stakes pre-outcome lane boundary | Restate the operational stakes specification, hash-bind inputs, keep practitioner review absent and owner/human-blocked, and fix the negative-sentence population before lane-local outcome regeneration. |  |
| 2026-12-11 | issue-14 Part A stakes inherited-ordering limitation and generated-block binding | Record the inherited post hoc ordering limitation and require byte-exact generated stakes blocks in validation while keeping Part B absent and issue 14 open. |  |
| 2026-12-11 | adversarial-suite prefreeze scoring machinery — protocol before outcomes | Freeze adversarial scoring, false-fill, input-binding, and writer machinery before any adversarial outcome exists. |  |
| 2026-12-11 | adversarial-suite prefreeze schema correction — row schema key explicit | Require the exact self-identifying schema key in every future adversarial prediction row. |  |
| 2026-12-11 | adversarial-suite prefreeze instrument scan — strict-envelope cause collision disclosed | Disclose the unknown-document strict-envelope cause collision without repairing the oracle or schema. |  |
| 2026-12-11 | adversarial-suite prefreeze governance clarification — noninferential machinery grid | Clarify that the fixed case-condition machinery grid is noninferential and does not evade future measurement power gates. |  |
| 2026-12-11 | adversarial-suite replay-writer correction — recompute from canonical inputs | Require replay writing to recompute complete-grid science from the canonical artifact and original rows, with a fixed input-artifact digest pin. |  |
| 2026-12-12 | reproducibility lock freshness and caveat correction | Require offline freshness checks for both uv lockfiles in validation and preserve prominent reproducibility nonclaims and caveats. |  |
| 2026-12-12 | I9-IMG 2 registration-draft machinery — prefreeze boundary before implementation | Freeze only draft machinery semantics and fail-closed custody/admission rules before any implementation or seed-4409 outcome bytes exist. |  |
| 2026-12-12 | I9-IMG 2 prefreeze power and model-pin limitation — arithmetic fixed, base revision unresolved | Fix the McNemar planning arithmetic while requiring unresolved exact auditor pins to fail closed. |  |
| 2026-12-12 | I9-IMG 2 freeze-target correction — immutable tagged-tree and admission binding | Require immutable tagged-tree protocol/governance validation, hardened filesystem custody, reader provenance, governed head-to-head evidence, and deterministic floor derivation. |  |
| 2026-12-12 | I9-IMG 2 correction-schema constants — reader and head-to-head bindings fixed before implementation commit | Fix exact correction schema, prompt, scorer, canonical-digest, and input-format constants before implementation bytes are committed. |  |
| 2026-12-12 | I9-IMG 2 correction admission tightening — status-only tagged transition and scorer dependency | Permit only the registration-status line transition in tagged protocol bytes, bind scorer bytes, and forbid caller-controlled admission exceptions. |  |
| 2026-12-12 | I9-IMG 2 correction-2 exact canonical data boundary — path custody and byte-exact task JSONL | Reject every symlinked or ambiguous canonical-data path component and require byte-exact task JSONL with no ignored bytes. |  |
| 2026-12-12 | issue-14 Part B oracle-review instrument governance — inherited draft quarantined; packet semantics fixed before further implementation | Quarantine the inherited draft, fix the deterministic review seed and exact 110-row synthetic packet/custody rules, and create no reviewer evidence. |  |
| 2026-12-12 | issue-14 Part B oracle-review packet v2 governance — superseded draft family; exact rendering and CSV bytes fixed before implementation | Supersede the quarantined v1 draft family with a governed v2 family using i9_image.render pages, a disjoint derived seed, exact minimal CSV bytes, and no reviewer evidence. |  |
| 2026-12-12 | adversarial-suite input-byte architecture governance — floor-output packet track stopped | Stop the autonomous floor-output packet track and authorize only a future tiny deletion-first input-byte review lane. |  |
| 2026-12-13 | OCF-1 oracle construct and comparator-floor governance — protocol frozen before outcomes | Open only the narrowed delegated OCF-1 lane and freeze its deterministic comparator/construct protocol before outcomes. |  |
| 2026-12-18 | I9-IMG 2 freeze — owner authorization, status-only transition, tag and push | Freeze I9-IMG 2 as drafted on owner authorization; the base auditor stays unpinned and H4 unevaluated. |  |
| 2026-12-18 | I9-IMG 2R — multi-reader addendum, registered before seed 4409 | Register five open VLM readers on the same 240 pages, scored on fields and on the derived audit. |  |
| 2026-12-18 | I9-IMG 2 recording path — runner, admission and environment, written before seed 4409 | Fix the label-free runner, the Modal environment and fail-closed admission before the seed exists. |  |
| 2026-12-18 | I9-IMG 2 freeze proof — tag object, target and push | Record the pushed tag object and target commit before generating the seed. |  |
| 2026-12-19 | I9-IMG 2 and I9-IMG 2R — recorded, admitted and computed; what deviated | Publish both study artifacts as computed and disclose the interrupted recording and the working-directory workaround. |  |
| 2026-12-19 | I9-IMG 2R field-route breakdown — post-hoc, exploratory | Add a labelled post-hoc replay that locates audit errors in empty boxes and marks. |  |
| 2026-12-19 | I9-IMG 2R breakdown revised — tolerant reading and absent-value replays, post-hoc | Recompute the breakdown under a tolerant reading and withdraw three draft statements a review showed were scoring effects. |  |
| 2026-12-19 | I9-IMG 3 — second layout, scan-like pages, wording and size, registered before seed 5521 | Register a fresh-seed study of a second layout, scan-like pages, three wordings and a 32B reader, with the tolerant reading primary. |  |
| 2026-12-19 | I9-IMG 3 freeze proof — tag object, target and push | Record the pushed tag object and target commit before generating seed 5521. |  |
| 2026-12-20 | I9-IMG 3 recorded, admitted and computed — results and what deviated | Admit the seed-5521 records, commit the study (17 of 24 predictions met) and record the interrupted recording. |  |
| 2026-12-20 | Post-hoc attribution and scorer sensitivity for both image studies, after a second review | Add a post-hoc per-field attribution and scorer-sensitivity artifact and narrow the paper to what it shows. |  |
| 2026-12-20 | Paper corrections after a third review: label-echo count, abstract, length, statements | Count label echoes on expiration boxes in the post-hoc sensitivity table, shorten the paper, and state AI use, ethics and licences. |  |
<!-- decisions-index:end -->

## Format

```
## YYYY-MM-DD — <study id> — <title>
- Decision: ...
- Rationale: ...
- Evidence: ...
- Alternatives rejected: ...
```

## 2026-08-17 — P0 — Base model + cloud
- Decision: Qwen3.8-27B (Apache-2.0, VL) QLoRA 4-bit on Modal L4 (primary)
  with GCP your-gcp-project spot fallback.
- Rationale: shared stack; document scans are multimodal-native; the 2025-01-20
  I-9 edition postdates most frontier training.
- Evidence: HF card; Modal token verified; GCP Compute API enabled.

## 2026-08-17 — P0 — Oracle: M-274 / 8 CFR 274a.2 rules engine
- Decision: oracle implements edition, combination, document-validity,
  expiry, timeliness (3 business days), reverification, category, and
  consistency rules; generator builds valid packets and injects violations;
  self-check gate requires oracle == injected set.
- Rationale: static federal rules = deterministic oracle; the 3-business-day
  deadline and List A/B/C table are the load-bearing rules.
- Evidence: forge tests (5 green; every violation type reachable).

## 2026-08-17 — P0 — Synthetic-only data
- Decision: no real PII or real forms, ever; packets are procedurally
  generated with placeholder identities; rendering uses no real document
  imagery.
- Rationale: I-9 data is heavy PII/immigration data; synthetic preserves the
  methodology without any privacy surface.
- Evidence: generate.py (placeholder names/numbers).

## 2026-08-17 — P4 — Modal SFT/RLVR wiring + shared train_cli
- Decision: `cloud/modal_train.py`'s `train()` previously ignored its own
  `data: bytes` param and trained on a hardcoded empty dataset. Fixed by
  extracting the actual training logic into a new, plain,
  filesystem-path-based `habeas_model.train_cli.run_sft(data_path, out_dir,
  smoke, epochs)` — shared by both `modal_train.py` (bytes → temp file →
  `run_sft` → `vol.commit()`) and a new `train_cli.py` CLI entrypoint used
  by the GCP spot fallback, so the two cloud paths can't silently diverge
  (docs/TRAINING_PLAN.md §1's one-code-path reproducibility requirement).
  `run_sft` decodes each SFT record's `image_b64` into a `PIL.Image` under
  an `images` column (required by TRL's multimodal `SFTTrainer` collator —
  not optional) and passes `processing_class=AutoProcessor(...)`, not just
  a tokenizer. Smoke mode caps both the data slice (8 records) and step
  count (`max_steps=5`) — belt-and-suspenders.
- New `cloud/modal_rlvr.py` (didn't exist in habeas before — specula's own
  copy is still a stub): GRPO RLVR against `habeas_model.rlvr_reward.
  oracle_reward_func`, which wraps `habeas_model.schema.to_forge_verdict` +
  `habeas_forge.score.reward` into TRL's `reward_funcs(completions,
  **kwargs)` signature. Uses `GRPOConfig(loss_type="dr_grpo", epsilon=0.2,
  epsilon_high=1.0)` — Dr. GRPO and DAPO's decoupled clip are both native
  TRL options (verified against installed `trl==0.24.0`), no custom
  subclass needed. DAPO's dynamic sampling (drop/resample zero-reward-
  variance prompt groups) is **not** natively supported by TRL and is
  deliberately not implemented in v1 — ships without it, monitoring
  TRL's own `frac_reward_zero_std` metric instead; a custom `GRPOTrainer`
  subclass is a documented follow-up only if that metric shows it matters
  empirically. Loads the SFT adapter via `PeftModel.from_pretrained(base,
  base_adapter, is_trainable=True)`, never the raw base model.
- Fixed `cloud/Dockerfile`'s `CMD` (referenced a nonexistent
  `habeas_model.train` module) to `habeas_model.train_cli`, added `ENV
  PYTHONPATH` for the two `package = false` projects. Fixed
  `cloud/gcp_spot.sh`'s startup script (same dangling-module bug) to run
  `dataset_builder build` then `train_cli.py`; also fixed a separate real
  gap found while doing this — `data/` is gitignored, so a fresh clone on
  a GCE box has no pilot/train/val files at all — added the missing
  `pilot`/`split` regeneration step (seed 7, matching the Stage 1 entry
  above) before dataset building.
- Also fixed (unrelated pre-existing issue, found incidentally while
  testing these files import cleanly): `modal.gpu.L4(count=1)` is
  deprecated against the installed Modal SDK (1.2.6) — `DeprecationError:
  use gpu="L4" instead`. Updated both `modal_train.py` and the new
  `modal_rlvr.py` to the current `gpu="L4"` string form.
- Rationale: one training code path (not two), correct multimodal data
  wiring (the `images` column gap would have silently crashed or trained
  on garbage at real-run time), and RLVR built on native TRL features
  rather than reinvented ones.
- Evidence: `model/tests/test_train_cli.py` (`_load_sft_records` decode +
  smoke-cap tests, isolated from the actual untestable-without-GPU
  `run_sft` training call), `model/tests/test_rlvr_reward.py`
  (`oracle_reward_func` batch-alignment + unparseable-completion tests) —
  17/17 model tests green total. Both `cloud/modal_train.py` and
  `cloud/modal_rlvr.py` verified to import cleanly (no errors, no
  deprecation warnings) with the locally-installed Modal SDK; `bash -n`
  clean on `gcp_spot.sh`. Independently reviewed via `opencode run` —
  traced the gcp_spot.sh path-consistency (cd forge/cd .. sequencing) and
  the TRL reward_funcs kwarg-passing convention, found no bugs in what it
  examined before the review process ended without a final written verdict
  (a recurring flakiness this session, not specific to this diff).
- Flagged, not verified: real multimodal image-column format against the
  actual Qwen3.8-27B processor (no GPU/model weights available locally —
  same flag as the original P4 plan); whether TRL 0.24.0's `GRPOTrainer`
  genuinely supports multimodal `images` columns end-to-end (its GRPO
  implementation has historically been text-first) — a smoke-run-time risk
  to watch, not resolvable by static review.

## 2026-08-17 — P4 — dataset_builder teacher-trace source + RLVR prompts
- Decision: `build_record(task, target_source="oracle"|"teacher", teacher=
  None)` — default `"oracle"` unchanged; `"teacher"` calls a `Provider`
  (moved from `benchmark_eval.py` into `dataset_builder.py`, both now
  reuse one definition — `benchmark_eval` imports it back), parses via
  `habeas_model.schema.to_forge_verdict` (promoted from `benchmark_eval.
  _to_forge_verdict`, kept as a back-compat alias there), and
  verifier-filters per docs/methodology.md's "SFT cold-start on
  verifier-filtered traces distilled from a stronger model." `build_dataset`
  threads the same params and skips filtered-out (`None`) records.
  Separately, `build_rlvr_prompt`/`build_rlvr_prompts` (+ a `prompts` CLI
  subcommand) produce a **structurally distinct** RLVR-prompt JSONL (no
  assistant turn at all) from `train.jsonl` `Task`s, so RLVR data cannot be
  pointed at the SFT trace file by construction (methodology.md's "RLVR
  data never mixed into SFT").
- **Bug found and fixed during independent review** (`opencode run`): the
  first verifier-filter implementation checked exact-match via
  `habeas_forge.score.score_predictions`'s `caught`/`total`/`fp` — but
  those are severity-weighted sums over a *set* of (type, severity) pairs,
  so a task with two violations sharing the same (type, severity) (e.g.
  two `DOC_EXPIRED`) would pass the "exact match" check even if the
  teacher's trace reported only one of them. Fixed by comparing
  `collections.Counter((type, severity) for v in violations)` — a true
  multiset comparison — directly in `build_record`, independent of
  `score_predictions`. Confirmed via a live demonstration
  (`score_predictions` returns `caught==total==1.0, fp==0` for a 2-vs-1
  duplicate-violation pair) and empirically confirmed **currently
  unreachable via the generator** (`_valid_packet` never produces more
  than one expirable List A/B document, and the `REMOTE_EXAM_INVALID`
  injection branch always sets exactly one of its two sub-conditions bad,
  never both) — fixed anyway since it's a latent correctness gap that
  self-play or a generator change could make reachable later, and the fix
  was cheap and file-local.
- Rationale: a "verifier-filtered trace" claim needs to actually be exact;
  set-based aggregate scoring (fine for `score_predictions`'s intended use
  — recall/precision reporting at the benchmark level) is the wrong tool
  for a hard pass/fail filter gating what enters the SFT dataset.
- Evidence: `model/tests/test_dataset_builder.py::
  test_build_record_teacher_source_duplicate_violation_undercount_filtered`
  (regression test, hand-constructs a duplicate-violation task) + all other
  `dataset_builder`/`rlvr_reward`/`train_cli` tests — 17/17 green.
- Alternatives rejected: changing `score_predictions` itself to multiset
  semantics — would be a second CONTRACTS.md-scoped scoring change in one
  session (after the verdict_correct fix) with wider blast radius across
  every consumer of severity-weighted recall; the exact-match need is
  local to this one filter, so fixing it there is narrower and safer.

## 2026-08-18 — P4 — real full run: batch_size=1 wasted A100 headroom
- Decision: watching the real full run's first 2 steps live (GPU memory
  ~23.8GB/40GB, GPU utilization 36%), noticed `per_device_train_batch_size=1`
  — a default set while validating against the tighter-memory L4 (22GB) —
  was never revisited after moving to the A100 (40GB): ~17GB (41%) sat
  idle, and the low utilization meant the GPU was spending most of its
  time waiting on 4 sequential single-sample passes per step rather than
  computing. Added `batch_size`/`grad_accum` params to `run_sft` (CLI:
  `--batch-size`/`--grad-accum`), exposed via `gcp_spot.sh`'s
  `BATCH_SIZE`/`GRAD_ACCUM` env vars (defaults 1/4, unchanged behavior
  unless overridden). Relaunched the real run with `BATCH_SIZE=2` (keeping
  `GRAD_ACCUM=4`, so effective batch doubles from 4 to 8) — both uses the
  idle headroom directly and roughly halves total optimizer steps for the
  same epoch coverage (more samples processed per step). Estimated
  ~31hr → ~12-15hr.
- Rationale: found by literally watching the run rather than blindly
  trusting the VALIDATE-run-derived defaults carried over unchanged to a
  GPU with nearly double the memory — the same "measure the actual
  hardware, don't extrapolate" discipline that drove the L4→A100 decision
  in the first place, just applied one level deeper.
- Evidence: `nvidia-smi` telemetry from the live run (23.8GB/40GB, 36%
  util) before the change; `model` tests 17/17 green after adding the new
  params. Restarted after only 2 steps (~5 min) — negligible progress
  lost. `--batch-size 3` was considered but not used this round (untested,
  real risk of OOM on a run not being closely babysat) — `--batch-size 2`
  is a confident, well-estimated step from the observed 23.8GB baseline.

## 2026-08-18 — P4 — gcp_spot.sh MODE replaces SMOKE/VALIDATE (bit twice)
- Decision: replaced the `SMOKE`/`VALIDATE` boolean pair with a single
  required `MODE=smoke|validate|real` (`${MODE:?...}` — hard failure with
  a clear message if unset, `case` statement rejects anything else).
- Rationale: the two-boolean design's "SMOKE defaults to true unless
  VALIDATE=true" footgun (logged earlier this same date) was fixed once,
  then bit again in a different shape: launching a *real* run (both
  `SMOKE` and `VALIDATE` meant to be false) without explicitly setting
  `SMOKE=false` silently ran a smoke run instead, because `SMOKE`'s
  default won whenever it wasn't explicitly overridden — the exact same
  underlying defaulting problem, just triggered by omission rather than
  by setting `VALIDATE=true` alone. Two near-misses on the same class of
  bug is a design-not-usage problem: no combination of documentation or
  "remember to set X" discipline reliably prevents a silent wrong-mode
  launch when the interface allows an "obviously wrong" state (both
  unset, defaulting to the cheapest/safest mode) to look identical to
  "I meant this." A single required enum can't have this failure mode —
  you either name a real mode or the script refuses to run.
- Evidence: `MODE` unset → `line N: MODE: Set MODE=smoke|validate|real...`
  (bash's `${VAR:?msg}` parameter expansion, hard exit); `MODE=bogus` →
  explicit rejection message; `MODE=smoke` → parses and runs as before.
  Caught before any GPU time was spent on the wrong config both times
  (deleted the wrongly-configured instance within ~1 min each time).
- Alternatives rejected: adding a third "did you mean it" guard
  (confirmation prompt, `--force` flag) — doesn't fix the root cause
  (silent default winning), just adds friction; the required-enum fix is
  strictly better and no more code.

## 2026-08-18 — P4 — Checkpoint-resume before the real full run
- Decision: before launching a real full SFT run, added
  resume-from-checkpoint support: `train_cli.run_sft` now sets
  `save_strategy="steps", save_steps=20 (default), save_total_limit=3` on
  `SFTConfig`, and checks `transformers.trainer_utils.get_last_checkpoint
  (out_dir)` before calling `trainer.train()` — if a checkpoint already
  exists under `--out`, training resumes from there instead of restarting.
  `cloud/gcp_spot.sh`'s startup script was made idempotent to match: it
  now skips the `git clone` / data-regeneration steps if they already
  exist (a fresh clone would risk resuming against a different code
  version than the run started with; data regeneration is seed-fixed and
  byte-identical, so skipping it is just a restart-speed optimization,
  not a correctness one), and appends to `/root/train.log` instead of
  overwriting it. New `--save-steps` CLI flag exposes the interval.
- Rationale: at the observed ~135s/step, a real full run (full corpus, 2
  epochs) is an estimated ~30 hours, and only *preemptible* A100 quota is
  approved in this project — realistically several preemption-interrupted
  restarts, not one clean run. GCE re-runs the startup-script on every
  boot (including a restart after a preemptible-VM stop cycle), and the
  boot disk (repo, generated data, `/root/checkpoints`) persists across
  that as long as the instance itself isn't deleted — so the recovery
  path is: notice the instance is `TERMINATED`, run `gcloud compute
  instances start <name>`, and the startup-script + `run_sft`'s resume
  logic pick training back up automatically. A full managed-instance-group
  auto-healing setup was considered and deliberately not built — bigger
  scope than warranted for a run this session is actively monitoring
  anyway; manual restart-on-preemption is the accepted fallback, made safe
  by this resume logic rather than by auto-recreation.
- Evidence: `model/tests/` still 17/17 green (the resume-detection guard
  itself — `os.path.isdir` + `get_last_checkpoint` — was sanity-checked
  standalone against both an existing and a missing directory; the actual
  GPU-dependent `trainer.train(resume_from_checkpoint=...)` path can't be
  unit-tested without a GPU, consistent with the rest of `run_sft`).
- Alternatives rejected: syncing checkpoints to a GCS bucket instead of
  relying on local-disk persistence — the classic-preemptible instance
  model already persists the boot disk across a stop cycle (confirmed:
  it's not deleted unless the instance resource itself is deleted), so a
  second, more complex persistence layer wasn't needed for this case;
  would reconsider if the run ever needs to move to a Spot VM with
  `--instance-termination-action=DELETE` instead.

## 2026-08-18 — P4 — REAL CONFIG VALIDATED ON A100 ✓
- Decision: after fixing the boot-disk-size bug (previous entry), reran
  `VALIDATE=true GPU_TYPE=nvidia-tesla-a100 PREEMPTIBLE=true` (only
  preemptible A100 quota was approved) on a fresh `a2-highgpu-1g`
  instance (`habeas-train-0818-1317`, us-central1-a). Full success: all
  5/5 steps completed (`train_runtime: 672.9s`), checkpoint written and
  verified (`adapter_model.safetensors`, 499MB), GPU memory stable at
  ~23.7GB/40GB throughout (comfortable headroom, unlike the L4's
  near-100%-then-OOM). **Real training config (`max_length=4096`,
  full-resolution images) is confirmed to fit an A100 40GB.** This closes
  the caveat both `HANDOFF.md` and `TRAINING_PLAN.md` have carried since
  the Stage 0 smoke gate cleared.
- Rationale: this was the actual question the user's "bigger GPU" decision
  needed answered before committing to a full, multi-hour, multi-task real
  run — now answered with real evidence, not extrapolation.
- Evidence: live `nvidia-smi` telemetry (23.7GB stable across all 5
  steps), `train_runtime`/`train_loss` output, checkpoint file listing on
  the instance. Instance torn down immediately after confirmation.
- Next: a real full SFT run (full ~1600-task corpus, real epochs, no
  `--max-steps`/`--smoke` bound) can now proceed on
  `GPU_TYPE=nvidia-tesla-a100 PREEMPTIBLE=true` — note the preemption risk
  is real for a run this much longer than 11 minutes; consider requesting
  on-demand A100 quota before a very long full run, or accept
  checkpoint-and-resume risk on preemption (not yet built — `run_sft`
  doesn't currently support resuming from a partial checkpoint).

## 2026-08-18 — P4 — A100 VALIDATE attempt: 100GB boot disk was the real culprit
- Decision: launched an A100 40GB (`a2-highgpu-1g`) `VALIDATE=true` run to
  re-check GPU-memory fit after the L4 OOM (see the entry below). The
  model download repeatedly appeared to stall (near-zero network
  throughput for minutes at a time, `CLOSE-WAIT` connections) — initially
  diagnosed as HF anonymous-rate-limiting (repeated "unauthenticated
  requests" warnings) and worked around with a user-supplied `HF_TOKEN`,
  which did seem to help temporarily. The download eventually failed
  outright with `OSError: [Errno 28] No space left on device` —
  `df -h /` showed 93GB/97GB used. **The actual root cause was the boot
  disk, not the network**: the default `--boot-disk-size=100GB` (the DLVM
  image's own stated minimum) left far too little room once ~70GB+ of
  model weights started accumulating during download — the "stalls" were
  very likely disk-nearly-full write blocking, not HF throttling (the
  HF_TOKEN fix may have been solving a real but secondary problem, or
  coincidentally timed with the disk filling further). Fixed by adding
  `GCP_BOOT_DISK_SIZE` (default `300GB`) to `gcp_spot.sh`.
- Rationale: 100GB was sized for a driver+deps DLVM image, never
  re-evaluated once a 70GB+ model entered the picture. A generously-sized
  disk is cheap relative to GPU-hour cost; running out mid-download on an
  A100 wastes far more than the extra disk ever costs.
- Evidence: `df -h /` on the live instance (93G/97G used, 3.9G free);
  exact traceback (`_create_symlink` → `os.symlink` → `ENOSPC`) in the
  instance's systemd journal. Instance torn down, relaunching with the
  disk fix.
- Alternatives rejected: keep diagnosing as a network/HF-token issue —
  would have kept failing at the same disk ceiling regardless of transfer
  speed or auth.

## 2026-08-18 — P4 — VALIDATE run: real config does NOT reliably fit an L4
- Decision: ran `VALIDATE=true` (50 tasks, real `max_length=4096`,
  full-resolution images, `--max-steps 5`) on a fresh on-demand L4
  (`habeas-train-0818-1006`, us-central1-a). Step 1/5 completed
  successfully (21.5GB VRAM used, 151s), but step 2 crashed:
  `torch.OutOfMemoryError: CUDA out of memory. Tried to allocate 340.00
  MiB. GPU 0 has a total capacity of 22.03 GiB` — a *small* allocation
  request, meaning the run was sitting right at the ceiling with
  essentially zero headroom, and the very next micro-batch (different
  tasks → different real token counts within the 4096 cap) tipped it over.
  **Conclusion: an L4 does not reliably fit the real training config, even
  with `use_liger_kernel=True`.** This is exactly the finding the
  `VALIDATE` mode exists to surface cheaply (~15 min, one small instance)
  instead of discovering it hours into a full real run.
- Rationale: confirms the caveat already flagged in `docs/TRAINING_PLAN.md`
  and `HANDOFF.md` — the smoke pass (224×224 images, max_length=1024)
  validated the *tooling*, not real-scale GPU-memory fit, and the two are
  genuinely different questions with different answers here.
- Evidence: live `nvidia-smi`/journal output from the run; instance torn
  down immediately after the OOM was confirmed (no reason to keep paying
  for a dead process).
- **Decision needed from the user, not made unilaterally here**: real
  training needs either (a) a bigger GPU (A100 40GB+ — another manual GCP
  quota-increase round-trip, higher $/hr), or (b) a reduced real config
  that reliably fits an L4 (e.g. `max_length=2048` instead of 4096, and/or
  moderate image downscale — not smoke's 224×224, but something like
  448×448 — trading some context/fidelity for reliability on cheaper
  hardware). Both are legitimate; this is a cost/quality tradeoff call for
  the user, not an engineering-only decision.

## 2026-08-18 — P4 — gcp_spot.sh VALIDATE mode + a SMOKE/VALIDATE footgun
- Decision: added a `VALIDATE=true` mode to `gcp_spot.sh` — real config
  (`max_length=4096`, full-resolution images) on a small task count
  (`VALIDATE_N`, default 50), bounded to `VALIDATE_STEPS` (default 5) via
  a new `train_cli.py --max-steps` override (independent of `--smoke`).
  This is the deliberate middle ground between the Stage 0 smoke gate
  (deliberately undersized, doesn't answer real-scale GPU-memory
  questions) and a full real run — check the real config fits an L4 with a
  handful of cheap steps before committing to hours of real training.
- **Bug caught immediately on first use**: launching with only
  `VALIDATE=true` set (not also `SMOKE=false`) silently ran a **smoke**
  run instead — `SMOKE` defaulted to `true` regardless, and the script's
  `if SMOKE ... elif VALIDATE ...` branching let the default win. Fixed by
  making `SMOKE`'s default conditional on `VALIDATE`: `VALIDATE=true` now
  makes `SMOKE` default to `false` unless explicitly overridden. Verified
  via a standalone bash snippet exercising both branches before relaunching.
- Rationale: this is a real config-footgun class of bug — silent wrong-mode
  execution is worse than a hard failure, since it looks like it's doing
  the right thing (an actual instance came up, an actual run started) while
  answering the wrong question entirely. Caught before any GPU time was
  wasted on the wrong config (deleted immediately, ~1 min after launch).
- Evidence: `bash -c` dry-run of the default-selection logic for both
  `VALIDATE=true` (→ `SMOKE=false`) and unset (→ `SMOKE=true`) cases.

## 2026-08-18 — P4 Stage 0 — SMOKE-LORA GATE CLEARED ✓
- Decision: after 7 live iterations on GCP (each catching and fixing one
  real bug — see the entries below, all from this same session/date),
  `habeas-train-0818-0342` (on-demand L4, us-east1-b, project
  `<gcp-project-id>`) completed a full smoke SFT run:
  `python -m habeas_model.train_cli --data data/sft-train.jsonl --out
  /root/checkpoints/sft --smoke` — 5/5 training steps, `train_loss: 6.4`
  (a fresh, untrained LoRA's starting loss — expected, not a target),
  clean exit, and a real adapter checkpoint written to
  `/root/checkpoints/sft-final/` (`adapter_model.safetensors`, 499MB,
  confirmed via `ls -la` on the instance). This is the Stage 0 gate
  docs/TRAINING_PLAN.md requires before any real SFT run — **cleared**.
  Bugs found and fixed, in the order hit: (1) `modal.Image.from_dockerfile`
  path resolution, (2) `load_in_4bit=not smoke` → OOM-on-real-hardware bug
  (pre-existing since P0), (3) Modal's local client connection instability
  (pivoted to GCP), (4) `load_in_4bit=True` bare kwarg rejected by
  installed transformers (needs `quantization_config=BitsAndBytesConfig`),
  (5) missing `torchvision` (Qwen3VL's video sub-processor), (6)
  `SFTConfig.max_seq_length` renamed to `max_length`, (7) `gcp_spot.sh`'s
  bare Ubuntu image had **no NVIDIA driver at all** (silent CPU training),
  (8) pip transitively upgraded `torchaudio` past the DLVM image's pinned
  `torch`, an ABI break, (9) `jinja2` too old on the DLVM image, (10) a
  fixed ~4.74GiB fp32-lm_head-upcast OOM in trl's default loss (fixed via
  `use_liger_kernel=True`, not a sequence/image-size workaround — see the
  entry below for the empirical trail on that one specifically).
- Rationale: this is exactly why the gate exists — every one of these 10
  bugs would have surfaced mid-way through a real, multi-hour, real-money
  training run instead, most of them well after real spend had already
  happened. None were catchable by static review alone (each needed the
  actual installed package versions + actual GPU hardware to reproduce).
- Evidence: `/root/checkpoints/sft-final/adapter_model.safetensors`
  (499106600 bytes) on the live instance; full stdout/journal captured at
  each of the 7 iterations, referenced across today's DECISIONS.md
  entries. Instance torn down after confirmation (on-demand billing, no
  reason to keep it running once the artifact is verified).
- Next: this specific smoke checkpoint is disposable (`--smoke` uses 8
  synthetic tasks and 224×224 downscaled images purely to fit an L4) — not
  meant to be a real starting adapter. `docs/TRAINING_PLAN.md`'s Stage
  1/2 (real SFT on the full corpus) is now unblocked to actually execute,
  pending a separate decision on real training's own GPU sizing (the
  liger-kernel fix + max_length=4096 real-mode headroom hasn't itself been
  live-tested at full scale — flagging, not assuming it "just works" at
  10x the data and 4x the sequence length).

## 2026-08-18 — P4 Stage 0 — L4 VRAM fit: liger-kernel fused loss
- Decision: after fixing the driver/torchaudio/jinja2 issues, the smoke
  run reached the actual training step and hit
  `torch.OutOfMemoryError: CUDA out of memory. Tried to allocate 4.74 GiB`
  inside trl's default chunked cross-entropy loss (`h.float() @
  w.float().t()` in `sft_trainer.py`). Two attempted workarounds — halving
  `max_length` (4096→1024) and downscaling the rendered image
  (700×920→224×224) — both produced the **identical** 4.74GiB allocation
  failure, proving the OOM wasn't driven by sequence length or image size
  at all: it's the cost of upcasting the full `lm_head` weight matrix
  (`vocab_size × hidden_size × 4 bytes`) to fp32 once per loss chunk, a
  fixed cost independent of the batch. On top of the 4-bit model's ~17GB
  footprint, that fixed chunk doesn't fit an L4's ~22GB usable VRAM. Fixed
  by enabling `use_liger_kernel=True` in both `SFTConfig` (`train_cli.py`)
  and `GRPOConfig` (`modal_rlvr.py`) — Liger Kernel's fused CE loss
  computes cross-entropy without ever materializing the full fp32 logits
  matrix, the actual fix rather than a sequence/image-size workaround.
  Added `liger-kernel` to `model/pyproject.toml` (with a `sys_platform ==
  'linux'` marker — it transitively pulls `triton`, which has no macOS
  wheel and broke local `uv sync` entirely until the marker was added),
  `cloud/Dockerfile`, and `cloud/gcp_spot.sh`.
- Rationale: this is a genuine hardware-fit problem for a 27B multimodal
  model on a 24GB-class GPU, not a code bug — the fix needed to actually
  reduce the loss computation's memory footprint, not just shrink inputs
  that weren't the bottleneck. Reverted the earlier (ineffective)
  max_length/image-downscale changes' rationale accordingly — they're kept
  as-is since they're still reasonable smoke-mode economy, just weren't
  the fix for this particular OOM.
- Evidence: identical `Tried to allocate 4.74 GiB` message across 3 live
  smoke attempts with varying `max_length`/image size (ruling out those
  variables empirically, not by inspection); `liger-kernel` installs and
  imports cleanly on the live instance; `model` tests 17/17 green after
  the `sys_platform` marker fix restored local `uv sync`.
- Alternatives rejected: a bigger/different GPU for the smoke gate
  specifically — defeats the point of a *cheap* validation gate; Liger
  Kernel is the standard, well-supported fix for exactly this failure mode
  and required no infrastructure change.

## 2026-08-18 — P4 Stage 0 — gcp_spot.sh had no GPU driver at all
- Decision: after the torchvision/max_length fixes, the smoke run got much
  further (loading model weights) before failing with `ValueError: Your
  setup doesn't support bf16/gpu. You need to assign use_cpu if you want
  to train the model on CPU.` — `nvidia-smi` on the instance: command not
  found; `torch.cuda.is_available()`: `False`. The bare
  `--image-family=ubuntu-2204-lts` image `gcp_spot.sh` used has **no
  NVIDIA driver installed at all** — the L4 accelerator was attached but
  invisible to every process on the box, so the ~25+ minutes of "model
  loading" progress observed in two earlier attempts was actually running
  on CPU the whole time, only caught when `transformers`' `TrainingArgs`
  validation explicitly checked for GPU/bf16 support. Fixed by switching
  to Google's Deep Learning VM image family
  (`pytorch-2-9-cu129-ubuntu-2204-nvidia-580`,
  project `deeplearning-platform-release`) — PyTorch/CUDA/driver
  preinstalled and version-matched, the standard approach for GCP GPU
  workloads rather than manually apt-get installing a driver on a bare
  image. Also removed `torch`/`torchvision` from the startup script's own
  `pip install` line, since a bare `pip install torch` on top of the DLVM
  image risks silently replacing its CUDA-linked build with a mismatched
  or CPU-only wheel from PyPI's default index.
- Rationale: this is the highest-value bug the smoke gate has caught so
  far — a "successful"-looking CPU run would have produced a technically-
  working but catastrophically slow and pointless LoRA adapter, and this
  exact silent-CPU-fallback failure mode is called out generically in
  `mlops-pipeline-design`'s corner-cases checklist ("pipeline ran without
  error ≠ validated").
- Evidence: `nvidia-smi`/`torch.cuda.is_available()` checks on the live
  instance; `gcloud compute images describe-from-family` confirms the new
  image family exists with a 100GB disk (matches the script's existing
  `--boot-disk-size=100GB`, no change needed there).
- Alternatives rejected: manually `apt-get install nvidia-driver-XXX` +
  reboot on the bare image — slower, more fragile (driver/CUDA/torch
  version matching is exactly what the DLVM image exists to solve), and
  reboot-in-startup-script adds its own failure modes.

## 2026-08-18 — P4 Stage 0 — Smoke-LoRA gate: torchvision + SFTConfig API bugs
- Decision: fixed two more real bugs found by re-running the smoke test
  after the quantization_config fix, each one progressing further before
  failing on the next: (1) `AutoProcessor.from_pretrained("Qwen/
  Qwen3.8-27B")` raises `ImportError: Qwen3VLVideoProcessor requires the
  Torchvision library` — the multimodal processor pulls in a video
  sub-processor unconditionally even for image-only use; added
  `torchvision` to `cloud/Dockerfile`, `cloud/gcp_spot.sh`, and
  `model/pyproject.toml` (a sibling repo, specula, hit the identical gap
  independently — cross-repo corroboration this isn't environment-specific
  noise). (2) `SFTConfig(max_seq_length=4096)` raises `TypeError:
  unexpected keyword argument 'max_seq_length'` — renamed to `max_length`
  in the installed trl (confirmed via `inspect.signature` against the
  actual installed package); fixed in `train_cli.py`.
- Rationale: same as the quantization_config entry above — these are
  exactly the class of bug the smoke gate exists to surface before a real,
  costly training run hits them instead.
- Evidence: both found via the same live GCP smoke run
  (`habeas-train-0818-0236`, us-east1-b), redeployed via `git pull` + a
  `systemd-run` transient unit on the running instance (faster than
  recreating — reuses the already-downloaded pip packages and partial HF
  model cache) rather than tearing down/recreating each time. `model`
  tests still 17/17 green (neither change is exercised by local unit tests
  — both are live-execution-only paths).

## 2026-08-18 — P4 Stage 0 — Smoke-LoRA gate: quantization API bug found + fixed
- Decision: fixed `train_cli.run_sft` and `modal_rlvr.rlvr`'s model loading
  — both passed a bare `load_in_4bit=True` kwarg to
  `AutoModelForMultimodalLM.from_pretrained`, which the installed
  `transformers` version rejects outright: `TypeError:
  Qwen3_5ForConditionalGeneration.__init__() got an unexpected keyword
  argument 'load_in_4bit'`. Fixed to `quantization_config=
  BitsAndBytesConfig(load_in_4bit=True)`. Also fixed the deprecated
  `torch_dtype=` kwarg to `dtype=` in both places (a warning, not a crash,
  but flagged during the same run). Added `bitsandbytes` to
  `model/pyproject.toml`'s dependencies (was only ever installed via the
  Dockerfile/gcp_spot.sh pip lines, not declared for local dev).
- Rationale: this is exactly what the smoke-LoRA gate exists to catch — a
  static-analysis/code-review pass couldn't have found this (the earlier
  Plan sub-agent's design correctly flagged 4-bit as required for VRAM, but
  had no way to verify the exact `from_pretrained` kwarg contract against
  the real installed transformers version without executing it on real
  hardware).
- Evidence: caught via an actual GCP L4 on-demand smoke run (instance
  `habeas-train-0818-0236`, us-east1-b, project
  `<gcp-project-id>` — Modal was abandoned for this attempt
  after repeated local client connection instability, unrelated to the
  training code itself; see the same date's Modal-vs-GCP entry below for
  that context). Full traceback captured via `gcloud compute ssh ...
  --command='tail /root/train.log'`. Fix applied, redeployed to the same
  running instance for re-verification (see follow-up entry once the rerun
  completes).
- Alternatives rejected: none — this is a straightforward API-contract fix,
  not a design decision.

## 2026-08-18 — P4 Stage 0 — Modal local-client instability -> GCP pivot
- Decision: after ~2 hours of Modal `modal run --detach` attempts
  consistently crashing 2-4 minutes into the image build (an asyncio/h2/
  grpclib `AttributeError` on 'H2Connection' object, reproduced across the
  system Python 3.9 install AND a from-scratch clean Python 3.12 venv, both
  authenticated correctly, both showing identical remote-side build
  progress via streamed logs before crashing) — while all short one-shot
  Modal CLI calls (`app list`, `container list`, `profile current`) worked
  reliably throughout — concluded this is local-environment network/OS
  behavior (plausibly background-process socket throttling) specific to
  this automated session, not a Modal service issue or a bug in
  `cloud/modal_train.py`/`modal_rlvr.py`. Pivoted to the GCP spot/on-demand
  fallback (`cloud/gcp_spot.sh`), which runs entirely server-side via a
  startup script — no persistent local streaming connection required,
  sidestepping the failure mode entirely. GCP's own smoke run succeeded
  through pip install, data generation, and model download on the first
  code-complete attempt (the only failure was the `load_in_4bit` bug
  above, a real code issue, not an infra one).
- Also found and fixed along the way: `gcp_spot.sh`'s `--metadata=` flag
  broke on commas in embedded comments (gcloud parses `--metadata` as a
  comma-separated dict) — switched to `--metadata-from-file`, which is also
  the more robust pattern generally; GPU-attached GCP VMs require
  `--maintenance-policy=TERMINATE` even when non-preemptible (no live
  migration support for GPUs) — the script's new `PREEMPTIBLE` toggle
  handles this correctly either way; this project's actual GPU quota was 0
  (not the "1000" HANDOFF.md previously claimed) until manually requested
  via the console — see HANDOFF.md's corrected environment section; the
  first preemptible attempt that did get scheduled was preempted mid-run
  before completing, so the script now defaults to on-demand
  (`PREEMPTIBLE=false`) for reliability on short validation runs, with spot
  available via an env var for later real (longer, costlier) training.
- Evidence: `docs/HANDOFF.md` environment section corrected; `cloud/
  gcp_spot.sh` diff (metadata-from-file, PREEMPTIBLE toggle, SMOKE-scoped
  PILOT_N=20).

## 2026-08-17 — P4 Stage 2 — Verdict-consistency scoring fix + RLVR reward()
- Decision: `score_predictions` (CONTRACTS.md §2's scorer) previously only
  compared violation-instance sets (`caught`/`total`/`fp`) and never
  checked whether `predicted.verdict` (PASS|FLAG) itself was right or even
  self-consistent with the listed violations — a model could score
  perfect severity-weighted recall while emitting a self-contradictory
  `PASS` alongside listed violations (or `FLAG` with none). Added a
  `verdict_correct` field (`predicted.verdict == expected.verdict`) to
  `score_predictions`'s return dict and a `verdict_accuracy` aggregate to
  `summarize` — additive, existing keys/tests unaffected (`make validate`:
  12/12 green, up from 8; new `verdict_correct`/`verdict_accuracy` keys
  don't break `test_scoring`'s narrow key-lookup assertion).
- Also added `reward(expected, predicted, fp_penalty=0.3,
  verdict_bonus=0.2, unparseable_reward=-1.0) -> float` in the same file,
  reusing the (now-fixed) `score_predictions` — the scalar RLVR reward
  docs/TRAINING_PLAN.md §Stage 3 calls for. Branches: unparseable → worst
  score (no partial credit, methodology.md's outcome-verifier-only rule);
  clean-PASS expected (total==0, no recall ratio to compute) → scored
  purely on `verdict_correct` minus fp penalty; general case →
  severity-weighted recall minus fp penalty plus/minus a verdict_bonus.
  Pure function of `(Verdict, Verdict | None)` — no dependency on
  `habeas_model` (wrong direction; raw-text parsing into a `Verdict` stays
  a `habeas_model`-layer concern).
- Rationale: this was going to become load-bearing for RLVR reward shaping
  (a reward function built on an incomplete scorer would silently
  under-penalize verdict-contradicting outputs), and the fix benefits SFT
  eval and benchmark eval identically since they share the same scorer —
  closing it once here beats three separate patches later.
- Evidence: `forge/tests/test_forge.py::test_scoring_verdict_consistency`,
  `test_reward_general_case`, `test_reward_clean_pass_case`,
  `test_reward_unparseable` — all green.
- Alternatives rejected: patching only inside the new `reward()` function
  and leaving `score_predictions`/`summarize` untouched — would leave
  benchmark/SFT eval reporting the same blind spot RLVR was fixed for,
  and duplicate the verdict-comparison logic instead of sharing it.

## 2026-08-17 — P4 Stage 1 — Scale up training corpus (seed 7, n=2000)
- Decision: regenerated `data/pilot.jsonl` at `n=2000` (was 400), re-split
  (train=1597, val=403, overlap=0), re-leakprobed (clean 0/403, leaked
  10/10 planted). `n=2000` chosen as a reasonable middle ground pending
  real per-step GPU timing from the (not-yet-run) smoke LoRA — cheap to
  regenerate at a different `n` once that timing exists.
- Rationale: 301 training tasks (the P0/P1/P2-era pilot size) validates the
  pipeline but is too small for a real SFT run; docs/TRAINING_PLAN.md §Stage
  1 calls for scaling before Stage 2.
- Evidence: `contamination.split_overlap` confirms `data/golden.jsonl`
  (seed 777, unchanged) stays zero-overlap against the new, larger
  train/val — same check used for the original P2 golden-benchmark commit.
- Alternatives rejected: leaving `n` at 400 and scaling later — no
  advantage to deferring a free, local, deterministic regeneration step.

## 2026-08-17 — P3 — Dataset builder + benchmark_eval provider adapter
- Decision: `habeas_model.dataset_builder` reads forge `Task` JSONL and
  emits chat-format SFT records (system = `SYSTEM_PROMPT`, user = form/doc
  facts + base64 rendered page, assistant = oracle-derived `VerdictOut`
  JSON); `habeas_model.benchmark_eval` adds a minimal `Provider` protocol
  (`complete(system, user, image_b64) -> str`), concurrent
  (`ThreadPoolExecutor`) + JSONL-checkpointed eval (`run_eval`, skips
  already-scored `task_id`s on re-run — resumable per CONTRACTS.md §6), and
  scoring via `habeas_forge.score.score_predictions`/`summarize`. Both
  modules import `habeas_forge` via `sys.path` insertion (`model/tests/
  conftest.py`), matching forge's own existing test-time pattern, since
  both packages are `[tool.uv] package = false` (no build backend, so no
  normal path-dependency wiring is possible between them).
- Rationale: HANDOFF.md's "wire a provider adapter into
  benchmark_eval._predict_one" next-action required the module to exist
  first; scaffolding it against the current train/val data now (rather than
  waiting on the smoke-LoRA gate) lets both be validated independently.
  Image rendering during dataset-build/eval is seeded from
  `int(task.signature[:16], 16)` (not a fresh `random.Random()`) so the same
  task always renders identical bytes — required for CONTRACTS.md §6's
  "identical inputs" guarantee across eval runs/models; found and fixed
  during test-writing (a non-seeded render made `_user_content`'s reported
  image length nondeterministic per call).
- Evidence: `model/tests/` — 6 tests green (`test_dataset_builder.py`,
  `test_benchmark_eval.py`, incl. a `run_eval` resumability check and a
  perfect-provider severity-weighted-recall==1.0 sanity check). `uv sync
  --extra dev` run in `model/` (torch/transformers/trl/peft + click/numpy
  added to `model/pyproject.toml`). Independently reviewed via
  `opencode run`.
- Alternatives rejected: persisting rendered images to disk at pilot-
  generation time in forge and loading them in `model/` — deferred; on-
  demand re-render from `task.form` (now deterministic) is simpler and
  avoids a forge/CLI change outside this workstream's scope, at the cost of
  the model/ render not being byte-identical to whatever image forge's own
  `image_form_sha256` was computed from (acceptable: same form content,
  different but reproducible noise draw).

## 2026-08-17 — P2 — Golden benchmark (seed 777) + generator entropy fix
- Decision: generated the golden benchmark via
  `habeas_forge.cli pilot --seed 777 --n 1000 --out data/golden.jsonl`
  (1000 tasks, 728 FLAG). Fixed a generator bug discovered during zero-
  overlap verification: `generate_packet()`'s `COMBINATION_INVALID`
  injection fallback (when stripping documents leaves the list empty) used
  a hardcoded document (`number="D1"`, fixed expiration) instead of a
  randomized number — a zero-entropy fallback that, combined with the
  generator's otherwise-small "valid packet" field space (64 name
  combinations × 2 editions × 2 categories × fixed dates), produced
  byte-identical `FormI9` signatures across independent seeds. Confirmed:
  golden (seed 777) vs train/val (seed 7) had exactly 1 overlap each before
  the fix, both traced to this fallback path; 0/0 after randomizing the
  fallback document number.
- Rationale: CONTRACTS.md §4 requires the benchmark be zero-overlap with
  train/val; any zero-entropy code path in the generator is a latent
  contamination-monitor blind spot regardless of dataset size.
- Evidence: `contamination.split_overlap(train, golden)` /
  `split_overlap(val, golden)` both 0 after the fix (were 1/1 before);
  `make validate` still 8/8 green; independently reviewed via `opencode run`.
- Alternatives rejected: re-seeding golden generation until no collision
  appears (masks the bug rather than fixing it; a real deployment could hit
  the same fallback and produce a genuinely duplicate task).

## 2026-08-17 — P1 — Citation verification: 8 CFR 274a.2 / M-274
- Decision: verified all 9 pre-existing `verify.py` citation strings against
  authoritative source text; corrected 4. Final citations: EDITION_WRONG →
  M-274 Ch.1 / 8 CFR 274a.2(a)(2) [corrected: was (a)]; FIELD_INCOMPLETE →
  8 CFR 274a.2(b)(1)(i)(A) [corrected: was (b)(1)(i)]; DATA_INCONSISTENT →
  M-274 Ch.4 (Completing Section 2) / Ch.9 (Correcting Errors) [chapter
  numbers from search excerpts, not a full PDF read — see HANDOFF.md
  follow-up]; COMBINATION_INVALID → 8 CFR 274a.2(b)(1)(v) [confirmed
  unchanged]; DOC_INVALID → M-274 Ch.4 / 8 CFR 274a.2(b)(1)(v)(A)-(C)
  [refined: was (v) alone]; DOC_EXPIRED → 8 CFR 274a.2(b)(1)(v) [corrected:
  was (v)(A), which is actually the List A document enumeration, not the
  expiration clause]; TIMELINESS → 8 CFR 274a.2(b)(1)(ii) [confirmed
  unchanged]; REVERIFICATION → 8 CFR 274a.2(b)(1)(vii) [confirmed unchanged,
  text matches verbatim]; CATEGORY_MISMATCH → 8 CFR 274a.2(b)(3)
  [corrected: was (b)(1)(i)(A), which is the Section-1-completion clause,
  not the attestation-under-penalty-of-perjury clause].
- Rationale: oracle citations must trace to real authority, not the
  placeholder guesses made during P0 scaffold; CONTRACTS.md §3 requires the
  oracle to cite M-274/8 CFR precisely.
- Evidence: govinfo.gov CFR-2025-title8-vol1 §274a.2 full text (PDF pages
  808-813, fetched 2026-08-17) for all 8 CFR subsections; WebSearch excerpts
  of the current M-274 Handbook table of contents / "9.0 Correcting Errors
  or Missing Information on Form I-9" for the two M-274 chapter cites (not a
  full handbook PDF read — flagged as a P1-remainder follow-up in
  HANDOFF.md).
- Alternatives rejected: keeping placeholder citations (violates
  "verifier-as-oracle must be traceable").

## 2026-08-17 — P1 — Remote-examination (E-Verify) branch
- Decision: model `FormI9.remote_examination` / `everify_enrolled` /
  `remote_copies_retained`; add `ViolationType.REMOTE_EXAM_INVALID` (HIGH,
  weight 1.0) firing when remote exam is used without E-Verify enrollment or
  without retained document copies, cited to 8 CFR 274a.2(b)(1)(ix) (the DHS
  alternative-documentation-examination-procedure clause).
- Rationale: 8 CFR 274a.2(b)(1)(ix) is a distinct compliance branch not
  covered by the existing physical-exam rules; reusing an existing type
  would conflate two different failure classes. Both sub-failures
  (no E-Verify enrollment, copies not retained) reuse one type since they're
  the same compliance class ("remote exam performed out of compliance").
- Evidence: `forge/tests/test_forge.py::test_remote_exam_gate` +
  `test_every_violation_type_reachable` (8 tests green); 400-task pilot
  shows 82 remote-exam packets, 36 REMOTE_EXAM_INVALID occurrences,
  stratified split overlap 0.
- Alternatives rejected: reusing DOC_INVALID/FIELD_INCOMPLETE for remote-exam
  failures (would conflate document-classification/completeness failures
  with a procedural-alternative failure, weakening the taxonomy).

## 2026-08-17 — P1 — OCR-noise augmentation
- Decision: `render_form()` applies gaussian sensor noise, blur, slight
  rotation, and JPEG re-quantization scaled by `ocr_noise_level` (derived
  from `task()`'s `difficulty` param); recorded on `Task.ocr_noise_level`.
  Noise is strictly a rendering-layer perturbation applied only after
  `oracle_gate` has already passed on the clean `FormI9` — it never touches
  ground-truth fields, `signature()`, or `verify()`.
- Rationale: CONTRACTS.md §4 names OCR noise as a difficulty axis; the
  self-check gate (`oracle_gate`) must stay a pure function of `FormI9`, so
  noise had to be isolated to the image-rendering seam that already existed
  between `form` and `image_form_sha256`.
- Evidence: `forge/tests/test_forge.py::test_ocr_noise_does_not_affect_oracle`
  (same seed, noise 0.0 vs 1.0 → identical form/signature/expected),
  `test_ocr_noise_produces_valid_image`; `test_deterministic_same_seed`
  still green unmodified.
- Alternatives rejected: perturbing `FormI9` field values (e.g. character
  substitutions in `name_section1`) — would require the oracle to model OCR
  error tolerance, turning a rendering artifact into a ground-truth
  ambiguity; rejected as out of scope for this increment.

## 2026-08-20 — P4 — Real SFT run COMPLETE ✓
- Decision: full real SFT run (`GPU_TYPE=nvidia-tesla-a100 PREEMPTIBLE=true
  BATCH_SIZE=2 GRAD_ACCUM=4`, 400 steps, full corpus/epochs) launched
  2026-08-18 ~16:22 EDT on instance `habeas-train-0818-1622`, completed
  2026-08-20 ~00:06 UTC. Adapter checkpoint pulled to local
  `checkpoints/sft-final/` (986MB, LoRA adapter only — `checkpoints/` added
  to `.gitignore`, not committed) and the GCE instance deleted.
- Evidence: `train.log` final lines —
  `train_runtime=9389s`, `train_loss≈0.0103` at completion, steady
  `mean_token_accuracy` logged every 10 steps throughout. One preemption
  occurred mid-run (step ~330s region) — checkpoint-resume worked exactly
  as designed: restarted from `checkpoint-360` (the last periodic save
  before the preempt), not from scratch. `checkpoint-400`/`sft-final` both
  present and verified on disk (`du -sh` = 971MB on the instance, 986MB
  after local tar/scp round-trip — difference is filesystem block
  overhead, not data loss).
- Real per-step pace observed: ~231-236s/it steady-state throughout (batch
  size 2 change from earlier this session held up under the full run, not
  just the short validation pass).
- Not yet done: no eval run against `data/golden.jsonl` yet (needs a
  `Provider` adapter wrapping this checkpoint + a GPU to run inference on —
  next action, not done in this entry). RLVR stage (`cloud/modal_rlvr.py`,
  GRPO against `oracle_reward_func`) also not yet started — per
  `docs/TRAINING_PLAN.md`, uses this SFT adapter as its base.
- User directive: HF upload deferred until "the final version" (i.e. after
  eval/RLVR, not this raw SFT-only checkpoint).

## 2026-08-20 — P4 — Eval pipeline (2 live bugs) + first SFT eval numbers
- Built `model/src/habeas_model/local_provider.py` (`LocalHFProvider`,
  base+LoRA via transformers/peft, mirrors train_cli.py's exact 4-bit/
  bfloat16 load config) and `eval_cli.py` wiring it into
  `benchmark_eval.run_eval`. Two live bugs found running this on a GCP
  A100 (instance `habeas-eval-0819-2225`), both fixed and pushed before a
  usable eval completed:
  1. `apply_chat_template(images=...)` — not a recognized parameter; gets
     silently misrouted into `processor.__call__`'s kwargs, raising
     `TypeError: Qwen3VLProcessor: ...`. Fix: images belong inline in the
     message `content` list (`{"type": "image", "image": <PIL>}`) — the
     Jinja template only emits `<|vision_start|><|image_pad|><|vision_end|>`
     for content items carrying an image key, no separate kwarg needed.
  2. Qwen3's chat template defaults `enable_thinking` to **True** when
     unset (`{%- if enable_thinking is undefined or enable_thinking is
     true %}`). Without explicitly passing `enable_thinking=False`, the
     model emitted step-by-step CoT prose instead of the trained
     JSON-only verdict, overrunning `max_new_tokens=512` before reaching
     any parseable output (`predicted: null` on every task). CONTRACTS.md
     §6 requires non-thinking output — this was silently violating it.
  Both fixed via a live debug script isolating one task's raw completion
  before re-running the full eval — same iterate-on-real-hardware pattern
  as the training bugs.
- **First real SFT-adapter eval, 150/1000 golden-set subsample** (seed
  777 tasks, sequential subset — not random sample, a scope-reduction
  decision made with the user to avoid a ~25hr full-1000 run before any
  signal existed at all):
  `parse_rate=0.993`, `verdict_accuracy=0.927`,
  `severity_weighted_recall=0.615`, `false_positives_per_task=0.313`
  (n=150, 114 violation-bearing tasks). Results:
  `data/eval-results-sft-golden150.jsonl` (gitignored).
- Interpretation: near-perfect JSON-format compliance and strong
  PASS/FLAG calibration (92.7%) — the SFT adapter learned the output
  contract and top-level verdict well. Severity-weighted recall (61.5%)
  is the weak point: spot-checked example (task `i9-777-997742588`)
  showed a correct FLAG verdict with the right severity/CFR citation but
  the wrong violation *type* (`TIMELINESS` predicted vs
  `FIELD_INCOMPLETE` expected) — plausible root-cause misclassification
  rather than random noise. This is exactly the gap RLVR's
  `oracle_reward_func` (exact type/severity match, not just verdict
  match) is designed to close — proceeding to RLVR is the right next
  step rather than a second SFT pass.
- Per-task inference throughput: real, highly variable — observed
  ~90s/task in short bursts up to ~600s/task at points, averaging
  roughly 60-130s/task steady-state on one A100, single-sample sequential
  generation (`max_workers=1`, no batching — GPU util sat at 37-39%
  during generation, meaningful headroom unused; batching multiple
  eval prompts per forward pass is a real speedup opportunity not
  implemented here, flagged for a future eval-throughput pass rather
  than blocking RLVR on it).

## 2026-08-20 — P4 — RLVR research pass + 2 live bugs on first smoke run
- Before any RLVR GPU spend, researched 2026 SOTA (user request: "reach
  the biggest we can" before more GPU work) and corrected `modal_rlvr.py`'s
  original never-live-verified design: `epsilon_high=1.0` was wrong (DAPO
  paper value is 0.28, confirmed against installed `trl/grpo_config.py`);
  adopted GSPO (`importance_sampling_level="sequence"`, the algorithm
  Qwen3 itself trains with — arXiv:2507.18071) over plain GRPO's noisy
  token-level importance ratio. Also researched LLM-as-a-Verifier
  (arXiv:2607.05391, user-supplied) — not applicable to the RLVR reward
  itself (we have a deterministic oracle, strictly safer against reward
  hacking than any LLM-verifier), but a real future upgrade path for
  Stage 4 self-play (best-of-N candidate selection) and Stage 5 judges
  (continuous logprob scoring) — noted in methodology.md, not built yet.
  Added `model/src/habeas_model/rlvr_cli.py` (GCP-path entrypoint, same
  Modal/GCP split `run_sft` already went through) and `cloud/gcp_rlvr.sh`
  (`MODE=smoke|validate|real`, same enum discipline as `gcp_spot.sh`).
  Added 6 verifier-hardening unit tests (fuzzing `reward()` against
  degenerate completions) per the research's "fuzz the verifier before
  training" recommendation.
- **First live RLVR smoke run** (`habeas-rlvr-0820-0244`, A100 preemptible)
  found 2 real bugs neither the literature review nor the code-only round
  caught:
  1. TRL warns at runtime that pairing `importance_sampling_level=
     "sequence"` with `loss_type="dapo"` (TRL's plain default, and this
     file's first guess) sums per-token contributions in a way that
     doesn't reproduce a true per-sequence objective — the library's own
     warning says explicitly to use `loss_type="grpo"` to reproduce
     GSPO's actual paper setup. Fixed: `loss_type="grpo"`.
  2. `oracle_reward_func` assumed `completions: list[str]`, but
     GRPOTrainer wraps each completion as `[{"role": "assistant",
     "content": text}]` whenever the dataset is conversational (ours is —
     `build_rlvr_prompt`'s `"prompt"` column is a list of role/content
     dicts). Crashed with `TypeError: expected string or bytes-like
     object` inside `to_forge_verdict` on the very first reward
     computation. Fixed: unwrap `completion[0]["content"]` when
     `completion` is a list, matching `grpo_trainer.py`'s own
     `is_conversational(inputs[0])` branch.
  Both fixed, tested (new `test_oracle_reward_func_conversational_
  completion_shape`), and pushed before the smoke run was re-attempted —
  same live-iterate-on-real-hardware discipline as every other bug this
  session.
- **3 more bugs found across re-attempts, in order**: (a) with liger
  enabled, crashed inside `compute_liger_loss`'s vision forward with
  "Image features and image tokens do not match, tokens: 5107, features:
  5104" — disabling `use_liger_kernel` (new toggle added) got past it,
  seeming to confirm a liger+multimodal-batching interaction; (b) with
  liger disabled, `per_device_train_batch_size` defaulted to HF's
  `TrainingArguments` default of 8 (never set explicitly) — OOM'd
  ("Tried to allocate 3.79 GiB" on a 39.49GB A100) inside the logprob
  forward pass; set explicit `batch_size=1`/`grad_accum` mirroring what
  fit SFT; (c) `GRPOConfig.__post_init__` requires `generation_batch_size`
  (`batch_size * grad_accum` by default) evenly divisible by
  `num_generations` — `grad_accum=4` with `group_size=8` failed that
  check; bumped default `grad_accum` to 8.
- **Status: BLOCKED, not resolved.** With all of the above fixed
  (`--no-liger-kernel --batch-size 1 --grad-accum 8`), the smoke run got
  further than ever — 3/5 steps completed cleanly — then hit the **same**
  "Image features and image tokens do not match" error again on step 4
  (tokens: 639, features: 638, a different off-by-1 this time vs the
  earlier off-by-3), this time **without liger enabled**. This disproves
  the liger-specific theory from bug (a) above — the real bug is
  independent of liger. Since `render_form()` always renders a fixed
  700×920 canvas (constant across every task, no per-task image-size
  variance), and the failure is intermittent (3 clean steps, then a
  failure) rather than deterministic, this points at TRL's own documented
  multi-image-batch-splitting bug (huggingface/trl#4488: "Missing
  `image_grid_thw` variable in batch input skips the split processing on
  `split_pixel_values_by_grid`") rather than anything in this repo's
  code — each GRPO micro-batch effectively carries `num_generations`
  duplicate copies of one source image, and TRL's own indexing of that
  duplicated-image pixel-value block is apparently still fragile in the
  installed `trl==1.10.0` for some (not all) micro-batch compositions,
  despite that issue reportedly being fixed in trl>=0.25.0.
- **Not attempted this round** (stopping to reassess rather than keep
  guessing at real GPU cost — 5 live attempts, multiple hours of A100
  wall-clock spent on this one blocker): monkey-patching TRL's
  `split_pixel_values_by_grid`/`_get_per_token_logps_and_entropies` per
  the fix described in trl#4488's closed PR #6570; bisecting trl versions
  around 0.25.0 for a possible regression in 1.10.0; filing/checking for
  an upstream trl issue matching this exact intermittent variant.
  Instance `habeas-rlvr-0820-0244` deleted; RLVR is paused, SFT-only
  checkpoint (`checkpoints/sft-final/`, eval numbers above) remains the
  current best artifact.
- **Confirmed DETERMINISTIC, not flaky (habeas-rlvr-0820-1012, same day,
  full retry of the identical config)**: same 8-record smoke set, same
  flags (`--no-liger-kernel --batch-size 1 --grad-accum 8`), same 3 clean
  steps, then the **exact same** error at step 4 — `tokens: 639, features:
  638`, byte-identical to the first attempt's numbers. Rules out a
  race/nondeterminism theory entirely: this is a specific micro-batch
  composition reached deterministically at step 4 of this smoke set that
  reliably triggers TRL's image-token/feature-count bug. A third retry
  would almost certainly reproduce it again — not worth the GPU spend to
  confirm further. Instance deleted. **Decision: pause RLVR here** rather
  than invest in a blind monkeypatch of TRL internals we can't fully see
  (real risk: a wrong patch could silently corrupt logprob computation
  instead of loudly crashing, which is worse than the current failure
  mode). Next real attempt should either (a) get a genuine fix/version
  from upstream trl, or (b) deliberately trade away part of GSPO's
  group-relative design (e.g. `group_size=1`, sacrificing the
  group-normalization RLVR depends on) as a fallback, not a first choice.

## 2026-08-21 — P4 — Teacher distillation attempted: negative result
- **Decision (user)**: pause RLVR (blocked, see above), pursue teacher
  distillation as the next lever instead — SFT was trained on raw oracle
  targets, not verifier-filtered teacher traces per methodology.md's
  actual Stage 2 spec, and the eval gap (weak violation-type recall,
  strong verdict/format) looked like exactly what real reasoning traces
  from a stronger model might fix.
- **Infra built**: `model/src/habeas_model/vertex_provider.py`
  (`VertexProvider`, Gemini via Vertex AI REST API, `gcloud auth
  print-access-token` auth — no new credentials, reuses the existing GCP
  project). Live-found and fixed 2 bugs before any real distillation
  volume: (1) `SYSTEM_PROMPT` never enumerated the actual
  `ViolationType`/`Severity` values, so the teacher invented its own
  labels the verifier-filter silently rejected — fixed by building the
  enum list into the prompt from `habeas_forge.schema` directly; (2)
  `_access_token`'s naive thread-safety and time-based-only refresh
  caused a real stalled run (8 concurrent `gcloud` calls contending on
  its own config-directory lock) and a real 807-call 401 cascade
  (token expired inside the 45-min refresh window) — fixed with a
  `threading.Lock` + retry-on-401-with-forced-refresh + retry-with-
  backoff-on-429.
- **Quota wall**: `gemini-2.5-flash` (the only servable model — all
  `gemini-1.5-*`/`gemini-pro`/`gemini-experimental`/`model-optimizer`
  quota rows are stale metadata, 404 on actual `generateContent` calls)
  has no dedicated per-model quota in this project; it falls under a
  non-adjustable system-default bucket (confirmed both via `gcloud alpha
  services quota update` — `COMMON_QUOTA_CONSUMER_OVERRIDE_TOO_HIGH, max:
  0` — and via the Console UI, user-confirmed "not adjusted"/no
  self-service option). At `max_workers=8` this saturated into a 429
  cascade; even at `max_workers=3` sustained throughput was ~2 records/15
  min (~150+ hours to complete the full 1597-task corpus) — genuinely
  impractical. No self-service fix exists; a real fix would need a
  Google Cloud support ticket (uncertain timeline, possibly needs a paid
  support tier), not pursued further this round.
- **Decision (user)**: stop at whatever was collected (399 verifier-
  filtered records, ~25% of the 1597-task corpus) rather than wait on
  quota, and retrain SFT on that set to see if distillation helps at all
  even at reduced scale.
- **Real retrain**: `habeas-train-0820-1627`, A100 preemptible, same
  `batch_size=2/grad_accum=4` as the original SFT run, 399 records → 100
  steps (vs. the original's 1597 records → 400 steps), survived one
  preemption via checkpoint-resume (resumed from step 6, not from
  scratch). Final `train_loss≈0.077`. Checkpoint:
  `checkpoints/sft-teacher-final/` (local, gitignored).
- **Eval result — NEGATIVE across every metric**, 150-task golden
  subsample (same subsample as the oracle-only baseline, apples-to-apples
  on the eval side):

  | Metric | Oracle-only SFT (1597 recs/400 steps) | Teacher-distilled (399 recs/100 steps) |
  |---|---|---|
  | parse_rate | 0.993 | 0.960 |
  | verdict_accuracy | 0.927 | 0.780 |
  | severity_weighted_recall | 0.615 | 0.398 |
  | false_positives_per_task | 0.313 | 0.740 |

  Reported honestly, not spun: this is a real regression, not a wash.
  **Confounded, not a clean test of "teacher distillation" as a
  technique** — the teacher-distilled run also had ~4x less data and ~4x
  fewer training steps than the baseline, either of which alone could
  plausibly explain a drop this size. A fair test would need a
  teacher-distilled corpus matching the oracle run's full 1597-task
  scale, which the quota wall above made infeasible this round.
  `data/sft-train-teacher.jsonl` (399 records) and the raw eval results
  are the artifacts if this is revisited once quota is available.
- **Net effect on "current best artifact"**: unchanged —
  `checkpoints/sft-final/` (the original oracle-only SFT adapter) remains
  the best-performing checkpoint measured so far.
  `checkpoints/sft-teacher-final/` is kept locally for reference/
  possible future analysis but is not promotable given these numbers.

## 2026-08-22 — P4 — Citation exact-match metric + definitive full-golden eval
- Added `citation_exact_match` to `score_predictions`/`summarize`
  (`forge/src/habeas_forge/score.py`) — README.md's promotion gate names
  a >95% citation-accuracy target that was never actually measured before
  this. Denominator is caught-violation-instance count (a miss or false
  positive has no citation to score); vacuously 1.0 when nothing was
  caught, matching `severity_weighted_recall`'s own no-denominator
  convention. 3 new tests (`forge/tests/test_forge.py`).
- **Full 1000-task golden eval** (not a subsample this time) of
  `checkpoints/sft-final` on `habeas-eval-0821-0943` (A100 preemptible,
  survived zero preemptions this run):

  | Metric | 150-task subsample (2026-08-20) | **Full 1000 (definitive)** |
  |---|---|---|
  | parse_rate | 0.993 | **1.000** |
  | verdict_accuracy | 0.927 | **0.931** |
  | severity_weighted_recall | 0.615 | **0.614** |
  | false_positives_per_task | 0.313 | **0.251** |
  | citation_exact_match | (not measured) | **0.915** |

  The 150-task subsample tracked the full 1000 closely on every
  overlapping metric (largest gap: false_positives_per_task, 0.313 vs
  0.251 — the subsample happened to be a bit noisier there, not
  systematically biased). Confirms `severity_weighted_recall` (61.4%) is
  the real, stable weak point, not a small-sample artifact — this is the
  metric a future RLVR or better-distillation pass needs to move.
  `citation_exact_match` (91.5%) is decent but below README's >95% gate.
  Raw per-task results: `data/eval-results-sft-golden-full.jsonl`
  (gitignored).
- This is now the **definitive, promotion-gate-comparable number** for
  `checkpoints/sft-final` — supersedes the 150-task subsample figure
  everywhere it's cited (docs/BENCHMARK.md, docs/HANDOFF.md updated).

## 2026-08-22 — P4 — Root-cause analysis + rules-reference prompt fix (Phase 0/0b)
- User asked for a deep, SOTA-informed dive into closing the
  severity-weighted-recall gap (61.4% vs the >95% promotion target)
  rather than another blind RLVR/distillation attempt. Free error
  analysis on the already-collected full-golden eval results
  (`data/eval-results-sft-golden-full.jsonl`) found the gap was far more
  tractable than assumed:
  - **189/436 missed instances (43%) were a single, 100%-consistent
    severity-inversion bug**, not a detection failure — the model
    correctly identifies the violation type but substitutes its own
    "common sense" severity for the oracle's fixed per-type constant:
    CATEGORY_MISMATCH/FIELD_INCOMPLETE (oracle=MEDIUM, model always
    guessed HIGH, 79/79 and 32/32) and DATA_INCONSISTENT (oracle=LOW,
    model always guessed MEDIUM, 78/78). Confirmed against `verify.py`'s
    `_SEV` dict: severity here is a static lookup table, not
    context-dependent.
  - **99/436 (23%) were EDITION_WRONG true misses** despite normal
    training representation (168/1597 tasks) — `VALID_EDITIONS =
    {"2023-08-01", "2025-01-20"}` is an external fact never stated in
    `SYSTEM_PROMPT`, purely inferable from training examples.
  - 2026 fine-tuning literature confirms this exact failure mode:
    fine-tuning learns patterns well but doesn't reliably memorize
    precise lookup-table facts; explicit rule-injection into the prompt
    is the documented cheap fix, cheaper than any retrain.
- **Phase 0** (severity table only, injected into `SYSTEM_PROMPT`, tested
  against the already-trained `checkpoints/sft-final` — no retrain) on a
  180-task subsample weighted toward the 4 problem types
  (`data/golden-targeted.jsonl` — 150 tasks containing at least one of
  CATEGORY_MISMATCH/DATA_INCONSISTENT/FIELD_INCOMPLETE/EDITION_WRONG +
  30 other tasks for baseline signal):
  `severity_weighted_recall=0.855` (vs 0.614 full-golden baseline),
  `verdict_accuracy=0.994`, `false_positives_per_task=0.183`. Real, large
  improvement — but `citation_exact_match` dropped to `0.559` (vs 0.915
  full-golden baseline): the newly-caught instances (thanks to the
  severity fix) still had un-stated citations for the model to guess at.
- **Root cause of the citation regression**: every violation type also
  fires from exactly one fixed CFR/M-274 citation (confirmed by reading
  every `_v()` call site in `verify.py` — `REMOTE_EXAM_INVALID`'s two
  branches even share the same citation) — same failure mode as
  severity, just not caught until severity-matching exposed it. Refactored
  `verify.py` to expose `TYPE_CFR: dict[ViolationType, str]` (was inline
  literal strings duplicated across call sites) and added it to
  `SYSTEM_PROMPT` alongside the severity table. Zero behavior change to
  `verify()` itself (forge tests green, same 15/15 before and after).
- **Phase 0b** (severity + citation tables, same checkpoint, same
  180-task subsample):
  `severity_weighted_recall=0.765` (still +15pts over the 0.614
  baseline, though a real dip from Phase 0's 0.855 — the longer prompt
  traded a little severity precision for citation precision, an honest
  tradeoff worth noting, not spun away), `citation_exact_match=1.000`
  (up from 0.559, and above the 0.915 full-golden baseline),
  `verdict_accuracy=0.994`, `false_positives_per_task=0.217`. Raw
  results: `data/eval-results-phase0b-targeted.jsonl`.
- **Decision: proceed to Phase 1** — rebuild the SFT training corpus
  with this prompt baked into every training example's system turn (not
  just used at inference), then retrain from scratch and re-evaluate on
  the full 1000-task golden set. Both Phase 0 and 0b passed the
  go/no-go bar (large gains on the target metric, no metric catastrophically
  broken) even before any retraining — a real, cheap, targeted fix
  instead of the originally-assumed need for RLVR or teacher distillation
  at scale.
- **User pushed back before committing to the retrain**: "you're not
  simply committing to 25 hours of GPU without reaching this level" —
  correctly caught that the retrain-in-flight didn't address a
  gate-critical gap. README.md's promotion table has "Timeliness/
  reverification flags: 100%" as its **own separate, strict line**, not
  folded into severity-weighted recall — and TIMELINESS/REMOTE_EXAM_INVALID
  were, by then, the two largest remaining miss categories (10 and 9 of
  180). Killed the in-flight retrain (`habeas-train-0822-1052`) rather
  than let it finish on an incomplete fix.
- **Root cause for TIMELINESS/REMOTE_EXAM_INVALID**: confirmed NOT a
  rendering/legibility issue (`generate.py`'s `render_form` prints hire
  date, Section 2 date, and both remote-exam booleans as plain text, same
  font as every correctly-detected field). Hypothesis: both require
  multi-step logic never stated in the prompt — TIMELINESS needs
  business-day arithmetic (skip weekends, count 3 days), REMOTE_EXAM_INVALID
  needs a two-flag OR conditional — versus the rules-reference table's
  simple constant lookups.
- **Phase 0c (tested the hypothesis)**: added a plain-language "decision
  logic" block transcribing every computed/conditional rule from
  `verify()` (COMBINATION_INVALID, DOC_EXPIRED, TIMELINESS, REVERIFICATION,
  REMOTE_EXAM_INVALID, DATA_INCONSISTENT, FIELD_INCOMPLETE), tested
  against the same checkpoint/subsample (no retrain):

  | Metric | Phase 0b (severity+citation) | Phase 0c (+decision logic) |
  |---|---|---|
  | severity_weighted_recall | 0.765 | 0.789 |
  | verdict_accuracy | 0.994 | **0.972 (regressed)** |
  | false_positives_per_task | 0.217 | **0.261 (regressed)** |
  | citation_exact_match | 1.000 | 1.000 |
  | TIMELINESS misses | 10 | **11 — unchanged** |
  | REMOTE_EXAM_INVALID misses | 9 | **10 — unchanged** |
  | CATEGORY_MISMATCH misses | 0 (fully fixed) | **13 — regressed back** |

  **Negative result, reported honestly.** The target metrics didn't move
  at all, and the longer/denser prompt (1643 → 2599 chars) broke a
  category that was previously fully fixed. Conclusion: stating the rule
  in prose doesn't help when the model can't reliably execute multi-step
  arithmetic/conditional logic with zero reasoning space (this pipeline
  runs non-thinking per CONTRACTS.md's output contract) — this looks like
  a genuine model-capability gap, not a missing-fact gap, and prompt
  engineering alone isn't the right tool for it. **Reverted** — `schema.py`
  no longer includes the decision-logic block; `SYSTEM_PROMPT` is back to
  exactly Phase 0b's version (severity + citation tables only, verified
  byte-length match: 1643 chars).
- **Decision**: proceed to the retrain with Phase 0b's prompt (the best
  validated configuration found this round), and carry TIMELINESS/
  REMOTE_EXAM_INVALID forward as an explicitly open problem — the
  README's own "Timeliness/reverification flags: 100%" gate line will
  most likely still fail after this retrain. RLVR (once the trl bug is
  resolved) is the more principled fix for this specific class of gap
  (verifiable, narrow reward directly on exact type+severity match,
  versus hoping prompt text alone teaches multi-step reasoning) —
  flagged, not attempted this round.

## 2026-12-01 — Audit — Floors, two scorers, structural contamination, dev-set declaration

One entry for the contract changes made in the research-unit refinement
pass. Every number below is in a committed file under `results/`
(regenerate: `make results`; verify: `make results-check`).

- **Decision 1 — no-model floors sit beside every model row.**
  `model/src/habeas_model/baselines.py`, `results/floors-golden-seed777.json`,
  `docs/BENCHMARK.md` §1.
  - Evidence: on golden (seed 777, n=1000) parsing the user turn with
    regexes and calling `verify()` scores recall 1.000, verdict accuracy
    1.000, 0 FP/task. A train-template lookup with no rules scores recall
    0.828 (95% interval [0.778, 0.873] over 273 templates), verdict accuracy
    1.000. The published SFT row is recall 0.614.
  - Consequence: the README headline ("beats frontier models"),
    "vision-native" and "zero contamination" are withdrawn. No comparator
    was ever run; the image duplicates the text prompt.
  - Alternatives rejected: removing the field dump from the prompt in this
    pass (it changes `SYSTEM_PROMPT`'s input and orphans the only evaluated
    configuration; it belongs to a versioned v2 benchmark).

- **Decision 2 — strict and contract scoring reported side by side.**
  CONTRACTS.md §2 said non-HIGH classes match on type alone;
  `score_predictions` has always required type and severity for every class.
  - Evidence: one prediction set with the right types and the three severity
    inversions recorded in the 2026-08-22 root-cause entry scores recall
    0.784 and 0.295 FP/task under the code, 1.000 and 0.000 under the
    contract (`scorer_probe` in the floors file).
  - Decision: keep `score_predictions` unchanged and name it "strict"; add
    `score_contract`; `run_eval` reports both. `reward()` is unchanged.
  - Alternatives rejected: (a) changing `score_predictions` to follow the
    contract — the published 0.614 row cannot be re-scored, so its meaning
    would silently change; (b) amending the contract to match the code —
    keeps a metric that counts one error as a miss and a false positive.
  - Also: `to_forge_verdict_with_diagnostics` counts coerced verdicts,
    dropped violations and duplicates. A completion with verdict "banana",
    an invented type and a triplicated true type still scores as correct
    (behaviour unchanged, so old numbers keep their meaning) but is now
    counted in `output_hygiene`.

- **Decision 3 — structural contamination signature, report-only.**
  `contamination.structural_signature`, `leakprobe --structural`,
  `results/contamination-seed7-vs-777.json`.
  - Evidence: exact-signature overlap train/golden is 0; 916 of 1000 golden
    tasks share a structural template with train (932 with the full seed-7
    pool); golden has 273 distinct templates.
  - Why report-only: the 84 template-disjoint golden tasks are all FLAG, so
    a build that refused on structural overlap would either always fail or
    leave an evaluation set with no PASS case. Refusal belongs with a
    widened generator.
  - Not changed: `generate.signature`, the `Task` schema and the generator's
    RNG consumption. Golden sha256 is unchanged
    (`results/data-manifest.json`).

- **Decision 4 — seed 777 is a development set.** The Phase 0/0b/0c prompt
  variants (2026-08-22 entries above) were selected on a 180-task subsample
  of golden. From this entry on, seed 777 is a dev set and no number on it
  is a held-out result. Seed **1009** is reserved as the test seed for the
  v2 benchmark (image-only prompt, widened value domains). It is not to be
  generated before the v2 generator and prompt are frozen, and no model,
  prompt or hyperparameter choice may use it.

- **Decision 5 — intervals resample templates.** `score.bootstrap_ci`
  resamples structural templates. For the lookup arm the 95% recall interval
  is [0.793, 0.862] by task and [0.778, 0.873] by template.

- **Decision 6 — CONTRACTS.md amendments.** §2: `REMOTE_EXAM_INVALID` (HIGH,
  1.0) added to the taxonomy table; it has been in the code since
  2026-08-17. §3–§5: category–document consistency, difficulty-decile
  stratification and near-miss difficulty are marked "not implemented as
  written" instead of being implemented, because implementing them changes
  expected labels or the golden bytes and needs a practitioner's review of
  the rule.

- **Decision 7 — keep `PYTHONPATH`, do not make `habeas_forge` an
  installable package (prototyped, rejected).** With a hatchling build
  backend and `package = true`, `uv lock` changed the project's own entry
  (`virtual` → `editable`) and bumped the lockfile `revision` 3 → 5, added
  an unpinned build backend, and still left `model/` importing forge by
  path unless `model/uv.lock` (torch stack) is re-resolved. The Makefile
  exports `PYTHONPATH` instead; no lock changes.

- **Interpreter pin.** `forge/.python-version` and `model/.python-version`
  = 3.11. A `.python-version` at the repo root was tried first and is not
  honoured from `forge/` (uv 0.13.10 picked CPython 3.15).

- **Reversal clause.** Decision 1's limitation test
  (`test_benchmark_is_solvable_from_prompt_text`) is expected to fail when
  the field dump leaves the prompt; delete it then, with a new floors file.
  Decision 3 becomes build-refusing when a generator exists whose
  template-disjoint evaluation set contains PASS tasks.

## 2026-12-02 — Leakage harness — protocol and predictions, written before the run

This entry is committed before any of the code it describes exists and
before the harness has been run inside this repository. The result is the
next entry. Nothing below is edited after the run; a correction is a new
dated entry.

**Status of everything here: post hoc.** The mutation, the learner and the
predictions were designed after reading `forge/src/habeas_forge/generate.py`
and after scratch pilots of the same designs on seeds 7 and 777 (outside
the tree, not committed, not cited as evidence). Seed 777 is a development
set (2026-12-01, Decision 4). Seed 1009 stays ungenerated. No number that
follows from this entry is a held-out result.

- **Question.** Can any arm that learns from the train split be shown to
  beat the cheap arms (lookup, regex → `verify()`), or must the model claim
  be narrowed further?

- **Splits, by design.**
  - Fit: `forge/data/train.jsonl` (seed 7, 1597 tasks). Nothing else is
    ever fitted on.
  - Dev: `forge/data/val.jsonl` (seed 7, 403 tasks). Reported, used for no
    choice: the learner has no tuned hyperparameter.
  - G0: `forge/data/golden.jsonl` (seed 777, 1000 tasks), unmutated.
  - G-disjoint: the golden tasks whose structural template
    (`contamination.structural_signature`) does not occur in train.
  - G-M5: every golden task rewritten by a label-preserving mutation, then
    relabelled by `verify()`. The run aborts unless verdict, violation
    types and severities are unchanged on every task. The mutation: hire
    and Section 2 dates +7 days; names from a pool the generator does not
    use; each document type replaced by another type valid for the same
    List, valid expiry dates and work-authorisation date replaced by other
    valid dates, `citizen` → `lpr`; and new literals for the violating
    values (edition, category, name suffix, expired dates, 9 instead of 6
    business days late). It applies to the text channel only; the stored
    image hash of a mutated task is stale and nothing reads it.

- **Arms.** `train_template_lookup`, `prompt_text_to_oracle` (now fed a
  non-empty image placeholder of realistic length), `oracle`, and three new
  ones:
  - `never_parses`: returns no prediction for every task.
  - `token_tree`: the smallest trained classifier this data supports. One
    binary decision tree per violation type over binary presence of
    whitespace-token unigrams and bigrams of the user turn (image
    placeholder line dropped), tokens seen in at least 2 train rows, Gini
    splits, depth ≤ 4, ties broken by token order. Deterministic, numpy
    only, no rules. Severity and citation come from the fixed type tables.
  - `token_tree_labels_shuffled`: the same fit with the train label rows
    permuted (`random.Random(0)`). The control.

- **Scorer change made in the same pass, deliberately.** An unparsed
  prediction will contribute its expected weight to the recall denominator
  in both scorers (it contributes 0 today, so abstaining raises recall;
  CONTRACTS.md §2 and §7 say "unparseable = miss"). The six committed arms
  all parse at 1.000, so their committed values must not move by any
  amount; if one does, work stops until the cause is recorded.

- **Statistics.** Severity-weighted recall, verdict accuracy, FP/task under
  both scorers. Percentile bootstrap, B=2000, seed 0, resampling structural
  templates of the evaluated set. For each learned arm, the paired
  difference in recall against `prompt_text_to_oracle` on the same
  resampled templates.

- **Predictions (recall, both scorers).**

  | Arm | G0 | G-disjoint | G-M5 |
  |---|---|---|---|
  | `prompt_text_to_oracle` | 1.000 | 1.000 | 1.000 |
  | `train_template_lookup` | 0.828494 | 0.000 | 0.000 |
  | `never_parses` | 0.000 | 0.000 | 0.000 |
  | `token_tree` | ≥ 0.98 | ≥ 0.90 | ≤ 0.40 |
  | `token_tree_labels_shuffled` | ≤ 0.05 | ≤ 0.05 | ≤ 0.05 |

  The tree rows are ranges because the learner is a new implementation.

- **Decision rule.**
  - `prompt_text_to_oracle` = 1.000 on all three sets → no arm can have a
    positive paired difference against it; the text-channel model claim is
    recorded as *no headroom*, and `docs/BENCHMARK.md` §2 is narrowed to
    historical rows.
  - `prompt_text_to_oracle` < 0.995 on any set → stop. Either
    `parse_prompt` has a bug or the mutation opened headroom; the docs are
    not narrowed until that is explained.
  - A missed prediction in the lookup or tree rows is reported as missed
    in the result entry. It does not change the rule above.

- **Reversal clause.** The scorer change is reverted only together with an
  amendment of CONTRACTS.md §2/§7 that states abstention is free. The
  harness arms leave `results/` when a generator exists on which
  `prompt_text_to_oracle` scores below 0.995 with independent labels.

## 2026-12-02 — Leakage harness — result

Result of the protocol entry above. Every number is in
`results/floors-golden-seed777.json` under `leakage_harness`, `arms` or
`effort` (regenerate: `make results`; verify: `make results-check`). Post
hoc, development seeds only, as that entry states.

- **Predictions: all met.**

  | Arm | G0 | G-disjoint | G-M5 | Predicted |
  |---|---|---|---|---|
  | `prompt_text_to_oracle` | 1.000 | 1.000 | 1.000 | 1.000 / 1.000 / 1.000 |
  | `train_template_lookup` | 0.828494 | 0.000 | 0.000 | 0.828494 / 0.000 / 0.000 |
  | `never_parses` | 0.000 | 0.000 | 0.000 | 0.000 / 0.000 / 0.000 |
  | `token_tree` | 1.000 | 1.000 | 0.338 | ≥ 0.98 / ≥ 0.90 / ≤ 0.40 |
  | `token_tree_labels_shuffled` | 0.018 | 0.028 | 0.000 | ≤ 0.05 each |

  Strict and contract scorers agree in every cell. The mutation changed
  1000 of 1000 forms and 0 labels. The code ran three times: a first run
  that computed the harness and then crashed while printing the table (a
  missing dictionary key in the renderer, fixed), a second that completed,
  and the committed one from a clean tree. The second and third agree on
  every compared key. No hyperparameter, seed, threshold or mutation part
  was changed after a value was seen.
  `model/tests/test_baselines.py::test_committed_harness_matches_the_pre_registered_predictions`
  holds the table.

- **Scorer change: the committed floors did not move.** The six arms of
  the 2026-12-01 file, the scorer probe and the val arms are equal, key
  for key, to the regenerated ones. The file gains `never_parses` (recall
  0.000; it was 1.000 under the old code),
  `leakage_harness` and `effort`.

- **Decision, by the rule in the protocol entry.** The regex arm is 1.000
  on G0, G-disjoint and G-M5. The text-channel model claim is recorded as
  **no headroom**: every paired recall difference against the regex arm is
  ≤ 0 with an upper interval bound ≤ 0. `docs/BENCHMARK.md` §2 is narrowed
  to two historical rows; the four rows of runs that were never made are
  removed; the teacher-distilled row is marked as scored under the old
  denominator.

- **What the trained arm showed.** 237 token features, 38 nodes over ten
  trees, fitted on 1597 rows. It is exact on a template-disjoint set and
  0.338 [0.273, 0.409] under the mutation with 0.88 FP/task. Its rules are
  generator literals (`leakage_harness.learner.rules`); `TIMELINESS` is
  learned as the absence of the one clean Section 2 date, which is why the
  date shift produces false positives. Consequence for any future model
  row: a template-disjoint split is necessary and not sufficient; the
  mutated set and the shuffled-label control are required beside it.

- **Not done, and why.**
  - No larger model was trained. The label function is `verify()` of
    printed fields, so the rules arm is the ceiling and a larger learner
    can only tie it; and the 27B fine-tune cannot be run on a machine
    without a GPU.
  - The image channel is not measured in this repository. No arm reads
    pixels, and no claim about it is made in either direction.
  - No tree or learner was added to the model stack; `token_tree` is a
    floor in `baselines`, not a product.

- **Limits.** One hand-written mutation; one seed pair; one learner; 16
  PASS templates in golden and none in G-disjoint. The predictions were
  informed by scratch pilots of the same designs, so "all met" is a
  reproduction inside the repository's own path, not an independent
  confirmation.

- **Correction to the protocol entry.** It cites CONTRACTS.md "§2 and §7"
  for "unparseable = miss"; the second passage is in §6. The entry is left
  as written.

- **Reversal clause.** As in the protocol entry. Additionally: if a later
  mutation part is added, the table above is not rewritten; the new set
  gets a new name and a new dated entry.

## 2026-12-02 — Robustness study and first open-model row — protocol and predictions, written before the run

This entry is committed and pushed before any of the code it describes
exists and before any of its measurements has been made inside this
repository. The result is the next entry. Nothing below is edited after
the run; a correction is a new dated entry.

**Status of everything here: post hoc.** It responds to an external audit
of `main` at `5cc5851` whose probes I have read (they reported: the token
tree's shuffled control reaches 0.050 over 20 shuffle seeds, not "at most
0.028"; the mutation's literal part alone gives the tree about 0.500 and
the synonym part alone about 0.838; a tree fitted on mutated train scores
1.000 on mutated golden; the regex arm falls to 0.000 when three prompt
keys are renamed or dates are US-formatted). Those figures informed the
predictions below, so a met prediction is a reproduction inside the
repository's own path, not an independent confirmation. Seed 777 stays a
development set. **Seed 1009 stays ungenerated** (2026-12-01, Decision 4):
it is reserved for the v2 benchmark, and nothing here is that benchmark.

- **Question.** Do the leakage-harness conclusions (lookup floor, tree
  1.000 → about 0.34 under mutation, regex ceiling 1.000, control near 0)
  survive other generator seeds, other shuffle seeds, a seen-mutation
  condition, each mutation part alone, per-class reading, and prompt-format
  changes? And where does one real open-weight language model, used as
  published with no training, sit beside the floors on the text channel?

- **Oracle changes made first, deliberately, in the same pass.**
  - `CATEGORY_MISMATCH` cites `8 CFR 274a.2(b)(3)`. eCFR (fetched
    2026-12-02) titles (b)(3) "Copying of documentation"; the attestation
    clause is (a)(3) "Attestation Under Penalty and Perjury". The 2026-08-17
    citation entry is wrong on this row. The citation becomes
    `8 CFR 274a.2(a)(3)`. This changes the bytes of every generated data
    file and of the system prompt, so the manifest and floors artifacts are
    regenerated. No recall, accuracy or FP figure of a no-model arm may move
    by any amount; if one does, work stops until the cause is recorded.
  - `FormI9` and `PresentedDoc` reject a date that is not ISO `YYYY-MM-DD`
    at construction, instead of `verify()` raising a bare `ValueError`
    later. No generated task may be rejected.
  - Not changed: federal holidays in the business-day count, and Section 2
    dated before hire. They stay listed as unmodelled.

- **Data, text channel only.** Five new seed pairs, pool seed / eval seed:
  101/1101, 102/1102, 103/1103, 104/1104, 105/1105. Pool n=2000 split
  80/20 by the existing `split` rule; eval n=1000. They are generated with
  a new `render=False` path that skips the page render (rendering is about
  0.2 CPU-s per task and nothing here reads pixels). Skipping the render
  changes the random stream, so an unrendered seed is not the set the
  rendered generator would give for that seed; its `image_form_sha256` is
  the literal `not-rendered`. The committed pair 7/777 is included as
  rendered. These seeds were chosen now and none has been generated.

- **Arms and conditions, per pair.** As in the harness: lookup, token tree,
  regex → `verify()`, on G0, G-disjoint, G-M5. Added:
  - control over shuffle seeds 0..19 (the tree refitted on permuted labels
    20 times); reported as mean, max and the full list;
  - seen condition: the tree fitted on mutated train, scored on G-M5;
  - ablation: the tree (fitted on unmutated train) on golden under each of
    the four mutation parts alone, and under all but each part;
  - per-class recall and precision for lookup and tree on G0 and G-M5, with
    template-bootstrap 95% intervals and Bonferroni intervals for ten
    classes (level 1 − 0.05/10); a class with no expected instance has
    recall `null`, not 1.0; a class never predicted has precision `null`;
  - prompt-format suite on the committed pair, form and label untouched,
    only the user turn rewritten: `key_rename` (three keys renamed),
    `us_dates` (MM/DD/YYYY), `lower_case`, `line_order` (lines reversed),
    `separator` (": " → " = "). Arms: the regex arm, the tree, and a
    `tolerant_parser` written for this suite (case-insensitive, key
    aliases, both date formats, any line order). The tolerant parser is
    written knowing the five rewrites; it can only show that a layout
    change does not close the leak, not that an unknown layout is covered.
    An arm that raises on a prompt is scored as unparsed.

- **Open-model row.** `Qwen/Qwen2.5-1.5B-Instruct-GGUF`, file
  `qwen2.5-1.5b-instruct-q4_k_m.gguf`, sha256
  `6a1a2eb6d15622bf3c96857206351ba97e1af16c30d7a74ee38970e434e9407e`,
  Apache-2.0, llama-cpp-python 0.3.38, CPU. Zero-shot: the repository's
  `SYSTEM_PROMPT` and the user turn without the image placeholder line.
  temperature 0, seed 0, `max_tokens` 320, context 2048. Parsed by
  `to_forge_verdict`; unparseable is a miss. Tasks: the first 60 lines of
  `forge/data/golden.jsonl` (generation order; 60 because a six-task timing
  smoke on *train* rows took 8–20 s per task on a loaded shared 8-vCPU
  machine). Every raw completion is committed. The floors are rescored on
  the same 60 tasks, with template-bootstrap paired recall differences
  against the lookup and the regex arm. The six smoke completions on train
  rows are not evidence and are not committed; in them the model returned
  PASS or a wrong type on five of six.
  Scope: one small model, one quantisation, one prompt, text channel, a
  development set, n=60. It is not the withdrawn fine-tune and says nothing
  about it or about any larger model.

- **Statistics.** As in the harness (percentile bootstrap, B=2000, seed 0,
  templates as units). Across seed pairs: min, max, mean, and sample
  standard deviation over the six pairs; no interval is put on six points.

- **Predictions (severity-weighted recall, strict scorer).**

  | Quantity | Prediction |
  |---|---|
  | regex → `verify()`, G0 / G-disjoint / G-M5, all six pairs | 1.000 |
  | lookup, G0, each pair | in [0.75, 0.90] |
  | lookup, G-disjoint and G-M5, each pair | 0.000 |
  | tree, G0, each pair | ≥ 0.98 |
  | tree, G-disjoint, each pair with a non-empty disjoint set | ≥ 0.90 |
  | tree, G-M5 (unseen), each pair | ≤ 0.45 |
  | tree, G-M5, seen condition, each pair | ≥ 0.95 |
  | control, max over 20 shuffle seeds, G0, each pair | ≤ 0.10 |
  | ablation, committed pair: literals alone | in [0.40, 0.60] |
  | ablation, committed pair: synonyms alone | in [0.75, 0.90] |
  | regex under `key_rename`, `us_dates`, `lower_case`, `separator` | 0.000 (unparsed) |
  | regex under `line_order` | 1.000 |
  | tolerant parser, all five rewrites | 1.000 |
  | Qwen2.5-1.5B zero-shot, 60 tasks | recall < 0.50 and below the lookup on the same tasks; parse rate ≥ 0.90 |

- **Decision rule.**
  - Any pair with regex < 0.995 on an unperturbed set → stop and explain,
    as in the harness entry.
  - A missed prediction is reported as missed in the result entry and in
    the artifact (`predictions` block with `met: false`); no seed, part,
    rewrite or task count is changed after a value is seen.
  - The BENCHMARK.md sentence "at most 0.028" is replaced by the 20-seed
    figure whatever it is.
  - If the open-model run cannot finish the 60 tasks, no model number is
    reported; the partial completions are kept out of `results/`.

- **Reversal clause.** The citation change is reversed only by a dated
  entry quoting the regulation text. The robustness artifact leaves
  `results/` under the same condition as the harness arms.

## 2026-12-02 — Robustness study and first open-model row — result

Run after the protocol entry above was committed (`71d3a9e`). Post hoc with
respect to the floors and the leakage harness. Artifact:
`results/robustness-study.json` (`make results`; recomputed and compared by
`make results-check`). Tables: `docs/BENCHMARK.md` §1c, generated.

**Predictions.** `habeas_model.robustness._predictions` evaluates 19
checks. They cover every row of the protocol table except the open-model
row; a row that names several sets or rewrites is split into one check
each. All 19 were met. The open-model row was **not evaluated**: see below.

**What was measured (six seed pairs; pair 7/777 rendered, five unrendered).**

- Regex → `verify()`: 1.000 on G0, G-disjoint and G-M5 on every pair.
- Train-template lookup on G0: 0.811 to 0.845 (mean 0.830, sample sd
  0.012); 0.000 on G-disjoint and G-M5 on every pair.
- Token tree on G0: 0.988 to 1.000; on G-disjoint (80 to 96 tasks): 0.974
  to 1.000; on G-M5 with the mutation unseen: 0.287 to 0.338 (mean 0.314,
  sample sd 0.017). The committed pair's 0.338 is the largest of the six.
- Token tree fitted on mutated train tasks, on G-M5: 1.000 on every pair.
  The fall is a statement about unseen literals, as the auditor said.
- Shuffled-label control, 20 shuffle seeds × 6 pairs: at most 0.019 on G0,
  at most 0.070 on G-disjoint, at most 0.003 on G-M5. The sentence "at most
  0.028 on any set" in `docs/BENCHMARK.md` was one shuffle seed on one pair
  and is replaced. The G-disjoint and G-M5 controls were not in the
  protocol; they were added because the replaced sentence said "any set".
- Ablation (committed pair): literals alone 0.500 (520 forms changed),
  synonyms alone 0.838, names alone 1.000, dates alone 1.000; all but
  literals 0.838, all but synonyms 0.500, all but names 0.338, all but
  dates 0.338.
- Per class (committed pair, tree, G-M5): recall 1.000 on `TIMELINESS`,
  `FIELD_INCOMPLETE` and `REMOTE_EXAM_INVALID` and 0.000 on the seven
  others; `TIMELINESS` precision 0.118 (it is predicted on nearly every
  task). The 0.338 is three classes of ten.
- Prompt rewrites (committed pair): the regex arm parses 0 of 1000 prompts
  under `key_rename`, `us_dates`, `lower_case` and `separator` and all 1000
  under `line_order`; the tolerant parser scores 1.000 on all five; the
  token tree scores 1.000, 0.510, 0.691, 0.922 and 0.865 on `key_rename`,
  `us_dates`, `lower_case`, `line_order` and `separator`.

**Oracle changes and their effect on the committed numbers.**

- `CATEGORY_MISMATCH` now cites `8 CFR 274a.2(a)(3)`. This corrects the
  2026-08-17 entry "citation verification" above, which records
  `8 CFR 274a.2(b)(3)` as the attestation clause. eCFR, read 2026-12-02:
  (a)(3) is "Attestation Under Penalty and Perjury"; (b)(3) is "Copying of
  documentation". That entry is left as written.
- A date that is not ISO `YYYY-MM-DD` is refused when a `FormI9` or
  `PresentedDoc` is built. Before, `verify()` raised on it.
- The data files were regenerated; their sha256 values changed because the
  expected labels carry the citation string, and `results/data-manifest.json`
  records the new ones. Forms are unchanged: the old golden file with labels
  recomputed by the new `verify()` is byte-identical to the regenerated one.
- No recall, verdict-accuracy or false-positive figure of any no-model arm
  in `results/floors-golden-seed777.json` moved. The stop condition of the
  protocol was not triggered.
- Still unmodelled, still listed in the README: federal holidays in the
  business-day count; a Section 2 date before the hire date.

**Open-model row: not run to completion; no number is reported.**
Qwen2.5-1.5B-Instruct Q4_K_M (sha256 in `habeas_model/open_model.py`) was
started on the first 60 golden tasks with the protocol's decoding, on 4
threads of a shared 8-vCPU machine with no GPU while other jobs held the
load average near 20. Three completions took 76 s, 70 s and 332 s of wall
time (218, 106 and 529 CPU-seconds). At that rate 60 tasks need more than
two hours; the run was not finished inside this work session. By the
protocol, no model number is reported and the partial completions are not
in `results/`. The recorder (`habeas_model.open_model record`) is resumable
and the replay path (`robustness.open_model_row`) is tested on synthetic
completions; `make results` picks the row up when the completions file
exists. The prediction for this row stands unevaluated. The claims table
says "not run".

**Claim binding.** The README claims table is now built from named keys of
`results/*.json` by `habeas_model.claims` and compared byte for byte; a
three-decimal figure elsewhere in the README must be one the table prints;
withdrawn phrases are searched for in every tracked document except this
log. The edit an auditor showed passing on 2026-12-02 (0.828 → 0.873, and
a title claiming superiority over frontier models) now fails.

**Dead ends.**

- An image-channel arm by OCR: no `tesseract` binary on the machine and
  none installed; not attempted.
- A vision-language model on the rendered page: too large for a shared CPU
  machine inside the session; not attempted.
- Rendering the five new seed pairs: about 10 CPU-minutes per pair for an
  image no arm in this study reads; replaced by `render=False`, disclosed
  above and in the artifact.

**Effort, observed.** The study: one process, 31 CPU-seconds, 64 s wall,
119 MB peak RSS, 133 tree fits, 15,000 unrendered tasks generated in 1.3
CPU-seconds, 0 GPU, 0 USD, 0 human labels (every label is `verify()`).
The open-model attempt: 853 CPU-seconds for three completions, 0 USD.

**Limits.** Six seed pairs of one generator. One learner. One mutation and
five rewrites, all written by someone who had read the generator and the
regex. The tolerant parser is an existence proof written after the
rewrites. No arm reads the image. No model row exists.

## 2026-12-02 — Robustness study — addendum to the result entry

Written after the result entry above was committed; that entry is left as
it is.

- The open-model recorder was stopped by hand after 7 of 60 completions:
  1859 s of wall time and 3368 CPU-seconds in total, on 4 threads, with the
  machine's load average near 19 throughout. The result entry's figures
  (three completions, 853 CPU-seconds) were the state when it was written.
  Nothing else about that row changes: no number is reported, and the seven
  completions are not in `results/`.
- The effort figures in the result entry (31 CPU-seconds, 64 s wall) are
  from the study run that preceded data regeneration, on the old data files
  with labels recomputed. The committed artifact was produced by a later
  run on the regenerated files and records its own (`effort` block: 35
  CPU-seconds, 73 s wall). The measured values of the two runs are equal:
  the input files are byte-identical.
- Regenerating the data (`make data`, 3000 rendered tasks) took 498
  CPU-seconds.
- The first commit of the study (`fbc3b96`) printed the §1c tables of
  `docs/BENCHMARK.md` in the wrong seed order and failed its own byte
  check; `e215981` fixed the order. No value changed.

## 2026-12-02 — Open-model row completed by the verification lane; prediction missed

Written after the round-2 independent verifier completed the row the
implementation lane had stopped. Earlier entries saying the row was not run
or unevaluated are left as written; this entry supersedes them.

- The verifier ran the unmodified recorder on a fresh clone's regenerated
  `golden.jsonl`: 60 of 60 completions, 4,583 CPU-seconds, 19 min 11 s wall,
  4 threads, peak RSS 2.0 GB, no GPU, USD 0. Rows 0–6 are byte-identical to
  the implementation lane's partial rows, so the two lanes observed the same
  deterministic decode.
- Committed evidence: `results/open-model-qwen2.5-1.5b-q4km-golden60.jsonl`
  (sha256 `854a5698…3a0501` as reported by the verifier) and its `.meta.json`.
  `make results` replays these completions; it does not decode again.
- Result on the first 60 golden tasks: severity-weighted recall 0.047
  [0.007, 0.099] by template, verdict accuracy 0.517, false positives 0.52
  per task, parse rate 0.783. The train-template lookup scores recall 0.807
  on the same tasks; regex → `verify()` and the trained token tree score
  1.000. The paired recall difference against lookup is −0.760
  [−0.904, −0.600].
- The pre-registered prediction is **missed**. Recall is below 0.50 and
  below lookup, but parse rate is 0.783, below the predicted 0.90. All 13
  unparsed completions are the 13 completions that hit the protocol's
  `max_tokens = 320`; truncation is therefore a protocol outcome, not a
  repairable parse error. The cap is not changed after the fact. Any longer
  `max_tokens` row must be a new, dated, labelled post hoc row.
- This is one small quantised open model, zero-shot, on the text channel,
  with one decoding configuration and 60 tasks. It is not a frontier
  comparison and it does not read the image.
- README intro prose was corrected because the generated claims table and
  the previous sentence contradicted each other once the row existed.

## 2026-12-03 — Reverification rule, value domains and the image channel — protocol and predictions, written before the run

Post hoc with respect to the generator and to seed 777 (a development set).
Seed 1009 stays ungenerated. Written before any of the measurements below
exist. What had been seen when this was written: the round-2 score report
(`599`, top deficits: reverification rule wrong for the domain, no
difficulty, label leak), the baseline counts in the next paragraph, and a
three-page smoke of the OCR engine on seed-7 *train* pages to learn that it
installs and what its output looks like (it dropped a hyphen in a date and
most spaces). No eval page had been read by the OCR engine.

**Baseline, observed at `63e6364`.** `make results-check` and `make
validate` pass. On the committed data, `REVERIFICATION` labels by
attestation category: golden 93 (citizen 55, authorized 33, undocumented 5);
train 163 (citizen 93, authorized 64, undocumented 6); val 41 (citizen 21,
authorized 18, undocumented 2). The generator's lapse literal `2025-06-01`
is before the hire date `2026-08-03`.

### 1. Oracle change (a defect fix, not a result)

`verify()` flagged `REVERIFICATION` whenever `work_auth_expiration` was
before the Section 2 date and `reverified` was false, for any attestation
category. That is wrong twice. 8 CFR 274a.2(b)(1)(vii) (eCFR, read
2026-12-03): "If an individual's employment authorization expires, the
employer ... must reverify on the Form I-9 ... not later than the date work
authorization expires". It concerns an authorization that expires during
employment, and M-274 section 6.1 excludes U.S. citizens, noncitizen
nationals and lawful permanent residents from reverification. Asking a
citizen to reverify is itself the kind of practice 8 U.S.C. 1324b is about.

New rule. `FormI9` gains `audit_date`, the date the packet is inspected.
`REVERIFICATION` fires iff the attestation category is `authorized`, a work
authorization expiry is recorded, `hire_date <= expiry < audit_date`, and
`reverified` is false. Not modelled, and listed as such: an `authorized`
worker whose authorization had already expired on the hire date (the
generator never emits it); automatic EAD extensions; receipts.

Consequences accepted in advance: every data file and every number in
`results/` is regenerated; `REVERIFICATION` and `CATEGORY_MISMATCH` can no
longer be injected into the same packet (the gate redraws); the prompt gains
an `Audit date` field, so the committed open-model completions no longer
match their prompts. The open-model row is re-recorded with the unchanged
protocol of the 2026-12-02 entry (same file, first 60 golden tasks,
`max_tokens` 320) if the recorder finishes; if it does not, the old
completions move to `results/superseded/` and the row is absent. The
2026-12-02 predictions are re-evaluated by the same code on the regenerated
data and printed as they fall; they were calibrated on the old generator and
a miss there is a consequence of this change, to be reported, not repaired.

A second rule checker (`habeas_forge.second_checker`), written from this
entry and CONTRACTS.md section 3 over the dumped dict with its own date
arithmetic and without importing `verify`, is compared with `verify()` on
every generated label and on a fuzz of forms the generator cannot produce.
It has the same author as `verify()`. It is a differential test, not an
independent label source.

### 2. Randomised value domains (`domain="randomized"`)

The fixed domain keeps one hire date, one DOB, three document types and one
literal per violation. The randomised domain draws: hire date (weekdays,
2024-01-01 to 2026-10-30), Section 2 offset (0 to 3 business days; 4 to 10
when late), DOB, valid and expired document dates relative to Section 2,
all ten document types, four valid and five invalid categories, three old
editions, work-authorization expiry on either side of the audit date with
and without reverification, name-or-DOB inconsistencies of several shapes,
audit date 30 to 900 days after Section 2. Labels are `verify()` of the
form, as before. Pool seed 2025 (n 2000, split 80/20 as usual), eval seed
2777 (n 1000, rendered), called R0.

### 3. Image-only condition

The user turn carries no field: only the page image. Arms that need no
image: always-FLAG, flag-every-type. The image arm is OCR, then a page
parser, then `verify()`: `rapidocr-onnxruntime` (locked in a new `ocr`
extra), default models, CPU. The parser is developed only on rendered pages
of seed-7 and seed-2025 *train* tasks and is frozen (commit) before the
engine reads an eval page. An unparseable page is an empty prediction. The
engine's raw text per page is committed so that scoring replays without the
engine. Sets: the first 400 lines of golden (fixed domain) and the first
400 lines of R0. The stop rule is the count, not the result. No
vision-language model is run in this entry; none is claimed.

If the FUNSD download works (`nielsr/funsd`, revision `7e7eeeed`, 50 test
scans), the same engine's word recall on those real scans is reported
beside its word recall on habeas pages, as a statement about how easy the
synthetic page is to read and nothing else. FUNSD carries no I-9 and no
legal label. Its files are not committed.

### 4. Statistics

Task-level proportions get Clopper-Pearson intervals (exact, so a boundary
cell is not printed as a zero-width interval); recall keeps the template
bootstrap, with the number of templates stated. Per-class cells use the
Bonferroni level for ten classes. Sixteen predictions follow; with sixteen
directional checks and no test statistic there is nothing to correct, and
the count of misses is reported whatever it is.

### 5. Predictions

| # | Quantity | Predicted |
|---|---|---|
| 1 | `REVERIFICATION` labels on a non-`authorized` category, all regenerated files and R0 | 0 |
| 2 | second checker vs `verify()`, generated labels and fuzz | 0 disagreements |
| 3 | regex → `verify()`, text channel, R0 | 1.000 |
| 4 | train-template lookup, R0 (randomised train) | ≤ 0.05 |
| 5 | literal heuristic (one substring test per class, fixed-domain literals), golden | ≥ 0.99 |
| 6 | literal heuristic, R0 | ≤ 0.50 |
| 7 | token tree fitted on fixed-domain train, R0 | ≤ 0.40 |
| 8 | token tree fitted on randomised train, R0 | in [0.30, 0.75] |
| 9 | that tree, class recall on DOC_EXPIRED, TIMELINESS, REVERIFICATION | each ≤ 0.50 |
| 10 | that tree, class recall on FIELD_INCOMPLETE, REMOTE_EXAM_INVALID | each ≥ 0.90 |
| 11 | shuffled-label control on R0, max of 20 seeds | ≤ 0.10 |
| 12 | OCR → parser → `verify()`, image only, golden-400 recall | in [0.50, 0.97] |
| 13 | same, R0-400 recall | in [0.40, 0.97] |
| 14 | same, both sets: recall in the top noise tercile below the bottom tercile | yes |
| 15 | same, both sets: verdict accuracy above always-FLAG | yes |
| 16 | same, both sets: false positives per task | ≥ 0.05 |

Reading rules fixed now. Prediction 3 holding means the text channel still
prints the label: randomising values removes the lookup and literal
shortcuts, it does not remove the leak, and no text-channel row becomes
interpretable because of it. An OCR row below 1 says the image-only
condition has difficulty for one off-the-shelf reader; it says nothing
about any language or vision model and nothing about real I-9 scans.

## 2026-12-03 — Reverification rule, value domains and the image channel — result

Protocol and predictions: the entry above (commit `630eecd`). Numbers are
in `results/domain-image-study.json`; `docs/BENCHMARK.md` §1d prints them
from that file. Nothing below is a held-out result.

**What was done.**

- `verify()` raises `REVERIFICATION` only for the `authorized` category,
  when the recorded date falls on or after the hire date and before the new
  `audit_date`, and no reverification is recorded. `FormI9` gained a
  required `audit_date`; the prompt and the rendered page print it.
- Every data file was regenerated and every file under `results/` was
  recomputed. Before: 93 golden `REVERIFICATION` labels, 55 on citizens, 33
  on `authorized`, 5 on `undocumented`. After: 87, all on `authorized`.
  Train went from 1597 to 1598 tasks and golden from 273 to 256 templates,
  because the oracle gate now redraws packets it used to accept.
- `habeas_forge.second_checker`, a randomised generator domain
  (`--domain randomized`), `habeas_model.page_ocr` (recorder, page parser)
  and `habeas_model.domain_study` were added.

**Predictions.** 13 of 16 met. The three misses are all on the OCR arm and
all in the same direction: the reader did better than predicted.

- 12 and 13 (recall inside a band whose top was 0.97): observed above the
  band on both sets.
- 16 (at least 0.05 false positives per task on both sets): observed below
  on both sets.

The predictions of 2026-12-02 were re-evaluated by the same code on the
regenerated data. All nineteen that do not involve the open model hold
(`results/robustness-study.json`, `predictions`). The acceptance values
pinned in `model/tests/test_baselines.py` were updated to the regenerated
figures; the old values are in the 2026-12-01 and 2026-12-02 entries.

**What the result is, and is not.**

- The leak is still there. On R0 the regex arm scores 1.000. Randomising
  values took the lookup to zero and the literal heuristic and both trees
  well below the ceiling. Those are properties of three cheap shortcuts.
  No text-channel row became interpretable.
- The image-only condition, as rendered, is not hard for a non-model
  pipeline. An off-the-shelf OCR engine, a parser of about a hundred lines
  and the oracle come within a few points of the text-channel ceiling on
  both sets. The pages are twelve lines of one clean font. Removing the
  field dump from the prompt is therefore not enough to make this a
  benchmark on which a model's score means something; the rendering would
  have to change too. This is a negative result for the plan in
  `docs/HANDOFF.md`, and it is the main thing this entry found.
- The same engine finds a smaller share of the words on the FUNSD test
  scans than on habeas pages (both rows are in §1d). That is the only
  real-document measurement in this repository. FUNSD has no Form I-9 and
  no label, so it says the habeas pages are easier to read than real
  scans and nothing more.
- The second checker agrees with `verify()` on every form. It has the same
  author and was written from the same entry. The earlier, wrong
  reverification rule would have passed the same test had the second
  checker been written from the earlier reading. No practitioner has
  reviewed either.

**Done after the protocol entry and before the eval pages were read.**

- A generator check on seed 5, 3000 unrendered tasks per domain, to see
  that both domains produce every class and no `REVERIFICATION` off
  `authorized`. It showed that `DOC_INVALID` is rare in both domains,
  because most ways of producing it are also another class and are
  redrawn. The generator was not changed for that.
- The first run of the second checker on those forms and on the fuzz set:
  no disagreement. It was not edited afterwards.
- The page parser was developed on the engine's text for the first 150
  `r-train.jsonl` pages and the first 100 `train.jsonl` pages. Two label
  patterns were loosened for misreadings seen there ("DOB" read with a
  zero; the "1" of "Section 1 name" read as a letter). On those train
  pages the final parser left 2 of 150 and 1 of 100 unparsed. It was
  committed in `f463668`, the engine then read the eval pages, and the
  parsing functions are unchanged since (`git diff f463668 --
  model/src/habeas_model/page_ocr.py` shows additions only).
- The literal heuristic was checked on fixed-domain train (every task
  right) before it was run on golden or R0.

**Deviations from the protocol entry.**

- Prediction 5 said "one substring test per class". `COMBINATION_INVALID`
  uses two: the fixed domain has no single substring for it.
- The FUNSD calibration was recorded with the engine installed in a
  scratch environment at the locked versions, with `pyarrow`, which is not
  locked. `make results-check` verifies the file's internal totals and
  hash and cannot recompute it, because the scans are not committed.
- A distractor the entry listed for the randomised domain (a document
  expiring exactly on the Section 2 date) is not guaranteed by the
  generator and is not asserted by the tests. Expiry dates fall on either
  side of the Section 2 date.
- `results/*.json` carry `"dirty": true` in their provenance for every
  file after the first that `make results` writes, because the first write
  dirties the tree. The inputs are identified by content hash.

**Open-model row.** The completions of 2026-12-02 were made for the old
prompt and scored on the old labels. They are under `results/superseded/`
and no number from them is printed anywhere. See the next entry for
whether the row was re-recorded.

**Dead ends.**

- A first exact-interval routine built binomial terms with `math.comb` and
  floats; it overflows near n = 1600. It was replaced with a log-space
  version before any use.
- The first page parser anchored the Section 3 line at the end of the
  page text and matched nothing; that was a missing multiline flag, seen
  on train pages.
- Recording the open model at the same time as the OCR engine on a shared
  eight-core machine made both crawl. The open-model recorder was stopped
  and restarted after the OCR records were complete; it resumes by task.

**Effort, observed.** No GPU, no paid service, no human label; every label
is `verify()`.

- Data: `make -j3 data`, 664 CPU-seconds, peak 100 MB.
- OCR records: 3430 CPU-seconds for 400 golden pages and 3603 for 400 R0
  pages (`/usr/bin/time`; the per-page timings are in the records), peak
  579 MB. Parser development pages: about 1045 CPU-seconds for the 150
  randomised pages; the 100 fixed pages were not timed.
- FUNSD: 1196 CPU-seconds for 50 scans, peak 833 MB; one 4.4 MB download.
- `make results`: 68 CPU-seconds.
- The machine was shared with other jobs throughout, so CPU-seconds
  include contention and are an upper bound on an idle machine.

**Not done.** No language or vision model on the image-only condition. No
real Form I-9. No practitioner review. No fresh test seed: 1009 is still
not generated, and R0 was drawn by a generator its author had just written.

## 2026-12-03 — Open-model row not re-recorded; the row is absent

The protocol entry of this date said the Qwen2.5-1.5B row would be
re-recorded with the unchanged 2026-12-02 protocol if the recorder
finished, and would otherwise be absent. It did not finish. On the shared
eight-core machine, with other jobs holding the cores, the recorder
(four threads, the same file, sha256 `6a1a2eb6…9407e`) completed 6 of 60
tasks across three starts before it was stopped. Six completions are not
the protocol's sixty and are not committed or scored.

Consequences: `results/robustness-study.json` has no `open_model` block,
the README row reads "not run", and the 2026-12-02 completions stay under
`results/superseded/` for the record. The 2026-12-02 open-model prediction
is neither met nor missed on the regenerated data; it was missed on the
old data, as that day's last entry records. The recorder is resumable and
its command is in the `Makefile`; on an idle machine the earlier run took
about 4600 CPU-seconds.

## 2026-12-03 — Real scanned forms — protocol and predictions, written before the run

The round-4 score report (`644`) names one deficit above the others: every
label is `verify()` of fields the prompt prints, the image-only "page" is
twelve typed lines that print the booleans, and no language or vision model
has read anything. This entry registers a study, **F-KV**, that answers a
narrower question with evidence this repository did not author: can a
reader recover what is written in a named field of a real scanned form from
the image alone, and does the image carry the answer or does the label
text?

F-KV is not an I-9 result. FUNSD has no Form I-9, no employment record and
no legal label, and `verify()` is never called. Nothing here makes a
text-channel row interpretable.

**Baseline, observed at `6358978` before any change.** `make results-check`
prints six `ok:` lines (93.98 CPU-seconds user). `make validate` exits 0:
forge 55 passed, model 94 passed and 1 skipped. The README row "A language
or vision model reads the document image" reads "not tested".

**What had been seen when this was written.** The FUNSD *training* split
only: its 149 annotation files and images, RapidOCR output on 109 of its
pages, and SmolVLM-500M completions on 12 of its
fields across three pages. The layout rule and the model prompt were written and changed
against those and are frozen by this commit. From the *test* split: nothing
in this study. One earlier measurement touched the 50 test scans: the
2026-12-03 word-recall calibration ran the same OCR engine over them and
committed counts only (`results/ocr-rapidocr-funsd-test.json`); no field,
link or answer was read. The first read of the test annotations by
`funsd_kv` happens after this commit.

**Corpus.** FUNSD (Jaume, Ekenel and Thiran, ICDAR-OST 2019,
arXiv:1905.13538), the authors' archive
`https://guillaumejaume.github.io/FUNSD/dataset.zip`, 16,838,830 bytes,
sha256 `c31735649e4f441bcbb4fd0f379574f7520b42286e80b01d80b445649d54761f`;
149 training and 50 test forms. Its terms allow non-commercial research and
educational use, and the page images come from RVL-CDIP. The archive is not
committed: `make funsd-fetch` downloads it and refuses any other hash. The
Hugging Face mirror used for word recall carries no entity links, so it
cannot serve here.

**Items.** A `question` entity is an item when its text has at least three
letters or digits and is unique on its page after case, spacing and
trailing punctuation are removed. It is *answered* when it links to exactly
one `answer` entity whose text is 1 to 40 characters; that text is the
gold. It is *unlinked* when it has no link at all. Labels linked to several
answers (table rows, multi-part fields), to long answers, or only to
non-answer entities are excluded and counted. An unlinked label is not
known to be an empty field (it may be a checkbox caption, a column header,
or a link the annotators missed), so it is used for a false-fill rate and
for nothing else.

**Condition.** The reader gets the page image and the label text. The label
is the question, as in document question answering; the gold answer, its
box and its link are not shown. Nothing printed on the page states the
score.

**Arms.**

- `always_empty` and `train_prior_text_only` (the most frequent training
  answer for the same label text, else the most frequent training answer):
  what the label text alone gives.
- `ocr_layout`: RapidOCR 1.4.4 boxes, then a fixed positional rule: the
  rest of the label's box, else the nearest box to the right on the same
  row, else the nearest box below.
- `ocr_gold_box` (diagnostic, not a reader): the OCR text inside the gold
  answer box. It bounds what the rule could reach with perfect location.
- `HuggingFaceTB/SmolVLM-500M-Instruct` at revision
  `753c1752602b5e739af7a7fa6947a635051897a3` (Apache-2.0), float32 on CPU,
  greedy, 24 new tokens, prompt `What is written in the field labelled
  "<label>" on this form? Answer with the field's value only.` The first
  line of the completion is the prediction after surrounding quotes and one
  trailing full stop are removed. Nothing else is repaired.
- Two controls on that model: `wrong_image`, the same questions with
  another test form's page (a derangement, seed 20261204), and
  `blank_image`, a white 762×1000 page.

**Sample for the model.** On this shared CPU one question costs tens of
CPU-seconds, so the model does not read every item. Test forms are put in
a seeded random order (seed 20261203). The image condition answers every
answered item of the first 20 forms; each control answers every answered
item of the first 8. A form with no answered item contributes nothing and
is not replaced. The recorder is resumable and appends in that order. It
encodes each page once and reuses the language model's key-value cache
for the page prefix; on one training page the completions with and
without that cache were identical on 6 of 6 fields.
If a record stops early, the study scores the forms it completed in full,
reports the row as incomplete, and prediction 12 is missed; no form is
skipped, reordered or replaced. The other arms are scored on all answered
test items and again on exactly the model's items.

**Metric and statistics.** Primary: ANLS with threshold 0.5 on case-folded
strings with whitespace removed, the document-VQA convention. Secondary:
exact match on letters and digits. Intervals are 95% percentile bootstrap
intervals that resample forms, B = 2000, seed 0, because items on one page
are not independent. Differences between arms are paired on the same items
and resampled the same way. Twelve predictions are listed and no
multiplicity correction is applied; the table reports every one.

**Predictions.**

| # | Quantity | Predicted |
|---|---|---|
| 1 | train-prior text-only floor, ANLS, all answered test items | ≤ 0.15 |
| 2 | OCR + layout rule, ANLS, all answered test items | in [0.50, 0.72] |
| 3 | OCR at the gold answer box (diagnostic), ANLS | in [0.65, 0.85] |
| 4 | OCR + layout rule minus train prior, paired by form | 95% interval above 0 |
| 5 | OCR + layout rule, false-fill rate on unlinked labels | in [0.40, 0.75] |
| 6 | SmolVLM-500M, image condition, ANLS on its items | in [0.60, 0.92] |
| 7 | SmolVLM-500M minus train prior, same items, paired by form | 95% interval above 0 |
| 8 | SmolVLM-500M minus OCR + layout rule, same items | difference > 0 |
| 9 | SmolVLM-500M shown another form's page, ANLS | ≤ 0.15 |
| 10 | SmolVLM-500M shown a blank page, ANLS | ≤ 0.10 |
| 11 | SmolVLM-500M image minus each control, same items, paired by form | both 95% intervals above 0 |
| 12 | all three SmolVLM-500M records hold every registered row | yes |

Training-split figures behind the bands: the layout rule scored 0.626 ANLS
on 972 items of 102 pages and the gold-box diagnostic 0.720; the false-fill
rate was 0.646; a split-half train prior scored 0.053 and 0.106; the model
scored 0.955 on 7 items of two pages, which is too few to narrow band 6.

**Reading rules fixed now.** If predictions 9 to 11 hold, the model's
answers come from the page it is shown. If 1 holds, the label text does not
carry them. Together those say F-KV is not circular in the way the
text-channel benchmark is; they say nothing about the I-9 rules. A model
row above the OCR row says a 500M-parameter open model reads fields on
these scans better than one fixed positional rule, not that it can audit a
form.

**Limits known before the run.** FUNSD's links have documented errors and
inconsistencies (Vu and Nguyen, "Revising FUNSD dataset for key-value
detection in document images", arXiv:2010.05322); the labels are used as
published and no item was corrected or dropped by hand. The forms are
RVL-CDIP pages, which come from tobacco-industry litigation records; the
training pages seen are typed or printed with some handwriting. The model's training data is not known to exclude these
pages or other RVL-CDIP pages; a high score may include memory of the
source, and the wrong-image control is what bounds the label-only part of
it. One model, one prompt, one decoding setting, no fine-tuning. Rendering
the USCIS I-9 layout and attaching practitioner labels remain not done.

## 2026-12-03 — Real scanned forms — result

Protocol and predictions: the entry above (commit `b573c18`). Numbers are
in `results/funsd-kv-study.json`; `docs/BENCHMARK.md` §1e prints them from
that file. The protocol file `model/src/habeas_model/funsd_protocol.py` and
the entry above were not edited after `b573c18`.

**What was done.** In this order, all after `b573c18`:

- RapidOCR 1.4.4 over the 50 test scans, then the frozen layout rule and
  the gold-box diagnostic on all 566 test items
  (`results/funsd-kv-ocr-layout-test.jsonl`,
  `results/funsd-kv-ocr-goldbox-test.jsonl`).
- SmolVLM-500M-Instruct at the registered revision on the registered
  sample: 98 rows shown the page, 39 shown another form's page, 39 shown a
  blank page. All three records hold every registered row and exited 0.
- `make funsd-study` scored them; `habeas_model.claims --write` wrote the
  README rows and the §1e tables.

**Predictions.** 12 of 12 met. The verdicts are computed by
`funsd_protocol.evaluate_predictions`, and a test recomputes them from the
committed artifact.

**What the result is.**

- The label text does not carry the answer: the train prior scores 0.076
  ANLS on the 317 answered test items. The OCR rule scores 0.568 and OCR
  read at the annotators' answer box 0.682, so this engine falls well short of
  the annotated strings even when it is told where to look.
- On its 98 items the model scores 0.743 [0.622, 0.850] against the OCR
  rule's 0.531 on the same items, a paired difference of +0.212
  [0.025, 0.384].
- Shown another form's page or a blank page the same model scores 0.000 on
  all 39 control items, against 0.606 on those items when shown the right
  page. By the reading rule fixed in the protocol, the model's answers come
  from the page it is shown.

**What it is not, and what is weak in it.**

- Not an I-9 result. No Form I-9, no rule, no `verify()`, no violation
  label. Every unmeasured row in the README claims table that concerned
  I-9 stays unmeasured.
- The model's margin over the OCR rule is thin. The lower end of the paired
  interval is 0.025 on 17 forms; prediction 8 was registered as "difference
  > 0", not as a separated interval, and twelve predictions were read with
  no multiplicity correction. Against OCR read at the gold answer box the
  difference is +0.051 [-0.120, 0.212], which is not separated from zero.
- The registered sample was the first 20 forms of the seeded order and the
  first 8 for the controls. Three of the 20 and one of the 8 hold no
  answered item, so the rows rest on 17 and 7 forms. That follows the
  protocol ("a form with no answered item contributes nothing and is not
  replaced"); it was not known when the protocol was written.
- Both controls score exactly zero with a degenerate interval. That bounds
  what the label and the model's priors give on these 39 items. It does not
  rule out memory keyed on the page image, which no control here can see.
- One model, one prompt, one decoding setting, one run. Greedy decoding on
  one machine; no second seed exists because nothing is sampled, and no
  second machine reproduced the completions.
- The bands for predictions 1 to 6 were set with training-split figures in
  hand, so meeting them shows the training split resembles the test split
  more than it shows foresight.

**Recording irregularities, none of which changed a row.**

- The three recorders were first started together and the image and blank
  ones were killed (signal 9) after about 70 seconds with no row written,
  to run one model process at a time for memory. The records were then
  written by one process each, in the registered order.
- The wrong-page record was written with 2 threads. A second start with 4
  threads found all 39 rows present, wrote none, and rewrote the
  `.meta.json`, which therefore says `threads: 4`. The image and blank
  records were written with 4 threads. Thread count was not registered.
  Whether it can change a greedy completion on this model was not tested.
- `provenance.git.dirty` is true in the artifact: it was computed on the
  working tree that this commit then recorded.

**Effort, observed.** CPU only, no GPU, no API call, 0 USD, 0 new labels.
The machine was shared with other jobs throughout, so the figures include
contention.

| Step | Wall | CPU-seconds (user + system) | Source |
|---|---|---|---|
| OCR, 50 test scans | 12 min 18 s | 1582 | `/usr/bin/time` |
| Model, page shown, 98 questions | 1 h 15 min 1 s | 6530 | `/usr/bin/time` |
| Model, another form's page, 39 questions | 32 min 12 s | 1253 | `/usr/bin/time` |
| Model, blank page, 39 questions | 28 min 28 s | 2006 | `/usr/bin/time` |
| Scoring (`funsd-study`) | 3 s | 1 | the artifact's `effort` block |

Model tokens, summed from the records: 203,963 prompt and 1,463
completion over 176 questions. Before the freeze, on the training split
only: OCR on 109 of 149 pages (3178 CPU-seconds, stopped by signal 15) and
14 model calls on training pages, 8 with the prefix cache and 6 without
(1061 CPU-seconds in the per-row timers). The two recorders killed at start cost 62 CPU-seconds. Peak
resident memory of a model process was 5.1 GB.

**Not done.** A model on an I-9 page. A rendered USCIS layout.
Practitioner labels. A second model, a second prompt, or the full 317
items for the model. A fresh I-9 test seed.

## 2026-12-04 — I-9-layout image study — protocol and predictions, written before the run

The round-6 score report names one deficit above the others: no model has
been evaluated on any I-9 page, synthetic or real, while a regular
expression plus the oracle scores perfectly on the text channel. F-KV
(2026-12-03) measured field reading on real scans that are not I-9s and
never called `verify()`. This entry registers a study, **I9-IMG**, that
closes the chain once: a page image goes in, a reader's answers are
assembled into a `FormI9`, `verify()` runs on what the reader read, and the
strict scorer compares that verdict with the oracle's verdict on the form
that was drawn. It spends held-out seed 1009 (2026-12-01, Decision 4).

I9-IMG is a result about a synthetic page this repository draws. It is not
the USCIS form, not a scan, and not handwriting. The oracle is still this
repository's own reading of the rules; no practitioner has checked it.

**Baseline, observed at `3fbe535` before any change.** `make validate`
exits 0: forge 55 passed, model 108 passed and 2 skipped. `make
results-check` prints six `ok:` lines and exits 0. `make funsd-check` exits
0. The README row "A language or vision model reads a Form I-9 page (an
I-9 layout, or a real one)" reads "not tested". Seed 1009 has never been
generated.

**What had been seen when this was written.** Development seeds only:

- Seed 3101: three pages through the model with the registered prompts and
  one page with a second prompt (below), then the dev rehearsal that is
  committed with this entry: 60 pages through the OCR reader and the first
  6 through the model (`results/i9-image/dev-study.json`). The rehearsal
  reads: OCR reader exact-set 0.950 on 60 pages; model 0 of 6 exact sets,
  filled-box field match 0.795 against 0.084 on another task's page,
  empty-box match 0.243, check-box match 0.417 against 0.333.
- Seed 3102: 300 pages, check-box ink counts only. Marked boxes had at
  least 285 dark pixels, unmarked boxes at most 236; the threshold is 260.
- Seed 3103, with 3101 and 3102: `verify(assemble(fields(form)))` equals
  the oracle's set on 13,500 tasks (three seeds, three domains, 1500 each).
- Seeds 3101 and 2777, 1000 tasks each: the `v2` repairs change no label
  (1000 of 1000 equal) and remove every anachronistic edition (181 and 169
  forms before, 0 after).

Three things were changed against those pages and are frozen by this
commit: the OCR reader matches a document title with `I`, `l` and `1` made
one letter, because the engine read "Form I-94" as "Forml-94" on two dev
pages and that turned a PASS into a FLAG; the P5 threshold was lowered from
0.90 to 0.85 and the P2 threshold raised from 0.20 to 0.40 after the
rehearsal; `TEST_N` was lowered from 200 to 120 because the engine took
about 36 seconds a page on this shared machine. From seed 1009: nothing.
No task, page, token or completion of that seed exists when this is
committed, and the commit is pushed before the seed is generated so the
order can be checked from the server's push record.

**Dead end, recorded.** A second field prompt that added "If the field is
empty, answer EMPTY" was tried on one page of seed 3101. It did not stop
the model answering an empty box with a neighbouring value, and it turned
a correct title into the label text. It was dropped; no completion from it
is committed.

**Data.** Domain `v2` (`generate.repair_v2`): the randomised domain of
2026-12-03 with two repairs that consume no random number. A form whose
hire date or Section 2 date is before 2025-01-20 does not carry the
2025-01-20 edition; it gets 2023-08-01. Before the repair 181 of 1000
forms of seed 3101 carried an edition that did not exist when they were
completed, which the oracle accepted. A List A document of a worker whose
authorization has an end date expires on that date when that leaves it
unexpired at Section 2. Tasks: `make_tasks(1009, 120, False, "v2")`,
generated once by `i9_image pages --spend-test-seed`, which refuses a
dirty tree, a wrong `n`, and a task file that already exists.

**Page.** `habeas_forge.i9_layout` draws one 1275 × 1650 page per form: 20
labelled boxes and 9 check boxes in the order of Sections 1 and 2 and
Supplement B, plus a labelled employer file note. No boolean is printed as
a word: the attestation, the alternative procedure, E-Verify enrolment and
retained copies are check boxes, and `section1_complete` is whether the
signature box is filled. The page then gets the generator's own scan
noise at the task's `ocr_noise_level`. The departures from the USCIS form
are `i9_layout.DEPARTURES` and are printed in `docs/I9-IMAGE.md`.

**Arms.** All are scored by `score_predictions` (strict) against
`verify()` of the form that was drawn.

| Arm | Sees | Pages |
|---|---|---|
| `truth_fields` | `fields(form)`, no reader. The ceiling of `assemble`. | 120 |
| `ocr_template` | RapidOCR tokens placed by the page's own box coordinates; a check box is marked when its ink count is above 260. It is told where every box is. | 120 |
| `pass_always` | nothing | 120 |
| `vlm` | SmolVLM-500M-Instruct, the page image and 24 questions, nothing else | first 40 |
| `vlm_wrong_page` | the same recorded answers, from another task's page (a seeded derangement of the 40, seed 20261204) | 40 |
| `vlm_blank_page` | the same 24 questions on a white page of the same size | 40 |

The model is `HuggingFaceTB/SmolVLM-500M-Instruct` at revision `753c175`,
greedy, 24 new tokens, CPU. It is the smallest vision-language model on
this machine that reads a full page, and the one F-KV used. The 20 box
questions are F-KV's prompt unchanged; the four check-box questions are in
`i9_protocol.MARK_PROMPTS`. The questions do not depend on the task, so
the wrong-page arm needs no model call: it is what the model said about a
different page. The first 40 tasks are the model's pages because 120 would
take about three hours of CPU on this machine; the 40 are the first in
generation order and are not chosen.

A completion is parsed by `read_completion`: a printed label echoed back
is an empty box; a date field is the first mm/dd/yyyy in the completion or
empty; the attestation is the first lone digit 1 to 4 or no box; the
alternative-procedure answer is yes only if it starts with "yes"; the two
yes/no rows are read by their first word. Nothing is repaired. If a required date or the
edition cannot be parsed, the page has no prediction and counts as a miss
on every measure.

**Measures.** Primary: the exact-set rate, the fraction of pages whose
predicted `(type, severity)` set equals the oracle's. Secondary:
severity-weighted recall, false positives per page, verdict accuracy, and
field match on filled boxes, empty boxes and check-box fields. Intervals
are 95% percentile bootstraps over tasks, 2000 resamples, seed 0. Paired
contrasts carry a sign-flip p-value from 10,000 draws. Six predictions are
tested; none is corrected for the other five, and the artifact prints all
six whether they held or not.

**Predictions.**

| | Prediction | Refuted if |
|---|---|---|
| P1 | The model reads filled boxes off the page it is shown: field match on filled boxes, task's page minus another's, is at least +0.30 with the interval's lower bound above 0. | difference < 0.30 or lower bound ≤ 0 |
| P2 | The model does not report an empty box as empty: match on empty boxes is at most 0.40. | > 0.40 |
| P3 | The model does not read check boxes: match on the four check-box fields, task's page minus another's, has an interval that includes 0. | the interval excludes 0 |
| P4 | Model-read pages do not reach the oracle's verdict: the model arm's exact-set rate is at most 0.25. | > 0.25 |
| P5 | The page is readable: the OCR reader's exact-set rate on all 120 pages is at least 0.85. | < 0.85 |
| P6 | On the same 40 pages the OCR reader's exact-set rate exceeds the model's by at least 0.50 with the interval's lower bound above 0. | difference < 0.50 or lower bound ≤ 0 |

P4 and P6 predict that the model arm fails. That is what six dev pages
showed, and it is the expected result of the study: a 500M-parameter model
that reads most typed values but invents values for empty boxes produces
forms the oracle flags for the wrong reasons.

**What this cannot show.** That any model reads a real Form I-9. That a
larger model fails the same way. That the OCR reader works without being
told the box coordinates, or on a layout it was not written for. That the
oracle is right: reverification still ignores the presented document's
expiry (`verify.py`), and that defect is in every label here.

**After the run.** The task file, the page manifest (sha256 of every
PNG), the OCR tokens and every model completion are committed under
`results/i9-image/`; `make i9-image-check` re-renders the pages, compares
their hashes and rescores the committed rows. Seed 1009 is then spent: its
pages are public, and no later result on them is held out.

## 2026-12-05 — I9-IMG outcome: the page is readable; the 500M model did not audit it

This entry records the outcome of the protocol frozen on 2026-12-04. It
does not amend that protocol, and no constant or prediction in
`model/src/habeas_model/i9_protocol.py` was edited after the freeze.

**Order of events, as observed in the tree and on the remote.** The freeze
commit `f2af0c6` was already the head of `origin/devin/q940-r9-habeas` when
finalization began. The test task file was not in that commit; on this
machine its filesystem timestamp is 2026-12-04 06:59:30Z, eleven seconds
after the freeze commit's committer timestamp. The page manifest records
generation at
2026-12-04T07:01:03Z at commit `f2af0c6`. Seed 1009 was generated once with
`n=120`; the guard in `i9_image pages` would have refused an existing task
file. The blank-page answers are independent of every task and were
committed with the freeze. The OCR and page-model records are outputs of
that already-spent seed and were not restarted in finalization. Their row
counts are complete: 120 OCR rows, 960 page-model rows (40 pages × 24
questions), 24 blank-page rows.

**Result.** `results/i9-image-study.json`; the generated table is
`docs/BENCHMARK.md` §1f. On 120 pages (85 FLAG, 119 expected violations,
severity-weight total 92.4):

- `fields(form)` through `assemble` is lossless, so the page representation
  itself loses nothing on these tasks.
- RapidOCR tokens placed by the page's own box coordinates reproduce the
  exact violation set on 116 of 120 pages: 0.967 [0.933, 0.992]. Its
  severity-weighted recall is 1.000 and it emits 0.025 false-positive
  violations per page. The four exact-set misses are three pages with a
  spurious `DATA_INCONSISTENT` and one page that did not parse.
- SmolVLM-500M-Instruct reproduces the exact violation set on 0 of its 40
  pages. PASS on every page scores 0.250 on the same pages because 10 are
  clean; the model is below that trivial verdict arm on the primary measure.
  Its severity-weighted recall is 0.392 [0.213, 0.576], but it emits 1.65
  [1.45, 1.85] false positives per page.
- The model does read filled boxes from the page shown: filled-box field
  match is 0.748 with the task's page against 0.057 with another task's
  page, a paired difference of +0.690 [+0.656, +0.724], sign-flip p
  0.0001. This does not rescue the audit measure: exact-set task-page minus
  wrong-page is -0.025 [-0.075, +0.000].
- Empty boxes are not read as empty (match 0.293), and check boxes do not
  separate from the wrong-page control (+0.031 [-0.044, +0.106], sign-flip
  p 0.5278). That pattern is consistent with the oracle reacting to values
  the model put in boxes that should have been blank and to check-box
  answers it could not read; the artifact does not causally attribute an
  individual violation to one misread field.
- All six predictions written before the seed was generated held. P4, P5
  and P6 predicted the model's audit failure and the OCR comparator's large
  margin, so "six of six" is not a positive model result.

**What this changes.** The claim that no model had been evaluated on an
I-9-layout page is now false; one has. The evidence is negative for that
model as an auditor and positive only for page-dependent filled-box text
reading. The synthetic page itself is readable by a template-aware OCR
pipeline. Nothing follows about the real USCIS form, scans, handwriting,
larger models, other prompts, or whether `verify()` agrees with a
practitioner.

**Deviations and recording irregularities.** None against the frozen
sampling, arms, controls or predictions. Two evidence-chain defects are
recorded rather than hidden: `results/i9-image-study.json`'s `git.dirty` is
true because deterministic scoring necessarily ran in the working tree that
then received the result files; and the original task/page rendering step
did not record CPU-seconds. In finalization, `claims._replace_block` was
found unable to fill an empty generated marker pair (an implementation bug
in the interrupted evidence chain, not part of the frozen protocol); it was
fixed and regression-tested. The raw test `.jsonl` files match the existing
repository convention for result records but are ignored by the broad
`*.jsonl` rule and therefore require `git add -f`.

**Effort, observed.** No GPU, no paid API, 0 USD, no new human labels. The
original records are CPU-only on an 8-vCPU shared Linux machine. RapidOCR:
5,706.6 CPU-seconds and 1,173.4 wall-seconds summed over 120 pages.
SmolVLM page rows: 9,354.7 CPU-seconds and 3,485.3 wall-seconds summed over
960 questions; 1,115,000 prompt tokens and 8,189 completion tokens.
Blank-page rows: 724.9 CPU-seconds and 554.9 wall-seconds over 24
questions; 27,875 prompt tokens and 171 completion tokens. Those sums are
in the committed `.meta.json` files. Deterministic rescoring and table
generation in finalization took about 5 CPU-seconds; validation effort is
in the round report rather than this artifact.

**Reversal clause.** This entry's outcome reading is reversed only by
showing that the committed raw records do not hash to the values in
`results/i9-image-study.json`, that the tasks differ from what seed 1009
generates, or that the deterministic rescore does not reproduce the table.
A larger model succeeding later would be new evidence, not a reversal of
this one.

## 2026-12-05 — round-13 correctness amendment: instance scoring, fail-closed expiration, render diagnostics, interval/multiplicity communication

- Decision: correct four implementation/statistical defects without editing the committed raw measurement records.
  1. `habeas_forge.score.score_predictions` is now the strict **cause-aware violation-instance multiset** scorer. Duplicate oracle rows are distinct instances; a cause-specific prediction is consumed one-to-one; an underspecified prediction can catch only one remaining instance; a prediction stating a different non-empty cause is a conflicting false positive rather than a generic match. The former `(type,severity)` set collapse is retained only as `score_type_severity_coarse` for replaying pre-round-13 artifacts.
  2. `verify()` fails closed when a valid List A/B document has no expiration date (blank or N/A after page assembly): it emits `FIELD_INCOMPLETE` because the packet does not establish that the document was unexpired. This is conservative because non-expiring variants exist and the synthetic schema cannot distinguish them; it is not an assertion that the document is expired. `verify_legacy_missing_expiration()` is retained solely for byte-for-byte replay of artifacts committed before this correction. `second_checker` implements the same fail-closed rule independently.
  3. `benchmark_eval` never calls a provider with an empty image after a rendering exception. Rendering failure is an explicit checkpoint diagnostic (`render_failed`, exception type/message) and an unparsed evaluation failure.
  4. Exact violation-set boundary cells print exact Clopper-Pearson intervals rather than zero-width bootstrap displays. The additive corrected analysis preserves `task` as the statistical unit and reports Holm-adjusted p-values over the committed contrast family, post hoc; the registered prediction outcomes are not rewritten.
- Evidence: `results/i9-image-corrected-analysis.json`, generated only from committed raw artifacts. It finds 6 of 120 held-out tasks with duplicate `(type,severity)` oracle instances (all two-cause `REMOTE_EXAM_INVALID` rows) and gives the exact task ids; on each, a one-cause report is exact under the legacy coarse scorer and not exact under the corrected multiset scorer. It finds 8 of 120 committed tasks with a valid List A/B document missing expiration and 8 of 120 labels changed under fail-closed semantics. Corrected replay leaves SmolVLM exact instance multiset at 0.000 [0.000, 0.088] and template OCR at 0.967 [0.917, 0.991]. CPU cost of generating the additive analysis is recorded in the artifact (`cpu_seconds`).
- Scope and reversal clause: this is a post hoc correctness amendment, not external validation. No real Form I-9, practitioner, employment-lawyer, or independent legal labels were added. If a primary legal source establishes a more precise distinction among non-expiring document variants, encode that distinction explicitly in the schema/generator and record a further amendment; do not silently treat uncertainty as compliance. Reverting to set-collapsed scoring or silent render fallback would require evidence that the corrected semantics are wrong, not merely convenience.

## 2026-12-05 — round-13 corrective amendment: exact cause, order-independent matching, R0 multiplicity audit

- Decision: correct the round-13 implementation semantics without editing committed raw measurement records.
  1. Violation rows now carry an optional explicit `cause` discriminator in the schema and model-output contract (for example `remote:enrollment`, `remote:copies`, `missing-expiration:passport`, or `document:passport`). Frozen task JSONL serialization omits the field to preserve pre-round-13 bytes; the deterministic oracle-visible fallback reconstructs those causes on load. Recall coverage remains deliberately lenient for an underspecified row, but `exact_instance_multiset` is multiset equality over `(type,severity,cause)`: a generic no-cause row is never exact when the oracle exposes a cause.
  2. Instance matching is no longer a greedy scan. It is maximum bipartite assignment, ordered lexicographically by covered cardinality, cause specificity, exact severity, and citation agreement, so the score is a function of the multiset rather than row order.
  3. The second checker's default comparison is now a normalized `(type,severity,cause)` instance multiset. Legacy type-set comparison remains only for byte-for-byte replay of the frozen domain artifact.
  4. Missing-expiration fail-closed semantics are bounded explicitly as a conservative synthetic-benchmark convention, not validated legal correctness. In corrected additive page replay, arbitrary non-date optional-date text is malformed evidence and unparsed; frozen artifacts retain the legacy absent-date conflation. A document-specific expiration-required/non-expiring representation remains unresolved.
  5. `results/r0-instance-corrected-analysis.json` is additive. It audits duplicate-instance exposure across golden/train/val and randomized train/val/R0, replays the same R0 arms with the legacy oracle while changing only the scorer, and records second-checker instance multiplicity agreement.
- Evidence: the additive I9 analysis finds exactly 7 of 120 committed I9-IMG tasks whose whole oracle is remote-examination-only and coverable by generic no-cause rows; all 7 remain non-exact under cause-aware equality. The R0 analysis finds 30 of 1000 R0 tasks duplicate-exposed, 0 in fixed-domain golden/train/val, and 51/18 in randomized train/val. With only the scorer changed, flag-every-type recall moves from 1.000 legacy coarse to 0.961 corrected; the randomized train tree is 0.566 corrected; OCR on the first 400 R0 pages is 0.983 corrected. Exact figures and intervals are in the two additive artifacts.
- Scope and reversal clause: this is still post hoc and internal. It adds no practitioner, employment-lawyer, independent legal, or real Form I-9 validation. It is reversible only by showing that the assignment objective is not maximum-cardinality/order-independent, that an artifact or test misstates its scorer/oracle, or that a primary legal source justifies a more precise machine-readable expiration schema; convenience or worse-looking corrected numbers are not grounds for reversion.

## 2026-12-05 — round-13 corrective-2 amendment: explicit prediction cause, cause-aware distillation, total overflow parsing

- Decision: correct three internal contract defects without editing frozen raw measurement records.
  1. Oracle-row canonicalization and prediction-row cause resolution are separate. `oracle_cause` may use an explicit oracle token or the controlled frozen pre-round-13 oracle fallback; `prediction_cause` is the explicit `cause` field only. Prediction prose mentioning `enroll`, `copies`, or a document cannot manufacture exact identity. Lenient recall coverage remains a separate, explicitly lenient behavior.
  2. The model-output `cause` vocabulary is closed and documented in the prompt/contract. SFT assistant targets carry the canonical oracle cause. Teacher distillation is kept only when the `(type,severity,cause)` instance multiset matches the oracle; wrong, missing, or out-of-vocabulary cause output is rejected rather than stripped into a valid-looking target.
  3. Strict Additional Information parsing is anchored, delimited, and total once overflow-document evidence is present. Punctuation-led malformed expiration text, `n/a`-ish or `none`-ish text, missing expiration text, and blank expiration after document evidence raise parse failure; they are neither dropped nor canonicalized as deliberate absence. Non-document noise in the large Additional Information box is not overflow-document evidence.
  4. Generated-block byte gates require exactly one marker pair per block. The I9 additive artifact now decomposes label changes into verdict, type-set, and instance-multiset/verdict counts; audits dev seed 3101 duplicates explicitly as dev-rehearsal-only evidence; and records whether committed reader field sets differ between strict and legacy malformed-date assembly.
- Evidence: focused regressions cover empty-cause boilerplate, ambiguous both-cause prose, wrong-cause teacher rejection, oracle targets carrying `document:passport`, and strict overflow `-bad`/`!bad`/`n/a-ish`/`none-ish`/blank-expiration failures. The regenerated additive I9 artifact reports 4 verdict changes, 7 type-set changes, and 8 instance-multiset/verdict changes among 120 held-out tasks; 3 duplicate-exposed dev-rehearsal tasks among 60, explicitly excluded from held-out claims; and 0 strict/legacy differences among the 161 committed OCR/VLM/blank reader field sets. Corrected arm values are unchanged by this corrective-2 amendment.
- Scope and reversal clause: this remains an internal synthetic-benchmark correctness amendment. It adds no practitioner, employment-lawyer, independent legal, or real Form I-9 validation. It is reversible only by showing that prediction prose can still manufacture exact cause identity, that teacher filtering or SFT targets drop/mis-type canonical causes, or that document-like malformed overflow evidence can still be dropped or canonicalized as absence.


## 2026-12-05 — round-13 corrective-3 amendment: raw reader evidence reaches strict assembly

- Decision: correct the end-to-end malformed-evidence path without editing frozen raw measurement records and without changing the registered/frozen measurement replay semantics.
  1. Corrected additive page replay now uses strict-evidence reader normalization at the raw OCR/VLM boundary. A clean complete date is canonicalized; explicit empty/N-A wording and complete printed-label-only noise remain absence; other visible malformed or truncated optional-date text is preserved into strict assembly, where it fails closed. The legacy normalizing reader remains only for byte-for-byte replay of frozen artifacts and for the explicit corrective-2 comparison arm.
  2. OCR Additional Information canonicalization is evidence-preserving in strict mode. Complete valid overflow entries keep the prior canonical form, but malformed, truncated, missing-colon, missing-expiration, or blank-expiration marker segments are reconstructed as marker-preserving malformed evidence instead of being dropped before assembly.
  3. Strict overflow assembly treats the complete document-like marker `Second List <letter> document` as evidence even when the colon or remainder is truncated. The entry grammar remains anchored and delimited: the marker triggers fail-closed parsing, not document reconstruction, and malformed entries are unparsed. Blank overflow titles are malformed. Junk in an optional Section 1 signature date is also not a clean signature under strict replay. Malformed expiration text in an otherwise empty document column is unparsed orphan evidence, while a well-formed orphan date is explicitly non-document reader noise.
  4. The additive artifact scans raw committed reader evidence before normalization, records the exact eight committed `b_exp` junk cases in machine-readable form, and recomputes a same-input delta against the corrective-2 post-sanitized reader path.
- Evidence: `results/i9-image-corrected-analysis.json` now scans 805 raw optional-date reader observations and finds 22 malformed observations, all in committed SmolVLM records; exactly 8 committed tasks have malformed `b_exp` evidence (`i9-1009-584602982`, `i9-1009-048977216`, `i9-1009-362724397`, `i9-1009-374697437`, `i9-1009-149914093`, `i9-1009-789787506`, `i9-1009-897562157`, `i9-1009-906111830`). Fourteen reader field sets are now strict-unparsed where the legacy assembler parsed them. Against the otherwise identical corrective-2 post-sanitized replay, SmolVLM parse rate moves 1.000→0.650 (Δ -0.350), severity-weighted recall 0.412→0.300 (Δ -0.112), false positives per page 2.325→1.575 (Δ -0.750), and verdict accuracy 0.800→0.500 (Δ -0.300). Wrong-page exact instance multiset moves 0.025 (k=1)→0.000 (k=0); main SmolVLM exact remains 0.000, and OCR/blank arm values are unchanged. Missing-expiration oracle verdict/type/multiset label-change counts are unchanged at 4/7/8 of 120. Focused regressions run through `read_completion`/`ocr_fields` into strict assembly for all eight committed `b_exp` cases, malformed/truncated overflow expiration text, missing-colon document markers, and blank expiration evidence.
- Scope and reversal clause: this remains an internal synthetic-benchmark correctness amendment. It adds no practitioner, employment-lawyer, independent legal, or real Form I-9 validation. It is reversible only by showing that raw malformed reader evidence still fails to reach strict assembly or explicit unparsed accounting, that malformed overflow evidence is still silently dropped, that the claimed deltas are not recomputed from the same committed records, or that frozen raw measurement artifacts changed; convenience or worse-looking corrected numbers are not grounds for reversion.

## 2026-12-08 — round-75 corrective amendment: provider-failure diagnostic rows, zero-denominator ratios undefined

- Decision: correct two implementation/statistical defects without editing any committed raw measurement record, frozen artifact, or result byte.
  1. `benchmark_eval._predict_one` now converts a raising `provider.complete` into a per-task checkpoint diagnostic row (`provider_failed`, exception type and truncated message) scoring as an unparsed miss, instead of letting the exception escape through `fut.result()` and discarding every other task's completed work. `run_eval` additionally guards the future result itself, so even a residual harness defect in one task cannot abort the run; both counts surface under `output_hygiene` (`provider_failures`, `harness_failures`). This generalises the round-13 render-failure semantics to the provider call.
  2. Zero-denominator ratio metrics are mathematically undefined and are now reported as null rather than a fabricated perfect 1.0: `summarize`'s `severity_weighted_recall` (no violation weight in the corpus) and `citation_exact_match` (nothing caught, so no citation to score), `class_recall` for a class the corpus never tests, `paired_recall_diff_ci`'s point estimate with zero total weight, and bootstrap/paired replicates that resample zero denominator weight (now skipped, so the interval is conditional on defined replicates). This reverses the vacuous-1.0 convention recorded on 2026-08-22 — that entry stays as history; the convention was wrong because it scored an untested or empty denominator as flawless.
  3. Frozen-artifact replay gates are byte-preserving and explicit about the correction. `habeas_forge.score.frozen_divergence` walks a recompute against a frozen artifact cell by cell and separates true mismatches from the cells where the frozen byte is the pre-correction vacuous encoding (frozen exactly 1.0 at a `citation_exact_match`/`severity_weighted_recall` leaf, corrected recompute null). The tolerance is sound beyond the enumerated cells because a null recompute means a zero denominator, which has no other value the frozen 1.0 could legitimately encode; a missing key is never tolerated, since absence and an explicit null are different bytes. Every `--check` replay gate fails on any true mismatch and prints the tolerated cells by name. Rerunning every gate against the frozen artifacts after the correction, all bytes match except these vacuous `citation_exact_match` cells, each on an arm that never catches a single instance: 22 cells in `results/floors-golden-seed777.json` (the `always_pass`, `always_flag` and `never_parses` floors plus the harness `never_parses` rows everywhere and the `train_template_lookup`/`token_tree_labels_shuffled` rows on the template-disjoint and mutated sets), 8 in `results/domain-image-study.json`, 3 in `results/i9-image-corrected-analysis.json`, and 6 in each of `results/i9-image/dev-study.json` and `results/i9-image-study.json` — 45 cells in total, all of the same kind. Every other byte — including every seeded bootstrap interval — is identical, confirming that no published corpus replicate ever resampled zero denominator weight. `results/robustness-study.json`, `results/r0-instance-corrected-analysis.json` and `results/contamination-seed7-vs-777.json` replay byte-identical with no tolerated cells at all.
- Evidence: adversarial regression tests in `forge/tests/test_zero_denominator.py` (zero-denominator nulls, schema-stability pins, end-to-end through the generator) and `model/tests/test_benchmark_eval.py` (provider raising on one, several, or all tasks; completed work survives; failures cost recall; messages truncated not dropped). No measurement was rerun; no model, OCR engine, or API was called; the artifacts under `results/` are byte-untouched and the replay gates above are the evidence.
- Scope and reversal clause: this is an internal correctness amendment, not external validation, and it does not change any published headline number — no published row had a zero denominator. It is reversible only by showing that a provider exception can still escape the eval loop or lose completed rows, that a zero-denominator ratio still prints as a number, or that the tolerated replay cells are anything other than the enumerated vacuous encodings; convenience is not grounds for reversion.

## 2026-12-08 — round-76 packaging amendment: installable research surfaces, console scripts, additive extension registries

- Decision: reverse the 2026-12-01 Decision 7 packaging prohibition as a packaging-only change. That older entry remains accurate history: at the time, packaging was prototyped and rejected because the lockfile consequences were not controlled. This entry supersedes only its forward-looking "keep `PYTHONPATH`, do not package" operational decision.
  1. `habeas-forge` and `habeas-model` are now real hatchling-built projects (`package = true`, `hatchling==1.33.0`). The forge lock entry changes only from `virtual` to `editable`; the model lock is re-resolved in uv's current revision-5 format and now records `habeas-forge` as an editable path dependency for locked development. Built wheel metadata carries the normal `habeas-forge>=0.1.0` dependency instead of a path.
  2. Console scripts are `habeas-forge = habeas_forge.cli:cli` and `habeas-model = habeas_model.cli:cli`. The model script is a thin command registry; the explicit `python -m ...` module entry points used by the Makefile remain canonical for artifact-writing and artifact-checking commands and are enumerated in `docs/PACKAGING.md`.
  3. `habeas-model`'s default dependencies are the CPU research/evidence-replay surface. The already declared CUDA-sized training stack moves behind the `train` extra rather than being imported or installed for evidence replay; `unsloth` remains only in the pre-existing `dev` extra. Training and provider imports were already lazy inside functions and remain so.
  4. Document domains and benchmark providers have additive process-local registries. A registered name cannot be replaced in the same process. The built-in fixed/randomized/v2 domain dispatch now goes through the domain registry with the same factory logic in the same order; `generate.task` still applies the same oracle gate. Provider factories are lazy and importing the registry does not import torch, transformers, llama-cpp, or a cloud SDK. `examples/minimal_extension.py` is the minimal document-domain plus provider extension example. The registries are intentionally not automatic third-party entry-point discovery, so artifact-replay commands do not execute unexpected installed code.
- Evidence: packaging-only tests build both wheels, install them into a fresh uv virtual environment with no source-tree `PYTHONPATH`, import both packages, run `habeas-forge domains`, `habeas-model --help`, `habeas-model providers`, and execute the extension example. The frozen generator boundary is directly pinned by the pre-existing golden-head byte/signature test. Commands run in this worktree: forge focused packaging/domain/golden tests (7 passed), forge domain/layout/scorer/contamination tests (78 passed), and `make validate` (forge 109 passed; model 176 passed, 2 skipped). Both source distributions and wheels also build under `uv build`. No measurement artifact was regenerated or checked out, and no model, OCR engine, API, or oracle-training process was run.
- Scope and reversal clause: this is not a scientific-protocol amendment. It does not alter oracle truth semantics, benchmark labels, scorer semantics, evidence bytes, results files, or any published claim; it adds no practitioner, legal, real-I-9, or external validation. The projects are still not published to a package index. This decision is reversible only by showing that the wheel-installed commands diverge from the documented module entry points, that the registry dispatch changes seeded task bytes or bypasses the oracle gate, or that the lockfiles no longer reproduce the development environment; inconvenience or the older rejected prototype is not by itself grounds for reversion.

## 2026-12-09 — round-82 contract correction: fail-closed model output, exact combinations, distinct injection

- Decision: correct three contract/implementation mismatches and synchronize the written contract, without editing any committed raw measurement record, frozen artifact, or result byte.
  1. Model output now fails closed in the strict scoring path. An invalid verdict, invented violation type or severity, missing/empty/wrong-typed required violation field, invalid cause, missing or non-list top-level `violations` field, or unparseable completion makes the whole prediction `None`; a well-formed violation row inside malformed output receives no recall, verdict, citation, or exact-multiset credit. `cause` remains the only optional row field because pre-round-13 model rows did not carry it; omitted or empty means underspecified. Duplicate rows remain valid output and are retained as scoreable instances. The diagnostics are evidence, not repair: `coerced_verdict` and `dropped_violations` are historical names for what the old converter would have done, joined by `malformed_violations`, `malformed_output`, `duplicate_violations`, and `tasks_fail_closed`. A checkpoint row whose diagnostics record a fail-closed defect is scored as failed even if it also stores a repaired-looking prediction; a checkpoint row with no diagnostics or with pre-round-82 partial diagnostics is not trusted to bypass the new contract.
  2. The document-combination oracle enforces the written exact rule: exactly one regulatory List A document and no other acceptable-list document, or exactly one List B plus exactly one List C document and no List A document. Counts are over regulatory document categories, while writing a document in the wrong Section 2 column remains the separate `DOC_INVALID` class; otherwise DOC_INVALID could never occur without a combination cascade. Thus A+B+C, duplicate acceptable-list documents, and extra acceptable-list documents are `COMBINATION_INVALID`. Unknown/unlisted document types do not count toward an acceptable combination and are already `DOC_INVALID`. The old lax column-presence test is retained only inside the explicitly legacy replay oracle.
  3. New task generation samples N distinct violation types without replacement. The old with-replacement draw could collapse duplicates and realize fewer than N types. That collapse mode is not valid for a new benchmark and is retained only as `INJECTION_LEGACY_WITH_REPLACEMENT`, explicitly passed by frozen-artifact replay paths. `CONTRACTS.md` now also states the true status of seed 1009: generated once for the registered I-9-layout study and spent.
- Evidence: the round-80 malformed-output probe (`verdict` `banana`, one invented type, one otherwise correct row) now yields diagnostics `coerced_verdict=1`, `dropped_violations=1`, `malformed_violations=1` and strict row `parsed=0`, `caught=0`, `verdict_correct=0`, `exact_instance_multiset=0` with the expected weight still in `total`. The round-80 A+B+C packet now yields `FLAG` with `COMBINATION_INVALID` and observed counts `1 List A, 1 List B, 1 List C documents`. Focused regression tests cover malformed required fields, invented types, invalid verdicts, unparseable/missing top-level output, stale/partial/repaired checkpoint rows, exact A/B/C multiplicity, the wrong-column/DOC_INVALID separation, distinct two-violation generation, impossible distinct counts, and the explicitly legacy injection mode. Final suites: forge 126 passed; model 184 passed, 2 skipped. Frozen replay checks passed for floors, robustness, domain, R0-corrected, I9-IMG raw including 120 page hashes, and I9-IMG corrected artifacts. No model, OCR engine, API, or fresh measurement was run; no bytes under `results/` were altered.
- Scope and reversal clause: this is an internal synthetic-benchmark correctness amendment, not external validation and not a new measurement. It does not make frozen pre-round-82 artifacts semantically current; their replay must use the named legacy oracle/injection modes. It is reversible only by showing that malformed output can still receive strict partial credit, that a stale or partial-diagnostics checkpoint can bypass fail-closed scoring, that the combination implementation miscounts the written regulatory categories, that distinct injection can still collapse duplicate requested types in current generation, or that a frozen replay path fails because its legacy mode was not preserved; convenience or worse-looking corrected numbers are not grounds for reversion.

## 2026-12-09 — round-82 strict-envelope amendment: exact raw completion parsing, closed object shapes

- Decision: tighten the round-82 model-output correction without editing any committed raw measurement record, frozen artifact, or result byte.
  1. Strict current scoring parses the complete raw completion as exactly one JSON value and requires that value to be a top-level object. There is no first-brace-to-last-brace extraction. JSON-grammar whitespace around the object is accepted; markdown fences, prose prefixes/suffixes, array wrappers, trailing values, truncation, malformed JSON, duplicate object member names, nonstandard NaN/Infinity constants, and non-string input fail closed.
  2. The written output shape is closed. The top-level object must have exactly `verdict` and `violations`; a violation row must have the seven required evidence fields plus at most optional `cause`. Extra or undeclared keys are malformed output and receive no partial credit. This is not a change to oracle semantics, scoring weights, combination semantics, injection semantics, checkpoint trust rules, or legacy replay modes.
  3. Legacy replay remains explicitly legacy where it already was: pre-round-13 coarse scoring, legacy missing-expiration oracle behavior, and legacy with-replacement injection are isolated behind their named replay paths. No permissive output-extraction mode is introduced for current scoring, and no frozen replay result byte is regenerated or altered.
- Evidence: adversarial parser regressions in `model/tests/test_benchmark_eval.py` cover a bare valid object, permitted JSON whitespace, a top-level array containing the object, markdown fence, prose prefix and suffix, trailing second JSON value, malformed/truncated output, extra top-level and row keys, duplicate object keys, and Python-specific non-JSON constants. `model/tests/test_rlvr_reward.py` now pins extra-key RLVR output to the unparsed reward. Validation after the change: 93 passed in the focused contract/benchmark/RLVR/baseline/forge regression selection; full suites passed separately (forge 126 passed; model 196 passed, 2 skipped). No model, OCR engine, API, or fresh measurement was run.
- Scope and reversal clause: this is an internal synthetic-benchmark contract correction, not external validation and not a new measurement. It is reversible only by showing that strict current scoring still extracts an embedded object, accepts a wrong top-level type or trailing/prose-wrapped content, accepts undeclared keys despite the closed contract, or breaks an explicitly named legacy replay path; convenience is not grounds for reversion.

## 2026-12-09 — round-82 checkpoint-contract amendment: versioned resume trust, exact raw rescore, fail-closed incompatibility

- Decision: close the cross-version checkpoint hole without editing any committed raw measurement record, frozen artifact, or result byte.
  1. Every newly written benchmark checkpoint row now carries `output_contract`: the strict-envelope contract name, explicit version `strict-envelope-v1`, and a behavioural digest of the parser's closed shapes, vocabularies, and fixed adversarial probe outcomes. The version must be bumped for every intentional strict-parsing semantics change; the digest independently changes when probed parser behaviour or a closed vocabulary changes. Rows also carry exact `raw_completion` bytes when a completion exists.
  2. Resume trusts a stored prediction and diagnostics only when contract name, version, and digest all match the running scorer exactly, with no missing or additional metadata keys. Missing, older, mismatched, and unknown contract identities never reuse stored credit or diagnostics. When exact raw completion bytes are present, those bytes alone are deterministically rescored under the current strict parser. When they are absent, the row scores as an unparsed failure, no provider call is made, and explicit checkpoint-contract counters report the failure. Deliberately deleting or replacing the row is the only way to request a fresh model recomputation; resume never spends provider budget silently.
  3. This is not a legacy output-extraction mode. Frozen artifacts and pre-round-82 oracle/injection interpretations remain byte-compatible only through their already explicit replay paths. Strict current benchmark resume is fail-closed.
- Evidence: adversarial regressions reproduce the verifier's prior-head brace-extraction checkpoint shape, including the same `i9-4-985646722` row content and zero malformed counters, and show parse rate, severity-weighted recall, and verdict accuracy are all zero after resume. Tests cover missing, older-version, unknown-digest, unknown-name, and extra-metadata-key contracts; exact raw-byte rescore; markdown-fenced, trailing-value, and array-wrapped raw bytes; legitimate current-contract resume without provider calls; and digest sensitivity to a parser semantics change. Focused validation after the change: 105 passed across the round-82 contract, benchmark eval, RLVR, baseline, scorer, and contamination selection. No model, OCR engine, API, or fresh measurement was run; no bytes under `results/` were altered.
- Scope and reversal clause: this is an internal synthetic-benchmark correctness amendment, not external validation and not a new measurement. It is reversible only by showing that a missing or incompatible checkpoint contract can still reuse stored prediction/diagnostic credit, that exact raw bytes are not scored by the current strict parser when rescore is claimed, that an incompatible row silently calls the provider or receives credit without exact bytes, or that an explicitly named frozen replay path changed bytes or semantics; convenience and the cost of re-evaluation are not grounds for reversion.

## 2026-12-09 — engineering correction: canonical PNG deflate bytes for seeded replay

- Decision: canonicalize only the PNG container compression inside `render_form()` and `render_i9_page()` without changing form semantics, oracle semantics, pixel generation, task signatures, scorer semantics, or any committed result byte. Pillow's Linux and macOS wheels can use different deflate implementations for the same filtered scanlines (system zlib versus bundled zlib-ng); correct PNG encoders need not emit identical compressed bytes. `canonicalize_png()` now decompresses the already deterministic filtered payload and recompresses it through the managed CPython's zlib using Pillow's PNG encoder parameters (level 6, windowBits 15, memLevel 9, filtered strategy), then writes the same PNG chunk layout Pillow uses. On the Linux evidence platform this is byte-identical to the pre-correction output, so frozen synthetic replay artifacts remain valid byte-for-byte.
- Evidence: the locked Pillow 12.3.0 macOS wheels contain `PIL/.dylibs/libz.1.3.1.zlib-ng.dylib` while the locked Linux x86-64 wheel links the platform `libz.so.1`, so the codec backends differ even though both emit valid PNG. Focused probes in `forge/tests/test_render_determinism.py` show that a PNG whose identical filtered payload is compressed with divergent deflate parameters canonicalizes back to the same bytes, that canonicalization is idempotent, and that five fully rendered legacy-replay tasks and their train/validation split outputs are byte-identical across separate process invocations with `PYTHONHASHSEED` 0, 1, and 42. The probe hash is the small-prefix hash already implied by the frozen seed-7 pool; the first five regenerated rows remain byte-identical to that pool on Linux. `make results-check` exited 0 after regeneration, including the committed data manifest; `make i9-image-check` exited 0, with all 60 development and 120 test pages re-rendering to their committed sha256 manifests. No measurement artifact under `results/` was regenerated or altered.
- Scope and reversal clause: this is an engineering determinism correction, not a benchmark-semantics amendment and not external validation. It is reversible only by showing that the filtered PNG payload or any rendered pixel differs across the locked platforms, that the canonical deflate parameters do not reproduce the Linux evidence bytes, or that the normalization changes anything other than the compression representation of identical PNG payloads; convenience is not grounds for reversion.

## 2026-12-09 — issue-13 SROIE non-acquisition in the autonomous CPU lane

- Decision: do not acquire SROIE in the autonomous CPU evidence lane. `results/prior-benchmark-overlap.json` keeps `sroie.status` as `not run` because no lawful local corpus was supplied and the campaign prohibited a new external corpus acquisition or terms decision. This entry records the issue-13 failure path for this lane only; it is not a holding that SROIE cannot generally be obtained, not a terms interpretation, and not a substitute for reading the release terms.
- Evidence: the artifact's `sroie` block carries the schema-correct `not run` status and reason. No SROIE corpus, receipt text, image, annotation, derived count, or sha256 was added. The FUNSD-only replication remains digest/count-only. The Laatiri paper-definition arm is separately `not run` because the full paper definition is `not opened`; the artifact does not claim that the paper failed to state a definition.
- Scope and reversal clause: this limitation is reversed only if the owner supplies a lawful local SROIE snapshot and terms decision, or explicitly authorizes acquisition after the release terms are read. In that case the release sha256 must be pinned before the first count and the artifact regenerated; until then no SROIE rate may be estimated, imputed, or copied into habeas's replication result.

## 2026-12-10 — round-85 statistical-boundary amendment: additive boundary-aware replay, no fabricated ratio intervals

- Decision: adopt the additive post hoc boundary-aware interval surface in `forge/src/habeas_forge/boundary_stats.py`, `model/src/habeas_model/i9_boundary_analysis.py`, and `results/i9-image-boundary-analysis.json`. A zero-width percentile bootstrap at a configured estimand boundary is labelled a boundary degeneracy rather than a finite-sample confidence statement. Weighted-ratio, ratio-of-sums, count-rate, and paired-difference estimands do not receive exact Bernoulli intervals; exact Clopper-Pearson arithmetic is used only for separately named binary audit events with explicit trial units, or for already existing binary-proportion intervals copied with provenance. Frozen task bytes, reader records, protocols, the original I9-IMG study, and the prior corrected-analysis artifact are unchanged. The generated claims table may cite the additive artifact, and `make i9-image-check` now includes its deterministic byte check.
- Evidence: `results/i9-image-boundary-analysis.json` is deterministic replay from committed artifacts and records the corrected-replay scan, frozen-arm scan, frozen paired-contrast scan, estimand kinds, units, clustering caveat, and post-hoc-selection caveat. Focused regression coverage is in `forge/tests/test_boundary_stats.py` and `model/tests/test_i9_boundary_analysis.py`. No model, OCR engine, paid API, practitioner/legal label, real form, fresh seed, or new external corpus was used.
- Scope and reversal clause: this is a statistical-communication correction on synthetic committed evidence, not a new registered measurement and not external validation. It is reversible only by showing that the artifact misclassifies a zero-width boundary interval under its own written policy, assigns exact Bernoulli bounds to ratio/rate estimands, fails to reconstruct the named binary audit event deterministically from committed rows, changes frozen evidence bytes, or cannot be byte-regenerated; disappointment at the width or interpretation of an honestly labelled interval is not grounds for reversion.

## 2026-12-10 — round-85 FUNSD derived-data privacy disclosure: notice and count-only surface, no autonomous redaction

- Decision: adopt the artifact-adjacent FUNSD disclosure surface in `results/FUNSD-NOTICE.md`, `results/funsd-derived-privacy.json`, `model/src/habeas_model/funsd_privacy.py`, and the `docs/FUNSD.md` link text. The scanner hashes committed `results/funsd-kv-*` files and writes counts/provenance classes only; it does not republish matched strings or row identifiers and does not claim proof of absence. Existing row-level answer and completion strings are not redacted or transformed in this round because they are part of independent exact/ANLS replay evidence. Whether raw retention remains justified, whether future rows should be minimized, and whether root license-adjacent notice text is sufficient remain maintainer/legal/data-use decisions. The generated claims table may cite the additive artifact, and `make funsd-check` now includes its deterministic byte check.
- Evidence: `results/funsd-derived-privacy.json` records file hashes, row/string counts, scanner/version digest, pattern-class counts, and provenance classes for the committed FUNSD-derived surface. Focused regression coverage is in `model/tests/test_funsd_privacy.py`. No FUNSD row was edited, no fresh corpus acquisition occurred in this integration, no contact-shaped value is republished by the artifact, and no legal or policy conclusion is asserted.
- Scope and reversal clause: this is a privacy/provenance disclosure and drift-control correction, not evidence that the derived rows are free of personal data and not a minimization decision. It is reversible only by showing that the artifact republishes a matched string or row identifier, omits or misclassifies a committed in-scope file, cannot be byte-regenerated, falsely claims proof of absence, or that the disclosure text misstates the inherited terms/provenance; a future maintainer decision to redact or change retention would be a new dated decision with replay consequences, not a reversal of this disclosure.

## 2026-12-10 — round-85 evidence-construct correction: identity exactness named, narrow field-localization helper

- Decision: adopt the additive construct documentation in `docs/EVIDENCE-FIDELITY.md` and helper in `forge/src/habeas_forge/evidence_fidelity.py`. The frozen scorer key `exact_instance_multiset` is honestly interpreted as identity exactness over `(type,severity,cause)`, not correct audit-report prose or full semantic evidence fidelity. The only implemented scoring addition is normalized exact equality of the controlled `field` locator among matched violation instances. Its assignment objective is semantic-first with localization only as a dynamically bounded final tie-break. Empty localization denominators are null, never perfect. The default scorer output shape, strict envelope, frozen replay bytes, frozen results, benchmark evaluation path, and committed model evidence are unchanged. The structured-evidence output-contract text is pre-freeze design only and freezes nothing.
- Evidence: focused regression coverage is in `forge/tests/test_evidence_fidelity.py`, including literal-`x` narrative localization failure, frozen scorer shape preservation, correct/wrong controlled locators, null empty denominators, row-order ties, strict/contract denominators, and the multi-instance amplification boundary. No direct-audit completions are newly measured; no model, OCR engine, paid API, practitioner/legal label, real form, fresh seed, or new external corpus was used.
- Scope and reversal clause: this is a synthetic-benchmark construct correction and future-contract drafting package, not external validation and not a registered measurement. It is reversible only by showing that localization can outweigh semantic assignment reward, that empty denominators are reported as perfect, that the helper alters the frozen/default scorer or strict envelope, that it uses free-text similarity/template imitation/a model judge, or that the document incorrectly claims full observed/expected/correction fidelity; the absence of current direct-audit measurements is a scope limitation, not a defect to be hidden.

## 2026-12-10 — F-KV 2.0 — protocol and predictions, written before the run

- Decision: register the following F-KV 2.0 design and predictions before any F-KV 2.0 test-split record exists. The only pre-existing pilot evidence is train-split variance evidence in `results/funsd-kv2/pilot-train.json`; it is not a test outcome. In this autonomous lane the entry and constants module are local commits only: the agent did not tag or push. Before any test record is created, the maintainer must create and push the annotated `fkv2-protocol` tag at the protocol commit and use `git merge-base --is-ancestor fkv2-protocol <test-record commit>` as the outward freeze proof. Until then the design is written before outcomes but the issue's pushed-tag proof is incomplete.

**Question.** On scanned FUNSD fields, does SmolVLM-500M read fields better than the fixed OCR layout rule and the trivial text-only floor, and how do two published KIE models compare under the same item rules? This is field-reading evidence, not an I-9 compliance result.

**Arms (every floor named).** Floors: `always_empty` and `train_prior_text_only`, computed exactly as in `funsd_kv.compute`. Non-model reference: `ocr_layout`. Diagnostic: `ocr_gold_box`. Models: `smolvlm500m` (`HuggingFaceTB/SmolVLM-500M-Instruct` at `753c1752602b5e739af7a7fa6947a635051897a3`), `donut_docvqa` (`naver-clova-ix/donut-base-finetuned-docvqa` at `b19d2e332684b0e2d35d9144ce34047767335cf8`, MIT), and `layoutlmv3_funsd_rule` (`HYPJUDY/layoutlmv3-base-finetuned-funsd` at `50d41c6a1ac760da43c41d056dc5875e5b646987`, CC BY-NC-SA 4.0). The LayoutLM image processor is separately pinned to `microsoft/layoutlmv3-base` at `cfbbbff0762e6aab37086fdd4739ad14fe7d5db4`; the fine-tune's generic `LABEL_0`..`LABEL_6` ids are interpreted only in the positional FUNSD order `O, B-HEADER, I-HEADER, B-QUESTION, I-QUESTION, B-ANSWER, I-ANSWER`. LayoutLM answer-labelled OCR lines are the only right/below candidates for the fixed layout rule; the same-box continuation is unchanged. Controls are wrong-image and blank-image for both image models on the first 8 forms of the order. Every model receives `funsd_kv.VLM_PROMPT.format(label=...)` verbatim; Donut wraps it in its DocVQA task prompt. No prompt is tuned on any split.

**Data, split, seeds and freeze proof.** FUNSD test only for outcomes: 50 forms, 317 answered items and 249 unlinked items under the existing item rules, with the archive sha256 pin inherited from F-KV. Seeds: form order 20261203, wrong-image derangement 20261204, train pilot order 20261205, bootstrap 0, sign-flip 0. H1 uses positions 21–50 of `vlm_form_order(test_forms, 20261203)`. The train pilot forms are 92298125, 00865872, 0060007216, 0011859695, 93329540, 0011845203, 81619511_9513, 0011856542, 91161344_91161347, 00040534. Required test record files are the five paths in `funsd_protocol_2.FILES`; every `.meta.json` must carry `protocol_commit`. The pushed tag proof in the first paragraph is required before any of those files exists.

**Unit.** Form. Items on one page are not independent.

**Metric.** ANLS with threshold 0.5. Secondary descriptive metric: exact match. False-fill on unlinked labels remains descriptive for the non-model arms. Replication stratification is descriptive only.

**Interval.** 95% percentile bootstrap over forms, B=2000, seed 0. Two-sided sign-flip over per-form summed differences, 10,000 draws, seed 0. H2–H5 are one Holm family at family alpha 0.05.

**Sample size.** Existing inputs are `results/funsd-kv-study.json` fields `vlm.image.paired_anls_minus.ocr_layout.difference` = 0.2121, `ci95_by_form` = [0.0246, 0.3839], `vlm.image.scored_forms` = 17, `vlm.image.answered.n_items` = 98, `arms.ocr_layout.answered.n_forms` = 45, and `arms.ocr_layout.answered.n_items` = 317. Treating that interval as normal gives SE = (0.3839 - 0.0246) / (2 x 1.959964) = 0.09166 and sigma = 0.09166 x sqrt(17) = 0.37792. H1 has 28 fresh forms (45 - 17), so SE = 0.37792 / sqrt(28) = 0.07142, MDE at two-sided alpha 0.05 and power 0.80 is 2.801585 x SE = 0.2001, and power at the optimistic pilot difference 0.2121 is 0.844. Using the conservative upper sigma 0.49538 gives MDE 0.2623 and power 0.620. Detecting 0.15 at 80% power under the original sigma needs (2.801585 x 0.37792 / 0.15)^2 = 49.8 forms, while only 45 forms with answered items exist; the registration states this ceiling rather than changing the test.

The comparator pilot artifact is `results/funsd-kv2/pilot-train.json`. Its variance fields are `variance.donut_minus_ocr_layout.sigma_by_form` and `variance.layoutlmv3_minus_ocr_layout.sigma_by_form`; each sigma is the sample standard deviation across the 10 train forms of the per-form mean item ANLS difference. The observed train-pilot sigmas are Donut 0.38946 and LayoutLMv3 0.17120. Because LayoutLMv3 was fine-tuned on FUNSD train and its train pilot is optimistic, its registered sigma is max(0.17120, 0.37792) = 0.37792. At n = 45 and Holm's strictest two-sided step alpha = 0.0125, the multiplier is 2.497705 + 0.841621 = 3.339327:

| Variance input | sigma | SE at 45 | MDE at 80% power | power at 0.2121 |
|---|---:|---:|---:|---:|
| existing SmolVLM/OCR proxy | 0.37792 | 0.05634 | 0.1881 | 0.897 |
| Donut pilot | 0.38946 | 0.05806 | 0.1939 | 0.876 |
| LayoutLMv3 registered pilot | 0.37792 | 0.05634 | 0.1881 | 0.897 |

The H2 variance is not measured directly; the existing SmolVLM/OCR proxy is the only committed input. H3 uses the Donut pilot scale. H4 uses the floored LayoutLMv3 scale. H5 compares two models whose covariance is unknown, so no honest single power value is registered for it; it remains inside the fixed Holm family and is reported with its interval rather than narrowing the test after outcomes.

**Decision rule.** H1 is supported only if SmolVLM minus the OCR layout rule is positive on the fresh forms, the 95% form-bootstrap lower bound is above 0, and the two-sided sign-flip p is below 0.05. H2–H5 are supported only when the Holm-adjusted p is below 0.05 and the interval excludes zero on the predicted side (H2 and H4) or on either side (H3 and H5). Otherwise the result is "not supported" and its numbers are reported. Controls C1/C2 and completeness C3 are evaluated exactly as registered in `funsd_protocol_2.PREDICTIONS`.

**README sentence if negative.** If H1 is negative: "On the {k} FUNSD test forms the model had not answered before, SmolVLM-500M's paired ANLS margin over the fixed OCR layout rule is {d} [{lo}, {hi}]; the interval includes zero, so this repository does not show that the model reads these fields better than one fixed OCR rule." If H2 is negative: "SmolVLM-500M does not beat the text-only floor on FUNSD test fields: {d} [{lo}, {hi}]."

**Predictions.** H1: SmolVLM minus OCR rule, fresh forms, paired by form — greater than 0, lower bound above 0, p below 0.05. H2: SmolVLM minus train prior, all answered items — greater than 0 after Holm. H3: Donut-DocVQA minus OCR rule — nonzero after Holm. H4: LayoutLMv3-FUNSD + rule minus OCR rule — greater than 0 after Holm. H5: SmolVLM minus Donut-DocVQA — nonzero after Holm. C1: each image model shown another form's page has ANLS at most 0.15. C2: each image model shown a blank page has ANLS at most 0.10. C3: every registered record holds every registered row.

**Deviations.** Any change is a new dated entry. A deviation recorded is a limitation; a deviation unrecorded is misconduct. Donut's pre-training corpus is IIT-CDIP and may include FUNSD test pages; LayoutLMv3-FUNSD was fine-tuned on FUNSD train and test forms can repeat train templates; SmolVLM training data is unknown. These exposure caveats are part of every result reading.

- Evidence: `results/funsd-kv2/pilot-train.json` contains train-only form ids, counts, hashes, pinned revisions and variances; it contains no page text or completions. No file under `results/funsd-kv2/` other than that pilot exists at the time of this entry. Focused torch-free tests cover strict row refusal/order, candidate filtering, label mapping, window tiling, Holm arithmetic, prediction evaluation, synthetic end-to-end scoring, and the explicit not-run head-to-head state.
- Scope and reversal clause: this entry registers a field-reading study only. It creates no README claim, no test outcome, no seed spend, no tag, no push, no release, and no publication action in this lane. It is reversible only by a dated protocol amendment written before affected outcomes are inspected; a disappointing sign, width, or power calculation is not grounds for reversion.

## 2026-12-10 — F-KV 2.0 execution governance, written before any test row

- Decision: fix the execution rules for the registered F-KV 2.0 CPU measurement before any F-KV 2.0 test-split row exists. This is an execution-governance amendment, not a protocol change: `funsd_protocol.py`, `funsd_protocol_2.py`, seeds, prompts, item rules, model revisions, decoding constants and registered output file set are unchanged.

**Freshness and runtime.** Every main-arm recording is a fresh recording over the registered 50 test forms. No row is inherited, copied, seeded, replayed or salvage-imported from the prior 98-row `results/funsd-kv-smolvlm500m-test.jsonl` artifact; overlapping item ids are expected because item identity is deterministic, but overlapping rows are not evidence of freshness. The exact runtime is torch `2.15.0+cpu` plus transformers `4.49.0` for every model arm. The audit found no decisive pre-outcome reason to reject that runtime: transformers `4.49.0` is the version for which the SmolVLM prefix path was written, the same combination already loaded and ran the train-only Donut/LayoutLM pilot, and all test rows will be fresh rather than bit-reused. The prior SmolVLM record used torch `2.5.1+cpu`; kernel-level numeric comparability with that old artifact is therefore not assumed, and the registered determinism comparison remains descriptive rather than evidence of row reuse.

**Serialized commands and arm order.** From `model/`, with `HF_HUB_OFFLINE=1 TRANSFORMERS_OFFLINE=1` after pinning, run exactly these commands in this order, each with four torch threads:

```sh
$VLM_PY -m habeas_model.funsd_kv vlm-record --funsd ../forge/data/funsd --split test --threads 4 --condition image --max-new-tokens 24 --n-forms 50 --order-seed 20261203 --fkv2-registered --out ../results/funsd-kv2/smolvlm500m-test-all.jsonl
$VLM_PY -m habeas_model.funsd_kie donut-record --funsd ../forge/data/funsd --split test --threads 4 --condition image --n-forms 50 --order-seed 20261203 --fkv2-registered --out ../results/funsd-kv2/donut-docvqa-test.jsonl
$VLM_PY -m habeas_model.funsd_kie donut-record --funsd ../forge/data/funsd --split test --threads 4 --condition wrong_image --n-forms 8 --order-seed 20261203 --fkv2-registered --out ../results/funsd-kv2/donut-docvqa-test-wrong-image.jsonl
$VLM_PY -m habeas_model.funsd_kie donut-record --funsd ../forge/data/funsd --split test --threads 4 --condition blank_image --n-forms 8 --order-seed 20261203 --fkv2-registered --out ../results/funsd-kv2/donut-docvqa-test-blank-image.jsonl
$VLM_PY -m habeas_model.funsd_kie layoutlmv3-record --funsd ../forge/data/funsd --split test --threads 4 --ocr ../forge/data/funsd/ocr-rapidocr-test.jsonl --n-forms 50 --order-seed 20261203 --fkv2-registered --out ../results/funsd-kv2/layoutlmv3-funsd-test.jsonl
```

`funsd_execution.execution_commands` is the machine-checked binding of this plan to `funsd_protocol_2.FILES`. The initial invocation of each output must find that output absent. For a documented infrastructure interruption only, the identical command plus `--resume` may append never-before-written rows to a file that is already a structurally valid exact prefix. Completed rows are never deleted, edited, reordered, regenerated, or inspected for content to choose a repair. If JSONL parsing, item identity, uniqueness, index order, registered-order prefix shape, required payload type, output-path binding, tag provenance, or inherited-row rejection fails, the affected file is invalid; it is not silently repaired, truncated, normalized, or partly salvaged. Any invalid file is preserved byte-for-byte outside the results path, and restarting after such invalidation requires its own dated pre-outcome entry. Resume is not a content-selection mechanism.

**Inputs, revisions and controls.** The FUNSD archive sha256 is `c31735649e4f441bcbb4fd0f379574f7520b42286e80b01d80b445649d54761f`; the LayoutLM/OCR input `ocr-rapidocr-test.jsonl` must have sha256 `ebdcb2ba4a82f8fce2c7430345131651b70aab21700d184a9ca82fe752998dff`, matching the OCR predictions already used by the OCR-rule arm. Models/processors remain `HuggingFaceTB/SmolVLM-500M-Instruct` at `753c1752602b5e739af7a7fa6947a635051897a3`, `naver-clova-ix/donut-base-finetuned-docvqa` at `b19d2e332684b0e2d35d9144ce34047767335cf8`, `HYPJUDY/layoutlmv3-base-finetuned-funsd` at `50d41c6a1ac760da43c41d056dc5875e5b646987`, and `microsoft/layoutlmv3-base` at `cfbbbff0762e6aab37086fdd4739ad14fe7d5db4` for the image preprocessor only. The tag check must yield exactly `git rev-parse fkv2-protocol^{commit}` = `15f1a4b440f0572f1e30601d7a65f97ef7e92af7`; a missing or moved tag fails closed. Every record `.meta.json` must carry that exact `protocol_commit`.

**Resource and network controls.** This is CPU-only; no CUDA/GPU stack is installed or used. Preflight must leave at least 1.0 GiB free after runtime and model downloads, and must record memory, disk, CPU count, package versions, snapshot paths and file hashes. Public network use is allowed only before recording for package/model/processor download and metadata verification. During recording `HF_HUB_OFFLINE=1` and `TRANSFORMERS_OFFLINE=1` are set, the corpus is local, and no paid API or external inference is used. Model output content is never uploaded.

**Outcome quarantine.** Before all five fresh output files and their meta files are structurally complete, no score, study, head-to-head, ANLS/exact value, completion content, or per-row quality may be inspected as a measurement signal. Automated structural parsing/count/order validation is infrastructure validation, not outcome inspection. Smoke probes may use only train-split or synthetic structural fixtures and are infrastructure evidence only. Any harness correction after this entry and before outcomes must itself be documented in a dated entry before execution.

- Evidence: at the time of this entry no file exists at the five F-KV 2.0 test-record paths in `funsd_protocol_2.FILES`; `results/funsd-kv2/` still contains only the train-only pilot artifact. The pre-outcome harness corrections are in `model/src/habeas_model/funsd_execution.py`, `funsd_kv.py` and `funsd_kie.py`, with focused negative tests in `model/tests/test_funsd_execution.py`. No FUNSD test measurement, study, head-to-head, tag creation, push, release, upload, publication or seed spend occurred in this lane.
- Scope and reversal clause: this entry governs execution hygiene only and creates no performance claim. It is reversible or amendable only by another dated entry written before affected outcomes are inspected; infrastructure failure, slow runtime, inconvenient invalidation, or a disappointing result is not grounds for silent repair or post hoc rule change.

## 2026-12-10 — F-KV 2.0 pre-execution harness addendum: study loader fail-closed payload validation

- Decision: document one additional pre-outcome harness correction made after the execution-governance entry and before any F-KV 2.0 test row exists. `_strict_predictions` in `funsd_kie.py` now uses the same structural validator as recorder resume: blank lines, invalid JSON, missing or wrong indices, missing/non-string completion or prediction payloads, duplicates, unregistered rows and non-prefix order invalidate the record instead of being ignored or converted into empty predictions. This is a fail-closed provenance correction only; no frozen protocol, seed, prompt, model revision, decoding constant, registered output path, corpus byte or committed result changed.
- Evidence: focused synthetic tests cover the missing-payload case and malformed/incomplete structural failures. No F-KV 2.0 test measurement or outcome exists, and no row content was inspected as a tuning or repair signal.
- Scope and reversal clause: this entry satisfies the prior entry's requirement to document pre-execution harness corrections before execution. It is reversible only by another dated pre-outcome entry showing that the stricter structural validation rejects records the frozen protocol actually defines as valid; convenience or outcome impact is not grounds for reversion.

## 2026-12-10 — F-KV 2.0 pre-execution harness addendum: upfront runtime, provenance and input binding

- Decision: document the final pre-outcome harness correction class found in the execution audit before any F-KV 2.0 test row exists. Registered recorder invocations now fail before model loading or inference unless torch is exactly `2.15.0+cpu`, transformers is exactly `4.49.0`, the `fkv2-protocol` tag target is exactly `15f1a4b440f0572f1e30601d7a65f97ef7e92af7`, the SmolVLM model/revision are the registered pair, torch threads are exactly four, and the LayoutLMv3 OCR input hash is exactly `ebdcb2ba4a82f8fce2c7430345131651b70aab21700d184a9ca82fe752998dff`. Formerly several of these facts were only written to meta after inference, which would have produced noncompliant records before failing or being detected. This changes no frozen protocol value and no scientific estimand.
- Evidence: focused tests cover exact runtime acceptance/rejection, SmolVLM revision binding, LayoutLMv3 OCR-hash binding, exact output-file binding, and the prior malformed/inherited/resume refusals. No FUNSD test measurement or outcome exists; the synthetic smoke probes are infrastructure evidence only.
- Scope and reversal clause: this entry is required by the preceding execution-governance entries because it documents harness corrections before execution. It is reversible only by another dated pre-outcome entry showing that one bound input is not actually part of the registered execution decision; a desire to use whatever environment happens to be installed is not grounds for reversion.

## 2026-12-10 — F-KV 2.0 pre-execution harness addendum: record meta completeness and stale-meta refusal

- Decision: document the last pre-outcome harness correction before any F-KV 2.0 test row exists. Study loading of the five required F-KV 2.0 records now fails unless each `.meta.json` carries exactly `protocol_commit` = `15f1a4b440f0572f1e30601d7a65f97ef7e92af7`; the reused legacy SmolVLM wrong/blank control files are outside that five-file freshness requirement and are not retroactively mutated. Recorder startup/resume also refuses a stale meta file with no record, or meta beside an incomplete record, because either state is inconsistent recording provenance rather than resumable infrastructure evidence. No frozen protocol, corpus byte, seed, prompt, model revision, decoding constant, output path or committed result changed.
- Evidence: focused synthetic tests cover missing/wrong protocol meta, stale meta without a record, and meta beside an incomplete record; the synthetic end-to-end study fixture now carries the required meta field. No FUNSD test measurement or outcome exists.
- Scope and reversal clause: this entry is required by the preceding execution-governance entries because it documents harness corrections before execution. It is reversible only by another dated pre-outcome entry showing that a required record may validly lack exact tag provenance or that the inconsistent states are valid evidence; convenience is not grounds for reversion.

## 2026-12-10 — F-KV 2.0 pre-execution correction: canonical output binding, invocation-time input bytes, offline enforcement

- Decision: correct the independent pre-outcome execution-control rejection before any F-KV 2.0 test measurement or test row exists. The defect class is harness fail-closed binding, not the frozen scientific protocol: output recognition used a suffix test that could treat an external `/tmp/.../results/funsd-kv2/...` path as a registered result path; the pinned FUNSD archive and extracted corpus bytes were not rechecked by the recorders at invocation/immediately before inference; LayoutLM OCR input binding occurred too late in the recorder body; and offline execution was procedural rather than enforced. The correction must canonicalize registered outputs only to the current checkout's exact governed `results/` paths, fail closed for symlink or lexical escape, verify the pinned archive plus byte-exact extracted corpus state in every registered recorder before inference, verify the registered OCR bytes immediately before LayoutLM inference, and require `HF_HUB_OFFLINE=1` plus `TRANSFORMERS_OFFLINE=1` before registered model/processor loading or inference. Train-only or synthetic nonregistered paths remain available for tests and development. No frozen protocol module, seed, prompt, item rule, model revision, decoding constant, registered output file set, corpus byte, or committed result is changed by this entry.
- Evidence: this entry is written before the correction implementation bytes and before execution. At the time of writing, no F-KV 2.0 test measurement has occurred in this lane, none of the five registered test record/meta paths exists, no test-page smoke has been run, and no outcome, score, completion content, or per-row quality signal has been inspected. The independent rejection report is verification evidence about harness structure only.
- Scope and reversal clause: this is an execution-governance correction only. It creates no performance claim, no measurement claim, no seed spend, no tag, no push, no release, no upload, and no publication action, and it does not authorize execution by itself. It is reversible only by another dated entry written before affected outcomes are inspected that shows one corrected control rejects an invocation the frozen protocol and execution governance actually define as valid; inconvenience, runtime cost, or a later disappointing result is not grounds for reversion.

## 2026-12-10 — F-KV 2.0 pre-execution correction: hermetic tag-provenance tests and annotated-tag enforcement

- Decision: correct the fresh-runner validation defect before any F-KV 2.0 test measurement or test row exists. The defect is in test/CI harness design, not in the frozen scientific protocol: one unit test called the production provenance check against whatever refs happened to be present in the validation checkout, so a shallow or tagless CI checkout failed closed even though that absence is exactly what production recording is supposed to reject. Ordinary validation must not depend on tags `actions/checkout` did not fetch. Focused tests must instead exercise production provenance logic in hermetic temporary git repositories, or monkeypatch only the seam under test when checking metadata propagation. CI must not fetch provenance tags merely to satisfy unit tests. Production recording must still require the exact pushed-tag target `15f1a4b440f0572f1e30601d7a65f97ef7e92af7` and fail closed when the tag is absent or moved; because the registered proof is an annotated tag, a lightweight ref at the target must also fail closed. This tightens provenance validation and does not weaken it. Canonical output binding, fixed-input byte binding, offline enforcement, resume freshness, seeds, prompts, item rules, model revisions, decoding constants, and the registered output file set are unchanged.
- Evidence: this entry is written before the correction implementation bytes and before execution. At the time of writing, no F-KV 2.0 test measurement has occurred in this lane, none of the five registered test record/meta paths exists, no test-page smoke has been run, and no outcome, score, completion content, or per-row quality signal has been inspected. Temporary hermetic tag fixtures used by tests are not repository provenance tags and are never pushed.
- Scope and reversal clause: this is an execution-governance correction only. It creates no performance claim, no measurement claim, no seed spend, no tag, no push, no release, no upload, and no publication action, and it does not authorize execution by itself. It is reversible only by another dated entry written before affected outcomes are inspected that shows the frozen protocol actually permits lightweight local provenance refs or requires validation to depend on the checkout's incidental tag state; convenience or CI cost is not grounds for reversion.

## 2026-12-10 — F-KV 2.0 failed invocation adjudication: pre-outcome module-resolution setup failure

- Decision: classify the preserved 2026-12-10T23:32Z first F-KV 2.0 shell invocation failure as a **pre-outcome invocation/setup failure**, not scientific evidence, not a measurement result, and not a valid completed measurement. The attempted cwd was `/home/ubuntu/measurement-worktrees/habeas-fkv2-execution/model`; `$VLM_PY` was `/home/ubuntu/research-measurements/habeas-fkv2-test-run/runtime/.venv/bin/python`; the exact attempted command was `/home/ubuntu/research-measurements/habeas-fkv2-test-run/runtime/.venv/bin/python -m habeas_model.funsd_kv vlm-record --funsd ../forge/data/funsd --split test --threads 4 --condition image --max-new-tokens 24 --n-forms 50 --order-seed 20261203 --fkv2-registered --out ../results/funsd-kv2/smolvlm500m-test-all.jsonl`. It started at `2026-12-10T23:32:07.228927942Z`, ended at `2026-12-10T23:32:07.253082052Z`, and exited status `1`. Stdout is empty (0 bytes); stderr is 205 bytes with sha256 `861e0f5d2aa9cfd01d79e317fa829de7c4b95d5259f38aa10457894dd4bf2610` and the sole line `Error while finding module specification for 'habeas_model.funsd_kv' (ModuleNotFoundError: No module named 'habeas_model')`. `logs/runner-events.jsonl` is 274 bytes with sha256 `2d66f8af8dae4e4ff91cad5eba2da2c4adb36f04ebc2a9b9bef8ce89bf2e5374`; `run-serial-registered.sh` has sha256 `1b6967ee7f2009a9349b141b6ce4027b88d8051597f5b5a6d5afaf9f87acd37d`; `execution-seal-manifest.json` has sha256 `92645d4efd6c2c66f65c9086753b568f42d8d6009f36687f2d199f1ab4d9f4a5`.
- Exact zero-side-effect facts bound here: Python module resolution failed before `habeas_model` existed to the interpreter, so no registered recorder/module code executed; no model or processor loaded; no input row, inference, output record, meta file, score, study, head-to-head, or other outcome occurred, exists, or was inspected. The other four arms were never attempted. The lane stopped immediately. No retry, repair, resume, GPU use, network use during recording, paid API use, training, tag/push/PR/publication action, scoring, or outcome inspection occurred. All five registered record/meta paths and the study/head-to-head paths remained absent. The failed event is preserved negative infrastructure evidence only and must never be represented as model behavior, C3 evidence, a measurement row, a study input, or a scientific claim.
- Governance interpretation: under the written F-KV 2.0 entries, the exact attempted argv is non-terminal solely because the failure occurred before registered package/module execution and produced zero measurement side effects; habeas has no lacuna-style exactly-one-attempt terminal clause, and the literal initial-output-absence condition remains intact. This creates no general retry privilege. A repeated shell invocation is operationally a repeated invocation and is prohibited if silent, casual, selective, outcome-motivated, or outside this entry.
- Narrow authorization: authorize only the adjudicated module-resolution/runtime-dependency correction: explicit absolute source-tree `PYTHONPATH` binding to this governed checkout plus exact pinned missing import-closure packages, with registered argv, cwd, command order, seeds, inputs, input revisions, model revisions, decoding constants, output paths, offline variables, CPU-only operation, and four threads unchanged. No protocol/module scientific semantic, harness behavior, output set, corpus byte, model identity, or command token may change. No execution is authorized by this entry alone.
- Required control before any new invocation: after the correction, an exact-interpreter/exact-cwd/exact-environment preflight must prove module resolution/import closure without accessing corpus content, loading a model/processor, opening outputs, inferring, scoring, or inspecting outcomes; all five output/meta/study/head-to-head paths must still be absent; no matching recorder process may exist; input bytes and tag provenance must remain exact; offline variables/resources must pass; and an independent reverifier must accept the corrected preflight before any new invocation. Any new nonzero exit after registered module code has started is governed separately and must not be casually retried.
- Scope and reversal clause: this is execution-governance classification only. It creates no performance claim, measurement claim, seed spend, tag, push, release, upload, publication, or execution authorization beyond the narrow correction and preflight described above. It is reversible only by another dated pre-outcome entry showing that registered module code or another measurement side effect did execute in the preserved failed invocation, or that the frozen F-KV 2.0 text actually imposes a terminal one-attempt rule; convenience, sunk cost, runtime cost, or later disappointing results are never grounds for reversion.

## 2026-12-11 — F-KV 2.0 corrected registered measurement result

- Decision: integrate the corrected registered F-KV 2.0 measurement exactly as aggregate-scored from the five fresh record files. The result is field-reading evidence on public FUNSD scans under the frozen protocol; it is not Form I-9 compliance evidence, not practitioner or legal validation, and not evidence about training-data innocence. H1, H2, H5, C1, C2 and C3 are `met`; H3 and H4 are `missed` and therefore not supported, with their numbers reported rather than narrowed or suppressed. No frozen protocol, prompt, seed, item rule, model revision, decoding constant, scoring rule, or statistical methodology is changed.

### Artifact-bound prediction verdicts

Numeric values below are copied programmatically from `results/funsd-kv2-study.json` without rounding. Intervals are the registered 95% form-bootstrap intervals; H2–H5 use the registered Holm family.

| prediction | quantity | verdict | observed difference/control value | interval | sign-flip p | Holm p |
|---|---|---|---|---|---|---|
| H1 | SmolVLM minus OCR rule, fresh forms, paired by form | met | 0.1786 | [0.1027, 0.2684] | 0.0003 | — |
| H2 | SmolVLM minus train prior, all answered items | met | 0.6804 | [0.6116, 0.7501] | 0.0001 | 0.0004 |
| H3 | Donut-DocVQA minus OCR rule | missed | -0.0688 | [-0.1561, 0.0337] | 0.2159 | 0.2159 |
| H4 | LayoutLMv3-FUNSD + rule minus OCR rule | missed | -0.0375 | [-0.0784, 0.008] | 0.1007 | 0.2014 |
| H5 | SmolVLM minus Donut-DocVQA | met | 0.2577 | [0.1829, 0.333] | 0.0001 | 0.0004 |
| C1 | each image model shown another form's page, ANLS | met | [0.0, 0.0] | — | — | — |
| C2 | each image model shown a blank page, ANLS | met | [0.0, 0.0] | — | — | — |
| C3 | every registered record holds every registered row | met | all five fresh registered records complete: true | — | — | — |

H1 uses 28 forms and 219 answered items. H2–H5 use 45 forms and 317 answered items. Control denominators are the registered 39 items over 7 scored forms for each image-model control. The generated arm-level ANLS values behind those contrasts are: SmolVLM 0.7565 [0.7012, 0.813], Donut-DocVQA 0.4988 [0.4237, 0.5819], LayoutLMv3-FUNSD plus rule 0.5301 [0.4527, 0.607], OCR layout rule 0.5676 [0.4854, 0.6502], train-prior text-only floor 0.0761 [0.0371, 0.1156], always-empty floor 0.0 [0.0, 0.0], and OCR-at-gold-box diagnostic 0.6824 [0.614, 0.7465].

### Fresh record and aggregate-evidence binding

| arm | generated file field | record sha256 | registered items | recorded items | scored items | scored forms | complete | meta path | meta sha256 |
|---|---|---|---:|---:|---:|---:|---|---|---|
| smolvlm500m | ../results/funsd-kv2/smolvlm500m-test-all.jsonl | 0b2ed05abc40bb20bfcb09d9d255bcd706042b883c5be5ab53a46fa194a21f28 | 317 | 317 | 317 | 45 | true | `results/funsd-kv2/smolvlm500m-test-all.jsonl.meta.json` | 23f3bc1b81833055f7cc021163ff39ce21f676746a7c07102c1c03e0fa2113fe |
| donut_docvqa | ../results/funsd-kv2/donut-docvqa-test.jsonl | c92cf2f7409ae3c98358177bf1d3c872e9cb99234b14f3d6c4891a24f4a0f1d7 | 317 | 317 | 317 | 45 | true | `results/funsd-kv2/donut-docvqa-test.jsonl.meta.json` | 536d01011c1fc6580649e072d1ba5894614fcd1b2bbd5b7a0b6c8c98d2980190 |
| donut_docvqa_wrong_image | ../results/funsd-kv2/donut-docvqa-test-wrong-image.jsonl | 151eec8bd4c13abf7c41f65763a8fa79f55b4a5ab9aab7d07bfb5331d55a26e0 | 39 | 39 | 39 | 7 | true | `results/funsd-kv2/donut-docvqa-test-wrong-image.jsonl.meta.json` | 3ceecda7a325603f19c274937b77194f3051565556470cdaad7b30e7262d1caa |
| donut_docvqa_blank_image | ../results/funsd-kv2/donut-docvqa-test-blank-image.jsonl | 4f058928bbe447530201081c62c055b46fcbbf758118bbe4f04be3014d21a574 | 39 | 39 | 39 | 7 | true | `results/funsd-kv2/donut-docvqa-test-blank-image.jsonl.meta.json` | 3a4a2aff601d76620c2f42d4f6d81904e9379521202a4641b7aa7956dfc1ccb3 |
| layoutlmv3_funsd_rule | ../results/funsd-kv2/layoutlmv3-funsd-test.jsonl | 07dd9fd52fd428e96063dd32fea60f7dc0541954b23b10b363828914a307df74 | 317 | 317 | 317 | 45 | true | `results/funsd-kv2/layoutlmv3-funsd-test.jsonl.meta.json` | 8172dcb0255dfe28d7ed693650f14dd416d39994c7993830925ab6e3fc508433 |

Aggregate artifacts: `results/funsd-kv2-study.json` sha256 `aee5f0b37d051ae1945828886e06b59d4899fda6a37ff6ae746f6f041716761d`; `results/kie-h2h.json` sha256 `920ede1ddf28d4aae011159aa18e40c15f8cc637ec96e4cda397b68ffbf50ef0`. The head-to-head artifact records status `measured`, study file `funsd-kv2-study.json`, and study sha256 `aee5f0b37d051ae1945828886e06b59d4899fda6a37ff6ae746f6f041716761d`; `i9_image_2` is `null`.

The two already committed legacy SmolVLM control replay inputs named by the study are outside the five-file freshness requirement and were not mutated:

| control record | generated file field | sha256 | registered items | recorded items | complete |
|---|---|---|---:|---:|---|
| smolvlm500m_wrong_image | ../results/funsd-kv-smolvlm500m-test-wrong-image.jsonl | 6e1a52c07086f04115dd559c91e146e84472a66452dfdb998fc2349420ba3c62 | 39 | 39 | true |
| smolvlm500m_blank_image | ../results/funsd-kv-smolvlm500m-test-blank-image.jsonl | 8cef8379cf15b84d03a50bf0a982d3bd81d516f249d561e2ca2d31e0d8cd15d6 | 39 | 39 | true |

### Corrected pre-outcome setup history and execution seal

The pre-outcome sequence is the 2026-12-10 protocol registration, the execution-governance entry, the pre-execution harness addenda/corrections, and the failed-invocation adjudication. The preserved first invocation failed before `habeas_model` module resolution, executed no registered recorder code, loaded no model/processor, opened no input row or output, and produced no measurement side effect; it remains negative infrastructure evidence only. Corrected preflight verification was `ACCEPT` at exact setup head `477ee5ff116a8cb1f42e5842aafd7a2a0c90d23a`, with annotated `fkv2-protocol` tag target `15f1a4b440f0572f1e30601d7a65f97ef7e92af7`, exact pinned FUNSD/OCR input bytes, a clean worktree, all five record/meta paths absent, derived study/head-to-head paths absent, and offline child environment exact. The corrected execution report `/home/ubuntu/research-measurements/round86-implementation/habeas-fkv2-corrected-measurement-execution.md` records five command-start events, five command-end events, five zero exits in registered order, structural validation pass, no early stop, and no pre-completion scoring/study/head-to-head. Corrected execution seal `/home/ubuntu/research-measurements/habeas-fkv2-measurement-final/execution-seal-corrected.json` has sha256 `ccf7b5b4a55adb3c8363e917cc67d8aafee9733019e8c8d61cb83fa6a82b86e9`; independent structural verification in this integration lane found five arms, five zero exits, matching sizes/hashes/line counts, no anomaly, and every prohibited-action flag false.

### Deviations, invalid rows, README wording, and evidence-byte handling

No registered-measurement deviation, invalid row, incomplete fresh record, outcome-directed repair, retry, resume, row deletion, row reordering, or methodology tuning is recorded in the generated artifacts or execution seal. Every required meta carries the exact protocol commit. The raw JSONL completion/prediction payloads are preserved only as opaque evidence bytes for deterministic replay; this entry and the integration lane do not print, quote, paraphrase, or semantically inspect raw completions or page text. Because H1 and H2 are `met`, neither registered negative README sentence is applicable. H3 and H4 are `missed`, but the registration supplies exact negative README sentences only for H1 and H2; the integrated README rows therefore report H3/H4 as missed/not supported without inventing a new canonical sentence.

- Evidence: `results/funsd-kv2-study.json`, `results/kie-h2h.json`, the five `.jsonl` records and five `.meta.json` files named above, the corrected execution report and seal, `model/tests/test_funsd_kie.py`, and `model/tests/test_funsd_execution.py`. Programmatic aggregate scoring used the repository torch-free environment and wrote no model output; `make fkv2-check` byte-checked the generated study/head-to-head artifacts. The README claims block, evidence matrix, documentation, and decisions index are generated or writer-refreshed integration surfaces. One post-quarantine integration shell invocation omitted the repository `PYTHONPATH` export and failed before module import with no partial output; the same scoring commands were then run under the Makefile-equivalent environment. This post-outcome operations fact is not a registered-measurement deviation.
- Scope and reversal clause: this entry records the measured artifact-bound outcome only. It creates no external-validity, legal, practitioner-agreement, training-data-independence, or broad KIE ranking claim. It is reversible only by showing that a cited artifact hash/path/count is wrong, that the generated artifact does not contain the quoted verdict/interval/p-value, that the execution seal or preflight facts are misstated, or that frozen evidence bytes were changed; disappointment with the sign, width, missed predictions, or control outcome is not grounds for reversion.

## 2026-12-11 — F-KV 2.0 result-entry determinism clarification

- Decision: correct the result-entry record without rewriting the earlier entry or any result artifact. The registered determinism comparison is **98 of 98** shared completions byte-identical (`results/funsd-kv2-study.json` → `determinism.byte_identical_completions` = 98 and `determinism.shared_items` = 98). This is the determinism count required by the issue end state; it remains a descriptive overlap comparison, not evidence that the fresh F-KV 2.0 rows were reused.
- Clarification: the earlier sentence that `make fkv2-check` “byte-checked” the generated study/head-to-head artifacts was too broad. `h2h --check` is byte-exact for `results/kie-h2h.json`; `study --check` recomputes and compares the registered scientific keys of `results/funsd-kv2-study.json` while allowing runtime/provenance metadata to differ. That narrower comparison is intentional and does not weaken the scientific replay keys, but it is not a whole-file byte comparison of the study artifact.
- Template clarification: `docs/REGISTRATION-TEMPLATE.md` now explicitly requires the smallest effect worth detecting, the variance source as an artifact path and field or the pilot that produces it, the formula, the arithmetic, and n, in addition to quotas, exclusions, and unscorable-item handling. This makes the reusable template match the issue text; it does not change any existing registration.
- Scope and reversal clause: this entry changes governance documentation only. It creates no new measurement, changes no verdict, interval, p-value, record, completion, protocol, seed, or artifact byte, and does not close issue #16 by itself. It is reversible only by showing that the quoted determinism fields or replay-check scope are misstated.

## 2026-12-11 — F-KV 2.0 h2h replay-scope correction

- Decision: correct the immediately preceding replay-scope clarification without rewriting it. `h2h --check` recomputes the head-to-head object and compares the complete parsed JSON object with `results/kie-h2h.json`; it does not compare raw file bytes, so formatting, whitespace, or key-order differences can pass that command. Raw byte identity is separately enforced when the canonical writer output is compared byte-for-byte and by the evidence-matrix sha256 binding. The committed artifact is not changed.
- Documentation correction: the README prose about the older fine-tune row is time-qualified. That row had no comparator when recorded; the newer F-KV 2.0 comparator rows are separate generated results and do not retroactively make the old row re-scorable.
- Scope and reversal clause: this entry is documentation/check-scope governance only. It creates no new measurement, changes no outcome, verdict, interval, protocol, seed, record, completion, or artifact byte, and does not close issue #16 by itself. It is reversible only by showing that `h2h --check` actually compares raw bytes, that the evidence-matrix byte binding is absent, or that the README sentence is misquoted.

## 2026-12-11 — issue-14 Part A stakes pre-outcome lane boundary

- Decision: before any new stakes outcome bytes were generated in this lane, restate issue #14 Part A as the frozen stakes specification in `docs/STAKES.md`: hypotheses S1–S3, source constants, assumptions, arms, form unit, golden-template and I9-task resampling units, B = 2000 seed-0 interval rule, decision rules, and the exact negative README sentence. The canonical base already contained a prior committed stakes implementation and artifact; those outcome values were not inspected to tune this lane. The negative sentence rule is documented as applying only when every measured non-ceiling arm (`always_flag`, `oracle` and `truth_fields` excluded) has a nonnegative low-end point difference under R2 at m = 15 and q = 0.5. Input files are hash-bound in regenerated provenance. Part B practitioner review remains absent and owner/human-blocked; no reviewer minutes, practitioner agreement, legal validation, real packet, new seed, or held-out stakes claim is created.
- Evidence: `docs/STAKES.md`, `model/src/habeas_model/stakes.py`, and `model/tests/test_stakes.py` in the pre-outcome commit. No frozen protocol module or existing immutable outcome artifact is edited.
- Scope and reversal clause: this is a lane-boundary and specification-clarity entry only. It does not reopen legal authorities or implement practitioner-review instrumentation. It is reversible only by showing that issue #14's frozen text assigns a different negative-sentence population or input binding; outcome disappointment is not grounds for reversion.

## 2026-12-11 — issue-14 Part A stakes inherited-ordering limitation and generated-block binding

- Decision: record the stakes governance interpretation without rewriting history. Issue #14 did not verbatim freeze every denominator or implementation-detail choice; `docs/STAKES.md` is a lane-restated operational specification, not a verbatim frozen issue quotation. The original implementation and outcome bytes arrived together in `f009a748cfe1f07f52468903eea8adc28c73593f`; later original-branch commits `1516aa85a054833fa60f604c1f441636f214c685` and `2a7fac5b804175a06c1c8cffb1c2e81edc9bdb5f` changed outcome-affecting details after outcome bytes existed. Current stakes values are therefore descriptive post hoc arithmetic over existing committed artifacts, not a strongest-ordering pre-registered measurement. This corrects the overstated provenance wording in the current documentation and generated index; it does not rewrite the earlier append-only lane-boundary entry. This records an inherited ordering limitation; it does not imply fabrication, and it does not erase that the round91 lane-local regeneration order put specification/provenance commit `c4ab4ba047ec40ccfc1422804fae9fee92b24558` before regenerated outcome bytes in `473dabb52bd21b6abc01597df616a0571c26cfbe`.
- Validation decision: `make stakes-check` must fail unless both generated README/docs stakes blocks are byte-identical in context to the canonical regenerated block from `results/stakes.json`, in addition to the existing artifact byte check. This binds decision text and exact dollar context rather than accepting any artifact-present number anywhere in the block.
- Boundary: the current arithmetic is preserved unless independent evidence proves it wrong. No frozen protocol, raw outcome, human label, practitioner review, legal validation, real Form I-9, external evidence, seed, or model output is created or altered. Issue #14 remains open because Part B practitioner review and legal validation are absent.
- Scope and reversal clause: this is governance, documentation, and validation-binding interpretation only. It creates no measurement claim, held-out claim, practitioner/legal validation, or issue closure. It is reversible only by a later dated entry showing that the cited commit ordering or issue-specification scope is factually misstated, or that the generated-context binding is not part of the validation path; inconvenience, cost, or disappointment with outcomes is not grounds for reversion.

## 2026-12-11 — adversarial-suite prefreeze scoring machinery — protocol before outcomes

- Decision: before any adversarial-suite inference, prediction row, score, or outcome byte exists, freeze the machinery contract in `docs/ADVERSARIAL-PREFREEZE.md`. The constructed `adv-1` suite may be serialized only as an input-label instrument artifact named `results/adversarial-suite.json`; that artifact is not a result and carries the explicit status that the suite is unscored and no model outcome exists. The contract fixes the input-artifact schema, stored prediction-row schema, complete case/condition grid, structured-text input hashes, currently unfrozen rendered-page channel, mutually exclusive evidence/output classes, false-fill semantics for wrong-case and blank-input controls, strict-envelope parsing, corrected cause-aware instance exactness, case unit, fixed-family grouping, constructed-suite limits, multiplicity non-registration, floor interpretation, and fail-closed writer/provenance controls. Only deterministic validation, serialization, replay, and fixture-test machinery is authorized under this entry. No model, OCR engine, network download, paid endpoint, seed spend, human label, practitioner/legal review, real form, inference, evaluation outcome, or issue closure is authorized.
- Rationale: the round-92 deficit was that a constructed suite existed without a lawful scoring path, while empty-output, abstention, malformed-output, unavailable-evidence, and false-fill behavior could be conflated or silently dropped. Fixing classification and input binding before any row exists prevents outcome-directed repair and prevents fixture rows from being promoted into model evidence.
- Evidence: `docs/ADVERSARIAL-PREFREEZE.md` in this pre-outcome commit. Implementation, tests, generated documentation surfaces, and the input-label artifact are later evidence of machinery only; they are not model evidence.
- Alternatives rejected: scoring the dynamically rebuilt suite without frozen input bytes; treating empty or malformed text as abstention; treating PASS-with-empty-violations on a blank or wrong input as correct absence; dropping missing rows from denominators; overwriting artifacts in place; and waiting until after rows exist to define false-fill or provenance rules.
- Scope and reversal clause: this is a prefreeze machinery decision only. It creates no measurement claim, no model outcome, no external-validity claim, and no closure of issue #18. It is reversible only by a later dated entry before affected outcomes are inspected, showing that a schema or classification rule is internally inconsistent or fail-open; disappointment with a future result is not grounds for reversion.

## 2026-12-11 — adversarial-suite prefreeze schema correction — row schema key explicit

- Decision: correct the just-registered prefreeze machinery document before any implementation, prediction row, artifact byte, or outcome exists: the exact stored-row key set includes the top-level `schema` key, whose value must be exactly `habeas.adversarial-prediction-row/v1`. The omission was a drafting inconsistency, not permission for schema-less rows. Every other part of the immediately preceding machinery entry is unchanged.
- Evidence: `docs/ADVERSARIAL-PREFREEZE.md`; no adversarial artifact, prediction row, model output, or outcome exists.
- Scope and reversal clause: this is a pre-implementation consistency correction only. It creates no measurement, inference, outcome, external validation, or issue closure. It is reversible only by a later dated entry before affected outcomes exist, showing that an exact row schema should not be self-identifying; convenience is not grounds for reversion.

## 2026-12-11 — adversarial-suite prefreeze instrument scan — strict-envelope cause collision disclosed

- Decision: before implementation or any artifact byte, add a deterministic oracle-output contract scan to the adversarial input-label artifact contract. The scan is instrument validation, not a result. It must disclose that the constructed unknown-document case exposes `document:library_card` while `strict-envelope-v1` admits document causes only from its closed acceptable-document vocabulary. The scorer must not repair the oracle, drop the case, treat that serialization as valid model output, or describe the privileged oracle serialization as fully valid under v1. Any schema widening requires a separately governed strict-envelope version decision; this entry does not implement one.
- Rationale: the collision was discovered while writing prefreeze fixture machinery before any outcome existed. Recording it now prevents a false ceiling, silent case exclusion, or outcome-directed schema repair later.
- Evidence: `docs/ADVERSARIAL-PREFREEZE.md`; no adversarial artifact, prediction row, model output, inference, or outcome exists.
- Scope and reversal clause: this is a pre-implementation instrument-validation correction only. It creates no measurement, oracle amendment, output-contract amendment, external validation, or issue closure. It is reversible only by a later dated entry before affected outcomes exist, showing that the collision description is factually wrong; inconvenience or a lowered ceiling is not grounds for reversion.

## 2026-12-11 — adversarial-suite prefreeze governance clarification — noninferential machinery grid

- Decision: clarify before any adversarial-suite prediction row, model outcome, or issue closure that the prefreeze scoring machinery registration is noninferential machinery, not a measurement protocol with a confirmatory hypothesis. Its fixed replay grid is every accepted constructed case in the input-label artifact crossed with `linked`, `wrong_case`, and `blank_input` for exactly one declared channel and arm; at implementation validation time this is 142 cases and 426 rows per complete structured-text arm grid. Because no population sampling, confirmatory contrast, decision rule, or hypothesis is registered, power arithmetic and a multiplicity correction are not applicable. Rates are fixed-suite descriptive quantities under the contract. This clarification does not exempt any future inferential measurement registration from the sample-size/power gate.
- Rationale: the existing registration gate used the word “protocol” in a title as a proxy for inferential measurement registrations. The adversarial entry uses that word in “protocol before outcomes” while expressly creating no measurement claim; the gate therefore needed a narrow explicit noninferential-machinery branch rather than either fake power arithmetic or a silent exception.
- Evidence: `docs/ADVERSARIAL-PREFREEZE.md` and `results/adversarial-suite.json` as input-label machinery only. No model inference, adversarial prediction row, replay outcome, external validation, or issue closure exists.
- Scope and reversal clause: this clarification only governs interpretation of the noninferential machinery registration and its test gate. It creates no measurement claim, no model outcome, no external-validity claim, and no closure of issue #18. It is reversible only by a later dated entry before affected outcomes are inspected, showing that the machinery does register an inferential hypothesis or measurement claim; convenience is not grounds for reversion.

## 2026-12-11 — adversarial-suite replay-writer correction — recompute from canonical inputs

- Decision: correct the adversarial prefreeze writer boundary before any adversarial-suite prediction row, replay outcome, or issue closure. Independent verification showed that the first implementation validated a self-assembled replay object and therefore failed to enforce locally knowable complete-grid, input-artifact-digest, and scientific-aggregate invariants. The corrected writer must accept the canonical input-label artifact plus the original stored prediction rows for exactly one arm/channel, validate those rows fail-closed, recompute the classified replay and every aggregate from them, and write only that recomputed product. A hand-shaped replay object is never accepted as the writer's scientific input. If raw completion bytes are required to classify a row, their absence or contradiction fails closed rather than being repaired. The canonical input artifact gains a fixed SHA-256 pin in the checker so coordinated generator/artifact drift cannot pass silently; any future change to the artifact or pin requires its own dated pre-outcome governance entry.
- Rationale: complete-grid cardinality, case membership, artifact digest equality, class counts, exactness counts/rates, family/control slices, numerator/denominator totals, unavailable counts, status, and provenance consistency are all locally checkable scientific invariants. Recomputing them from original rows is stronger than trusting summary fields. This correction does not and cannot prove what an external recorder did; provenance remains a declared machine-checkable chain rather than cryptographic proof of inference.
- Evidence: the independent rejection report at `/home/ubuntu/research-measurements/round92-scientific-wave/habeas-adversarial-prefreeze-verification.md`; no adversarial model row, replay outcome, inference, external validation, or issue closure exists.
- Alternatives rejected: keeping self-assembled replay validation with more aggregate cross-checks; trusting source-row hashes without raw completions; treating unavailable evidence as a writeable complete outcome; and relying only on git history without a fixed artifact digest pin.
- Scope and reversal clause: this is a pre-outcome fail-closed writer correction only. It creates no measurement claim, no model outcome, no seed spend, no external-validity claim, and no closure of issue #18. It is reversible only by a later dated entry before affected outcomes exist, showing that recomputation from canonical inputs plus original rows is impossible or less safe than the rejected writer; inconvenience is not grounds for reversion.

## 2026-12-12 — reproducibility lock freshness and caveat correction

- Decision: make freshness of both `forge/uv.lock` and `model/uv.lock` part of offline validation through `uv lock --check --offline`, and key CI dependency caching on both lockfiles. The immediate model-lock correction only synchronizes committed dependency metadata with current `model/pyproject.toml` and the editable `habeas-forge` metadata; it does not change any resolved package version. Correct the stale comparator-execution wording in `docs/RELATED-WORK.md`, and make the existing adversarial unscored status, historical-model non-reproducibility, legacy-versus-corrected label boundary, and leakage/export caveats prominent regression-tested nonclaims.
- Rationale: the model lock became stale when the `unsloth` requirement moved from the `dev` extra to the `train` extra, while CI cache metadata covered only `forge/uv.lock`. A lock-only correctness repair must not drift unrelated package versions, and reproducibility caveats already required by the evidence must not be silently removed.
- Evidence: `Makefile`, `.github/workflows/ci.yml`, `model/tests/test_repro_ops_docs.py`, the refreshed `model/uv.lock`, and the edited README/benchmark/related-work prose in this lane. Because those prose edits changed cited documentation and CI-file bytes, the deterministic evidence-ceiling map (`results/evidence-matrix.json` and `docs/EVIDENCE-MATRIX.md`) was regenerated by `python -m habeas_model.evidence_matrix --write`; that map is verification metadata, not a measurement outcome. No frozen protocol, scientific result outcome, raw completion, model output, human label, practitioner/legal review, external validation, seed, cloud operation, training, inference, OCR, or measurement is created or altered.
- Scope and reversal clause: this is reproducibility operations and documentation-governance only. It creates no measurement claim, comparator victory, broad KIE ranking, fresh held-out claim, leakage-resistance claim, or closure of any research issue. It is reversible only by a later dated entry showing that offline lock freshness is not part of the repository's validation contract or that a documented caveat is factually wrong; inconvenience or slower validation is not grounds for reversion.

## 2026-12-12 — I9-IMG 2 registration-draft machinery — prefreeze boundary before implementation

- Decision: before `i9_protocol_2.py`, `i9_image_2.py`, seed-4409 bytes, inference records, or measurement outcomes exist, register the machinery semantics in `docs/I9IMG2-PREFREEZE.md` as a draft. The document fixes the fresh seed 4409, n = 240, VLM n = 40, hypotheses H1-H4, power arithmetic, corrected-oracle labeling, wrong/blank controls, Donut and audit record shapes, exact statistical tests, complete-grid refusal, head-to-head admission, and frontier-provider fail-closed boundary. It is registration machinery, not proof of freeze. No owner-authorized signed/annotated tag, tag push, clean post-tag generation custody, seed spend, model/OCR inference, API call, training, measurement, practitioner/legal evidence, or issue closure exists or is claimed.
- Rationale: issue #18's seed-order requirement is meaningful only if the protocol and refusal rules are fixed before outcome bytes. The draft also prevents seed reuse, ambiguous custody, incomplete rows, unavailable rows, missing arms, and provider absence from being silently scored as failures or zeroes.
- Evidence: `docs/I9IMG2-PREFREEZE.md` in this pre-implementation commit. No seed-4409 artifact, model row, outcome, or external evidence exists.
- Alternatives rejected: copying the spent seed-1009 guard without tag ancestry and public-push proof; treating a draft constants module as frozen; generating pages to test convenience; repairing malformed completions; dropping incomplete grids; counting unavailable evidence as failure; and representing absent frontier arms as zero.
- Scope and reversal clause: this is a prefreeze machinery decision only. It creates no measurement claim, no registered freeze proof, no model outcome, no external-validity claim, and no closure of issue #18. It is reversible only by a later dated entry before affected outcomes are inspected, showing that a stated rule is internally inconsistent or fail-open; inconvenience, cost, or disappointment with a future result is not grounds for reversion.

## 2026-12-12 — I9-IMG 2 prefreeze power and model-pin limitation — arithmetic fixed, base revision unresolved

- Decision: fix before implementation the McNemar planning arithmetic recorded in `docs/I9IMG2-PREFREEZE.md`: PASS exact k = 31 of n = 120, point 0.258333 and upper 0.3462 from the committed corrected-analysis input; smallest difference 0.15; worst-case discordance 0.666667; paired-proportion planning n = 230.19, rounded to 231 and then to 240 as a multiple of the registered 40-page VLM slice. Also fix the honest model-pin limitation: Donut uses the exact F-KV 2.0 revision, while base Qwen has no exact revision honestly known in this checkout and therefore any base-auditor measurement must fail closed until owner-governed registration supplies one. This entry does not inspect or create outcomes.
- Evidence: `docs/I9IMG2-PREFREEZE.md`; no implementation, seed-4409 generation, inference, measurement, or owner authorization exists.
- Scope and reversal clause: this is prefreeze arithmetic and pin governance only. It creates no measurement claim, no freeze proof, no model outcome, and no closure of issue #18. It is reversible only by a later dated entry before affected outcomes exist, showing that the arithmetic or pin fact is wrong; convenience is not grounds for reversion.

## 2026-12-12 — I9-IMG 2 freeze-target correction — immutable tagged-tree and admission binding

- Decision: before correction implementation bytes, reject the fail-open admission boundaries found in independent verification of `ffcd4979475fbdb129a022369269efe764d280c1` and register `docs/I9IMG2-FREEZE-TARGET.md` as the exact future freeze-target contract. Generation custody must inspect immutable tagged-tree bytes with replacement refs disabled or rejected; require non-draft registered protocol bytes and governed dependency/governance bytes; refuse draft controlled working-tree bytes or untagged mutable self-description; fail closed on symlink, hardlink, nonregular, permission, and realpath custody ambiguity; require complete-grid SmolVLM/OCR provenance and meta-surface validation; bind head-to-head admission to governed/hash-bound pins, exact scorer/oracle/raw-completion evidence, provider class in governed pins, and deterministic floor derivation from canonical task data. This entry authorizes no generation, inference, measurement, seed spend, tag, push, provider use, or issue closure.
- Rationale: the rejected implementation validated git shape and row order but not the tagged target's scientific bytes; accepted self-described draft status; missed symlinked custody roots; admitted minimal VLM/OCR rows without provenance; and validated self-certified head-to-head pins, scorer-less booleans, renamed frontier kinds, caller-supplied floors, and a discarded `--data` surface. Those are machinery defects correctable before outcomes exist.
- Evidence: `docs/I9IMG2-FREEZE-TARGET.md` in this pre-implementation correction commit and the independent rejection report `/home/ubuntu/research-measurements/round93-scientific-wave/habeas-i9img2-prefreeze-verification.md`. No seed-4409 artifact, model row, OCR row, measurement, owner authorization, pushed tag, or external evidence exists.
- Alternatives rejected: trusting working-tree protocol bytes after finding a tag; treating any annotated ancestor tag as freeze proof; following or silently skipping symlinked scan roots; treating provenance strings as proof of inference; accepting bare correctness booleans; inferring provider class from arm names; printing caller-supplied floors; and retaining a compatibility-only `--data` option.
- Scope and reversal clause: this is pre-outcome machinery governance only. It creates no measurement claim, no freeze proof, no seed-4409 generation, no model/OCR outcome, no external validation, and no closure of issue #18. It is reversible only by a later dated entry before affected outcomes exist, showing that a stated invariant is impossible or less safe than the rejected boundary; inconvenience or future disappointing results are not grounds for reversion.

## 2026-12-12 — I9-IMG 2 correction-schema constants — reader and head-to-head bindings fixed before implementation commit

- Decision: before the correction implementation commit, fix the exact schema and prompt/digest constants that the immediately preceding freeze-target correction intentionally required but did not spell out: recording contract `habeas.i9img2-recording/v2`; SmolVLM logical prompt bytes `<image>\n{question}\n`; OCR row/meta and SmolVLM row schema names; head-to-head input/arm schema names; corrected instance-multiset metric/scorer/version/source digest; deterministic canonical JSON digest rules; and canonical task JSONL input format. These constants are machinery bindings only. They do not assert that any recorder, model, OCR engine, provider, oracle output, raw completion, measurement bundle, or custody proof exists.
- Rationale: requiring “exact” prompt, scorer, package, or pin provenance without fixing the exact bytes or digest rule would leave semantic freedom to post hoc implementation. This entry removes that freedom before the correction implementation commit.
- Evidence: `docs/I9IMG2-FREEZE-TARGET.md` in this pre-implementation correction commit. No seed-4409 generation, inference, OCR, measurement, owner authorization, pushed tag, provider execution, or issue closure exists.
- Scope and reversal clause: this is pre-outcome schema governance only. It creates no measurement claim, freeze proof, model outcome, external validation, or closure of issue #18. It is reversible only by a later dated entry before affected outcomes exist, showing that a fixed constant is internally inconsistent or not the intended frozen scorer/prompt byte surface; inconvenience is not grounds for reversion.

## 2026-12-12 — I9-IMG 2 correction admission tightening — status-only tagged transition and scorer dependency

- Decision: before the correction implementation commit, narrow the freeze-target correction interpretation further: the future tagged `i9_protocol_2.py` bytes may differ from the prefreeze draft only by the single top-level status assignment changing from `prefreeze_draft_not_registered` to `registered`; the tagged tree must also carry the exact governed `forge/src/habeas_forge/score.py` bytes; caller-controlled exceptions cannot admit head-to-head pins or floors; and reader accounting/capture consistency is part of admission. These are local byte/schema checks only, not proof of external honest execution.
- Rationale: equality between a mutable checkout and a tag is insufficient if both may drift together, a scorer digest is ineffective unless the immutable target carries the scorer bytes, and a test seam must not become a production admission bypass. Capture and accounting contradictions are internally inconsistent evidence rather than detail.
- Evidence: `docs/I9IMG2-FREEZE-TARGET.md` as amended before the correction implementation commit. No seed-4409 generation, inference, OCR, measurement, owner authorization, pushed tag, provider execution, or issue closure exists.
- Scope and reversal clause: this is pre-outcome admission governance only. It creates no measurement claim, freeze proof, model outcome, external validation, or closure of issue #18. It is reversible only by a later dated entry before affected outcomes exist, showing that this tightening contradicts the already registered correction contract; inconvenience is not grounds for reversion.

## 2026-12-12 — I9-IMG 2 correction-2 exact canonical data boundary — path custody and byte-exact task JSONL

- Decision: before correction-2 implementation bytes, repair only the two surviving independently verified defects. Canonical head-to-head task-data custody must reject every symlink component in the data-directory path, including parent and ancestor components; dangling, unreadable, unstattable, nonregular, substituted, or realpath-inconsistent components are custody errors. The canonical dataset file itself must be a single-link regular file. Canonical task JSONL is byte-exact input: each record line must be exactly the deterministic legacy `Task` serialization encoded as UTF-8, with no duplicate JSON object keys, no hidden or ignored top-level or nested fields, no whitespace/order/format normalization, no noncanonical bytes, exactly one LF terminator per record, and a terminal LF. Bytes that parse but would be dropped by the model are inadmissible. This entry authorizes no generation, inference, measurement, seed spend, tag, push, provider use, or issue closure.
- Rationale: independent verification of correction 1 showed that a symlinked parent of the canonical data directory was silently followed and that hidden extra task fields were silently discarded while semantic hashes remained unchanged. Because floor bits and oracle/input digests are checker-derived, ambiguous path custody and non-exact input bytes are admission-boundary failures, not cosmetic parsing details.
- Evidence: this pre-implementation decision and `docs/I9IMG2-FREEZE-TARGET.md` as amended in the same governance commit. The surviving defects are recorded in `/home/ubuntu/research-measurements/round93-scientific-wave/habeas-i9img2-correction1-verification.md`. No seed-4409 artifact, model/OCR row, measurement, owner authorization, pushed tag, provider execution, or external evidence exists.
- Alternatives rejected: checking only the leaf directory or file; relying on symlink-following realpath resolution as proof of custody; accepting pydantic's default ignored-extra behavior because semantic hashes are unchanged; merely documenting normalization; and redesigning unrelated admission machinery.
- Scope and reversal clause: this is pre-outcome correction governance only. It creates no measurement claim, freeze proof, model outcome, external validation, owner authorization, or closure of issue #18. It is reversible only by a later dated entry before affected outcomes exist, showing that byte-exact canonical input or component-wise fail-closed custody is impossible or less safe than the rejected boundary; inconvenience is not grounds for reversion.

## 2026-12-12 — issue-14 Part B oracle-review instrument governance — inherited draft quarantined; packet semantics fixed before further implementation

- Decision: the oracle-review sampler/scorer inherited in this checkout is pre-governance draft machinery and creates no evidence. Before any further semantic implementation bytes or sample artifacts in this lane, fix these instrument rules: `REVIEW_SEED` is deterministically derived as the first eight hexadecimal digits of SHA-256 over `habeas-oracle-review/seed/v1`, interpreted as a base-16 integer; it must remain disjoint from development seed 777, spent seed 1009, development seeds 3101–3103, the future issue-18 test seed, and every other seed-shaped use in the tree. The review packet is exactly 110 synthetic forms: 8 previously unselected pool forms containing each of the ten oracle violation types in enum order (80), then the first 20 previously unselected PASS pool forms, then 10 fixed synthetic boundary forms. The generated pool is `make_tasks(REVIEW_SEED, 2000, False, "v2")`; boundary forms are outside the generated type and PASS quotas. No form may satisfy two generated quotas, because selection consumes pool forms in order. Boundary forms may duplicate types with one another and with generated forms. This resolves the issue text's internal arithmetic ambiguity in favor of its additive “Add 10 hand-built boundary forms” instruction; the 100-form wording is superseded only for this instrument draft by the 80+20+10 construction, which still exceeds the stated 97-form power floor. The blank reviewer sheet must contain no oracle labels or answers; because the issue's illustrative `oracle_types` pre-filled column would violate that boundary, independent controlled count/class response columns are required instead. No PNG, page binary, returned sheet, reviewer metadata, or review outcome is committed. Input custody is by deterministic regeneration and byte comparison rather than committed rendered binaries. All input, linkage, page, and blank-sheet bytes must be canonical UTF-8 or deterministic PNG bytes, sha256-manifested, duplicate-safe, and order-checked. Scoring and validation must fail closed on absent, blank, malformed, extra-field, hidden-field, duplicate, symlinked, nonregular, wrong-schema, hash-mismatched, or otherwise custody-ambiguous files. No practitioner is contacted and no human label, agreement, reviewer time, qualification fact, legal validation, or measurement outcome is created or claimed.
- Rationale: issue #14 Part B requires a pre-practitioner instrument, but its sample-size and sheet-column wording is internally inconsistent. Leaving either ambiguity open would allow post hoc artifact design. The repository already carries ungoverned draft instrument bytes; quarantining them and fixing corrections before further edits is the strongest available ordering boundary without rewriting history. Synthetic-only inputs and fail-closed custody prevent the instrument itself from becoming fabricated human evidence or a channel for real personal data.
- Evidence: this pre-implementation governance entry. No new sample artifact, returned sheet, human evidence, practitioner contact, model/OCR inference, measurement, seed spend for a test protocol, or result artifact exists in this lane.
- Alternatives rejected: silently choosing 100 total forms despite the additive boundary instruction; treating 110 as an unprincipled convenience; exposing oracle labels in the blank sheet; committing generated PNG binaries as canonical evidence; accepting symlinked or schema-tolerant inputs; treating same-author second-checker agreement as practitioner validation; and editing the frozen claims/results surfaces.
- Scope and reversal clause: this is pre-practitioner instrument governance only. It does not freeze a practitioner-review sample for collection, does not authorize contacting a reviewer, does not alter `verify()`, stakes outcomes, frozen protocols, results, or claims, and does not close issue #14. It is reversible only by a later dated entry before any reviewer sheet is collected, showing that the arithmetic or custody rule is internally inconsistent or less protective than the rejected alternative; inconvenience is not grounds for reversion.

## 2026-12-12 — issue-14 Part B oracle-review packet v2 governance — superseded draft family; exact rendering and CSV bytes fixed before implementation

- Decision: every oracle-review draft or artifact-family byte produced before this governance commit, including the inherited pre-governance draft and the rejected `habeas.oracle-review-*`/`v1` correction-attempt packet family derived from `habeas-oracle-review/seed/v1`, is permanently quarantined as noncollection machinery and is superseded for any future governed packet. The replacement family is `oracle_review_packet/v2`; its semantics begin only after this governance commit and use schema identifiers `habeas.oracle-review-pages/v2`, `habeas.oracle-review-input/v2`, and `habeas.oracle-review-packet-manifest/v2`. `REVIEW_SEED` for this family is deterministically derived before implementation as the first eight hexadecimal digits of SHA-256 over the exact UTF-8 text `habeas-oracle-review/seed/v2`, interpreted base 16: `1240536016`. It must remain disjoint from development seed 777, spent seed 1009, development seeds 3101–3103, the future issue-18 test seed 4409, the quarantined v1 review seed, and every other seed use in the tree. The v2 family preserves the already governed construction shape: pool `make_tasks(REVIEW_SEED, 2000, False, "v2")` with corrected `verify()`; exactly 110 synthetic forms consisting of 8 previously unselected pool forms containing each of the ten violation types in enum order, then 20 previously unselected PASS pool forms, then the 10 fixed synthetic boundary forms; deterministic presentation shuffle; opaque `R0001`-style IDs; no overlap between generated and boundary task namespaces; and blank response cells. Reviewer pages in v2 must be produced exactly by `habeas_model.i9_image.render(task)`, using the task's own `ocr_noise_level`; `habeas_forge.generate.render_form` and its structured field dump are forbidden as reviewer-page substitutes. Reviewer-facing pages, instructions, and sheets must not expose oracle labels, violation answers, task IDs, internal hashes, citations, or oracle abstractions such as completeness booleans, reverification booleans, or the internal nonstandard category label. Boundary forms retain the fixed construction already governed, with `ocr_noise_level = 0.0` in their task objects; generated forms retain their generated noise levels because `i9_image.render` is the required representation. Canonical CSV in v2 is byte-exact minimal Python `csv` serialization: UTF-8, no BOM, LF line terminators, terminal LF, comma separator, double-quote quote character, quote-minimal escaping, exact logical header and rows, and no extra, hidden, quote-all, quote-none, whitespace-padded, or otherwise nonminimal bytes that merely parse to the same logical table. Validation must compare the complete input bytes with canonical reserialization while retaining exact logical schema validation; noncanonical bytes fail closed. The write-once, exact deterministic regeneration/hash custody, no symlink/hardlink/extra-file admission, no committed PNG binaries, no returned sheet or reviewer outcome artifact, no human labels/agreement/minutes, categorical-only metadata, synthetic-only inputs, and honor-system blinding limits from the prior governance remain in force. No reviewer contact, collection freeze, practitioner evidence, measurement, result artifact, or claim is created.
- Rationale: independent verification rejected the v1 correction because it used the structured field-dump renderer rather than the issue-specified I-9-layout renderer, falsely described that substitution, did not establish governance-before-implementation ordering for the inherited draft, and accepted quote-all CSV despite documenting a noncanonical-byte rejection. Because the inherited draft ordering cannot be retroactively purified, the honest correction is a superseding versioned family whose governance precedes its implementation bytes, not a rewrite of history.
- Evidence: this governance-only commit before any `oracle_review_packet/v2` implementation bytes, and the independent rejection report `/home/ubuntu/research-measurements/round93-scientific-wave/habeas-oracle-review-instrument-verification.md`. No v2 packet, returned sheet, reviewer metadata, reviewer outcome, practitioner contact, human label, agreement, reviewer minutes, model/OCR inference, measurement, or issue closure exists.
- Alternatives rejected: editing or silently repairing the quarantined v1 family in place while pretending the original ordering was valid; narrowing the instrument to a field dump (which would weaken independent review and contradict the issue); pre-filling oracle answers; committing generated PNG binaries; accepting nonminimal CSV bytes as canonical; changing the sample quotas or boundaries in the same correction; and treating deterministic regeneration as reviewer evidence.
- Scope and reversal clause: this is pre-practitioner instrument governance only. It does not freeze a collection packet, authorize reviewer contact, alter `verify()`, frozen protocols, claims, results, or stakes, or close issue #14. It is reversible only by a later dated entry before any v2 reviewer sheet is collected, showing that the exact renderer, seed derivation, or canonical-CSV rule is internally inconsistent or less protective than the rejected alternative; inconvenience is not grounds for reversion.

## 2026-12-12 — adversarial-suite input-byte architecture governance — floor-output packet track stopped

- Decision: under the user's explicit autonomous-session mandate, this is a maintainer/integrator architecture/scope governance decision, not a fabricated separate owner act, not artifact acceptance, not owner approval of generated bytes, not activation, and not practitioner/legal/external authority. The autonomous floor-output packet track is stopped. The rejected floor packet line ending at `a25960887a6b3ea5c33f0d23b57317d9e1518fcb` is terminal negative evidence: there must be no correction or patch loop, no reuse of that commit as a base, and no copying of its writer, checker, registry, dependency manifest, vectors, owner charter, kernel, or expected floor-artifact digest. No withdrawal event is manufactured for a packet family that never activated. The input-byte supplement is not `adversarial-floor/v2`; if ever approved it is a distinct `habeas.adversarial-suite-input-bytes/v1` object. The activation-sealed kernel/registry/importer/mutation-platform expansion is rejected as unjustified now; no v2 kernel, family registry, pinned-byte importer, mutation-vector platform, exact-scoring refactor, prompt-parser refactor, dependency-manifest platform, owner charter, or pre-activation floor writer may start under this entry.

  The exact adjudication-scope answers are:
  1. yes, a small exact structured-text input-byte supplement is worth reviewing as a distinct non-outcome artifact;
  2. no committed deterministic-floor comparator artifact is needed now; future measurements should construct and report comparators under their own registrations;
  3. no `deterministic_floor` evidence role is approved now; that question remains open if a future comparator is ever proposed;
  4. `prompt-text-to-oracle` arm scope remains unresolved/open and is not approved for a comparator artifact;
  5. constant-arm strict-envelope literals remain unresolved/open, and this entry approves no fixture values;
  6. exact integer-tenths output is not required now; the existing scorer/display representation remains unless a future measurement registration explicitly amends it;
  7. if comparator bytes are ever needed, finite materialized data is the default carrier; executable recomputation is not approved;
  8. the trusted-bootstrap, dependency-closure, scientific-refactor, and review burden of executable recomputation is not accepted, and no kernel lane may start under this entry.

  After this governance lands, only a future tiny deletion-first input-byte review lane is authorized. Its exact ownership set is `scripts/adversarial_input_review.py`, `model/tests/test_adversarial_input_review.py`, `governance/adversarial-suite/v1/structured-text-inputs.json`, and `governance/adversarial-suite/v1/input-review.md`, unless a later explicit architecture decision names a different equivalent set. It must start from canonical or an explicitly approved newer base, never the rejected packet commit; touch only that ownership set; create no `results/adversarial-floors.json`; and include no floor writer, results artifact, activation registry, exact-scoring refactor, prompt-parser refactor, custom canonical serialization platform, dependency-manifest platform, or owner charter. One independent rejection terminates that lane; there is no correction-patch loop.

  That future lane must satisfy the adjudicated all-or-nothing checklist rather than treating this paragraph as artifact acceptance: exact UTF-8 JSON emitter profile with sorted keys, two-space indentation, `ensure_ascii=False`, `allow_nan=False`, exactly one terminal LF, and byte-identical regeneration; pinned input artifact SHA-256 `2ac910ff823ac96fc980e84e3fd2a1bd1e0f90dac3906d6b1a3a3bc439dce28e`; exactly 142 cases in pinned input-artifact order with no missing, duplicate, or extra case IDs; strict padded RFC 4648 base64 inputs decoding to strict UTF-8 with matching SHA-256 bindings; wrong-case bytes exactly linked from the artifact-named source case; blank input exactly `b""`; no semantic-label digest used as an input-byte digest; one standard-library-only harness with a closed import whitelist and no `habeas_model`, `habeas_forge`, scorer, parser, oracle, randomness, network, provider, OCR, training, endpoint, or benchmark import; no file-writing mode and stdout-only output; executable mutation probes for payload-byte changes, case reordering, missing/extra/duplicate case IDs, wrong-source substitution, blank substitution, schema/key drift, malformed or noncanonical base64, digest mismatch, duplicate keys, and malformed UTF-8 all failing closed; focused tests first and not represented as full validation; final ordinary validation, privacy, claims, decisions-index, adversarial-input, diff-check, and clean-tree gates; and independent reproduction of artifact/bundle digests, case/order/wrong/blank validation, static isolation, mutation refusal, and byte-identical rendering.

  This entry creates no measurement, model evidence, OCR evidence, training evidence, endpoint evidence, seed spend, outcome, practitioner validation, legal validation, external truth, artifact acceptance, or owner approval of generated bytes. If the later lane is accepted, its supplement establishes mechanical byte/hash consistency only, not semantic correctness.
- Rationale: the implemented packet rejection showed that exact dependency closure, activation state, mutation closure, import purity, and filesystem custody expand into platform machinery. The activation-sealed successor enlarges those surfaces rather than reducing them, while the only independently useful missing object is a tiny exact input-byte supplement. A data-first review object is small enough for meaningful review; a committed floor-output comparator is not presently necessary because future measurements can construct and register their own comparators.
- Evidence: read-only adjudication `/home/ubuntu/research-measurements/round94-implementation-wave1/habeas-floor-successor-adjudication.md`, especially sections 5-7; canonical adversarial input-label artifact digest `2ac910ff823ac96fc980e84e3fd2a1bd1e0f90dac3906d6b1a3a3bc439dce28e`. This is architecture evidence only, not a measurement or outcome.
- Alternatives rejected: reviving or patching the rejected packet; reusing its commit base or bytes; implementing the activation-sealed kernel/registry/importer/mutation platform; treating deletion as a security proof; treating silence, green tests, agent authorship, implementation cost, or elapsed effort as owner approval; starting executable recomputation without explicit acceptance of its trusted-bootstrap, dependency-closure, scientific-refactor, and review burden; and treating this architecture decision as later artifact-specific acceptance.
- Scope and reversal clause: this is architecture governance only. It creates no supplement, no comparator, no floor artifact, no measurement claim, no model outcome, no seed spend, no freeze proof, no practitioner/legal/external validation, and no owner approval of generated bytes. It is reversible only by a later dated entry before any supplement or comparator bytes are created, showing that a stated scope rule is internally inconsistent or less protective than the rejected alternative; inconvenience, cost, or disappointment is not grounds for reversion.

## 2026-12-13 — OCF-1 oracle construct and comparator-floor governance — protocol frozen before outcomes

- Decision: under the user's standing delegated autonomous-integrator instruction, and within the bounded adjudication at `/home/ubuntu/research-measurements/round94-implementation-wave1/habeas-post-privacy-priority-adjudication.md` lines 64-232, exactly one narrowed OCF-1 lane is opened. This is transparently delegated lane-scope authority only. It is not direct owner review of generated bytes, owner scientific approval, legal or practitioner authority, artifact acceptance, execution authorization beyond the later bounded deterministic local implementation stage, merge acceptance, publication approval, or external validation.

  The governance-first ordering is binding: this G0 registration commit may contain only this append-only entry, the generated decisions-index update and its minimal `DECIDED` mapping, and the final frozen protocol module `model/src/habeas_model/oracle_construct_floor_protocol.py`. It must contain no `CONTRACTS.md` edit, study writer, test, result artifact, claims/evidence-matrix/README/BENCHMARK/RED-TEAM/Makefile change, or unrelated edit. The canonical base is exactly `435987f95f686164438453853a0a8f8894284013`.

  The sole measurement input is `results/adversarial-suite.json`, SHA-256 `2ac910ff823ac96fc980e84e3fd2a1bd1e0f90dac3906d6b1a3a3bc439dce28e`, schema `habeas.adversarial-suite/v1`, 142 constructed cases. The input artifact remains byte-identical and semantically untouched. Exactly six deterministic comparator arms are registered: `always_pass`, `always_flag_empty`, `never_parses`, `flag_every_type`, `prompt_text_to_oracle`, and `oracle_copy`. The complete grid is exactly 142 cases × 3 conditions (`linked`, `wrong_case`, `blank_input`) × 6 arms = 2556 cells. Missing, extra, duplicate, reordered, unavailable, wrong-digest, or malformed cells are structural refusals, never zeroes or silently dropped rows. Exactly one output object is registered: `results/oracle-construct-floor-study.json`, schema `habeas.oracle-construct-floor-study/v1`, status `deterministic_comparator_measurement_not_model_evidence`.

  The protocol module is final before the first artifact byte. Its exact committed bytes have SHA-256 `2ab92c8649926660e5ebc8a082d0adb84d0b78c2130ee22e97112970828c1619`. It pins the base, input, channel, grid and row order, arm roles, raw-output construction and digest rules, strict/contract scorer roles, integer weight-tenths, category mutation and probe rules, exact fixed contrasts, substantive expectation names, closed artifact key sets, explicit nullability, serialization profile, refusal conditions, absences, and nonclaims. If any part cannot be implemented exactly without hidden reconstruction or post-outcome protocol editing, the lane stops rather than approximating.

  The evidence requiring the later fixed-contract scope correction is explicit in canonical bytes: `CONTRACTS.md:68` still names the taxonomy row “Attestation category inconsistent with documents”; `CONTRACTS.md:210-213` admits that the implementation does not perform that comparison and only checks controlled-category membership; canonical `forge/src/habeas_forge/verify.py:209-217` implements exactly the controlled-vocabulary membership check. The later narrow correction must retain the legacy wire token `CATEGORY_MISMATCH` for compatibility while making its active meaning exactly “attestation category value outside the controlled synthetic category set”; remove active document-consistency language from the taxonomy row and §3 category bullet; make attestation/category-document consistency explicitly out of scope pending independent qualified domain review; describe controlled-vocabulary failure as a synthetic-benchmark/data-quality convention rather than a validated legal violation in a real packet; and leave severity, weight, wire token, oracle behavior, scorer behavior, parser behavior, historical labels, output compatibility, and unrelated contract text unchanged. This is not implementation of the missing legal rule and not a legal judgment.

  The maximum ownership ceiling for the complete lane is exactly: `CONTRACTS.md`; `Makefile`; generated marked blocks only in `README.md` and `docs/BENCHMARK.md`; `docs/DECISIONS.md` append-only entry plus generated index block; generated-only `docs/EVIDENCE-MATRIX.md` and `results/evidence-matrix.json`; only affected rows in `docs/RED-TEAM.md`; `model/src/habeas_model/claims_rows.py`; generated-index mechanism-only `model/src/habeas_model/decisions_index.py`; `model/src/habeas_model/evidence_matrix.py`; `model/src/habeas_model/oracle_construct_floor_protocol.py`; `model/src/habeas_model/oracle_construct_floor_study.py`; `model/tests/test_oracle_construct_floor_study.py`; and `results/oracle-construct-floor-study.json`. `forge` oracle/scorer/parser/generator/adversarial modules, existing frozen protocols, capture/replay modules, the input artifact, existing results, privacy surfaces, seeds, cloud/OCR/training/endpoint/provider files, terminal Fragment M/broad-G0/floor-packet/privacy objects, publication surfaces, and all other paths are barred.

  OCF-1 is terminal and authorized once in this exact shape. One independent adversarial rejection terminates it; there is no correction loop, renamed successor, expanded oracle-rule implementation, generalized floor platform, capture/replay contract, or reuse of terminal object families. No new inference, OCR, training, recording, FUNSD acquisition, network acquisition, endpoint use, cloud use, GPU use, model download, seed spend, tag/ref creation, push, release, publication, external validation, legal evidence, practitioner evidence, real-person data, or real-form evidence is authorized or created.

  **Sample size.** The measurement universe is the fixed constructed input artifact `results/adversarial-suite.json`: exactly 142 committed cases, crossed with 3 fixed conditions and 6 fixed comparator arms for exactly 2556 cells. This is not population sampling and licenses no population inference; power arithmetic is not applicable to the fixed-suite descriptive measurement. The multiplicity family is closed before outcomes at exactly the three registered contrasts, and the registered substantive expectations are correctness gates rather than inferential hypotheses.
- Rationale: the fixed contract currently describes an active category/document comparison that the implementation has never enforced, while the committed adversarial instrument remains unscored and lacks explicit cheap-floor context. A governance-first deterministic comparator/construct study can correct the scope mismatch and produce internally checkable instrument evidence without fabricating unavailable external evidence. The privileged `prompt_text_to_oracle` arm is a structured-text leakage ceiling, and `oracle_copy` is a strict-envelope/scorer diagnostic; neither is capability evidence.
- Evidence: the controlling adjudication cited above; canonical base `435987f95f686164438453853a0a8f8894284013`; the pinned input artifact hash `2ac910ff823ac96fc980e84e3fd2a1bd1e0f90dac3906d6b1a3a3bc439dce28e`; canonical `CONTRACTS.md` and `verify.py` facts quoted in this entry; and the pre-outcome frozen protocol bytes hash `2ab92c8649926660e5ebc8a082d0adb84d0b78c2130ee22e97112970828c1619`. No study artifact, outcome byte, model outcome, human label, practitioner review, legal review, external validation, or measurement claim exists in this G0 commit.
- Alternatives rejected: implementing category/document consistency from self-authored intuition; treating a model or GPU as a source of legal authority; silently leaving the contract untruth in place; reopening or reusing terminal privacy, Fragment M, broad-G0, capture/replay, or floor-packet families; constructing a generalized comparator platform; adding contrast families after output inspection; using population inference for a constructed suite; and proceeding without complete pre-outcome protocol closure.
- Scope and reversal clause: this is governance-only protocol registration. It creates no measurement result, artifact acceptance, owner approval of generated bytes, legal or practitioner validation, real-I-9 oracle validity, model evidence, deployment value, privacy decision, publication, release, external adoption, or issue closure. It is reversible only by a later dated entry written before any affected outcome bytes exist, showing that a pinned rule is internally inconsistent or less protective than the rejected alternative; inconvenience, implementation cost, or disappointment with a future result is never grounds for reversion.

## 2026-12-18 — I9-IMG 2 freeze — owner authorization, status-only transition, tag and push

- Decision: the owner authorized, in an interactive session on 2026-12-18, the freeze of I9-IMG 2 exactly as drafted: the commit carrying this entry, an annotated `i9img2-protocol` tag on it, the push of both to `origin`, and one `--spend-test-seed` generation of seed 4409 from a later commit. The only byte change to `model/src/habeas_model/i9_protocol_2.py` is the status assignment, as `docs/I9IMG2-FREEZE-TARGET.md` requires. No constant, hypothesis, prompt or record path of the draft changes.
- What stays unresolved: `BASE_REVISION` is still `None`, because the freeze contract allows no other byte change. The base-auditor arm therefore stays fail-closed and H4 will be reported as not evaluated. `Qwen/Qwen3.8-27B` exists on the Hub today; pinning it would need a new protocol, which this entry does not create.
- Who did the work: the commit, tag, push, generation and recording steps are run by a coding agent in the owner's session, under the owner's git identity, on that authorization. The owner did not hand-write the code. A reader should weigh the custody checks accordingly: they prove byte and ordering facts, not who typed.
- Evidence: this commit; the tag object and its `origin` copy once pushed; `model/tests/test_i9_image_2.py`.
- Scope and reversal clause: this is a freeze, not a measurement. It is reversible only by a later dated entry written before seed 4409 exists; after the seed is spent it is not reversible.

## 2026-12-18 — I9-IMG 2R — multi-reader addendum, registered before seed 4409

- Decision: register, in the freeze commit, a reader addendum on the same 240 pages: `model/src/habeas_model/i9_protocol_2r.py` and `docs/I9IMG2R.md`. Five open vision-language models (SmolVLM-500M, SmolVLM2-2.2B, Qwen2.5-VL-7B, Qwen3-VL-8B, InternVL3.5-8B, each at a pinned Hub revision) answer the 24 frozen questions on every page; `verify()` turns each reader's answers into an audit; both are scored on the same page. Each reader is also asked the text-field questions with one added sentence allowing the answer `EMPTY`, asked for a direct audit of every page, and shown a wrong page (first 40 pages) and a blank page. Predictions RA, RB, RC, RE and RF form one Holm family of 25 tests; T1, T2, RD and the lenient reading are descriptive.
- Why: I9-IMG 2 as drafted has one document model and a 40-page slice of one small model. The question the next write-up asks is whether field-reading accuracy tells you whether the derived audit is right, and that needs several readers scored both ways on the same pages.
- What the author had seen when writing the predictions: the spent seed-1009 result (SmolVLM-500M: derived audit 0 of 40 exact), and a rehearsal on development seed 3102 with 4 pages per reader, run on 2026-12-18. In the rehearsal, under the frozen prompt, the three 8B-class readers matched 98% of filled boxes and 30% to 44% of empty boxes, and no reader's derived audit was exact on any page. With the abstain sentence the three 8B-class readers were exact on 2, 3 and 4 of 4 pages and the two small readers on none. The predictions are therefore informed guesses, not blind ones, and four pages per reader is far too few to trust the size of any of this. The abstain prompt and the lenient reading were added because of the rehearsal; their wording was fixed before any seed-4409 byte.
- What it does not change: no I9-IMG 2 constant, hypothesis, record path or scorer. Addendum records use their own file names and are not read by the I9-IMG 2 study.
- Evidence: `model/src/habeas_model/i9_protocol_2r.py`, `model/src/habeas_model/i9_image_2r.py`, `docs/I9IMG2R.md`, `model/tests/test_i9_image_2r.py`. No seed-4409 artifact exists at this commit.
- Scope and reversal clause: registration only; no outcome. A change after the tag is a new dated entry, never an edit.

## 2026-12-18 — I9-IMG 2 recording path — runner, admission and environment, written before seed 4409

- Decision: the draft left inference "outside this lane". The recording path is fixed in the freeze commit: `cloud/i9img2_infer.py` (a runner that sees page bytes, page hashes, questions and model pins, and no label), `cloud/modal_i9img2.py` (one L40S GPU, package versions pinned in the file), and `model/src/habeas_model/i9img2_recorder.py` (bundle export, OCR recording, and admission of raw capture into the registered row files, refusing on any missing cell). Decoding is greedy; text fields get 24 new tokens and the direct audit 768. SmolVLM-500M runs in float32, the other readers in bfloat16; questions about one page are batched 12 at a time and audits 8 pages at a time.
- Two rules fixed here because the rehearsal showed they were needed: a Donut answer that parses to something other than a string is an empty prediction; and the loaded model snapshot must be the pinned commit or the runner stops.
- Known difference from seed 1009: SmolVLM-500M was recorded there on CPU with transformers 4.49, one question at a time. Here it runs on a GPU with transformers 5.27.1 and batched questions. Rows are not expected to be byte-identical across the two studies, and no claim compares them cell by cell.
- Evidence: the three files above and the rehearsal run on development seed 3102. No seed-4409 artifact exists at this commit.
- Scope and reversal clause: recording machinery only. The checks prove schema, hash and ordering facts about the records; they cannot prove that a remote GPU ran what its metadata says.

## 2026-12-18 — I9-IMG 2 freeze proof — tag object, target and push

- Decision: record the freeze facts before the seed is generated. Annotated tag `i9img2-protocol` is object `90c277c8e08d6a959703ecb0caec1e21d682afa3`, targeting commit `375f574426b244806f88df710d5d3a642b74b9fa`. `git ls-remote origin` showed the same tag object and target at 2026-12-18T22:08:17Z, after `main` was pushed at that commit. This entry's commit is the first descendant of the tag; generation runs from it.
- Evidence: `git ls-remote origin refs/tags/i9img2-protocol`; `git cat-file -p i9img2-protocol`.
- Scope and reversal clause: a record of custody facts only. The push time is the session's clock reading, not a GitHub server timestamp.

## 2026-12-19 — I9-IMG 2 and I9-IMG 2R — recorded, admitted and computed; what deviated

- Decision: publish the two study artifacts as computed, `results/i9-image-2-study.json` and `results/i9-image-2r-study.json`, with the generated claims rows that read them. No row was scored and no study was run until every registered arm had been admitted. The analysis modules and the runner (`cloud/i9img2_infer.py`, `model/src/habeas_model/i9_image_2.py`, `model/src/habeas_model/i9_image_2r.py`, both protocol files) are byte-identical to the tagged commit.
- Outcome in words; the artifacts hold the figures. I9-IMG 2: H1 missed, H2 and H3 met, H4 not evaluated. I9-IMG 2R: most of the registered family was met. The misses are the PASS-floor prediction for Qwen3-VL-8B, whose derived audit under the frozen question came out above the PASS floor, and the abstain-sentence prediction for the two small readers, which the sentence did not move. Both misses are reported in the claims qualifiers and the paper draft, not dropped.
- Deviation 1, interrupted recording. The first launch passed the page bundle from the launching machine and waited on it. That machine lost its connection: three arms never started and two were cancelled part-way; SmolVLM2-2.2B finished. The remaining arms were restarted on 2026-12-19 through a new entry point in `cloud/modal_i9img2.py` that reads the same bundle from the run's storage volume and does not depend on the launching machine. The runner resumes by page and question, so cells captured before the cancellation were kept and not asked again. Decoding is greedy, so a re-asked cell would give the same text; no cell was recorded twice. The wrapper changed after the seed was spent; the runner, pins, prompts, batch sizes and GPU type did not.
- Deviation 2, working directory. `seed_file_ancestry_errors` resolves the seed file from the repository root, so `admit` and both `study` commands were run from the root with `--results results`. From `model/` they refuse with a custody error. The custody code was not changed.
- Not a deviation but worth stating: the I9-IMG 2 artifact reports its replay status as reader-only, because no auditor arm has a pinned revision. Every record was captured on a rented GPU whose metadata the checks cannot verify.
- Who did the work: a coding agent in the owner's session, as for the freeze.
- Evidence: the two study artifacts; the admitted rows and `*.meta.json` files under `results/i9-image/` with prefix `v2-seed4409-n240`; `git diff i9img2-protocol HEAD -- cloud model/src`.
- Scope and reversal clause: one seed, one synthetic generator, five open readers, one added sentence. A re-analysis is a new dated entry; these artifacts are not edited.

## 2026-12-19 — I9-IMG 2R field-route breakdown — post-hoc, exploratory

- Decision: add `model/src/habeas_model/i9_image_2r_breakdown.py` and its artifact `results/i9-image-2r-breakdown.json`. It replays the admitted reader records with part of the reading replaced by the truth (empty text boxes, the four marks, both, filled text boxes), counts per field how often an empty box was answered with content and what the content was, and sorts wrong audits by whether they raise or miss violations.
- Why: the registered tables show that empty boxes are where the three larger readers fail and do not explain why readers with similar empty-box scores have different audits. The paper draft said so; this fills that gap.
- What it is not: registered. It was designed after both study artifacts had been computed and read. No hypothesis is tested, no claims row cites it, and the registered artifacts are unchanged. The replays are counterfactual arithmetic: a model that read empty boxes correctly might also behave differently elsewhere.
- Evidence: the artifact; `make i9-image-2-replay` recomputes it byte-for-byte; section 3.5 and Figure 3 of `docs/paper/paper.md`.
- Scope and reversal clause: description of one seed's records. A different breakdown is a new dated entry.

## 2026-12-19 — I9-IMG 2R breakdown revised — tolerant reading and absent-value replays, post-hoc

- Decision: extend `model/src/habeas_model/i9_image_2r_breakdown.py` and recompute `results/i9-image-2r-breakdown.json`. Every count is now given under two readings: the registered strict reader, and a tolerant reading (`model/src/habeas_model/i9_tolerant.py`) that treats an answer saying only that the box is empty as empty and reads a yes/no out of a sentence. Added: field precision, recall and F1 over text boxes; for each mark question, how often a reader answered as marked when no box was marked; two replays that correct absent values (empty boxes and unmarked marks) or present values.
- Why: an independent review of the paper draft found that the first breakdown counted "(Blank)" and "N/A" as content in an empty box, and that the draft's statements built on it were partly a scoring effect. The review was right. Statements withdrawn from the draft: that filled-box errors never decide an audit, that more than half of the wrong empty-box answers copy another value, and that Qwen2.5-VL-7B is held back by reading marks (under the strict reader it is held back by answering in a sentence; under the tolerant reading it answers yes or no where neither box is marked).
- Also recorded here: the 2026-12-18 registration entry speaks of "a rehearsal" on development seed 3102; the frozen protocol and `docs/I9IMG2R.md` say two 4-page rehearsals. Two is correct. The earlier entry is left as written.
- What it is not: registered. The tolerant reading was written after the seed-4409 results were read. It is registered only for I9-IMG 3, on a fresh seed.
- Evidence: the artifact; `make i9-image-2-replay`.
- Scope and reversal clause: description of one seed's records. The registered artifacts are unchanged.

## 2026-12-19 — I9-IMG 3 — second layout, scan-like pages, wording and size, registered before seed 5521

- Decision: register `model/src/habeas_model/i9_protocol_3.py` at annotated tag `i9img3-protocol`. Seed 5521, 120 forms, three page sets (layout A, a new layout B, layout B scan-like), four pinned readers (the three larger readers of I9-IMG 2R and Qwen3-VL-32B), two conditions (plain, empty), three wordings of the text-field question. The primary reading is the tolerant one; the strict reading is reported beside it. One Holm family of 24 two-sided paired tests with predicted signs. `docs/I9IMG3.md` states the design in words.
- Frozen with the protocol: `i9_tolerant.py`, `i9_image_3.py`, `i9img3_recorder.py`, `forge/src/habeas_forge/i9_layout_b.py` and the unchanged runner `cloud/i9img2_infer.py`. `cloud/modal_i9img2.py` gains entry points that run several stored jobs for one reader; it is a wrapper and is not frozen.
- What the author had seen when writing the predictions: every seed-4409 result, the post-hoc breakdown, and one 4-page rehearsal of this pipeline on development seed 3103 with all four readers. The predictions are informed by them. On the rehearsal the sentence raised the audit for every reader, the 32B reader got all four audits right with the sentence, and template A read no layout-B page correctly.
- Custody: the generate command refuses unless the tag is annotated, is on origin with the local tag object, HEAD descends from it, the frozen files equal the tag, the tree is clean and no seed artifact exists. Admission and the study refuse unless the commit that added the task file descends from the tag.
- Who did the work: a coding agent in the owner's session, with the owner's approval to push the freeze.
- Evidence: the files above; `model/tests/test_i9_image_3.py`. No seed-5521 byte exists at this commit.
- Scope and reversal clause: registration only. Layout B and the scan-like degradation come from the same generator and author as layout A; neither is a real scan. Any change after the tag is a new dated entry.

## 2026-12-19 — I9-IMG 3 freeze proof — tag object, target and push

- Decision: record the freeze facts before the seed is generated. Annotated tag `i9img3-protocol` is object `15940135dd35d6d9f5da11eab5df163e90d01465`, targeting commit `5e5df337a937a48f120c0d705e7a36a4d4ee9048`. `git ls-remote origin` showed the same tag object and target, and `main` at that commit, at 2026-12-19T17:56:49Z. This entry's commit is the first descendant of the tag; generation runs from a descendant.
- Evidence: `git ls-remote origin refs/tags/i9img3-protocol`; `git cat-file -p i9img3-protocol`.
- Scope and reversal clause: a record of custody facts only. The push time is the session's clock reading, not a GitHub server timestamp.

## 2026-12-20 — I9-IMG 3 recorded, admitted and computed — results and what deviated

- Decision: admit the seed-5521 records and commit `results/i9-image-3-study.json`. The study reports 17 of 24 registered predictions met. Met: the sentence effect on layout B for all four readers (G1) and on the mean over three wordings (G7); every reader with the sentence above template A on layout B (G4); the 32B reader above the 8B reader of its family without the sentence (G6); the absent-value replay above the present-value replay for all four readers (G8); template B above InternVL3.5-8B with the sentence (G5, one of four). Missed: scan-like pages did not lower any of the three smaller readers' audits with the sentence (G3, three); template B was not separable from Qwen2.5-VL-7B, Qwen3-VL-8B or Qwen3-VL-32B with the sentence (G5, three); 32B minus 8B with the sentence (G6, one).
- Not predicted and reported as description only: without the sentence the smaller readers score lower on layout A than on layout B, and higher on scan-like pages than on clean ones. No explanation is tested.
- What deviated from a clean run: (1) the first upload of the label-free bundle to the volume hung and was redone in four parts; the bundle bytes are bound by the job hashes. (2) Recording was spawned as eleven detached runs on 2026-12-19; all stopped after roughly 100 minutes with cells incomplete and no error in the logs I could retrieve. The cause is not known. On 2026-12-20 ten runs were spawned for the unfinished cells only; the frozen runner resumes a cell from its stored rows, so each row was written once by the pinned model and prompt. A row's place in the first or second session is not recorded in the row. (3) The strict reading of the 32B reader without the sentence is exact on no page because it answers "Neither." and "[blank]", which the strict reader cannot parse; the registered primary reading is the tolerant one.
- Tolerant-reader history, for the record: its patterns were tightened once ("No entry required" had been read as empty) and broadened once (`The field "X" is blank.`) on first-study records and the development rehearsal, before the tag. Nothing in it changed after the tag.
- Who did the work: a coding agent in the owner's session, on the owner's personal Modal workspace.
- Evidence: `results/i9-image-3/`, `results/i9-image-3-study.json`; `make i9-image-3-replay` recomputes the study byte-for-byte and checks the paper blocks; section 4 of `docs/paper/paper.md`.
- Scope and reversal clause: one seed, one generator, synthetic pages, four open readers. The checks bind rows to page hashes, prompts and revisions and cannot prove what a rented GPU ran.

## 2026-12-20 — Post-hoc attribution and scorer sensitivity for both image studies, after a second review

- Decision: add `model/src/habeas_model/i9_attribution.py` and its artifact `results/i9-attribution.json`, and restructure `docs/paper/paper.md` around what they show. The analysis, under the tolerant reading and without a sentence about empty boxes: (1) replays the audit with the absent values of one field group corrected at a time; (2) counts how many empty boxes are matched only because the answer repeats a printed label, and how many empty expiration boxes are charged as content for an "N/A"-style answer, and replays the audit under the opposite convention for each; (3) splits marks matched into marks the rules always read and the E-Verify and copies lines; (4) reruns the binary tests of the I9-IMG 3 family as exact McNemar tests with Holm.
- Why: a second independent review of the paper (scored after commit `37875a4`) found that the draft's claim was broader than its data. It was right. What the artifact shows: document titles in unused List columns, the citizenship mark, the employee signature date and the reverification title account for every audit that correcting all absent values restores; expiration dates, the work-until date, additional information, and the E-Verify and copies lines restore none. Counting a label echo as content would take the no-sentence audits of Qwen3-VL-8B and InternVL3.5-8B to near zero, so those levels depend on a registered scorer rule; with the sentence there are no label echoes. Reading expiration abstentions as empty changes no audit. McNemar agrees with the registered sign-flip verdict on every binary test.
- Correction to the earlier 2026-12-20 entry: it says the 32B reader's strict score is near zero because the strict reader cannot parse "Neither." and "[blank]". The strict reader does parse "Neither." The causes are answers in brackets ("[blank]", "[Empty]"), sentences saying the field is blank, and marked boxes given inside a sentence. The earlier entry is left as written.
- Also changed: prediction tallies in the paper's generated summaries now count control tests apart (RA and RC in the first family, G4 and G8 in the second); the direct-audit counts left the abstract; secondary first-study material moved to appendices; figure files were renamed to match their numbers in the paper (`fig1-page-sets`, `fig2-fields-vs-audit`, `fig3-registered-tests`, `fig4-where-audit-errors-come-from`, `fig5-second-study`), so earlier entries that name `fig1-fields-vs-audit`, `fig2-registered-tests`, `fig3-where-audit-errors-come-from` or `fig4-three-page-sets` refer to the old names.
- What it is not: registered. It was written after both studies were read, in response to a review. No claims row cites it. The replays are counterfactual arithmetic.
- Not done from that review, and why: real printed-and-scanned pages, a practitioner's review of the oracle, and commercial or frontier models need the owner's hands, a second person, or a paid API outside the compute approved for this round.
- Evidence: the artifact; `make i9-image-3-replay` recomputes it byte-for-byte; section 3.3 of the paper; `docs/RETRACTIONS.md`.
- Scope and reversal clause: description of two seeds' records under one reading. The registered artifacts are unchanged.

## 2026-12-20 — Paper corrections after a third review: label-echo count, abstract, length, statements

- Decision: correct `model/src/habeas_model/i9_attribution.py` so the label-echo count includes expiration boxes, regenerate `results/i9-attribution.json`, and revise `docs/paper/paper.md`: a generated abstract of about 250 words (`abstract1`, `abstract3` blocks), the earlier summary blocks moved to the heads of sections 3 and 4, the second study's field, wording, template and size detail moved to Appendix G, the dataset and metric part of related work moved to Appendix H, the marks split moved to Appendix C, the draft preamble removed, and a section 9 with statements on AI tools, data and ethics, and licences. `CITATION.cff` added.
- Why: a third review (read-only, a separate model instance, on commit `6b7a3da`) found that the sensitivity table left label echoes on expiration boxes out of the "of which label echoes" and "matched if an echo were content" columns, although the reader counts those as empty boxes by the same rule. The line that excluded them was mine and the table's caption did not state the exclusion. The audit columns do not change with the correction; the two field-count columns do, for Qwen3-VL-8B and InternVL3.5-8B on both seeds. The review also found prose the tables contradict (listed in `docs/RETRACTIONS.md`), that the label-echo convention was missing from the abstract and the limits, that the paper was about twice workshop length, and that the paper did not say an AI coding agent did the work or what its "independent reviews" were.
- What the paper now says that it did not: three statements depend on the label-echo convention and do not survive the opposite one (Qwen3-VL-8B above the PASS floor under the frozen question; the below, beside, above ordering of the second study without the sentence; the size of the 32B to 8B gap without the sentence). RE is counted as an at-risk test and the text says a reader may count it as a control. The drop in filled-box match for InternVL3.5-8B with the sentence is almost entirely List C expiration boxes printed "N/A" that it answers EMPTY. One surname ending in "Jr." is scored wrong for every reader because normalization strips the period.
- Not done from that review, and why: a whole-form extraction arm with nulls (new registration and compute beyond the approved cap), printed-and-scanned pages, a practitioner's review, and commercial models. Three papers the reviewer saw in search results as possibly closer prior work (arXiv 2604.18803, 2602.07038, 2310.05338) were not read and are not cited. Model licences were not audited. The audit columns were not added beside the second study's main table for the other page sets.
- Evidence: `results/i9-attribution.json`; `make i9-image-3-replay`; `docs/RETRACTIONS.md`.
- Scope and reversal clause: post-hoc artifact and prose only. No registered artifact, protocol or record changed.
