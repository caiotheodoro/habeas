"""Canonical task-data derivation for the planned head-to-head.

This module is deterministic offline machinery only. It calls no model,
provider, network, credential, or inference surface.
"""
from __future__ import annotations

import hashlib
import os
import re
import stat
from collections.abc import Mapping
from typing import Any

from .head_to_head import (
    FLOOR_ARMS,
    FLOOR_TO_BASELINE,
    GOVERNED_SCORER_SHA256,
    canonical_json_sha256,
)

_DATASET_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.-]*$")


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
    if os.path.islink(data_dir):
        raise ValueError(f"canonical input data directory is symlinked: {data_dir}")
    path = os.path.join(data_dir, dataset + ".jsonl")
    if not os.path.lexists(path):
        raise ValueError(f"canonical input data is absent: {path}")
    try:
        st = os.lstat(path)
    except OSError as exc:
        raise ValueError(f"canonical input data type is ambiguous: {path}") from exc
    if stat.S_ISLNK(st.st_mode) or not stat.S_ISREG(st.st_mode) or st.st_nlink != 1:
        raise ValueError(f"canonical input data is symlinked, hardlinked, or nonregular: {path}")
    tasks: list[Task] = []
    with open(path, encoding="utf-8") as f:
        for line_no, line in enumerate(f, 1):
            if not line.strip():
                raise ValueError(f"{path}:{line_no}: blank line in canonical input")
            tasks.append(Task.model_validate_json(line))
    if not tasks:
        raise ValueError(f"{path}: canonical input is empty")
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
    with open(path, "rb") as f:
        tasks_sha256 = hashlib.sha256(f.read()).hexdigest()
    return {"input_hashes": input_hashes, "oracle_label_hashes": oracle_label_hashes,
            "floor_correct": floor_correct, "tasks_sha256": tasks_sha256}


def derive_h2h_datasets(data_dir: str, datasets: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    out = {}
    for dataset, spec in datasets.items():
        items = spec.get("items") if isinstance(spec, Mapping) else None
        out[dataset] = derive_h2h_data(data_dir, dataset, items if isinstance(items, list) else None)
    return out
