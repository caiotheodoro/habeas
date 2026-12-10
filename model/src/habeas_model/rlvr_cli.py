"""RLVR (GRPO/GSPO/DAPO) training, shared by the Modal app and the GCP
spot fallback — same split as train_cli.py's run_sft: a plain,
filesystem-path-based function with no Modal/GCP-specific code, so both
`cloud/modal_rlvr.py` (bytes -> temp file -> run_rlvr -> volume commit)
and this module's own CLI (used by `cloud/gcp_rlvr.sh`) call the exact
same training logic. Required by docs/TRAINING_PLAN.md §1's
reproducibility contract — one `habeas_model` commit SHA to record, not
two silently-diverging training implementations (the same reason
train_cli.py exists instead of duplicating SFT's logic in modal_train.py).

Input: an RLVR-prompt JSONL matching `dataset_builder.build_rlvr_prompt()`'s
output shape (`{"task_id", "prompt": [...], "images": [b64], "expected_verdict",
"chat_template_kwargs"}`) — build it via `python -m habeas_model.dataset_builder
prompts --tasks-file ... --out ...`. Deliberately distinct from the SFT-trace
JSONL (no assistant turn, no gold trace) so RLVR data structurally cannot
leak into SFT training (methodology.md: "RLVR data never mixed into SFT").
"""

from __future__ import annotations

import base64
import io
import json
import os

import click


def batch_summary(input_ids: list[list[int]], image_token_id: int,
                  pixel_shape: tuple, grid: list | None) -> dict:
    """Torch-free shape/count summary of one multimodal forward batch.

    This is the diagnostic comparison at the heart of the RLVR image-token
    failure: how many image placeholder tokens each row carries, how long each
    row is, what pixel shape arrived, and whether ``image_grid_thw`` was present.
    """
    return {"len": [len(r) for r in input_ids],
            "image_tokens": [r.count(image_token_id) for r in input_ids],
            "pixel_values": list(pixel_shape), "image_grid_thw": grid}


def _jsonable_ids(value):
    if value is None:
        return None
    if hasattr(value, "tolist"):
        value = value.tolist()
    return value


def install_probe(model, image_token_id: int, path: str, limit: int) -> None:
    """Install a forward pre-hook that appends batch_summary rows as JSONL.

    The hook is deliberately torch-free: it only uses ``tolist``/``shape`` when
    the framework supplies tensor objects. ``limit`` bounds the number of rows
    so a smoke run cannot write an unbounded diagnostic file.
    """
    seen = [0]

    def hook(module, args, kwargs):
        del module
        if seen[0] >= limit:
            return
        seen[0] += 1
        ids = kwargs.get("input_ids") if kwargs else None
        if ids is None and args:
            ids = args[0]
        pv = kwargs.get("pixel_values") if kwargs else None
        grid = kwargs.get("image_grid_thw") if kwargs else None
        ids_list = _jsonable_ids(ids)
        row = batch_summary(ids_list or [], image_token_id,
                            tuple(pv.shape) if pv is not None else (),
                            _jsonable_ids(grid))
        with open(path, "a", encoding="utf-8") as f:
            f.write(json.dumps(row, separators=(",", ":")) + "\n")

    target = model.get_base_model() if hasattr(model, "get_base_model") else model
    target.register_forward_pre_hook(hook, with_kwargs=True)


def image_token_metadata(processor) -> dict:
    """Identify which processor attribute supplied the image placeholder token."""
    token = getattr(processor, "image_token", None)
    source = "processor.image_token" if token is not None else None
    tokenizer = getattr(processor, "tokenizer", None)
    if token is None and tokenizer is not None:
        token = getattr(tokenizer, "image_token", None)
        source = "processor.tokenizer.image_token" if token is not None else None
    token_id = None
    if token is not None:
        converter = getattr(processor, "convert_tokens_to_ids", None)
        if converter is None and tokenizer is not None:
            converter = getattr(tokenizer, "convert_tokens_to_ids", None)
        if converter is not None:
            token_id = converter(token)
    return {"token": token, "token_id": token_id, "source": source}


def write_probe_metadata(path: str, metadata: dict) -> None:
    with open(path, "a", encoding="utf-8") as f:
        f.write(json.dumps({"probe_metadata": metadata}, separators=(",", ":")) + "\n")


def _as_rows(ids):
    ids = _jsonable_ids(ids) or []
    if ids and all(isinstance(x, int) for x in ids):
        return [ids]
    return ids


def processor_placeholder_summary(record: dict, processor, image_token_id: int) -> dict:
    """Torch-free processor-side placeholder count for one RLVR prompt record.

    The processor object is dependency-injected, so unit tests can use a fake;
    no model forward or training API is involved. The exact processor call is
    the closest pre-training comparison point for the rows later logged by
    ``install_probe``.
    """
    kwargs = dict(record.get("chat_template_kwargs") or {})
    encoded = processor.apply_chat_template(
        record["prompt"], tokenize=True, add_generation_prompt=True,
        images=record.get("images"), return_dict=True, **kwargs)
    if isinstance(encoded, dict):
        ids = encoded.get("input_ids")
        pixel = encoded.get("pixel_values")
        grid = encoded.get("image_grid_thw")
    else:
        ids, pixel, grid = encoded, None, None
    row = batch_summary(_as_rows(ids), image_token_id,
                        tuple(pixel.shape) if pixel is not None and hasattr(pixel, "shape") else (),
                        _jsonable_ids(grid))
    return {"probe_stage": "processor", "task_id": record.get("task_id"), **row}


def write_processor_probe(records: list[dict], processor, image_token_id: int, path: str) -> None:
    for record in records:
        row = processor_placeholder_summary(record, processor, image_token_id)
        with open(path, "a", encoding="utf-8") as f:
            f.write(json.dumps(row, separators=(",", ":")) + "\n")


def _load_rlvr_records(prompts_path: str, smoke: bool) -> list[dict]:
    records = []
    with open(prompts_path) as f:
        for line in f:
            if line.strip():
                records.append(json.loads(line))
    if smoke:
        records = records[:8]
    from PIL import Image
    for r in records:
        r["images"] = [Image.open(io.BytesIO(base64.b64decode(b)))
                       for b in r["images"]]
    return records


def run_rlvr(prompts_path: str, base_adapter: str, out_dir: str,
             smoke: bool = False, iters: int = 200, group_size: int = 8,
             max_steps: int | None = None, use_liger_kernel: bool = True,
             batch_size: int = 1, grad_accum: int = 8,
             probe_batches: int = 0, probe_log: str | None = None,
             resume: bool = False) -> None:
    """Train an RL-tuned adapter on top of an SFT adapter via GRPO/GSPO
    against the forge oracle reward.

    `smoke=True` caps the prompt set to 8 records and bounds training to
    5 steps — a cheap tooling-only validation, mirroring run_sft's smoke
    path (same rationale: catch API/dependency/OOM bugs before any real
    spend, not a fidelity check).

    `max_steps` (independent of `smoke`) lets a caller bound a run to a
    handful of steps at the real prompt/image scale — the way to validate
    real GPU-memory fit before committing to a full run, same pattern as
    train_cli.run_sft's `--max-steps`.
    """
    from datasets import Dataset
    from peft import PeftModel
    from transformers import AutoModelForMultimodalLM, AutoProcessor, BitsAndBytesConfig
    from trl import GRPOConfig, GRPOTrainer

    from .rlvr_reward import oracle_reward_func

    records = _load_rlvr_records(prompts_path, smoke)
    ds = Dataset.from_list(records)  # columns: task_id, prompt, images, expected_verdict, chat_template_kwargs

    # Same VRAM/API constraints as train_cli.run_sft (see its comments and
    # docs/DECISIONS.md): 4-bit required to fit the base model,
    # quantization_config not a bare load_in_4bit kwarg, dtype= not
    # torch_dtype=.
    base = AutoModelForMultimodalLM.from_pretrained(
        "Qwen/Qwen3.8-27B", device_map="auto", dtype="bfloat16",
        quantization_config=BitsAndBytesConfig(load_in_4bit=True))
    model = PeftModel.from_pretrained(base, base_adapter, is_trainable=True)
    processor = AutoProcessor.from_pretrained("Qwen/Qwen3.8-27B")

    if probe_batches:
        token_meta = image_token_metadata(processor)
        if token_meta["token_id"] is None:
            raise RuntimeError("probe requested, but the processor exposed no image placeholder token id")
        probe_path = probe_log or f"{out_dir}-probe.jsonl"
        probe_parent = os.path.dirname(probe_path)
        if probe_parent:
            os.makedirs(probe_parent, exist_ok=True)
        write_probe_metadata(probe_path, {"image_token": token_meta,
                                          "n_records": len(records),
                                          "note": "processor rows precede forward batch_summary rows; compare image_tokens with pixel_values/grid before choosing a TRL patch"})
        write_processor_probe(records, processor, token_meta["token_id"], probe_path)
        install_probe(model, token_meta["token_id"], probe_path, probe_batches)

    trainer = GRPOTrainer(
        model=model,
        reward_funcs=oracle_reward_func,
        processing_class=processor,
        args=GRPOConfig(
            output_dir=out_dir,
            # GSPO (sequence-level importance sampling, the algorithm
            # Qwen3 itself trains with) + DAPO's clip values. loss_type is
            # "grpo" (sequence-length-normalized), NOT "dapo" — TRL itself
            # warns at runtime that pairing importance_sampling_level=
            # "sequence" with loss_type="dapo" sums per-token contributions
            # in a way that doesn't reproduce a true per-sequence objective,
            # and says explicitly: "to reproduce the GSPO paper's setup,
            # set loss_type='grpo'". Found live on the first RLVR smoke run
            # (see docs/DECISIONS.md) — "dapo" was this file's first guess
            # based on it being TRL's plain default, corrected once GSPO's
            # own pairing requirement became clear from the library's own
            # warning, not from a second literature pass.
            importance_sampling_level="sequence",
            loss_type="grpo",
            epsilon=0.2, epsilon_high=0.28,
            num_generations=group_size,
            max_steps=max_steps if max_steps is not None else (5 if smoke else iters),
            # per_device_train_batch_size defaults to 8 (HF TrainingArguments'
            # own default) if left unset — way too large for full multimodal
            # (image + max_length-scale text) sequences during the logprob
            # forward pass: a live smoke run OOM'd there ("Tried to allocate
            # 3.79 GiB" on a 39.49GB A100) once liger_kernel was disabled to
            # work around the image-batching bug above. 1/4 mirrors what
            # actually fit train_cli.run_sft on this same A100.
            # GRPOConfig requires generation_batch_size (=
            # per_device_train_batch_size * num_processes *
            # gradient_accumulation_steps, when steps_per_generation isn't
            # set explicitly) to be evenly divisible by num_generations —
            # found live (ValueError at __post_init__) when batch_size=1,
            # grad_accum=4, group_size=8 (4 not divisible by 8). Default
            # grad_accum=8 keeps batch_size*grad_accum a clean multiple of
            # the default group_size; callers changing group_size should
            # keep grad_accum a multiple of it too.
            per_device_train_batch_size=batch_size,
            gradient_accumulation_steps=grad_accum,
            # Same fixed fp32-lm_head-upcast OOM as SFT (see train_cli.py's
            # comment / docs/DECISIONS.md) applies here too — GRPOConfig
            # exposes the same fused-loss escape hatch. Toggleable: a live
            # RLVR smoke run crashed inside compute_liger_loss's vision
            # forward pass ("Image features and image tokens do not match")
            # — SFTTrainer used the same liger+images combo successfully,
            # so this looks specific to how GRPOTrainer's liger-loss path
            # batches pixel_values across num_generations copies of one
            # source image, not a general liger+VLM incompatibility. Kept
            # as a caller-controlled flag rather than hardcoding a verdict
            # either way pending confirmation on real hardware.
            use_liger_kernel=use_liger_kernel,
        ),
        train_dataset=ds,
    )
    has_checkpoint = os.path.isdir(out_dir) and any(
        name.startswith("checkpoint-") for name in os.listdir(out_dir))
    if resume and has_checkpoint:
        trainer.train(resume_from_checkpoint=True)
    else:
        trainer.train()
    trainer.save_model(f"{out_dir}-final")


@click.command()
@click.option("--prompts", "prompts_path", required=True, help="RLVR-prompt JSONL path")
@click.option("--base-adapter", required=True, help="SFT adapter dir to RL-tune")
@click.option("--out", "out_dir", required=True, help="checkpoint output dir")
@click.option("--smoke", is_flag=True, default=False)
@click.option("--iters", default=200)
@click.option("--group-size", default=8, help="num_generations (G).")
@click.option("--max-steps", default=None, type=int,
             help="Bound a run to N steps regardless of --smoke (for a "
                  "real-config, small-data GPU-memory validation).")
@click.option("--use-liger-kernel/--no-liger-kernel", default=True,
             help="Disable use_liger_kernel (debug flag, see run_rlvr's docstring).")
@click.option("--batch-size", default=1, help="per_device_train_batch_size.")
@click.option("--grad-accum", default=8,
             help="gradient_accumulation_steps. Must combine with --batch-size "
                  "to be a multiple of --group-size (GRPOConfig constraint).")
@click.option("--probe-batches", default=0, type=int,
             help="Append batch_summary JSONL for the first N model forward batches.")
@click.option("--probe-log", default=None,
             help="Probe JSONL path; default is <out>-probe.jsonl.")
@click.option("--resume", is_flag=True, default=False,
             help="Resume from the checkpoint in --out when one exists.")
def main(prompts_path: str, base_adapter: str, out_dir: str, smoke: bool,
        iters: int, group_size: int, max_steps: int | None,
        use_liger_kernel: bool, batch_size: int, grad_accum: int,
        probe_batches: int, probe_log: str | None, resume: bool) -> None:
    run_rlvr(prompts_path, base_adapter, out_dir, smoke=smoke, iters=iters,
             group_size=group_size, max_steps=max_steps,
             use_liger_kernel=use_liger_kernel, batch_size=batch_size,
             grad_accum=grad_accum, probe_batches=probe_batches,
             probe_log=probe_log, resume=resume)
    click.echo(f"wrote checkpoint to {out_dir}-final")


if __name__ == "__main__":
    main()
