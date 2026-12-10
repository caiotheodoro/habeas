"""CLI: run benchmark_eval.run_eval against a local HF Provider.

The harness records exact raw completions and writes a sidecar
``<out>.meta.json`` describing the prompt, set, seed, adapter/base identity it
was given, package versions visible after loading, and GPU identity if torch
reports one. The sidecar is provenance for a future registered replay; by
itself it is not a model outcome and does not freeze the model protocol.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
from importlib import metadata as importlib_metadata
from typing import Any

import click

from .benchmark_eval import run_eval
from .local_provider import LocalHFProvider
from .schema import SYSTEM_PROMPT


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def _read_prompt(system_prompt_file: str | None) -> tuple[str, dict[str, Any]]:
    if system_prompt_file is None:
        return SYSTEM_PROMPT, {
            "source": "habeas_model.schema.SYSTEM_PROMPT",
            "path": None,
            "sha256": sha256_bytes(SYSTEM_PROMPT.encode()),
        }
    with open(system_prompt_file, "rb") as f:
        prompt = f.read().decode("utf-8")
    if not prompt:
        raise ValueError(f"system prompt file is empty: {system_prompt_file}")
    return prompt, {
        "source": "file",
        "path": system_prompt_file,
        "sha256": sha256_bytes(prompt.encode()),
    }


def _adapter_meta(adapter_path: str | None) -> dict[str, Any]:
    if adapter_path is None:
        return {"kind": "base-only", "path": None,
                "adapter_model_safetensors_sha256": None,
                "adapter_config_sha256": None}
    if not os.path.isdir(adapter_path):
        raise FileNotFoundError(f"adapter directory does not exist: {adapter_path}")
    weights = os.path.join(adapter_path, "adapter_model.safetensors")
    config = os.path.join(adapter_path, "adapter_config.json")
    return {"kind": "peft-adapter", "path": adapter_path,
            "adapter_model_safetensors_sha256": sha256_file(weights) if os.path.isfile(weights) else None,
            "adapter_config_sha256": sha256_file(config) if os.path.isfile(config) else None}


def _package_versions() -> dict[str, str | None]:
    names = ("torch", "transformers", "peft", "trl", "accelerate", "datasets", "bitsandbytes")
    out: dict[str, str | None] = {}
    for name in names:
        try:
            out[name] = importlib_metadata.version(name)
        except importlib_metadata.PackageNotFoundError:
            out[name] = None
    return out


def _gpu_meta() -> dict[str, Any]:
    try:
        import torch
    except Exception as exc:
        return {"torch_imported": False, "torch_import_error_type": type(exc).__name__,
                "cuda_available": None, "device_count": None, "device_names": []}
    try:
        available = bool(torch.cuda.is_available())
        count = int(torch.cuda.device_count()) if available else 0
        names = [torch.cuda.get_device_name(i) for i in range(count)]
    except Exception as exc:
        return {"torch_imported": True, "probe_error_type": type(exc).__name__,
                "cuda_available": None, "device_count": None, "device_names": []}
    return {"torch_imported": True, "cuda_available": available,
            "device_count": count, "device_names": names}


def write_eval_meta(out_path: str, *, tasks_path: str, set_name: str, seed: int,
                    prompt_name: str, prompt_meta: dict[str, Any], adapter_name: str,
                    adapter_meta: dict[str, Any], base_model: str, base_revision: str | None,
                    max_new_tokens: int) -> str:
    """Write deterministic run provenance beside an eval JSONL and return its path."""
    if not set_name:
        raise ValueError("set_name must not be empty")
    if not prompt_name:
        raise ValueError("prompt_name must not be empty")
    if not adapter_name:
        raise ValueError("adapter_name must not be empty")
    meta = {
        "schema_version": "habeas.model-eval-meta/v1",
        "status": "harness provenance only; not a registered model outcome",
        "set_name": set_name,
        "prompt_name": prompt_name,
        "adapter_name": adapter_name,
        "seed": seed,
        "output": {"path": out_path, "sha256": sha256_file(out_path) if os.path.isfile(out_path) else None},
        "tasks": {"path": tasks_path, "sha256": sha256_file(tasks_path) if os.path.isfile(tasks_path) else None},
        "prompt": prompt_meta,
        "adapter": adapter_meta,
        "base_model": {"name": base_model, "revision": base_revision},
        "decoding": {"max_new_tokens": max_new_tokens, "do_sample": False,
                     "enable_thinking": False},
        "packages": _package_versions(),
        "gpu": _gpu_meta(),
    }
    meta_path = out_path + ".meta.json"
    os.makedirs(os.path.dirname(meta_path) or ".", exist_ok=True)
    with open(meta_path, "w", encoding="utf-8") as f:
        f.write(json.dumps(meta, indent=2, sort_keys=True) + "\n")
    return meta_path


def run(adapter_path: str | None, tasks_path: str, out_path: str,
       base_model: str = "Qwen/Qwen3.8-27B", max_new_tokens: int = 512,
       system_prompt_file: str | None = None, set_name: str = "unspecified",
       seed: int = 0, base_revision: str | None = None,
       prompt_name: str | None = None) -> dict:
    if not set_name or set_name == "unspecified":
        raise ValueError("set_name must be explicit")
    if base_revision is not None and not re.fullmatch(r"[0-9a-f]{40}", base_revision):
        raise ValueError("base revision must be a full lowercase commit sha when supplied")
    prompt, prompt_meta = _read_prompt(system_prompt_file)
    adapter_meta = _adapter_meta(adapter_path)

    # Seeding happens before model loading, matching the registered eval shape.
    # The import is local so the research/test surface stays torch-free until
    # this command is actually invoked.
    from transformers import set_seed
    set_seed(seed)

    provider = LocalHFProvider(adapter_path, base_model=base_model,
                               max_new_tokens=max_new_tokens,
                               base_revision=base_revision)
    # max_workers=1: single GPU — concurrent generate() calls would just
    # serialize on the device anyway and risk overlapping CUDA contexts.
    summary = run_eval(tasks_path, provider, out_path, max_workers=1,
                       system_prompt=prompt)
    if prompt_name is None:
        if system_prompt_file is None:
            prompt_name = "current"
        else:
            stem = os.path.splitext(os.path.basename(system_prompt_file))[0]
            prompt_name = stem if stem in {"train", "published"} else "file"
    adapter_name = "base" if adapter_path is None else os.path.basename(os.path.normpath(adapter_path))
    write_eval_meta(out_path, tasks_path=tasks_path, set_name=set_name, seed=seed,
                    prompt_name=prompt_name, prompt_meta=prompt_meta, adapter_name=adapter_name,
                    adapter_meta=adapter_meta,
                    base_model=base_model, base_revision=base_revision,
                    max_new_tokens=max_new_tokens)
    return summary


@click.command()
@click.option("--adapter", "adapter_path", default=None,
              help="SFT adapter dir. Omit only with --base-only.")
@click.option("--base-only", is_flag=True, default=False,
              help="Evaluate the base model with no PEFT adapter.")
@click.option("--tasks", "tasks_path", required=True, help="golden/eval task JSONL")
@click.option("--out", "out_path", required=True, help="per-task results JSONL (resumable)")
@click.option("--set-name", required=True, help="Registered or descriptive set name for .meta.json")
@click.option("--system-prompt-file", default=None,
              help="Exact prompt text file; default is current SYSTEM_PROMPT")
@click.option("--prompt-name", default=None,
              help="Registered prompt name; inferred for train.txt/published.txt, otherwise file")
@click.option("--seed", default=0, show_default=True, type=int,
              help="transformers seed set before model loading")
@click.option("--base-model", default="Qwen/Qwen3.8-27B")
@click.option("--base-revision", default=None,
              help="Exact base-model revision. No default is invented here.")
@click.option("--max-new-tokens", default=512)
def main(adapter_path: str | None, base_only: bool, tasks_path: str, out_path: str,
        set_name: str, system_prompt_file: str | None, prompt_name: str | None,
        seed: int, base_model: str, base_revision: str | None, max_new_tokens: int) -> None:
    # Domain-safety notice (docs/COMPLIANCE.md): stderr only, so the JSON
    # summary on stdout stays machine-parseable. This is the most
    # decision-adjacent surface in the tree — it scores verdict output.
    from habeas_forge.safety import emit_notice
    emit_notice()
    if base_only and adapter_path is not None:
        raise click.UsageError("--base-only and --adapter are mutually exclusive")
    if not base_only and adapter_path is None:
        raise click.UsageError("pass --adapter or explicitly pass --base-only")
    summary = run(None if base_only else adapter_path, tasks_path, out_path,
                 base_model=base_model, max_new_tokens=max_new_tokens,
                 system_prompt_file=system_prompt_file, set_name=set_name,
                 seed=seed, base_revision=base_revision, prompt_name=prompt_name)
    click.echo(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
