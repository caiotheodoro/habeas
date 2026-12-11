# Habeas — Handoff (fresh-agent bootstrap)

**What this is:** a seeded generator of synthetic Form I-9 packets, a
deterministic rules oracle (`verify()`), scorers, no-model floors, and three
measured studies: the text channel and its leakage (`docs/BENCHMARK.md`
§1 to §1d), field reading on real scans that are not I-9s (F-KV, §1e,
`docs/FUNSD.md`), and readers of an I-9-layout page scored through the
oracle (I9-IMG, §1f, `docs/I9-IMAGE.md`). No fine-tuned model is published
here; the training plan (`docs/TRAINING_PLAN.md`) is design only. Synthetic
I-9 data only; never use real forms. Specs: `README.md`, `CONTRACTS.md`,
`docs/methodology.md`.

## Repo map

```
forge/    habeas_forge: seeded I-9 packet generator + M-274/8 CFR rules
          engine (verifier-as-oracle) + contamination monitor + CLI
model/    habeas_model: dataset_builder.py (forge Task -> SFT chat-format
          JSONL, base64 rendered page per task), benchmark_eval.py
          (Provider adapter protocol + concurrent/checkpointed eval +
          forge-oracle scoring), schema.py = model-output contract +
          parser + SYSTEM_PROMPT
cloud/    Modal app (L4 24GB, QLoRA) + Dockerfile + GCP spot script
eval/     deterministic golden harness notes
docs/     DECISIONS.md, BENCHMARK.md (report template), HANDOFF.md,
          methodology.md
```

## Status update (2026-12-11, F-KV 2.0)

- The corrected registered F-KV 2.0 execution is complete at setup head
  `477ee5ff116a8cb1f42e5842aafd7a2a0c90d23a`. The five fresh record files and
  metadata under `results/funsd-kv2/` are tracked opaque evidence bytes;
  `results/funsd-kv2-study.json` and `results/kie-h2h.json` are the aggregate
  artifacts. Do not print or summarize raw completions as page text.
- The governing reading is the 2026-12-11 result entry in
  `docs/DECISIONS.md`: the primary SmolVLM/OCR and SmolVLM/text-floor
  predictions and the SmolVLM/Donut contrast were met, the Donut/OCR and
  LayoutLMv3/OCR predictions were missed, and the completeness and image
  controls were met. This remains field-reading evidence on public FUNSD
  scans, not Form I-9 evidence; training-exposure caveats are part of the
  result.
- `make fkv2-check` replays the committed rows against the hash-pinned FUNSD
  corpus without torch, a model, or an OCR engine. The train-split pilot under
  `results/funsd-kv2/` remains registration variance evidence only.

## Status update (2026-12-05, I9-IMG)

- Seed 1009 has been spent once on the registered I-9-layout image study.
  `results/i9-image-study.json` and `docs/BENCHMARK.md` §1f are the result;
  `docs/I9-IMAGE.md` is the reading guide. The raw test records are tracked
  under `results/i9-image/` despite the broad `*.jsonl` ignore rule.
- Outcome: the synthetic page is readable by the template-aware OCR
  comparator (legacy coarse exact violation set 0.967 on 120 pages); SmolVLM-500M reads
  filled boxes from the page shown but has legacy coarse exact violation set 0.000 on its
  40 pages, below PASS-on-every-page's 0.250 because it emits false-positive
  violations. All six registered predictions held; several predicted the
  model failure. Do not quote the prediction count as a positive model
  result. Frozen I9-IMG rows are legacy coarse type/severity-set replay;
  the corrected cause-aware instance-multiset analysis is additive in
  `results/i9-image-corrected-analysis.json`. Randomized R0 rows in
  `results/domain-image-study.json` are likewise legacy coarse; the additive
  scorer correction is `results/r0-instance-corrected-analysis.json`.
- `make i9-image-check` re-renders every page, checks sha256, rescores the
  committed OCR tokens and model completions, and calls neither an engine
  nor a model. CI runs it.
- Still not done: a real Form I-9, handwriting or a scan of the USCIS form,
  practitioner labels, a second model or prompt, a fresh test seed.

## Status update (2026-12-03, F-KV)

- `habeas_model.funsd_kv` scores field reading on the public FUNSD scans:
  image and field label in, annotated value as gold. Arms: text-only prior,
  RapidOCR plus a fixed layout rule, SmolVLM-500M, and wrong-page and
  blank-page controls on the model. Protocol and predictions were committed
  before the test split was read (`docs/DECISIONS.md`, "Real scanned
  forms"). Read `docs/FUNSD.md` first: it is not an I-9 result.
- `make funsd-check` fetches the corpus (not committed, sha256-checked),
  rescores the committed predictions and diffs against
  `results/funsd-kv-study.json`. CI runs it.
- Result: all three model records complete, twelve of twelve predictions
  met (`docs/BENCHMARK.md` §1e). The model's margin over the OCR rule is
  thin and rests on a subsample; the result entry in `docs/DECISIONS.md`
  says what is weak in it.
- The prediction files under `results/funsd-kv-*.jsonl` are tracked
  although `*.jsonl` is gitignored; add a new one with `git add -f`.
- At the time of that F-KV entry a model on an I-9 page and a fresh test
  seed were still undone; I9-IMG (2026-12-05, above) has since measured one
  synthetic-layout model arm. Still not done: a rendered USCIS layout and
  practitioner labels.

## Status update (2026-12-01)

Read this block first; the dated sections below are kept as written and are
stale where they disagree with it.

- `make sync validate study bench results-check` runs on Linux from a fresh
  clone (CPython 3.11 pinned in `forge/.python-version`). `make validate`
  runs both suites. CI: `.github/workflows/ci.yml`.
- The 400-task pilot (seed 7) currently yields **293 FLAG**, not the 287
  recorded below (`make study` prints it), and the suites hold far more than
  the 8 tests recorded below.
- No-model floors are committed (`results/floors-golden-seed777.json`,
  `docs/BENCHMARK.md` §1). Prompt text → regex → `verify()` scores 1.000;
  the train-template lookup scores recall 0.862. The published SFT row
  (0.614) is below both and cannot be re-scored from this tree.
- Seed 777 is a development set. See `docs/DECISIONS.md`, 2026-12-01.
- 2026-12-03: the reverification rule was wrong for the domain (it labelled
  citizens) and is fixed; all data and results were regenerated. A
  randomised value domain and an image-only condition scored for one OCR
  engine exist (`docs/BENCHMARK.md` §1d, `results/domain-image-study.json`).
  At that date no language or vision model had run on the image-only
  condition. I9-IMG (2026-12-05, above) is the one such run. Still not done:
  any real form or any review of the oracle by a practitioner.
- Next action that changes what can be claimed (partly done on 2026-12-03,
  see above): remove the field dump from
  the user turn (image-only input), widen the generator's value domains,
  ship that as a versioned v2 benchmark with a fresh test seed, and run an
  OCR-plus-rules baseline beside any model. This supersedes "Next actions"
  item 3 below (the real SFT run it describes as not launched was completed
  on 2026-08-20).

## Status (2026-08-17)

- **P0 scaffold**: complete — README, CONTRACTS, forge (schema, rules-engine
  oracle, generator, score, contamination, cli), model, cloud, docs.
- **P1 oracle**: complete — citations verified against eCFR/govinfo 8 CFR
  274a.2 (CFR-2025-title8-vol1); remote-examination (E-Verify) branch live
  (`REMOTE_EXAM_INVALID`, 8 CFR 274a.2(b)(1)(ix)); OCR-noise augmentation
  live (rendering-layer only, `Task.ocr_noise_level`). See DECISIONS.md.
- **Verified green**: `make validate` (8 tests; every violation type
  reachable, including REMOTE_EXAM_INVALID); 400-task pilot (287 FLAG, 82
  remote-exam packets), split overlap 0, contamination leak-probe ROC clean.
- **P2 golden benchmark**: complete — `data/golden.jsonl` (seed 777, 1000
  tasks, 728 FLAG), zero overlap vs train/val confirmed. Fixed a generator
  entropy bug found in the process (see DECISIONS.md).
- **P3 dataset builder**: scaffolding complete —
  `habeas_model.dataset_builder.build_dataset()` (also a small CLI: `python
  -m habeas_model.dataset_builder build --tasks-file ... --out ...`) turns
  forge Task JSONL into chat-format SFT records (system/user/assistant +
  base64 rendered page); image rendering is seeded from the task signature
  for reproducibility. `habeas_model.benchmark_eval` adds a minimal
  `Provider` adapter protocol, concurrent + JSONL-checkpointed (resumable)
  eval, and scoring via `habeas_forge.score`. `model/tests/` added (6
  tests green) — needed `uv sync --extra dev` in `model/` (heavy deps:
  torch/transformers/trl/peft) and `click`+`numpy` added to
  `model/pyproject.toml`. **Smoke LoRA on Modal not run** — deferred,
  shared gate, specula is the lead repo for that.
- **P4 Stage 0 (smoke-LoRA gate): CLEARED ✓ (2026-08-18)** — a real SFT
  smoke run completed end-to-end on a GCP on-demand L4
  (`habeas-train-0818-0342`, us-east1-b, project
  `<gcp-project-id>`): 5/5 training steps, checkpoint
  written (`adapter_model.safetensors`, 499MB, verified on disk), clean
  exit. Took 10 fixed bugs across 7 live iterations to get there — see
  `docs/DECISIONS.md`'s "SMOKE-LORA GATE CLEARED" entry for the full list
  and each bug's own entry for detail. Instance torn down after
  confirmation (on-demand billing). **Modal was abandoned for this attempt**
  — its local client proved unreliable for long-lived connections in this
  session (unrelated to the training code); `cloud/modal_train.py`/
  `modal_rlvr.py` carry the same code fixes but haven't themselves been
  live-verified on Modal.
- **P4 real-scale GPU fit: CONFIRMED on A100 40GB ✓ (2026-08-18)** — L4
  does not reliably fit the real config (confirmed via a `VALIDATE=true`
  run: step 1/5 succeeded at 21.5/22GB, step 2 OOM'd). A100 40GB
  (`a2-highgpu-1g`) does: `VALIDATE=true GPU_TYPE=nvidia-tesla-a100
  PREEMPTIBLE=true` completed 5/5 steps at a stable ~23.7GB/40GB,
  checkpoint verified. Only **preemptible** A100 quota is approved in
  `<gcp-project-id>` (not on-demand) — real full runs accept
  that preemption risk for now. Also fixed along the way: `gcp_spot.sh`'s
  boot disk was too small (100GB — the model needs 70GB+, filled the disk
  mid-download and looked like network stalls before erroring outright;
  default is now 300GB), and added optional `HF_TOKEN` pass-through.
- **P4 real SFT run: COMPLETE ✓ (2026-08-20)** — full corpus, real epochs,
  A100 preemptible, batch_size=2/grad_accum=4, 400 steps, ran on
  `habeas-train-0818-1622`. Survived one mid-run preemption via the
  checkpoint-resume path (resumed from `checkpoint-360`, not from scratch).
  Final `train_loss≈0.0103`, `train_runtime=9389s`. Adapter pulled to local
  `checkpoints/sft-final/` (986MB, gitignored); instance deleted. See
  DECISIONS.md's "Real SFT run COMPLETE" entry.
- **P4 SFT eval: DONE ✓, definitive full-golden number (2026-08-22)** —
  full 1000-task golden set on `habeas-eval-0821-0943` (A100, deleted
  after, zero preemptions): `parse_rate=1.000, verdict_accuracy=0.931,
  severity_weighted_recall=0.614, false_positives_per_task=0.251,
  citation_exact_match=0.915`. Supersedes the earlier 150-task subsample
  (which tracked closely — confirms the weak point, severity-weighted
  recall, is real and stable, not sample noise). Two live bugs fixed
  getting the eval pipeline working in the first place (`local_provider.py`'s
  `apply_chat_template` call — images must be inline in content blocks,
  not an `images=` kwarg; and `enable_thinking=False` must be passed
  explicitly or Qwen3's template defaults to CoT-prose output). Good
  verdict calibration and near-perfect format compliance; weak
  violation-type precision (61.4%) and below-target citation accuracy
  (91.5% vs README's >95% gate) — see DECISIONS.md for full numbers.
  This is the target RLVR/better-distillation is meant to improve, not a
  sign the SFT run needs redoing. Also tried teacher distillation as an
  alternative lever — **negative result** (quota-limited to 399/1597
  records, worse on every metric, confounded by data-scale mismatch —
  see DECISIONS.md's "Teacher distillation attempted" entry). The only
  adapter is still `checkpoints/sft-final/` (oracle-only); it is not in this
  tree and its row cannot be re-scored (`docs/BENCHMARK.md` §2).

## Next actions

0. **P4 RLVR: BLOCKED (2026-08-20)**. Research-grounded rewrite (GSPO
   sequence-level importance sampling, correct DAPO clip values, GCP-path
   `rlvr_cli.py`) fixed 4 real bugs live (chat-template images kwarg,
   `enable_thinking` default, `loss_type` GSPO-pairing, conversational
   completion shape) — see docs/DECISIONS.md's RLVR entries. Got a smoke
   run to 3/5 steps clean, then hit an intermittent "Image features and
   image tokens do not match" error that survives disabling
   `use_liger_kernel` — looks like TRL's own documented multi-image-batch
   -splitting bug (huggingface/trl#4488). **Confirmed deterministic on a
   full retry** (identical failure, same token counts, same step) — not a
   flaky race, so a third retry isn't worth the GPU spend. Not fixable
   from this repo's side without either a real trl fix/version or trading
   away GSPO's group_size>1 design. **Paused, not abandoned** — next
   session should try the PR #6570 monkeypatch (with real trl source in
   hand, not blind) or a trl version bisect. `checkpoints/sft-final/`
   (the SFT-only adapter, eval numbers above) remains the only
   adapter; HF upload stays deferred until RLVR either lands or is
   deliberately descoped.
0b. **P4 teacher distillation: NEGATIVE RESULT (2026-08-21)**. Built
   `vertex_provider.py` (Gemini via Vertex AI), fixed 2 real bugs
   (prompt's missing closed vocabulary, thread-safety/retry gaps), then
   hit a hard quota wall (`gemini-2.5-flash` has no dedicated per-project
   quota, stuck on a non-adjustable system default — confirmed both via
   `gcloud` and the Console, no self-service fix). Only collected 399/1597
   task records before quota made further collection impractical
   (~150+ hours at sustainable throughput). Retrained SFT on that smaller
   set anyway (`checkpoints/sft-teacher-final/`) — **eval came back worse
   on every metric** than the original oracle-only SFT (verdict_accuracy
   78.0% vs 92.7%, severity_weighted_recall 39.8% vs 61.5%). Confounded by
   ~4x less data/fewer steps, not a clean read on teacher distillation as
   a technique — see docs/DECISIONS.md for full numbers. **Net: no change** —
   `checkpoints/sft-final/` (oracle-only) is still the only adapter. Revisiting needs either a quota increase (support
   ticket) or accepting the smaller-corpus confound as unavoidable.
1. **P1 remainder**: M-274 Handbook chapter numbers (as opposed to 8 CFR
   subsections, all verified) were cross-referenced via search excerpts, not
   a full chapter-by-chapter PDF read — worth a follow-up pass against the
   current M-274 PDF directly if a discrepancy surfaces in practice.
2. **P3 remainder**: wire a real provider (local vLLM/MLX or frontier API)
   behind the `Provider` protocol in `benchmark_eval.py` for actual
   head-to-head runs (current tests use an in-memory test double).
3. **P4 real SFT run**: config confirmed to fit an A100 — the actual full
   run (full corpus, real epochs, `GPU_TYPE=nvidia-tesla-a100
   PREEMPTIBLE=true`, no `--max-steps`/`--smoke`) hasn't been launched
   yet. Preemption risk is real for a run this much longer than the
   11-minute validation pass; `run_sft` has no checkpoint-resume support
   if preempted. Per methodology.md, real training should also use
   teacher-distilled verifier-filtered traces rather than the validation
   run's raw oracle-target data.

## Bootstrap (fresh agent)

```sh
cd <your clone of habeas>
make sync && make validate
cd forge && uv run python -m habeas_forge.cli pilot --seed 7 --n 400 --out data/pilot.jsonl
cd forge && uv run python -m habeas_forge.cli split --pilot data/pilot.jsonl --out-train data/train.jsonl --out-val data/val.jsonl
cd forge && uv run python -m habeas_forge.cli leakprobe --train data/train.jsonl --eval-file data/val.jsonl
```

## Environment (already configured)

- **Modal**: profile `your-modal-profile` (token verified 2026-08-17, $30/mo free
  credit, L4 24GB). Volume `habeas-checkpoints`.
- **gcloud**: active account `you@example.com`, project
  `your-gcp-project`, Compute API enabled. **GPU quota is actually 0
  globally** (`GPUS_ALL_REGIONS` limit 0.0, confirmed 2026-08-17 via
  `gcloud compute project-info describe` — no GPU quota line present at
  all) — the "GPU quota 1000" claimed here previously was wrong/stale.
  `cloud/gcp_spot.sh` cannot actually launch an L4 instance until a quota
  increase is requested and approved (manual GCP process, not scriptable).
- uv + Python ≥3.11; macOS: `make sync` runs `chflags -R nohidden .venv`.

## Parallel repos

specula (food-label compliance — lead), suture (policy-issuance QC), plumb
(AIA pay-app review). Same scaffold/methodology; independently operable.
