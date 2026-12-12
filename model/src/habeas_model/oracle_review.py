"""Validation, custody, and scoring for the synthetic I-9 oracle-review instrument.

This module validates returned-sheet shape and scores reviewer/oracle agreement
only after strict input custody passes. It creates no human evidence by itself:
only a real qualified reviewer returning a governed frozen sheet can create
review evidence. Scoring calls no model, OCR, network, or legal authority.
"""
from __future__ import annotations

import csv
import io
import math
import os
import re
import statistics
import subprocess
import sys
from pathlib import Path
from typing import cast

import click
from habeas_forge.score import exact_binomial_ci as clopper_pearson

from .oracle_review_custody import canonical_csv_bytes, parse_json_strict, read_regular_file, sha256_bytes, snapshot_tree, strict_utf8_lf
from .oracle_review_packet import (
    BOUNDARY_QUOTA,
    CLASSES,
    LINKAGE_HEADER,
    METADATA_HEADER,
    PASS_QUOTA,
    POOL_N,
    QUALIFICATIONS,
    RELATIONSHIPS,
    REVIEW_SEED,
    SHEET_HEADER,
    TOTAL_N,
    TYPE_NAMES,
    TYPE_QUOTA,
    boundary_forms,
    select_sample,
    verify_packet,
    write_sample,
)
from .oracle_review_score import bootstrap_kappa as _bootstrap_kappa
from .oracle_review_score import cohens_kappa as _kappa

BOOTSTRAP_REPLICATES = 2000
BOOTSTRAP_SEED = 0
EMAIL_RE = re.compile(r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b", re.I)
HEX64_RE = re.compile(r"[0-9a-f]{64}\Z")
PACKET_MANIFEST_KEYS = {"schema", "packet_family", "ordering", "self_hash", "files"}
PACKET_FILE_KEYS = {"path", "bytes", "sha256"}
INPUT_MANIFEST_KEYS = {"schema", "packet_family", "sample_tasks_jsonl", "task_row_sha256", "selection_counts", "exclusions", "seed_selection", "source_sha256"}
EXPECTED_REVIEW_IDS = tuple(f"R{i:04d}" for i in range(1, TOTAL_N + 1))

# Sampling and packet-construction API compatibility: these names are imported
# here so callers have one public module surface.
__all__ = [
    "BOUNDARY_QUOTA", "LINKAGE_HEADER", "METADATA_HEADER", "PASS_QUOTA", "POOL_N",
    "REVIEW_SEED", "SHEET_HEADER", "TOTAL_N", "TYPE_NAMES", "TYPE_QUOTA", "boundary_forms", "cli",
    "score_sheet", "select_sample", "validate_sheet", "verify_packet", "write_sample",
]


def _read_bytes_no_email(path: str | Path, label: str) -> bytes:
    data = read_regular_file(path, label)
    try:
        text = data.decode("utf-8", errors="replace")
    except Exception:
        text = ""
    if EMAIL_RE.search(text):
        raise ValueError(f"{label}: email-shaped string is forbidden")
    return data


def _read_csv_strict(path: str | Path, header: tuple[str, ...], label: str) -> tuple[bytes, list[dict[str, str]]]:
    data = _read_bytes_no_email(path, label)
    text = strict_utf8_lf(data, label)
    try:
        rows_raw = list(csv.reader(io.StringIO(text, newline=""), strict=True))
    except csv.Error as exc:
        raise ValueError(f"{label}: malformed CSV") from exc
    if not rows_raw or rows_raw == [[""]]:
        raise ValueError(f"{label}: blank sheet")
    if canonical_csv_bytes(rows_raw) != data:
        raise ValueError(f"{label}: noncanonical CSV bytes")
    got = tuple(rows_raw[0])
    if got != header or len(set(got)) != len(got):
        raise ValueError(f"{label}: header must be exactly {header}")
    rows = []
    for line_number, values in enumerate(rows_raw[1:], 2):
        if len(values) != len(header):
            raise ValueError(f"{label}: row {line_number} has {len(values)} fields, expected {len(header)}")
        if any(v != v.strip() for v in values):
            raise ValueError(f"{label}: row {line_number} has leading or trailing whitespace")
        if any(any(ord(c) < 32 for c in v) or "\x7f" in v for v in values):
            raise ValueError(f"{label}: row {line_number} has hidden control characters")
        rows.append(dict(zip(header, values, strict=True)))
    return data, rows


def _load_linkage(path: str | Path) -> dict[str, dict[str, object]]:
    _, rows = _read_csv_strict(path, LINKAGE_HEADER, "oracle linkage")
    ids = [row["review_id"] for row in rows]
    if len(ids) != len(set(ids)):
        raise ValueError("oracle linkage: duplicate review_id")
    if tuple(ids) != EXPECTED_REVIEW_IDS:
        raise ValueError("oracle linkage: review_id ordering or exact ID set is not canonical")
    out = {}
    for row in rows:
        if not HEX64_RE.fullmatch(row["form_sha256"]):
            raise ValueError("oracle linkage: bad form sha256")
        if row["source"] not in {"generated", "boundary"} or row["oracle_verdict"] not in {"PASS", "FLAG"}:
            raise ValueError("oracle linkage: uncontrolled source or verdict")
        parsed: dict[str, object] = dict(row)
        oracle_counts: dict[str, int] = {}
        for t in TYPE_NAMES:
            value = row[f"{t}_oracle_count"]
            if not value.isdigit():
                raise ValueError(f"oracle linkage: bad count for {t}")
            oracle_counts[t] = int(value)
        parsed["oracle_counts"] = oracle_counts
        expected = sum(oracle_counts.values())
        if (row["oracle_verdict"] == "PASS") != (expected == 0):
            raise ValueError("oracle linkage: verdict/count inconsistency")
        out[row["review_id"]] = parsed
    return out


def _json_file(path: Path, label: str) -> object:
    return parse_json_strict(read_regular_file(path, label), label)


def _exact_keys(value: object, keys: set[str], label: str) -> dict:
    if not isinstance(value, dict) or set(value) != keys:
        raise ValueError(f"{label}: wrong schema or hidden field")
    return value


_REGENERATION_CHECKED: set[tuple[str, str]] = set()


def _tree_digest(root: Path) -> str:
    actual = snapshot_tree(root, "oracle-review packet")
    payload = "".join(f"{path}\0{sha256_bytes(data)}\n" for path, data in sorted(actual.items())).encode("utf-8")
    return sha256_bytes(payload)


def _verify_input_regeneration(root: Path) -> None:
    """Require exact deterministic regeneration once per process and tree digest."""
    key = (os.path.abspath(root), _tree_digest(root))
    if key not in _REGENERATION_CHECKED:
        verify_packet(root)
        _REGENERATION_CHECKED.add(key)


def _validate_internal_custody(linkage_path: str | Path) -> dict[str, str]:
    """Validate exact regeneration plus complete internally byte-bound custody.

    Deterministic regeneration is the independent input check in this
    pre-collection machinery. A future frozen packet must additionally be
    committed before any reviewer receives it.
    """
    linkage = Path(linkage_path)
    if linkage.name != "oracle-linkage.csv" or linkage.parent.name != "internal":
        raise ValueError("oracle linkage: must be internal/oracle-linkage.csv inside the packet")
    root = linkage.parent.parent
    _verify_input_regeneration(root)
    manifest_path = root / "internal" / "packet-manifest.json"
    manifest = _exact_keys(_json_file(manifest_path, "packet manifest"), PACKET_MANIFEST_KEYS, "packet manifest")
    if manifest["schema"] != "habeas.oracle-review-packet-manifest/v2" or manifest["ordering"] != "POSIX relative path ascending":
        raise ValueError("packet manifest: wrong schema or ordering")
    if manifest["packet_family"] != "oracle_review_packet/v2":
        raise ValueError("packet manifest: wrong or superseded packet family")
    files = manifest["files"]
    if not isinstance(files, list) or not files:
        raise ValueError("packet manifest: missing file rows")
    rows = []
    for row in files:
        row = _exact_keys(row, PACKET_FILE_KEYS, "packet manifest file row")
        if not isinstance(row["path"], str) or not isinstance(row["bytes"], int) or not isinstance(row["sha256"], str):
            raise ValueError("packet manifest: wrong file-row value types")
        if not HEX64_RE.fullmatch(row["sha256"]) or row["bytes"] < 0:
            raise ValueError("packet manifest: malformed hash or byte count")
        rows.append(row)
    paths = [row["path"] for row in rows]
    if len(paths) != len(set(paths)) or paths != sorted(paths):
        raise ValueError("packet manifest: duplicate or noncanonical path ordering")
    actual = snapshot_tree(root, "oracle-review packet")
    expected_paths = sorted(set(paths) | {"internal/packet-manifest.json"})
    if sorted(actual) != expected_paths:
        raise ValueError("packet custody: file-set mismatch including hidden or extra inputs")
    for row in rows:
        data = actual[row["path"]]
        if len(data) != row["bytes"] or sha256_bytes(data) != row["sha256"]:
            raise ValueError(f"packet custody: byte mismatch for {row['path']}")
    input_manifest = _exact_keys(_json_file(root / "internal" / "input-manifest.json", "input manifest"),
                                 INPUT_MANIFEST_KEYS, "input manifest")
    if input_manifest["schema"] != "habeas.oracle-review-input/v2":
        raise ValueError("input manifest: wrong schema")
    if input_manifest["packet_family"] != "oracle_review_packet/v2":
        raise ValueError("input manifest: wrong or superseded packet family")
    counts = input_manifest.get("selection_counts")
    if counts != {"generated_type_rows": 80, "generated_pass_rows": 20, "boundary_rows": 10, "total_rows": TOTAL_N}:
        raise ValueError("input manifest: sample counts are not the governed exact counts")
    if set(input_manifest["sample_tasks_jsonl"]) != {"path", "rows", "sha256"}:
        raise ValueError("input manifest: wrong sample-tasks schema or hidden field")
    if input_manifest["sample_tasks_jsonl"]["path"] != "internal/sample.tasks.jsonl" or input_manifest["sample_tasks_jsonl"]["rows"] != TOTAL_N:
        raise ValueError("input manifest: wrong sample-tasks path or row count")
    if set(input_manifest["seed_selection"]) != {"text", "rule"} or set(input_manifest["exclusions"]) != {"type_rows", "pass_rows", "boundary_rows"}:
        raise ValueError("input manifest: wrong seed-selection or exclusion schema")
    task_rows = input_manifest.get("task_row_sha256")
    if not isinstance(task_rows, list) or len(task_rows) != TOTAL_N:
        raise ValueError("input manifest: wrong task-row count")
    if any(not isinstance(row, dict) or set(row) != {"selection_index", "task_id", "sha256"} for row in task_rows):
        raise ValueError("input manifest: wrong task-row schema or hidden field")
    indices = [row.get("selection_index") for row in task_rows]
    task_ids = [row.get("task_id") for row in task_rows]
    row_hashes = [row.get("sha256") for row in task_rows]
    if indices != list(range(TOTAL_N)) or len(task_ids) != len(set(task_ids)) or any(not HEX64_RE.fullmatch(str(h)) for h in row_hashes):
        raise ValueError("input manifest: duplicate, malformed, or noncanonical task ordering")
    task_lines = actual["internal/sample.tasks.jsonl"].splitlines(keepends=True)
    if len(task_lines) != TOTAL_N or [sha256_bytes(line) for line in task_lines] != row_hashes:
        raise ValueError("input manifest: task row hashes do not bind the canonical input rows")
    sampling = _json_file(root / "internal" / "sampling-metadata.json", "sampling metadata")
    if not isinstance(sampling, dict) or sampling.get("total_n") != TOTAL_N or not HEX64_RE.fullmatch(str(sampling.get("blank_sheet_sha256"))):
        raise ValueError("sampling metadata: wrong schema or blank-sheet hash")
    source_hashes = input_manifest.get("source_sha256")
    expected_source_keys = {"verify_py", "generate_py", "schema_py", "oracle_review_packet_py", "oracle_review_custody_py", "i9_image_py", "i9_common_py", "i9_layout_py"}
    if not isinstance(source_hashes, dict) or set(source_hashes) != expected_source_keys or any(not HEX64_RE.fullmatch(str(source_hashes.get(key))) for key in expected_source_keys):
        raise ValueError("input manifest: missing or malformed source hash")
    for key, module_name in {"oracle_review_packet_py": "habeas_model.oracle_review_packet",
                             "oracle_review_custody_py": "habeas_model.oracle_review_custody"}.items():
        module_file = getattr(sys.modules.get(module_name), "__file__", None)
        if not module_file or sha256_bytes(Path(module_file).read_bytes()) != source_hashes[key]:
            raise ValueError("oracle-review instrument source changed after packet construction; refusing silent recomputation")
    return {"blank_sheet_sha256": str(sampling["blank_sheet_sha256"]),
            "verify_py_sha256": str(source_hashes["verify_py"]),
            "packet_manifest_sha256": sha256_bytes(read_regular_file(manifest_path, "packet manifest"))}


def _validate_sheet_rows(rows: list[dict[str, str]], linkage: dict[str, dict[str, object]],
                         allow_blank_minutes: bool) -> dict[str, dict[str, object]]:
    if not rows:
        raise ValueError("returned sheet: blank sheet")
    seen = set()
    parsed = {}
    response_columns = [c for c in SHEET_HEADER if c != "review_id"]
    if all(all(row[c] == "" for c in response_columns) for row in rows):
        raise ValueError("returned sheet: blank sheet")
    for row in rows:
        rid = row["review_id"]
        if rid in seen:
            raise ValueError(f"returned sheet: duplicate review_id {rid}")
        seen.add(rid)
        if rid not in linkage:
            raise ValueError(f"returned sheet: unknown review_id {rid}")
        if row["verdict"] not in {"PASS", "FLAG"}:
            raise ValueError(f"{rid}: verdict must be PASS or FLAG")
        counts: dict[str, int] = {}
        classes: dict[str, str] = {}
        for t in TYPE_NAMES:
            raw_count = row[f"{t}_count"]
            if not raw_count.isdigit():
                raise ValueError(f"{rid}: {t} count must be a nonnegative integer")
            count = int(raw_count)
            counts[t] = count
            cls = row[f"{t}_class"]
            if count == 0 and cls != "":
                raise ValueError(f"{rid}: {t} class must be blank when count is zero")
            if count > 0:
                if cls not in CLASSES:
                    raise ValueError(f"{rid}: {t} class must be technical, substantive, or uncertain")
                classes[t] = cls
        total = sum(counts.values())
        if row["verdict"] == "PASS" and total != 0:
            raise ValueError(f"{rid}: nonzero counts on PASS")
        if row["verdict"] == "FLAG" and total == 0:
            raise ValueError(f"{rid}: FLAG requires a positive count")
        minutes_raw = row["minutes"]
        if minutes_raw == "":
            if not allow_blank_minutes:
                raise ValueError(f"{rid}: minutes are required")
            minutes = None
        else:
            try:
                minutes = float(minutes_raw)
            except ValueError:
                raise ValueError(f"{rid}: minutes must be a nonnegative number") from None
            if not math.isfinite(minutes) or minutes < 0:
                raise ValueError(f"{rid}: minutes must be a nonnegative number")
        parsed[rid] = {"counts": counts, "classes": classes, "verdict": row["verdict"], "minutes": minutes}
    missing = sorted(set(linkage) - seen)
    if missing:
        raise ValueError("returned sheet: missing review_id " + ",".join(missing))
    if seen != set(linkage):
        raise ValueError("returned sheet: exact review_id set mismatch")
    return parsed


def _validate_metadata(path: str | Path, sheet_data: bytes, blank_sha256: str) -> dict[str, str]:
    data, rows = _read_csv_strict(path, METADATA_HEADER, "reviewer metadata")
    del data
    if len(rows) != 1:
        raise ValueError("reviewer metadata: exactly one row is required")
    row = rows[0]
    if not row["reviewer_index"].isdigit() or int(row["reviewer_index"]) < 1:
        raise ValueError("reviewer metadata: reviewer_index must be a positive integer")
    if row["qualification_category"] not in QUALIFICATIONS:
        raise ValueError("reviewer metadata: uncontrolled qualification category")
    if row["relationship_to_owner_category"] not in RELATIONSHIPS:
        raise ValueError("reviewer metadata: uncontrolled relationship category")
    if not HEX64_RE.fullmatch(row["blank_sheet_sha256"]) or row["blank_sheet_sha256"] != blank_sha256:
        raise ValueError("reviewer metadata: blank sheet sha256 does not match the frozen blank sheet")
    if not HEX64_RE.fullmatch(row["returned_sheet_sha256"]) or row["returned_sheet_sha256"] != sha256_bytes(sheet_data):
        raise ValueError("reviewer metadata: returned-sheet byte hash does not match the sheet bytes")
    return row


def _current_verify_sha256() -> str:
    module = sys.modules.get("habeas_forge.verify")
    filename = getattr(module, "__file__", None)
    if not filename:
        raise ValueError("current verify source is unavailable")
    return sha256_bytes(Path(filename).read_bytes())


def _assert_committed_bytes(path: str | Path, label: str) -> None:
    """Require working-tree bytes to be exactly a tracked HEAD blob.

    This is a local custody check only. It never pushes, writes refs, or treats
    a repository operation as reviewer evidence.
    """
    p = Path(path)
    if not p.is_absolute():
        p = Path.cwd() / p
    parent = p.parent
    try:
        root_proc = subprocess.run(["git", "-C", str(parent), "rev-parse", "--show-toplevel"],
                                   text=True, capture_output=True, check=False)
    except OSError as exc:
        raise ValueError(f"{label}: git custody check is unavailable") from exc
    if root_proc.returncode != 0:
        raise ValueError(f"{label}: bytes are not committed unchanged in a git HEAD")
    root = Path(root_proc.stdout.strip())
    try:
        rel = p.relative_to(root).as_posix()
    except ValueError as exc:
        raise ValueError(f"{label}: bytes are not committed unchanged in a git HEAD") from exc
    if not rel or rel.startswith("../") or ":" in rel or "\n" in rel or "\x00" in rel:
        raise ValueError(f"{label}: unsafe committed-custody path")
    tracked = subprocess.run(["git", "-C", str(root), "ls-files", "--error-unmatch", "--", rel],
                             text=True, capture_output=True, check=False)
    if tracked.returncode != 0:
        raise ValueError(f"{label}: bytes are not committed unchanged in a git HEAD")
    blob = subprocess.run(["git", "-C", str(root), "cat-file", "blob", f"HEAD:{rel}"],
                          capture_output=True, check=False)
    if blob.returncode != 0 or blob.stdout != p.read_bytes():
        raise ValueError(f"{label}: bytes are not committed unchanged in a git HEAD")


def _validate_sheet_detailed(sheet_path: str | Path, metadata_path: str | Path,
                             linkage_path: str | Path, allow_blank_minutes: bool = False) -> tuple[dict[str, dict[str, object]], dict[str, str], str, dict[str, str]]:
    custody = _validate_internal_custody(linkage_path)
    if _current_verify_sha256() != custody["verify_py_sha256"]:
        raise ValueError("oracle source changed after packet construction; refusing silent recomputation")
    linkage = _load_linkage(linkage_path)
    sheet_data, rows = _read_csv_strict(sheet_path, SHEET_HEADER, "returned sheet")
    parsed = _validate_sheet_rows(rows, linkage, allow_blank_minutes)
    metadata = _validate_metadata(metadata_path, sheet_data, custody["blank_sheet_sha256"])
    _assert_committed_bytes(sheet_path, "returned sheet")
    _assert_committed_bytes(metadata_path, "reviewer metadata")
    return parsed, metadata, sha256_bytes(sheet_data), custody


def validate_sheet(sheet_path: str | Path, metadata_path: str | Path,
                   linkage_path: str | Path, allow_blank_minutes: bool = False) -> dict[str, dict[str, object]]:
    """Fail-closedly validate a returned sheet, categorical metadata, and packet custody."""
    parsed, _, _, _ = _validate_sheet_detailed(sheet_path, metadata_path, linkage_path, allow_blank_minutes)
    return parsed


def _minutes_summary(values: list[float | None]) -> dict[str, object]:
    reported = sorted(x for x in values if x is not None)
    if not reported:
        return {"total": 0.0, "mean": None, "median": None, "q1": None, "q3": None, "iqr": None, "n_reported": 0}
    med = statistics.median(reported)
    mid = len(reported) // 2
    lower = reported[:mid]
    upper = reported[mid:] if len(reported) % 2 == 0 else reported[mid + 1:]
    q1 = statistics.median(lower) if lower else reported[0]
    q3 = statistics.median(upper) if upper else reported[-1]
    return {"total": sum(reported), "mean": sum(reported) / len(reported), "median": med,
            "q1": q1, "q3": q3, "iqr": q3 - q1, "n_reported": len(reported)}


def score_sheet(sheet_path: str | Path, metadata_path: str | Path,
                linkage_path: str | Path,
                second_sheet_path: str | Path | None = None,
                second_metadata_path: str | Path | None = None) -> dict:
    """Rescore one or two validated sheets against the internal oracle linkage."""
    linkage = _load_linkage(linkage_path)
    first, first_meta, sheet_sha256, custody = _validate_sheet_detailed(sheet_path, metadata_path, linkage_path)
    sheets = [first]
    second_meta = None
    second_sheet_sha256 = None
    if second_sheet_path or second_metadata_path:
        if not (second_sheet_path and second_metadata_path):
            raise ValueError("second sheet and second metadata must be supplied together")
        second, second_meta, second_sheet_sha256, _ = _validate_sheet_detailed(second_sheet_path, second_metadata_path, linkage_path)
        sheets.append(second)
        if first_meta["reviewer_index"] == second_meta["reviewer_index"]:
            raise ValueError("second reviewer metadata must use a distinct reviewer_index")
    order = sorted(linkage)
    oracle_counts = {rid: linkage[rid]["oracle_counts"] for rid in order}
    pred = sheets[0]
    exact_set_hits: list[bool] = []
    count_vector_hits: list[bool] = []
    oracle_positive_count_hits: list[bool] = []
    cell_count_hits: list[bool] = []
    paired_kappa: list[tuple[list[int], list[int]]] = []
    disagreements = []
    per_type = {}
    minutes: list[float | None] = []
    for t in TYPE_NAMES:
        per_type[t] = {"oracle_positive_reviewer_zero": 0, "oracle_zero_reviewer_positive": 0,
                       "positive_count_mismatch": 0, "oracle_instances": 0, "reviewer_instances": 0}
    for rid in order:
        gold_counts = cast(dict[str, int], oracle_counts[rid])
        mine = cast(dict[str, int], pred[rid]["counts"])
        minutes_value = cast(float | None, pred[rid]["minutes"])
        gold_set = {t for t, n in gold_counts.items() if n}
        pred_set = {t for t, n in mine.items() if n}
        exact_set_hits.append(gold_set == pred_set)
        count_vector_hits.append(all(gold_counts[t] == mine[t] for t in TYPE_NAMES))
        if gold_set != pred_set:
            disagreements.append({"review_id": rid, "oracle_types": sorted(gold_set), "reviewer_types": sorted(pred_set),
                                  "oracle_counts": {t: gold_counts[t] for t in sorted(gold_set) if gold_counts[t]},
                                  "reviewer_counts": {t: mine[t] for t in sorted(pred_set) if mine[t]}})
        paired_kappa.append(([int(t in gold_set) for t in TYPE_NAMES], [int(t in pred_set) for t in TYPE_NAMES]))
        minutes.append(minutes_value)
        for t in TYPE_NAMES:
            gold_n, pred_n = gold_counts[t], mine[t]
            cell_count_hits.append(gold_n == pred_n)
            per_type[t]["oracle_instances"] += gold_n
            per_type[t]["reviewer_instances"] += pred_n
            if gold_n and not pred_n:
                per_type[t]["oracle_positive_reviewer_zero"] += 1
            elif pred_n and not gold_n:
                per_type[t]["oracle_zero_reviewer_positive"] += 1
            elif gold_n and pred_n and gold_n != pred_n:
                per_type[t]["positive_count_mismatch"] += 1
            if gold_n:
                oracle_positive_count_hits.append(gold_n == pred_n)
    n = len(order)
    exact_k = sum(exact_set_hits)
    vector_k = sum(count_vector_hits)
    positive_count_k = sum(oracle_positive_count_hits)
    cell_count_k = sum(cell_count_hits)
    floor_k = sum(not any(cast(dict[str, int], pred[rid]["counts"]).values()) for rid in order)
    kappa = _kappa(paired_kappa)
    out = {
        "schema": "habeas.oracle-review-score/v2",
        "status": "pre-fix agreement only; not legal validation; no oracle, claims, or results edited",
        "n_forms": n,
        "reviewer": {"reviewer_index": int(first_meta["reviewer_index"]),
                     "qualification_category": first_meta["qualification_category"],
                     "relationship_to_owner_category": first_meta["relationship_to_owner_category"]},
        "sheet_sha256": sheet_sha256,
        "blank_sheet_sha256": custody["blank_sheet_sha256"],
        "packet_manifest_sha256": custody["packet_manifest_sha256"],
        "verify_py_sha256": custody["verify_py_sha256"],
        "exact_type_set_agreement": {"k": exact_k, "n": n, "value": exact_k / n,
                                     "clopper_pearson_95": clopper_pearson(exact_k, n)},
        "form_count_vector_agreement": {"k": vector_k, "n": n, "value": vector_k / n,
                                        "clopper_pearson_95": clopper_pearson(vector_k, n)},
        "form_type_cell_count_agreement": {
            "k": cell_count_k, "n": len(cell_count_hits), "value": cell_count_k / len(cell_count_hits),
            "clopper_pearson_95": clopper_pearson(cell_count_k, len(cell_count_hits))},
        "oracle_positive_cell_count_agreement": {
            "k": positive_count_k, "n": len(oracle_positive_count_hits),
            "value": positive_count_k / len(oracle_positive_count_hits) if oracle_positive_count_hits else None,
            "clopper_pearson_95": clopper_pearson(positive_count_k, len(oracle_positive_count_hits)) if oracle_positive_count_hits else None},
        "all_pass_floor_exact_type_set": {"k": floor_k, "n": n, "value": floor_k / n,
                                          "clopper_pearson_95": clopper_pearson(floor_k, n)},
        "cohens_kappa_form_type_cells": None if kappa is None else round(kappa, 6),
        "cohens_kappa_form_cluster_bootstrap_95": _bootstrap_kappa(paired_kappa, BOOTSTRAP_REPLICATES),
        "bootstrap_replicates": BOOTSTRAP_REPLICATES, "bootstrap_seed": BOOTSTRAP_SEED,
        "reviewer_minutes": _minutes_summary(minutes),
        "per_type_disagreements": per_type,
        "disagreements": disagreements,
    }
    if len(sheets) == 2 and second_meta is not None:
        second = sheets[1]
        pair = []
        for rid in order:
            a = cast(dict[str, int], first[rid]["counts"])
            b = cast(dict[str, int], second[rid]["counts"])
            pair.append(([int(a[t] > 0) for t in TYPE_NAMES], [int(b[t] > 0) for t in TYPE_NAMES]))
        second_kappa = _kappa(pair)
        out["second_reviewer"] = {"reviewer_index": int(second_meta["reviewer_index"]),
                                  "qualification_category": second_meta["qualification_category"],
                                  "relationship_to_owner_category": second_meta["relationship_to_owner_category"]}
        out["second_sheet_sha256"] = second_sheet_sha256
        out["second_reviewer_cohens_kappa_form_type_cells"] = None if second_kappa is None else round(second_kappa, 6)
    return out


@click.group()
def cli() -> None:
    """Pre-practitioner oracle-review instrument."""


@cli.command()
@click.option("--out", required=True, type=click.Path(file_okay=False), help="Empty caller-specified packet directory.")
def sample(out: str) -> None:
    """Write the deterministic synthetic reviewer packet and internal linkage."""
    try:
        metadata = write_sample(out)
    except ValueError as exc:
        raise click.ClickException(str(exc)) from exc
    click.echo(__import__("json").dumps({"status": metadata["status"], "rows": metadata["total_n"],
                           "blank_sheet_sha256": metadata["blank_sheet_sha256"],
                           "packet_manifest_sha256": metadata["packet_manifest_sha256"]}, sort_keys=True))


@cli.command("verify-packet")
@click.option("--packet", required=True, type=click.Path(file_okay=False), help="Packet directory to regeneration-check.")
def verify_packet_cli(packet: str) -> None:
    """Regenerate deterministic input bytes and fail on any path or byte difference."""
    try:
        result = verify_packet(packet)
    except ValueError as exc:
        raise click.ClickException(str(exc)) from exc
    click.echo(__import__("json").dumps(result, sort_keys=True))


@cli.command("validate-sheet")
@click.option("--sheet", required=True, type=click.Path(dir_okay=False))
@click.option("--metadata", required=True, type=click.Path(dir_okay=False))
@click.option("--linkage", required=True, type=click.Path(dir_okay=False))
@click.option("--allow-blank-minutes", is_flag=True, help="Only for an explicitly approved partial pilot response.")
def validate_sheet_cli(sheet: str, metadata: str, linkage: str, allow_blank_minutes: bool) -> None:
    """Strictly validate a returned sheet and its categorical metadata."""
    try:
        rows = validate_sheet(sheet, metadata, linkage, allow_blank_minutes)
    except ValueError as exc:
        raise click.ClickException(str(exc)) from exc
    click.echo(__import__("json").dumps({"status": "valid", "rows": len(rows)}, sort_keys=True))


@cli.command()
@click.option("--sheet", required=True, type=click.Path(dir_okay=False))
@click.option("--metadata", required=True, type=click.Path(dir_okay=False))
@click.option("--linkage", required=True, type=click.Path(dir_okay=False))
@click.option("--second-sheet", type=click.Path(dir_okay=False))
@click.option("--second-metadata", type=click.Path(dir_okay=False))
@click.option("--out", type=click.Path(dir_okay=False), help="Write score JSON here instead of only stdout.")
def score(sheet: str, metadata: str, linkage: str, second_sheet: str | None,
          second_metadata: str | None, out: str | None) -> None:
    """Score reviewer/oracle agreement without model, OCR, network, or authority calls."""
    import json
    try:
        result = score_sheet(sheet, metadata, linkage, second_sheet, second_metadata)
    except ValueError as exc:
        raise click.ClickException(str(exc)) from exc
    text = json.dumps(result, indent=2, sort_keys=True) + "\n"
    if out:
        Path(out).write_text(text)
    click.echo(text, nl=False)


if __name__ == "__main__":
    cli()
