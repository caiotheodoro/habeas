#!/usr/bin/env bash
# GCP $300 fallback: GPU training. MODE is REQUIRED (no silent default —
# two separate SMOKE/VALIDATE booleans with defaults caused two real,
# expensive near-misses: a real-run launch attempt silently ran as a
# smoke run twice because SMOKE's own default won whenever the caller
# only set VALIDATE, or set neither. See docs/DECISIONS.md). Set
# MODE=smoke|validate|real:
#   smoke     — cheap tooling-only validation (Stage 0 gate), 8 tasks,
#               224x224 images, max_length=1024.
#   validate  — real config (max_length=4096, full-res images) on a small
#               task count, bounded to a few steps — the way to check
#               real-scale GPU-memory fit BEFORE committing to a full run.
#               The smoke config is deliberately too small to answer that
#               question — confirmed via a live L4 VALIDATE run
#               (2026-08-18, see docs/DECISIONS.md): step 1/5 succeeded at
#               21.5/22GB, step 2 OOM'd — an L4 does NOT reliably fit the
#               real config even with use_liger_kernel=True. That's why
#               GPU_TYPE exists below.
#   real      — full corpus, real epochs, no step bound.
# GPU_TYPE=nvidia-l4 (default) or nvidia-tesla-a100 — L4 confirmed
# insufficient for the real config (see above); A100 40GB is the current
# real-training target.
# PREEMPTIBLE=false (default) uses an on-demand instance — spot L4 capacity
# in this project has been unreliable (stockouts across most zones, and one
# spot instance got preempted mid-boot). For A100, only PREEMPTIBLE_
# NVIDIA_A100_GPUS quota was approved (not on-demand) as of 2026-08-18 —
# PREEMPTIBLE=true is currently required for GPU_TYPE=nvidia-tesla-a100,
# accepting the preemption risk since it's the only quota available.
# GCP_BOOT_DISK_SIZE=300GB (default): the DLVM image's own minimum is
# 100GB, and the model alone needs 70GB+ just for weights during download
# — a 100GB disk filled up mid-download ("No space left on device"),
# which manifested first as repeated network-looking stalls (writes
# blocking when the disk is nearly full) before finally erroring outright.
# Found via an actual A100 VALIDATE run, see docs/DECISIONS.md.
set -euo pipefail
PROJECT=${GCP_PROJECT:?set GCP_PROJECT}
ZONE=${GCP_ZONE:-us-central1-a}
# GPU_TYPE=nvidia-l4 (default) or nvidia-tesla-a100. MACHINE defaults are
# tied to GPU_TYPE — only override MACHINE directly for a non-standard
# core/memory count on the same accelerator family.
GPU_TYPE=${GPU_TYPE:-nvidia-l4}
if [ "$GPU_TYPE" = "nvidia-tesla-a100" ]; then
  MACHINE=${GCP_MACHINE:-a2-highgpu-1g}
else
  MACHINE=${GCP_MACHINE:-g2-standard-12}
fi
MODE=${MODE:?"Set MODE=smoke|validate|real (no default — see header comment)"}
case "$MODE" in
  smoke|validate|real) ;;
  *) echo "MODE must be smoke, validate, or real (got: $MODE)" >&2; exit 1 ;;
esac
PILOT_N=${PILOT_N:-2000}
VALIDATE_N=${VALIDATE_N:-50}
VALIDATE_STEPS=${VALIDATE_STEPS:-5}
PREEMPTIBLE=${PREEMPTIBLE:-false}
# HF_TOKEN (optional): raises HF Hub rate limits for the model download —
# not the fix for the disk-space issue above, but a real, cheap
# improvement in its own right (avoids the "unauthenticated requests"
# throttling warnings seen during the same run). Never hardcode a token
# in this script; pass it via the environment at launch time only.
HF_TOKEN=${HF_TOKEN:-}
# BATCH_SIZE (default 1): per_device_train_batch_size — 1 was validated
# against the tighter-memory L4 and never revisited on the A100 (40GB),
# where it left ~17GB idle and only 36% GPU utilization (found by
# watching a real run's first 2 steps live). Bump this on an A100 to
# actually use the headroom; GRAD_ACCUM stays fixed by default so a
# higher batch also raises the effective batch size (fewer total steps
# for the same epoch coverage), not just per-step throughput.
BATCH_SIZE=${BATCH_SIZE:-1}
GRAD_ACCUM=${GRAD_ACCUM:-4}
NAME="habeas-train-$(date +%m%d-%H%M)"

# GPU-attached VMs never support live migration, so --maintenance-policy
# TERMINATE is required either way — only --preemptible itself toggles.
if [ "$PREEMPTIBLE" = "true" ]; then
  PREEMPT_FLAGS="--maintenance-policy=TERMINATE --preemptible"
else
  PREEMPT_FLAGS="--maintenance-policy=TERMINATE"
fi

case "$MODE" in
  smoke)
    PILOT_N=20
    TRAIN_CLI_FLAG="--smoke"
    ;;
  validate)
    PILOT_N=$VALIDATE_N
    TRAIN_CLI_FLAG="--max-steps $VALIDATE_STEPS"
    ;;
  real)
    TRAIN_CLI_FLAG=""
    ;;
esac
TRAIN_CLI_FLAG="$TRAIN_CLI_FLAG --batch-size $BATCH_SIZE --grad-accum $GRAD_ACCUM"

STARTUP_SCRIPT="$(mktemp)"
trap 'rm -f "$STARTUP_SCRIPT"' EXIT
cat > "$STARTUP_SCRIPT" <<EOF
#!/bin/bash
set -euo pipefail
# The image family below (see instance-create below) is a Google Deep
# Learning VM: PyTorch + CUDA + the NVIDIA driver are already installed.
# A bare ubuntu-2204-lts image has NO GPU driver at all — an earlier
# attempt trained silently on CPU for 20+ min before transformers'
# TrainingArgs validation caught it ("doesn't support bf16/gpu"); found
# via an actual smoke run, see docs/DECISIONS.md.
# flash-attn/unsloth/vllm intentionally omitted: nothing in the current
# SFT/RLVR code paths imports them (see the cloud/Dockerfile comment).
# torch/torchvision intentionally NOT reinstalled here: the DLVM image's
# preinstalled build is CUDA-linked; a bare \`pip install torch\` can
# silently replace it with a mismatched or CPU-only wheel.
# jinja2>=3.1.0 required by transformers' apply_chat_template; the DLVM
# image ships 3.0.3 (found via an actual smoke run — ImportError
# otherwise, see docs/DECISIONS.md).
# liger-kernel: fused CE loss avoids trl's default fp32 lm_head upcast,
# which OOM'd an L4 with a fixed ~4.74GiB allocation regardless of
# max_length/image size (found via an actual smoke run).
pip3 install "jinja2>=3.1.0" transformers peft trl accelerate datasets bitsandbytes liger-kernel click pydantic pillow numpy
# One of the above transitively pulled torchaudio 2.11.0 while the image's
# torch stayed at 2.9.1 — an ABI break (peft -> transformers -> ... ->
# torchaudio's compiled extension: "undefined symbol"). We don't use audio
# at all, so just remove it rather than fight pip's resolver for a pin
# that would need re-verifying every image update. Found via an actual
# smoke run, see docs/DECISIONS.md.
pip3 uninstall -y torchaudio || true
# Idempotent: GCE re-runs the startup-script on every boot, including a
# restart after a preemptible-VM stop/preempt cycle (the boot disk, and
# anything on it — the repo clone, generated data, and any partial
# checkpoints under /root/checkpoints — persists across that as long as
# the instance itself isn't deleted). Re-cloning/re-pulling here would
# risk resuming a training run against a different code version than it
# started with, so skip everything that already exists instead.
[ -d /root/habeas ] || (cd /root && git clone https://github.com/caiotheodoro/habeas.git)
cd /root/habeas
export PYTHONPATH=/root/habeas/model/src:/root/habeas/forge/src
# SECURITY: HF_TOKEN is interpolated into the startup script, so it is stored
# in instance metadata and readable by anyone with compute.instances.get on
# the project and by any process on the VM. Use a short-lived, read-only token
# and revoke it after the run. Moving it to Secret Manager is not done here
# (it could not be tested without a GCP project).
$([ -n "$HF_TOKEN" ] && echo "export HF_TOKEN=$HF_TOKEN")
# data/ is gitignored: a fresh clone has no pilot/train/val files, so
# regenerate deterministically (seed 7, matches docs/DECISIONS.md P4 Stage
# 1) instead of assuming a prebuilt data artifact exists on the box. Seed
# is fixed, so this is byte-identical and safe to skip on a restart.
cd forge
[ -f data/train.jsonl ] || {
  python3 -m habeas_forge.cli pilot --seed 7 --n $PILOT_N --out data/pilot.jsonl
  python3 -m habeas_forge.cli split --pilot data/pilot.jsonl --out-train data/train.jsonl --out-val data/val.jsonl
}
cd ..
[ -f data/sft-train.jsonl ] || python3 -m habeas_model.dataset_builder build --tasks-file forge/data/train.jsonl --out data/sft-train.jsonl
# train_cli itself resumes from the last checkpoint under --out if one
# exists (see model/src/habeas_model/train_cli.py's run_sft) — this call
# is identical whether it's a fresh start or a post-preemption restart.
python3 -m habeas_model.train_cli --data data/sft-train.jsonl --out /root/checkpoints/sft $TRAIN_CLI_FLAG 2>&1 | tee -a /root/train.log
EOF

BOOT_DISK_SIZE=${GCP_BOOT_DISK_SIZE:-300GB}
gcloud compute instances create "$NAME" \
  --project="$PROJECT" --zone="$ZONE" --machine-type="$MACHINE" \
  --accelerator=type=$GPU_TYPE,count=1 \
  $PREEMPT_FLAGS \
  --image-family=pytorch-2-9-cu129-ubuntu-2204-nvidia-580 \
  --image-project=deeplearning-platform-release \
  --boot-disk-size=$BOOT_DISK_SIZE \
  --metadata-from-file=startup-script="$STARTUP_SCRIPT"

echo "started $NAME ($GPU_TYPE, preemptible=$PREEMPTIBLE, MODE=$MODE) — gcloud compute ssh $NAME --zone=$ZONE"
echo "tail progress:   gcloud compute ssh $NAME --zone=$ZONE --command='tail -f /root/train.log'"
