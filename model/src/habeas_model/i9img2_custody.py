"""Freeze, seed-custody, and ancestry guards for I9-IMG 2 prefreeze machinery."""
from __future__ import annotations

import json
import os
import re
import subprocess
from collections.abc import Callable

from . import i9_protocol_2 as P2
from .i9_image_2_paths import paths_v2

GitRunner = Callable[[list[str]], subprocess.CompletedProcess[str]]


class FreezePreconditionError(RuntimeError):
    """Raised when generation or measurement custody is not exactly proven."""


def _git_runner(args: list[str]) -> subprocess.CompletedProcess[str]:
    return subprocess.run(["git", *args], capture_output=True, text=True, check=False)


def _runner_text(runner: GitRunner, args: list[str]) -> tuple[int, str]:
    r = runner(args)
    return r.returncode, (r.stdout or "").strip()


_SEED_USE_RE = re.compile(r"(?i)\bseed[\"'=:_\s-]*4409\b")


def seed_use_filesystem_hits(results_dir: str) -> list[str]:
    """Local untracked/tracked custody scan for contextual seed-4409 use.

    This deliberately is not a bare substring scan: random hashes and sizes can
    contain 4409 without being a seed. Exact `seed4409`-style generation uses
    and filenames are custody evidence.
    """
    roots = [os.path.abspath(results_dir)]
    parent = os.path.dirname(roots[0])
    forge = os.path.join(parent, "forge")
    if os.path.isdir(forge):
        roots.append(forge)
    hits: list[str] = []
    for root in roots:
        if not os.path.isdir(root):
            continue
        for dirpath, _dirs, files in os.walk(root):
            for name in files:
                path = os.path.join(dirpath, name)
                if "seed4409" in name or _SEED_USE_RE.search(name):
                    hits.append(path)
                    continue
                try:
                    if os.path.getsize(path) <= 2_000_000:
                        with open(path, encoding="utf-8", errors="strict") as f:
                            if _SEED_USE_RE.search(f.read()):
                                hits.append(path)
                except (OSError, UnicodeDecodeError):
                    hits.append(path + " (unreadable custody scan)")
    return sorted(set(hits))

def generation_precondition_errors(results_dir: str, page_dir: str, spend_test_seed: bool,
                                   runner: GitRunner = _git_runner) -> list[str]:
    """Every locally checkable seed/freeze/custody precondition failure."""
    errors: list[str] = []
    for hit in seed_use_filesystem_hits(results_dir):
        errors.append(f"seed-use custody scan hit: {hit}")
    if not spend_test_seed:
        errors.append("explicit --spend-test-seed is absent")
    p = paths_v2(results_dir)
    for key in ("tasks", "pages", "ocr", "vlm", "donut", "donut_wrong", "donut_blank"):
        if os.path.exists(p[key]):
            errors.append(f"seed-custody path already exists: {p[key]}")
    seed_tag = os.path.basename(p["tasks"]).removesuffix(".tasks.jsonl")
    image_dir = os.path.dirname(p["tasks"])
    if os.path.isdir(image_dir):
        prior = sorted(name for name in os.listdir(image_dir) if name.startswith(seed_tag))
        for name in prior:
            errors.append(f"seed-custody path already exists: {os.path.join(image_dir, name)}")
    study_artifact = os.path.join(os.path.abspath(results_dir), "i9-image-2-study.json")
    if os.path.exists(study_artifact):
        errors.append(f"seed-custody path already exists: {study_artifact}")
    if os.path.isdir(page_dir) and os.listdir(page_dir):
        errors.append(f"page directory is not empty: {page_dir}")

    code, tag_type = _runner_text(runner, ["cat-file", "-t", P2.FREEZE_TAG])
    if code != 0 or tag_type != "tag":
        errors.append(f"{P2.FREEZE_TAG} is not a local annotated/signed tag object")
    code, tag_object = _runner_text(runner, ["rev-parse", f"refs/tags/{P2.FREEZE_TAG}"])
    if code != 0 or not tag_object:
        errors.append(f"{P2.FREEZE_TAG} object cannot be resolved")
    code, tag_commit = _runner_text(runner, ["rev-parse", f"{P2.FREEZE_TAG}^{{commit}}"])
    if code != 0 or not tag_commit:
        errors.append(f"{P2.FREEZE_TAG} does not resolve to a commit")
    code, head = _runner_text(runner, ["rev-parse", "HEAD"])
    if code != 0 or not head:
        errors.append("HEAD cannot be resolved")
    else:
        if tag_commit and head == tag_commit:
            errors.append("HEAD is the protocol tag commit rather than strictly descending from it")
        code, _ = _runner_text(runner, ["merge-base", "--is-ancestor", P2.FREEZE_TAG, "HEAD"])
        if code != 0:
            errors.append("HEAD does not descend from the protocol tag")
    code, remote = _runner_text(runner, ["ls-remote", "origin", f"refs/tags/{P2.FREEZE_TAG}"])
    remote_fields = remote.split()
    if code != 0 or len(remote_fields) < 2:
        errors.append(f"{P2.FREEZE_TAG} is not visible on origin; push proof is absent")
    elif tag_object and remote_fields[0] != tag_object:
        errors.append("origin tag object differs from the local annotated tag object")
    code, status = _runner_text(runner, ["status", "--porcelain"])
    if code != 0 or status:
        errors.append("the generation tree is dirty or git status is ambiguous")

    code, seed_hits = _runner_text(runner, ["grep", "-n", "-i", "-E", r"seed([\"' :=_-]*)4409([^0-9]|$)", "--", ":(top)results", ":(top)forge"])
    if code == 0 and seed_hits:
        errors.append("seed 4409 already appears under results/ or forge/: custody is not unused")
    elif code not in (0, 1):
        errors.append("seed-use scan is ambiguous")
    return errors


def require_generation_preconditions(results_dir: str, page_dir: str, spend_test_seed: bool,
                                     runner: GitRunner = _git_runner) -> None:
    errors = generation_precondition_errors(results_dir, page_dir, spend_test_seed, runner)
    if errors:
        raise FreezePreconditionError("seed 4409 generation refuses custody: " + "; ".join(errors))


def seed_file_ancestry_errors(results_dir: str, runner: GitRunner = _git_runner) -> list[str]:
    """Fail-closed git ancestry check for the future spent-seed files."""
    errors: list[str] = []
    p = paths_v2(results_dir)
    if not os.path.exists(p["tasks"]):
        return ["seed-4409 task file is absent; no spent seed exists to validate"]
    code, root = _runner_text(runner, ["rev-parse", "--show-toplevel"])
    if code != 0 or not root:
        return ["git checkout root is unavailable"]
    rel = os.path.relpath(os.path.abspath(p["tasks"]), root)
    _code, tag_commit = _runner_text(runner, ["rev-parse", f"{P2.FREEZE_TAG}^{{commit}}"])
    code, file_commit = _runner_text(runner, ["rev-list", "-1", "HEAD", "--", rel])
    if code != 0 or not file_commit:
        errors.append("no commit adding the seed-4409 task file is visible")
    else:
        if tag_commit and file_commit == tag_commit:
            errors.append("the commit adding the task file is the tag commit, not a post-freeze descent")
        code, _ = _runner_text(runner, ["merge-base", "--is-ancestor", P2.FREEZE_TAG, file_commit])
        if code != 0:
            errors.append("the commit adding the task file does not descend from the protocol tag")
    if os.path.exists(p["pages"]):
        with open(p["pages"], encoding="utf-8") as f:
            manifest = json.load(f)
        generated = manifest.get("generated_at_commit")
        if not generated:
            errors.append("pages manifest has no generated_at_commit")
        else:
            if tag_commit and str(generated) == tag_commit:
                errors.append("manifest generated_at_commit is the tag commit, not a post-freeze descent")
            code, _ = _runner_text(runner, ["merge-base", "--is-ancestor", P2.FREEZE_TAG, str(generated)])
            if code != 0:
                errors.append("manifest generated_at_commit does not descend from the protocol tag")
    else:
        errors.append("pages manifest is absent")
    return errors


def measurement_custody_errors(results_dir: str, runner: GitRunner = _git_runner) -> list[str]:
    """Post-generation measurement custody facts required before any recorder."""
    errors = seed_file_ancestry_errors(results_dir, runner)
    code, status = _runner_text(runner, ["status", "--porcelain"])
    if code != 0 or status:
        errors.append("measurement tree is dirty or git status is ambiguous")
    return errors

