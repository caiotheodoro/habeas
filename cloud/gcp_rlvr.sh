#!/usr/bin/env bash
# GCP RLVR launch: GRPO/GSPO against the forge oracle reward, base = an
# SFT adapter already produced by cloud/gcp_spot.sh. MODE is REQUIRED —
# same enum discipline as gcp_spot.sh (its header comment documents two
# real near-misses from a boolean-pair default; never repeat that
# pattern). Set MODE=smoke|validate|real:
#   smoke     — 8 prompts, 5 steps. Tooling-only validation (mirrors the
#               SFT smoke-LoRA gate that caught 10 real bugs before any
#               real SFT spend — expect this to find real bugs too).
#   validate  — a small prompt count, bounded steps, real image/prompt
#               scale — confirms real GPU-memory fit (group_size rollouts
#               are a different memory profile than SFT's single forward/
#               backward pass) before committing to a full run.
#   real      — full run against data/rlvr-prompts.jsonl (built from
#               train.jsonl, n=2000), no step bound.
# GPU_TYPE=nvidia-tesla-a100 (default here — L4 was already confirmed
# insufficient for the real SFT config; RLVR's rollout memory footprint
# is at least as demanding, no reason to re-attempt L4). PREEMPTIBLE=true
# required for A100 (only preemptible quota approved as of 2026-08-18,
# see docs/DECISIONS.md).
# BASE_ADAPTER: path to the SFT adapter dir on the instance (uploaded the
# same tar+scp way checkpoints/sft-final was pulled down after SFT
# training — see docs/DECISIONS.md's "Real SFT run COMPLETE" entry).
# HABEAS_REF is required and must be a full commit: a floating default-branch
# clone is not reproducible. EXTRA_RLVR_FLAGS passes diagnosis flags such as
# --probe-batches through to rlvr_cli; when unset it defaults to the documented
# no-liger/batch-size-1/grad-accum-8 failing configuration.
set -euo pipefail
# No default project: a committed project id is an account identifier, and a
# silent default bills whoever's gcloud happens to be authenticated.
PROJECT=${GCP_PROJECT:?set GCP_PROJECT}
ZONE=${GCP_ZONE:-us-central1-a}
GPU_TYPE=${GPU_TYPE:-nvidia-tesla-a100}
if [ "$GPU_TYPE" = "nvidia-tesla-a100" ]; then
  MACHINE=${GCP_MACHINE:-a2-highgpu-1g}
else
  MACHINE=${GCP_MACHINE:-g2-standard-12}
fi
MODE=${MODE:?"Set MODE=smoke|validate|real (no default — see header comment)"}
HABEAS_REF=${HABEAS_REF:?"Set HABEAS_REF to the exact 40-hex commit to evaluate/train (no floating default branch)"}
if ! printf '%s' "$HABEAS_REF" | grep -Eq '^[0-9a-f]{40}$'; then
  echo "HABEAS_REF must be a full lowercase git commit sha" >&2
  exit 2
fi
# Diagnosis-first default: the failure persisted without liger, so the first
# probe run must reproduce that configuration explicitly. Set EXTRA_RLVR_FLAGS
# to the empty string to remove these flags, or to additional flags such as
# --probe-batches 4 --probe-log /root/rlvr-probe.jsonl.
if [ "${EXTRA_RLVR_FLAGS+x}" != "x" ]; then
  EXTRA_RLVR_FLAGS="--no-liger-kernel --batch-size 1 --grad-accum 8"
fi
case "$MODE" in
  smoke|validate|real) ;;
  *) echo "MODE must be smoke, validate, or real (got: $MODE)" >&2; exit 1 ;;
esac
PREEMPTIBLE=${PREEMPTIBLE:-true}
BASE_ADAPTER=${BASE_ADAPTER:-/root/checkpoints/sft-final}
GROUP_SIZE=${GROUP_SIZE:-8}
VALIDATE_STEPS=${VALIDATE_STEPS:-5}
HF_TOKEN=${HF_TOKEN:-}
NAME="habeas-rlvr-$(date +%m%d-%H%M)"

if [ "$PREEMPTIBLE" = "true" ]; then
  PREEMPT_FLAGS="--maintenance-policy=TERMINATE --preemptible"
else
  PREEMPT_FLAGS="--maintenance-policy=TERMINATE"
fi

case "$MODE" in
  smoke)
    RLVR_CLI_FLAG="--smoke"
    ;;
  validate)
    RLVR_CLI_FLAG="--max-steps $VALIDATE_STEPS"
    ;;
  real)
    RLVR_CLI_FLAG=""
    ;;
esac
RLVR_CLI_FLAG="$RLVR_CLI_FLAG --group-size $GROUP_SIZE $EXTRA_RLVR_FLAGS"

STARTUP_SCRIPT="$(mktemp)"
trap 'rm -f "$STARTUP_SCRIPT"' EXIT
cat > "$STARTUP_SCRIPT" <<EOF
#!/bin/bash
set -euo pipefail
# Same DLVM image, same driver/dependency fixes as gcp_spot.sh — see that
# script's comments for why each of these is needed (bare ubuntu has no
# GPU driver; torchaudio ABI break; old jinja2). liger-kernel is deliberately
# absent from the draft pin file until an authorized image freeze verifies an
# exact pin; the diagnosis-first default below passes --no-liger-kernel.
[ -d /root/habeas ] || (cd /root && git clone https://github.com/caiotheodoro/habeas.git)
cd /root/habeas
git checkout --detach $HABEAS_REF
export PYTHONPATH=/root/habeas/model/src:/root/habeas/forge/src
pip3 install -r cloud/requirements-train.txt
pip3 uninstall -y torchaudio || true
# SECURITY: HF_TOKEN is interpolated into the startup script, so it is stored
# in instance metadata and readable by anyone with compute.instances.get on
# the project and by any process on the VM. Use a short-lived, read-only token
# and revoke it after the run. Moving it to Secret Manager is not done here
# (it could not be tested without a GCP project).
$([ -n "$HF_TOKEN" ] && echo "export HF_TOKEN=$HF_TOKEN")
# train.jsonl must already exist (either pre-uploaded or regenerated the
# same deterministic way gcp_spot.sh does) — RLVR prompts are built from
# it, never from val/golden (methodology.md: RLVR data never mixed into
# SFT, and prompts must never be sourced from the held-out eval sets).
cd forge
[ -f data/train.jsonl ] || {
  python3 -m habeas_forge.cli pilot --seed 7 --n 2000 --oracle legacy-missing-expiration --out data/pilot.jsonl
  python3 -m habeas_forge.cli split --pilot data/pilot.jsonl --out-train data/train.jsonl --out-val data/val.jsonl
}
cd ..
[ -f data/rlvr-prompts.jsonl ] || python3 -m habeas_model.dataset_builder prompts --tasks-file forge/data/train.jsonl --out data/rlvr-prompts.jsonl
python3 -m habeas_model.rlvr_cli --prompts data/rlvr-prompts.jsonl --base-adapter $BASE_ADAPTER --out /root/checkpoints/rlvr $RLVR_CLI_FLAG 2>&1 | tee -a /root/rlvr.log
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
echo "NOTE: $BASE_ADAPTER must exist on the instance before rlvr_cli runs — upload the SFT adapter first (tar+scp, same as sft-final was pulled down)."
echo "tail progress:   gcloud compute ssh $NAME --zone=$ZONE --command='tail -f /root/rlvr.log'"
