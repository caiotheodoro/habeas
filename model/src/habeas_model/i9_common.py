"""Shared file, path, rendering and comparison helpers for I9-IMG."""
from __future__ import annotations

import hashlib
import json
import os
import random
import subprocess

from habeas_forge import i9_layout as L
from habeas_forge.schema import Task

from . import i9_protocol as P


def sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def load_jsonl(path: str) -> list[dict]:
    with open(path) as f:
        return [json.loads(line) for line in f if line.strip()]


def load_tasks(path: str) -> list[Task]:
    with open(path) as f:
        return [Task.model_validate_json(line) for line in f if line.strip()]


def page_rng(task: Task) -> random.Random:
    """The render stream `dataset_builder._render_rng` uses."""
    return random.Random(int(task.signature[:16], 16))


def render(task: Task) -> bytes:
    return L.render_i9_page(task.form, task.ocr_noise_level, page_rng(task))


def wrong_page_perm(n: int, seed: int) -> list[int]:
    """A seeded derangement of range(n): perm[i] != i for every i."""
    rng = random.Random(seed)
    while True:
        perm = list(range(n))
        rng.shuffle(perm)
        if all(i != p for i, p in enumerate(perm)):
            return perm


def _git() -> dict:
    def run(*a: str) -> str:
        return subprocess.run(["git", *a], capture_output=True, text=True).stdout.strip()
    return {"commit": run("rev-parse", "HEAD"), "dirty": bool(run("status", "--porcelain"))}


def paths(results_dir: str, tag: str) -> dict[str, str]:
    d = os.path.join(results_dir, "i9-image")
    return {"tasks": os.path.join(d, f"{tag}.tasks.jsonl"),
            "pages": os.path.join(d, f"{tag}.pages.json"),
            "ocr": os.path.join(d, f"{tag}.ocr-template.jsonl"),
            "vlm": os.path.join(d, f"{tag}.smolvlm500m.jsonl"),
            "blank": os.path.join(d, "blank.smolvlm500m.jsonl")}


def tag_of(seed: int, n: int) -> str:
    return f"{P.DOMAIN}-seed{seed}-n{n}"


COMPARED_KEYS = ("protocol", "data", "arms", "contrasts", "by_class", "by_field",
                 "predictions", "records")


def frozen_divergence(got: dict, want: dict,
                      keys: tuple[str, ...] = COMPARED_KEYS) -> tuple[list[str], list[str]]:
    """Cell-level comparison against a frozen artifact — see
    `habeas_forge.score.frozen_divergence`. `hard` paths are true mismatches;
    `legacy` paths are exactly the pre-2026-12-08 vacuous perfect-1.0 cells of
    zero-denominator ratios, which the corrected scorer recomputes as null."""
    from habeas_forge.score import frozen_divergence as _divergence
    return _divergence(got, want, keys)
