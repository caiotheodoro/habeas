"""Canonical task-data derivation for the planned head-to-head.

This module is deterministic offline machinery only. It calls no model,
provider, network, credential, or inference surface.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import stat
from collections.abc import Mapping
from pathlib import Path
from typing import Any

from .head_to_head import (
    FLOOR_ARMS,
    FLOOR_TO_BASELINE,
    GOVERNED_SCORER_SHA256,
    canonical_json_sha256,
)

_DATASET_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]*$")


def _same_file(a: os.stat_result, b: os.stat_result) -> bool:
    return (a.st_dev, a.st_ino) == (b.st_dev, b.st_ino)


def _read_canonical_task_file(data_dir: str, dataset: str) -> tuple[bytes, str]:
    """Open the dataset through component-wise no-follow directory custody.

    Traversal uses directory file descriptors and compares the stat identity of
    every component with the descriptor actually opened. A symlink, dangling
    component, non-directory path component, hardlinked/nonregular dataset file,
    permission failure, stat/open mismatch, or missing descriptor-custody support
    is therefore ambiguous input rather than a silently followed path.
    """
    if not isinstance(data_dir, str) or not data_dir:
        raise ValueError("canonical input data directory is absent or not a path string")
    absolute = os.path.abspath(data_dir)
    parts = Path(absolute).parts
    if not parts or parts[0] != os.sep:
        raise ValueError(f"canonical input data directory cannot be made exact: {data_dir}")
    missing = [name for name in ("O_DIRECTORY", "O_NOFOLLOW") if not hasattr(os, name)]
    if missing or os.open not in os.supports_dir_fd or os.stat not in os.supports_dir_fd:
        raise ValueError("canonical input data custody requires directory-descriptor no-follow support")
    dir_flags = os.O_RDONLY | os.O_DIRECTORY | os.O_NOFOLLOW
    file_flags = os.O_RDONLY | os.O_NOFOLLOW | getattr(os, "O_NONBLOCK", 0)
    try:
        real = os.path.realpath(absolute, strict=True)
    except (OSError, RuntimeError) as exc:
        raise ValueError(f"canonical input data directory is dangling or realpath-ambiguous: {data_dir}") from exc
    if real != absolute:
        raise ValueError(f"canonical input data directory is symlinked, substituted, or realpath-inconsistent rather than the exact supplied path: {data_dir}")
    try:
        parent_fd = os.open(os.sep, dir_flags)
    except OSError as exc:
        raise ValueError("canonical input data custody cannot open the filesystem root without following links") from exc
    file_fd: int | None = None
    try:
        current = os.sep
        for part in parts[1:]:
            current = os.path.join(current, part)
            try:
                st = os.stat(part, dir_fd=parent_fd, follow_symlinks=False)
            except OSError as exc:
                raise ValueError(f"canonical input data path component is dangling or unstattable: {current}") from exc
            if stat.S_ISLNK(st.st_mode):
                raise ValueError(f"canonical input data path has a symlinked component: {current}")
            if not stat.S_ISDIR(st.st_mode):
                raise ValueError(f"canonical input data path component is not a directory: {current}")
            try:
                child_fd = os.open(part, dir_flags, dir_fd=parent_fd)
            except OSError as exc:
                raise ValueError(f"canonical input data path component cannot be opened without redirection: {current}") from exc
            try:
                opened = os.fstat(child_fd)
                if not stat.S_ISDIR(opened.st_mode) or not _same_file(st, opened):
                    raise ValueError(f"canonical input data path component was substituted during custody inspection: {current}")
            except Exception:
                os.close(child_fd)
                raise
            os.close(parent_fd)
            parent_fd = child_fd
        name = dataset + ".jsonl"
        path = os.path.join(absolute, name)
        if not os.path.lexists(path):
            raise ValueError(f"canonical input data is absent: {path}")
        try:
            st = os.stat(name, dir_fd=parent_fd, follow_symlinks=False)
        except OSError as exc:
            raise ValueError(f"canonical input data type is ambiguous: {path}") from exc
        if stat.S_ISLNK(st.st_mode) or not stat.S_ISREG(st.st_mode) or st.st_nlink != 1:
            raise ValueError(f"canonical input data is symlinked, hardlinked, or nonregular: {path}")
        try:
            file_fd = os.open(name, file_flags, dir_fd=parent_fd)
        except OSError as exc:
            raise ValueError(f"canonical input data cannot be opened without redirection: {path}") from exc
        opened = os.fstat(file_fd)
        if not stat.S_ISREG(opened.st_mode) or opened.st_nlink != 1 or not _same_file(st, opened):
            raise ValueError(f"canonical input data was substituted during custody inspection: {path}")
        with os.fdopen(file_fd, "rb", closefd=True) as f:
            file_fd = None
            return f.read(), path
    finally:
        os.close(parent_fd)
        if file_fd is not None:
            os.close(file_fd)


def _json_object_no_duplicate_keys(raw: bytes, path: str, line_no: int) -> Any:
    def hook(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
        keys = [k for k, _ in pairs]
        if len(keys) != len(set(keys)):
            raise ValueError("duplicate object key")
        return dict(pairs)

    try:
        text = raw.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise ValueError(f"{path}:{line_no}: canonical input is not UTF-8") from exc
    try:
        return json.loads(text, object_pairs_hook=hook)
    except (json.JSONDecodeError, ValueError) as exc:
        raise ValueError(f"{path}:{line_no}: malformed canonical task JSON or duplicate object key") from exc


def derive_h2h_data(data_dir: str, dataset: str, items: list[str] | None = None) -> dict[str, Any]:
    """Deterministically derive input, oracle, and floor bits from canonical tasks.

    The canonical dataset is ``<data_dir>/<dataset>.jsonl`` containing one
    forge Task per line. This is the only production floor path; input JSON
    cannot supply floor bits.
    """
    import habeas_forge.score as score_module
    from habeas_forge.schema import Task, task_dump_legacy_json
    from habeas_forge.score import score_predictions

    from .baselines import make_arms

    score_path = getattr(score_module, "__file__", None)
    if not isinstance(score_path, str):
        raise ValueError("governed scorer source is unavailable; floor derivation is ambiguous")
    with open(score_path, "rb") as f:
        scorer_sha256 = hashlib.sha256(f.read()).hexdigest()
    if scorer_sha256 != GOVERNED_SCORER_SHA256:
        raise ValueError("governed scorer source bytes do not match the registered scorer hash")

    if not _DATASET_RE.fullmatch(dataset) or dataset in {".", ".."}:
        raise ValueError(f"canonical dataset name is unsafe or outside the closed vocabulary: {dataset!r}")
    blob, path = _read_canonical_task_file(data_dir, dataset)
    if not blob:
        raise ValueError(f"{path}: canonical input is empty")
    if not blob.endswith(b"\n"):
        raise ValueError(f"{path}: canonical input lacks its terminal LF")
    lines = blob[:-1].split(b"\n")
    tasks: list[Task] = []
    for line_no, raw in enumerate(lines, 1):
        if not raw:
            raise ValueError(f"{path}:{line_no}: blank line in canonical input")
        obj = _json_object_no_duplicate_keys(raw, path, line_no)
        try:
            task = Task.model_validate(obj)
        except Exception as exc:
            raise ValueError(f"{path}:{line_no}: canonical task schema validation failed") from exc
        canonical = task_dump_legacy_json(task).encode("utf-8")
        if raw != canonical:
            raise ValueError(f"{path}:{line_no}: noncanonical or ignored task bytes are inadmissible")
        tasks.append(task)
    ids = [t.task_id for t in tasks]
    if len(set(ids)) != len(ids):
        raise ValueError(f"{path}: canonical task ids are duplicated")
    if items is not None and ids != items:
        raise ValueError(f"{dataset}: canonical data grid does not exactly match the declared item order")
    arms = make_arms([])
    input_hashes = {t.task_id: hashlib.sha256(task_dump_legacy_json(t).encode()).hexdigest() for t in tasks}
    oracle_label_hashes = {
        t.task_id: canonical_json_sha256(t.expected.model_dump(mode="json")) for t in tasks
    }
    floor_correct: dict[str, dict[str, bool]] = {}
    for floor in FLOOR_ARMS:
        arm = arms[FLOOR_TO_BASELINE[floor]]
        floor_correct[floor] = {
            t.task_id: bool(score_predictions(t.expected, arm(t))["exact_instance_multiset"])
            for t in tasks
        }
    tasks_sha256 = hashlib.sha256(blob).hexdigest()
    return {"input_hashes": input_hashes, "oracle_label_hashes": oracle_label_hashes,
            "floor_correct": floor_correct, "tasks_sha256": tasks_sha256}


def derive_h2h_datasets(data_dir: str, datasets: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    out = {}
    for dataset, spec in datasets.items():
        items = spec.get("items") if isinstance(spec, Mapping) else None
        out[dataset] = derive_h2h_data(data_dir, dataset, items if isinstance(items, list) else None)
    return out
