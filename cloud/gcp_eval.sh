#!/usr/bin/env bash
# DRAFT GCP model-eval launch script. It has been syntax-checked only; it has
# not launched infrastructure and is not evidence of any model evaluation.
#
# Required inputs:
#   GCP_PROJECT         project to bill (no committed default)
#   HABEAS_REF          exact 40-hex git commit to clone and checkout
#   BASE_REVISION       exact 40-hex base-model revision; never defaulted here
#   EVAL_ADAPTERS       space-separated adapter directory names expected under
#                       /root/checkpoints on the instance (weights are never
#                       committed or uploaded by this repository)
#   PRICE_URL           GCP price-page URL read at launch time
#   PRICE_ACCESS_DATE   YYYY-MM-DD date that page was read
# Optional: GCP_ZONE, GCP_BOOT_DISK_SIZE, HF_TOKEN (short-lived read-only only).
set -euo pipefail

PROJECT=${GCP_PROJECT:?set GCP_PROJECT}
ZONE=${GCP_ZONE:-us-central1-a}
HABEAS_REF=${HABEAS_REF:?set HABEAS_REF to the exact 40-hex commit}
BASE_REVISION=${BASE_REVISION:?set BASE_REVISION to the exact 40-hex base-model revision}
EVAL_ADAPTERS=${EVAL_ADAPTERS:?set EVAL_ADAPTERS to adapter directory names under /root/checkpoints}
PRICE_URL=${PRICE_URL:?set PRICE_URL from the GCP price page read at launch}
PRICE_ACCESS_DATE=${PRICE_ACCESS_DATE:?set PRICE_ACCESS_DATE}
HF_TOKEN=${HF_TOKEN:-}
GPU_TYPE=nvidia-tesla-a100
MACHINE=${GCP_MACHINE:-a2-highgpu-1g}
BOOT_DISK_SIZE=${GCP_BOOT_DISK_SIZE:-300GB}
NAME="habeas-eval-$(date +%m%d-%H%M)"

if ! printf '%s' "$HABEAS_REF" | grep -Eq '^[0-9a-f]{40}$'; then
  echo "HABEAS_REF must be a full lowercase git commit sha" >&2
  exit 2
fi
if ! printf '%s' "$BASE_REVISION" | grep -Eq '^[0-9a-f]{40}$'; then
  echo "BASE_REVISION must be a full lowercase revision sha" >&2
  exit 2
fi
for adapter in $EVAL_ADAPTERS; do
  if ! printf '%s' "$adapter" | grep -Eq '^[A-Za-z0-9._-]+$'; then
    echo "adapter names may contain only letters, digits, dot, underscore and dash: $adapter" >&2
    exit 2
  fi
done

STARTUP_SCRIPT="$(mktemp)"
trap 'rm -f "$STARTUP_SCRIPT"' EXIT
cat > "$STARTUP_SCRIPT" <<EOF
#!/bin/bash
set -euo pipefail
[ -d /root/habeas ] || (cd /root && git clone https://github.com/caiotheodoro/habeas.git)
cd /root/habeas
git checkout --detach $HABEAS_REF
export PYTHONPATH=/root/habeas/model/src:/root/habeas/forge/src
pip3 install -r cloud/requirements-train.txt
pip3 uninstall -y torchaudio || true
$([ -n "$HF_TOKEN" ] && echo "export HF_TOKEN=$HF_TOKEN")
cat > /root/eval-cost-provenance.json <<EOF2
{"price_url":"$PRICE_URL","access_date":"$PRICE_ACCESS_DATE","note":"URL/date recorded at launch; no cost amount is inferred by the script"}
EOF2
cd forge
[ -f data/train.jsonl ] || {
  python3 -m habeas_forge.cli pilot --seed 7 --n 2000 --oracle legacy-missing-expiration --out data/pilot-seed7-n2000.jsonl
  python3 -m habeas_forge.cli split --pilot data/pilot-seed7-n2000.jsonl --out-train data/train.jsonl --out-val data/val.jsonl
}
[ -f data/golden.jsonl ] || python3 -m habeas_forge.cli pilot --seed 777 --n 1000 --oracle legacy-missing-expiration --out data/golden.jsonl
[ -f data/r0-seed2777.jsonl ] || python3 -m habeas_forge.cli pilot --seed 2777 --n 1000 --domain randomized --oracle legacy-missing-expiration --out data/r0-seed2777.jsonl
cd ..
python3 -m habeas_model.model_rescore sets --data-dir forge/data --out-dir data/model-sets
mkdir -p /root/eval-results /root/checkpoints
# Adapter weights are never committed or uploaded by the repository. A fresh
# instance therefore starts without them; wait up to six hours for the operator
# to tar+scp each externally supplied directory into /root/checkpoints rather
# than pretending the bytes exist. If the wait expires the startup script fails
# closed and no eval record is produced.
for adapter in $EVAL_ADAPTERS; do
  deadline=$((\$SECONDS + 21600))
  while [ ! -d "/root/checkpoints/\$adapter" ]; do
    if [ "\$SECONDS" -ge "\$deadline" ]; then
      echo "timed out waiting for adapter directory /root/checkpoints/\$adapter" >&2
      exit 1
    fi
    echo "waiting for adapter directory /root/checkpoints/\$adapter" | tee -a /root/eval.log
    sleep 60
  done
done
run_eval() {
  arm="\$1"
  set_name="\$2"
  prompt_name="\$3"
  prompt_file="\$4"
  out="/root/eval-results/\${arm}/\${set_name}.\${prompt_name}.jsonl"
  mkdir -p "/root/eval-results/\${arm}"
  if [ "\$arm" = "base" ]; then
    adapter_args="--base-only"
  else
    adapter_args="--adapter /root/checkpoints/\$arm"
  fi
  prompt_args=""
  if [ -n "\$prompt_file" ]; then
    prompt_args="--system-prompt-file \$prompt_file"
  fi
  python3 -m habeas_model.eval_cli \$adapter_args \
    --tasks "data/model-sets/\${set_name}.jsonl" \
    --out "\$out" --set-name "\$set_name" \
    --seed 0 --base-revision "$BASE_REVISION" \
    \$prompt_args 2>&1 | tee -a /root/eval.log
}
# Current-prompt arms first, in the registered order. The base-only arm is a
# harness control; adapter names are supplied externally and are never invented.
for set_name in golden g_disjoint g_m5 r0; do
  for adapter in base $EVAL_ADAPTERS; do
    run_eval "\$adapter" "\$set_name" current ""
  done
done
# Historical prompt replays on golden only.
for adapter in $EVAL_ADAPTERS; do
  run_eval "\$adapter" golden train results/model/prompts/train.txt
  run_eval "\$adapter" golden published results/model/prompts/published.txt
done
# TODO before any registered run: implement the first-20 golden determinism
# rerun exactly as the frozen protocol requires. This draft deliberately does
# not approximate it.
EOF

gcloud compute instances create "$NAME" \
  --project="$PROJECT" --zone="$ZONE" --machine-type="$MACHINE" \
  --accelerator=type=$GPU_TYPE,count=1 \
  --maintenance-policy=TERMINATE --preemptible \
  --image-family=pytorch-2-9-cu129-ubuntu-2204-nvidia-580 \
  --image-project=deeplearning-platform-release \
  --boot-disk-size="$BOOT_DISK_SIZE" \
  --metadata-from-file=startup-script="$STARTUP_SCRIPT"

echo "started $NAME (draft eval harness; not evidence) — gcloud compute ssh $NAME --zone=$ZONE"
echo "upload adapter directories under /root/checkpoints by tar+scp while the startup script waits; never commit them"
echo "tail progress: gcloud compute ssh $NAME --zone=$ZONE --command='tail -f /root/eval.log'"
