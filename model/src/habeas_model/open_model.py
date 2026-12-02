"""One open-weight language model, as published, on the text channel.

Protocol: docs/DECISIONS.md, 2026-12-02 ("Robustness study and first
open-model row"). Post hoc; seed 777 is a development set.

`record` calls the model and writes one JSON line per task with the raw
completion. It needs `llama-cpp-python` and a GGUF file, neither of which
this repository installs or ships; the file's sha256 is checked before the
first call. Scoring never calls a model: `habeas_model.robustness` replays
the committed completions through `to_forge_verdict` and the two scorers.

    python -m habeas_model.open_model record --gguf /path/q15.gguf \\
        --sha256 6a1a2e... --tasks ../forge/data/golden.jsonl --n 60 \\
        --out ../results/open-model-qwen2.5-1.5b-q4km-golden60.jsonl
"""

from __future__ import annotations

import hashlib
import json
import os
import platform
import resource
import time

import click

from habeas_forge.schema import Task

from .leakage import prompt_text
from .schema import SYSTEM_PROMPT

MODEL_REPO = "Qwen/Qwen2.5-1.5B-Instruct-GGUF"
MODEL_FILE = "qwen2.5-1.5b-instruct-q4_k_m.gguf"
MODEL_SHA256 = "6a1a2eb6d15622bf3c96857206351ba97e1af16c30d7a74ee38970e434e9407e"
DECODING = {"temperature": 0.0, "seed": 0, "max_tokens": 320, "n_ctx": 2048}


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def _sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


class LlamaCppProvider:
    """`dataset_builder.Provider` over a local GGUF file. Text only: the
    image argument is ignored, and the caller must not pass the placeholder
    line as if it were an image."""

    def __init__(self, gguf: str, sha256: str, n_threads: int = 4):
        got = _sha256_file(gguf)
        if got != sha256:
            raise SystemExit(f"{gguf}: sha256 {got} is not the declared {sha256}")
        from llama_cpp import Llama, __version__  # not a dependency of this repo
        self.runtime = f"llama-cpp-python {__version__}"
        self.n_threads = n_threads
        self.llm = Llama(model_path=gguf, n_ctx=DECODING["n_ctx"], n_threads=n_threads,
                         seed=DECODING["seed"], verbose=False)
        self.last_usage: dict = {}

    def complete(self, system: str, user: str, image_b64: str = "") -> str:
        r = self.llm.create_chat_completion(
            messages=[{"role": "system", "content": system},
                      {"role": "user", "content": user}],
            temperature=DECODING["temperature"], max_tokens=DECODING["max_tokens"])
        self.last_usage = dict(r.get("usage") or {})
        return r["choices"][0]["message"]["content"] or ""


@click.group()
def cli():
    pass


@cli.command()
@click.option("--gguf", required=True)
@click.option("--sha256", default=MODEL_SHA256)
@click.option("--tasks", "tasks_path", default="../forge/data/golden.jsonl")
@click.option("--n", default=60, help="The first n lines of the task file.")
@click.option("--threads", default=4)
@click.option("--out", required=True)
def record(gguf: str, sha256: str, tasks_path: str, n: int, threads: int, out: str) -> None:
    tasks = []
    with open(tasks_path) as f:
        for line in f:
            if line.strip():
                tasks.append(Task.model_validate_json(line))
            if len(tasks) == n:
                break
    done = {}
    if os.path.exists(out):
        with open(out) as f:
            done = {r["task_id"]: r for r in map(json.loads, f) if "task_id" in r}
    provider = LlamaCppProvider(gguf, sha256, threads)
    with open(out, "a") as f:
        for i, t in enumerate(tasks):
            if t.task_id in done:
                continue
            user = prompt_text(t)
            w0, c0 = time.perf_counter(), time.process_time()
            raw = provider.complete(SYSTEM_PROMPT, user)
            row = {"index": i, "task_id": t.task_id,
                   "system_sha256": sha256_text(SYSTEM_PROMPT),
                   "user_sha256": sha256_text(user), "raw": raw,
                   "wall_s": round(time.perf_counter() - w0, 3),
                   "cpu_s": round(time.process_time() - c0, 3),
                   "usage": provider.last_usage}
            f.write(json.dumps(row, sort_keys=True) + "\n")
            f.flush()
            click.echo(f"{i + 1}/{len(tasks)} {row['wall_s']}s")
    meta = {"model_repo": MODEL_REPO, "model_file": MODEL_FILE, "gguf_sha256": sha256,
            "runtime": provider.runtime, "decoding": DECODING, "threads": threads,
            "n_tasks": len(tasks), "task_file": os.path.basename(tasks_path),
            "selection": f"first {n} lines", "gpu": "none", "external_cost_usd": 0,
            "cpu_count": os.cpu_count(), "platform": platform.platform(),
            "peak_rss_kb": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            "resumed_rows": len(done)}
    with open(out + ".meta.json", "w") as f:
        json.dump(meta, f, indent=2, sort_keys=True)
        f.write("\n")
    click.echo(f"wrote {out}")


if __name__ == "__main__":
    cli()
