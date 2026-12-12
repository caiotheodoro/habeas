"""Stored-row schemas and fail-closed validators for I9-IMG 2 machinery.

The validators never repair a completion, drop an inconvenient row, synthesize
a row, or turn unavailable evidence into a failure. Fixture rows can exercise
schema logic but are refused as measurement evidence downstream.
"""

from __future__ import annotations

import hashlib
import json
import math
import re
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from habeas_forge import i9_layout as L
from habeas_forge.schema import Task

from . import i9_protocol_2 as P2
from .i9_common import wrong_page_perm

DONUT_ROW_SCHEMA = "habeas.i9img2-donut-row/v1"
AUDIT_ROW_SCHEMA = "habeas.i9img2-audit-row/v1"
VLM_ROW_SCHEMA = "habeas.i9img2-vlm-row/v2"
OCR_ROW_SCHEMA = "habeas.i9img2-ocr-row/v2"
OCR_META_SCHEMA = "habeas.i9img2-ocr-meta/v2"
RECORDING_CONTRACT = "habeas.i9img2-recording/v2"
DONUT_CONDITIONS = ("image", "wrong_page", "blank")
CAPTURE_EVENTS = ("completed", "empty_capture", "explicit_abstention", "unavailable")
EVIDENCE_ROLES = ("model_inference", "machine_capture", "fixture")
VLM_PROMPT_TEMPLATE = "<image>\n{question}\n"

DONUT_ROW_KEYS = {
    "schema", "index", "task_id", "field", "condition", "page_sha256", "input_sha256",
    "completion", "prompt_tokens", "completion_tokens", "provenance",
}
DONUT_PROVENANCE_KEYS = {
    "recorded_by", "recording_contract", "evidence_role", "model", "revision", "prompt_sha256",
}
AUDIT_ROW_KEYS = {
    "schema", "index", "task_id", "arm", "page_sha256", "input_sha256", "capture_event",
    "raw_completion", "provenance",
}
AUDIT_PROVENANCE_KEYS = {
    "recorded_by", "recording_contract", "evidence_role", "model", "revision",
    "system_prompt_sha256", "prompt_sha256", "measurement_bundle_sha256", "custody_sha256",
}
VLM_ROW_KEYS = {
    "schema", "index", "task_id", "field", "page_sha256", "input_sha256",
    "completion", "prompt_tokens", "completion_tokens", "provenance",
}
VLM_PROVENANCE_KEYS = {
    "recorded_by", "recorder_version", "recording_contract", "evidence_role", "model",
    "revision", "prompt_sha256", "capture_event", "measurement_bundle_sha256",
    "custody_sha256", "package_versions",
}
OCR_ROW_KEYS = {
    "schema", "index", "task_id", "page_sha256", "input_sha256", "lines", "ink",
    "wall_s", "cpu_s", "capture_event", "provenance",
}
OCR_PROVENANCE_KEYS = {
    "recorded_by", "recorder_version", "recording_contract", "evidence_role", "engine",
    "measurement_bundle_sha256", "custody_sha256",
}
OCR_META_KEYS = {
    "schema", "engine", "engine_config", "packages", "models", "rows", "registered_rows",
    "recorded_by", "recorder_version", "evidence_role", "measurement_bundle_sha256",
    "custody_sha256", "page_hashes_sha256", "platform", "gpu", "external_cost_usd",
    "cpu_s_sum", "wall_s_sum",
}
_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")


def is_sha256(value: Any) -> bool:
    return isinstance(value, str) and bool(_SHA256_RE.fullmatch(value))


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def blank_input_sha256() -> str:
    """Registered semantic digest of the white-page input, not a page outcome."""
    w, h = L.PAGE
    return sha256_text(f"habeas.i9img2.blank-input/v1\n{w}x{h}\nwhite\n")


def donut_prompt(field: str) -> str:
    if field not in P2.QUESTIONS:
        raise ValueError(f"unregistered I-9 field {field!r}")
    return P2.DONUT_TASK_PROMPT.format(question=P2.QUESTIONS[field])


def donut_prompt_sha256(field: str) -> str:
    return sha256_text(donut_prompt(field))


def vlm_prompt(field: str) -> str:
    """Registered logical SmolVLM prompt bytes for admission hashing."""
    if field not in P2.QUESTIONS:
        raise ValueError(f"unregistered I-9 field {field!r}")
    return VLM_PROMPT_TEMPLATE.format(question=P2.QUESTIONS[field])


def vlm_prompt_sha256(field: str) -> str:
    return sha256_text(vlm_prompt(field))


def load_jsonl_strict(path: str | Path) -> list[dict[str, Any]]:
    """Parse every line; blank lines, invalid JSON and non-objects are fatal."""
    rows: list[dict[str, Any]] = []
    with open(path, encoding="utf-8") as f:
        for line_no, line in enumerate(f, 1):
            if not line.strip():
                raise ValueError(f"{path}:{line_no}: blank line in a record")
            try:
                row = json.loads(line)
            except json.JSONDecodeError as exc:
                raise ValueError(f"{path}:{line_no}: invalid JSON") from exc
            if not isinstance(row, dict):
                raise ValueError(f"{path}:{line_no}: row is not a JSON object")
            rows.append(row)
    return rows


def _exact_keys(row: Mapping[str, Any], keys: set[str], what: str) -> None:
    if set(row) != keys:
        raise ValueError(f"{what}: keys differ: {sorted(set(row) ^ keys)}")


def _nonce_negative_int(row: Mapping[str, Any], key: str, what: str) -> None:
    if isinstance(row[key], bool) or not isinstance(row[key], int) or row[key] < 0:
        raise ValueError(f"{what}: {key} is not a nonnegative integer")


def _validate_donut_provenance(row: Mapping[str, Any], what: str) -> None:
    provenance = row["provenance"]
    if not isinstance(provenance, dict):
        raise ValueError(f"{what}: provenance is not an object")
    _exact_keys(provenance, DONUT_PROVENANCE_KEYS, what + " provenance")
    if not provenance["recorded_by"] or not isinstance(provenance["recorded_by"], str):
        raise ValueError(f"{what}: provenance recorded_by is empty")
    if provenance["recording_contract"] != RECORDING_CONTRACT:
        raise ValueError(f"{what}: wrong recording contract")
    if provenance["evidence_role"] not in EVIDENCE_ROLES:
        raise ValueError(f"{what}: evidence role outside the closed vocabulary")
    if provenance["model"] != P2.DONUT_MODEL or provenance["revision"] != P2.DONUT_REVISION:
        raise ValueError(f"{what}: model or revision does not match the registration draft")
    if provenance["prompt_sha256"] != donut_prompt_sha256(row["field"]):
        raise ValueError(f"{what}: prompt hash does not match the registered field prompt")


def wrong_page_mapping(n: int = P2.TEST_N, seed: int = P2.WRONG_PAGE_SEED) -> dict[int, int]:
    """Target index -> deterministic disjoint source index."""
    if n < 2:
        raise ValueError("wrong-page control needs at least two pages")
    perm = wrong_page_perm(n, seed)
    if len(perm) != n or sorted(perm) != list(range(n)) or any(i == p for i, p in enumerate(perm)):
        raise ValueError("wrong-page permutation is not a derangement of the registered grid")
    return dict(enumerate(perm))


def expected_donut_grid(tasks: Sequence[Task], condition: str) -> list[tuple[str, str]]:
    if condition == "blank":
        return [("blank", field) for field in L.FIELD_KEYS]
    if condition not in DONUT_CONDITIONS:
        raise ValueError("unknown Donut condition")
    return [(task.task_id, field) for task in tasks for field in L.FIELD_KEYS]


def validate_donut_rows(rows: Sequence[Mapping[str, Any]], tasks: Sequence[Task],
                        manifest: Mapping[str, Any], condition: str) -> dict[str, Any]:
    """Validate one complete Donut record in exact registered order."""
    if condition not in DONUT_CONDITIONS:
        raise ValueError("unknown Donut condition")
    want_grid = expected_donut_grid(tasks, condition)
    if len(rows) != len(want_grid):
        raise ValueError(f"donut {condition}: incomplete grid: {len(rows)} rows for {len(want_grid)} registered cells")
    pages = manifest.get("pages")
    if not isinstance(pages, Mapping):
        raise ValueError("pages manifest has no page hash mapping")
    task_index = {task.task_id: i for i, task in enumerate(tasks)}
    wrong = wrong_page_mapping(len(tasks)) if condition == "wrong_page" else {}
    for pos, (row, (want_task, want_field)) in enumerate(zip(rows, want_grid, strict=True)):
        what = f"donut {condition} row {pos}"
        if not isinstance(row, Mapping):
            raise ValueError(f"{what}: not an object")
        _exact_keys(row, DONUT_ROW_KEYS, what)
        if row["schema"] != DONUT_ROW_SCHEMA:
            raise ValueError(f"{what}: wrong row schema")
        if row["index"] != pos or row["task_id"] != want_task or row["field"] != want_field:
            raise ValueError(f"{what}: row is missing, extra, reordered, duplicated, or schema-laundered")
        if row["condition"] != condition:
            raise ValueError(f"{what}: condition mismatch")
        if row["field"] not in L.FIELD_KEYS:
            raise ValueError(f"{what}: unregistered field")
        if not isinstance(row["completion"], str):
            raise ValueError(f"{what}: completion is not exact string bytes")
        for key in ("prompt_tokens", "completion_tokens"):
            _nonce_negative_int(row, key, what)
        if not is_sha256(row["input_sha256"]) or not is_sha256(row["page_sha256"]):
            raise ValueError(f"{what}: input or page hash is malformed")
        want_hash: object
        if condition == "blank":
            want_hash = blank_input_sha256()
        elif condition == "image":
            want_hash = pages.get(want_task)
        else:
            source_task = tasks[wrong[task_index[want_task]]].task_id
            want_hash = pages.get(source_task)
        if not is_sha256(want_hash):
            raise ValueError(f"{what}: no manifest page hash for the bound input")
        if row["input_sha256"] != want_hash:
            raise ValueError(f"{what}: input hash does not match the bound input")
        expected_page_hash = blank_input_sha256() if condition == "blank" else want_hash
        if row["page_sha256"] != expected_page_hash:
            raise ValueError(f"{what}: page hash does not match the shown input")
        _validate_donut_provenance(row, what)
    return {"condition": condition, "required_rows": len(want_grid), "rows": len(rows),
            "complete": True, "missing": 0, "extra": 0, "unavailable": 0}


def completions_by_task(rows: Sequence[Mapping[str, Any]], tasks: Sequence[Task],
                        manifest: Mapping[str, Any], condition: str) -> dict[str, dict[str, str]]:
    """Validated exact completion strings keyed by target task; no repair."""
    validate_donut_rows(rows, tasks, manifest, condition)
    if condition == "blank":
        return {"blank": {str(r["field"]): str(r["completion"]) for r in rows}}
    out: dict[str, dict[str, str]] = {}
    for row in rows:
        out.setdefault(str(row["task_id"]), {})[str(row["field"])] = str(row["completion"])
    return out


def _validate_audit_provenance(row: Mapping[str, Any], what: str) -> None:
    provenance = row["provenance"]
    if not isinstance(provenance, dict):
        raise ValueError(f"{what}: provenance is not an object")
    _exact_keys(provenance, AUDIT_PROVENANCE_KEYS, what + " provenance")
    if not provenance["recorded_by"] or not isinstance(provenance["recorded_by"], str):
        raise ValueError(f"{what}: provenance recorded_by is empty")
    if provenance["recording_contract"] != RECORDING_CONTRACT:
        raise ValueError(f"{what}: wrong recording contract")
    if provenance["evidence_role"] not in EVIDENCE_ROLES:
        raise ValueError(f"{what}: evidence role outside the closed vocabulary")
    for key in ("model", "revision"):
        if not isinstance(provenance[key], str) or not provenance[key]:
            raise ValueError(f"{what}: provenance {key} is empty")
    for key in ("system_prompt_sha256", "prompt_sha256", "measurement_bundle_sha256", "custody_sha256"):
        if not is_sha256(provenance[key]):
            raise ValueError(f"{what}: provenance {key} is absent or malformed")


def validate_audit_rows(rows: Sequence[Mapping[str, Any]], tasks: Sequence[Task],
                        manifest: Mapping[str, Any], arms: Sequence[str]) -> dict[str, Any]:
    """Validate a complete task x arm audit grid without laundering rows."""
    if not arms or len(set(arms)) != len(arms) or any(not a for a in arms):
        raise ValueError("audit arms must be non-empty and distinct")
    pages = manifest.get("pages")
    if not isinstance(pages, Mapping):
        raise ValueError("pages manifest has no page hash mapping")
    want = [(arm, task.task_id) for arm in arms for task in tasks]
    if len(rows) != len(want):
        raise ValueError(f"audit grid incomplete: {len(rows)} rows for {len(want)} registered cells")
    for pos, (row, (want_arm, want_task)) in enumerate(zip(rows, want, strict=True)):
        what = f"audit row {pos}"
        if not isinstance(row, Mapping):
            raise ValueError(f"{what}: not an object")
        _exact_keys(row, AUDIT_ROW_KEYS, what)
        if row["schema"] != AUDIT_ROW_SCHEMA or row["index"] != pos:
            raise ValueError(f"{what}: wrong schema or order")
        if row["arm"] != want_arm or row["task_id"] != want_task:
            raise ValueError(f"{what}: row is missing, extra, reordered, duplicated, or schema-laundered")
        if row["capture_event"] not in CAPTURE_EVENTS:
            raise ValueError(f"{what}: capture event outside the closed vocabulary")
        if not is_sha256(row["input_sha256"]) or not is_sha256(row["page_sha256"]):
            raise ValueError(f"{what}: input or page hash is malformed")
        want_hash = pages.get(want_task)
        if not is_sha256(want_hash) or row["input_sha256"] != want_hash or row["page_sha256"] != want_hash:
            raise ValueError(f"{what}: row is not bound to the task's manifest page")
        raw = row["raw_completion"]
        if row["capture_event"] in ("explicit_abstention", "unavailable"):
            if raw is not None:
                raise ValueError(f"{what}: abstention/unavailable evidence cannot carry completion bytes")
        elif not isinstance(raw, str):
            raise ValueError(f"{what}: completed or empty-capture rows need exact completion bytes")
        if row["capture_event"] == "empty_capture" and isinstance(raw, str) and raw.strip():
            raise ValueError(f"{what}: empty capture contradicts non-empty bytes")
        _validate_audit_provenance(row, what)
    unavailable = sum(r["capture_event"] == "unavailable" for r in rows)
    return {"arms": list(arms), "required_rows": len(want), "rows": len(rows),
            "complete": True, "missing": 0, "extra": 0, "unavailable": unavailable}


def _package_versions(value: Any, what: str) -> None:
    if not isinstance(value, Mapping) or not value:
        raise ValueError(f"{what}: package/environment metadata is absent")
    for name, version in value.items():
        if not isinstance(name, str) or not name or not isinstance(version, str) or not version:
            raise ValueError(f"{what}: package/environment metadata is malformed")


def validate_vlm_row_provenance(row: Mapping[str, Any], what: str) -> None:
    provenance = row.get("provenance")
    if not isinstance(provenance, Mapping):
        raise ValueError(f"{what}: provenance is not an object")
    _exact_keys(provenance, VLM_PROVENANCE_KEYS, what + " provenance")
    for key in ("recorded_by", "recorder_version"):
        if not isinstance(provenance[key], str) or not provenance[key]:
            raise ValueError(f"{what}: provenance {key} is empty")
    if provenance["recording_contract"] != RECORDING_CONTRACT:
        raise ValueError(f"{what}: wrong recording contract")
    if provenance["evidence_role"] not in EVIDENCE_ROLES:
        raise ValueError(f"{what}: evidence role outside the closed vocabulary")
    if provenance["evidence_role"] != "model_inference":
        raise ValueError(f"{what}: fixture or non-inference rows are not measurement evidence")
    if provenance["capture_event"] not in CAPTURE_EVENTS:
        raise ValueError(f"{what}: capture event outside the closed vocabulary")
    if provenance["capture_event"] not in ("completed", "empty_capture"):
        raise ValueError(f"{what}: row is not completed captured model output")
    if provenance["model"] != P2.VLM_MODEL or provenance["revision"] != P2.VLM_REVISION:
        raise ValueError(f"{what}: model or revision does not match the registration")
    if provenance["prompt_sha256"] != vlm_prompt_sha256(str(row["field"])):
        raise ValueError(f"{what}: prompt hash does not match the registered question prompt")
    for key in ("measurement_bundle_sha256", "custody_sha256"):
        if not is_sha256(provenance[key]):
            raise ValueError(f"{what}: provenance {key} is absent or malformed")
    _package_versions(provenance["package_versions"], what)


def validate_vlm_rows_strict(rows: Sequence[Mapping[str, Any]], tasks: Sequence[Task],
                             manifest: Mapping[str, Any], vlm_n: int = P2.VLM_N) -> dict[str, Any]:
    """Validate exact SmolVLM grid cardinality, hashes, tokens, and provenance."""
    if vlm_n <= 0 or len(tasks) < vlm_n:
        raise ValueError("smolvlm registered page slice is incomplete")
    sub = list(tasks[:vlm_n])
    want = [(task.task_id, field) for task in sub for field in L.FIELD_KEYS]
    if len(rows) != len(want):
        raise ValueError(f"smolvlm record incomplete: {len(rows)} rows for {len(want)} registered cells")
    pages = manifest.get("pages", {})
    bundle_custody_env: tuple[object, object, str] | None = None
    for pos, (row, (task_id, field)) in enumerate(zip(rows, want, strict=True)):
        what = f"smolvlm row {pos}"
        if not isinstance(row, Mapping):
            raise ValueError(f"{what}: not an object")
        _exact_keys(row, VLM_ROW_KEYS, what)
        if row["schema"] != VLM_ROW_SCHEMA:
            raise ValueError(f"{what}: wrong row schema")
        if row["index"] != pos or row["task_id"] != task_id or row["field"] != field:
            raise ValueError(f"{what}: missing, extra, reordered, duplicated, or unregistered")
        want_hash = pages.get(task_id)
        if not is_sha256(want_hash) or row["page_sha256"] != want_hash or row["input_sha256"] != want_hash:
            raise ValueError(f"{what}: wrong page/input hash")
        if not isinstance(row["completion"], str):
            raise ValueError(f"{what}: completion is not exact string bytes")
        for key in ("prompt_tokens", "completion_tokens"):
            _nonce_negative_int(row, key, what)
        validate_vlm_row_provenance(row, what)
        prov = row["provenance"]
        if prov["capture_event"] == "empty_capture" and (row["completion"] != "" or row["completion_tokens"] != 0):
            raise ValueError(f"{what}: empty capture contradicts completion bytes or token accounting")
        env_key = json.dumps(prov["package_versions"], sort_keys=True, separators=(",", ":"))
        key = (prov["measurement_bundle_sha256"], prov["custody_sha256"], env_key)
        if bundle_custody_env is None:
            bundle_custody_env = key
        elif key != bundle_custody_env:
            raise ValueError(f"{what}: measurement bundle, custody, or package environment differs within one record")
    return {"required_rows": len(want), "rows": len(rows), "complete": True,
            "pages": len(sub), "missing": 0, "extra": 0}


def validate_ocr_meta(meta: Mapping[str, Any], tasks: Sequence[Task], manifest: Mapping[str, Any]) -> None:
    """Fail-closed validation of the OCR recorder metadata surface."""
    if not isinstance(meta, Mapping):
        raise ValueError("OCR meta is not an object")
    _exact_keys(meta, OCR_META_KEYS, "OCR meta")
    if meta["schema"] != OCR_META_SCHEMA:
        raise ValueError("OCR meta schema is wrong")
    for key in ("engine", "engine_config", "recorded_by", "recorder_version", "platform", "gpu"):
        if not isinstance(meta[key], str) or not meta[key]:
            raise ValueError(f"OCR meta {key} is empty")
    if meta["evidence_role"] != "machine_capture":
        raise ValueError("OCR meta evidence role is not machine capture")
    _package_versions(meta["packages"], "OCR meta")
    models = meta["models"]
    if not isinstance(models, Mapping) or not models or any(not is_sha256(v) for v in models.values()):
        raise ValueError("OCR meta model hashes are absent or malformed")
    for key in ("measurement_bundle_sha256", "custody_sha256", "page_hashes_sha256"):
        if not is_sha256(meta[key]):
            raise ValueError(f"OCR meta {key} is absent or malformed")
    pages = manifest.get("pages")
    if not isinstance(pages, Mapping):
        raise ValueError("pages manifest has no page hash mapping")
    if any(not is_sha256(pages.get(t.task_id)) for t in tasks):
        raise ValueError("pages manifest does not contain exact hashes for the registered grid")
    canonical = json.dumps({t.task_id: pages.get(t.task_id) for t in tasks}, sort_keys=True, separators=(",", ":"))
    if meta["page_hashes_sha256"] != sha256_text(canonical):
        raise ValueError("OCR meta page-hash digest does not match the registered manifest grid")
    if meta["rows"] != len(tasks) or meta["registered_rows"] != len(tasks):
        raise ValueError("OCR meta row cardinality does not match the registered grid")
    for key in ("cpu_s_sum", "wall_s_sum", "external_cost_usd"):
        if isinstance(meta[key], bool) or not isinstance(meta[key], (int, float)) or not math.isfinite(meta[key]) or meta[key] < 0:
            raise ValueError(f"OCR meta {key} is not nonnegative numeric accounting")


def validate_ocr_rows_and_meta(rows: Sequence[Mapping[str, Any]], meta: Mapping[str, Any],
                               tasks: Sequence[Task], manifest: Mapping[str, Any]) -> dict[str, Any]:
    """Validate the complete OCR row grid together with its provenance meta."""
    validate_ocr_meta(meta, tasks, manifest)
    if len(rows) != len(tasks) or [r.get("task_id") for r in rows if isinstance(r, Mapping)] != [t.task_id for t in tasks]:
        raise ValueError("OCR record is incomplete, reordered, duplicated, or has extra rows")
    pages = manifest["pages"]
    for pos, (task, row) in enumerate(zip(tasks, rows, strict=True)):
        what = f"OCR row {pos}"
        if not isinstance(row, Mapping):
            raise ValueError(f"{what}: not an object")
        _exact_keys(row, OCR_ROW_KEYS, what)
        if row["schema"] != OCR_ROW_SCHEMA or row["index"] != pos or row["task_id"] != task.task_id:
            raise ValueError(f"{what}: wrong schema, order, or task binding")
        want_hash = pages[task.task_id]
        if row["page_sha256"] != want_hash or row["input_sha256"] != want_hash:
            raise ValueError(f"{what}: bound to the wrong page/input")
        if row["capture_event"] not in CAPTURE_EVENTS:
            raise ValueError(f"{what}: capture event outside the closed vocabulary")
        if row["capture_event"] not in ("completed", "empty_capture"):
            raise ValueError(f"{what}: row is not completed captured OCR output")
        if not isinstance(row["lines"], list) or not isinstance(row["ink"], Mapping):
            raise ValueError(f"{what}: OCR lines/ink surface is malformed")
        if row["capture_event"] == "empty_capture" and (row["lines"] or any(row["ink"].values())):
            raise ValueError(f"{what}: empty capture contradicts nonempty OCR output")
        for key, value in row["ink"].items():
            if not isinstance(key, str) or not key or isinstance(value, bool) or not isinstance(value, int) or value < 0:
                raise ValueError(f"{what}: OCR ink accounting is malformed")
        for line in row["lines"]:
            if not isinstance(line, Mapping) or set(line) != {"x0", "y0", "x1", "y1", "text", "conf"}:
                raise ValueError(f"{what}: OCR line shape is malformed")
            if not isinstance(line["text"], str):
                raise ValueError(f"{what}: OCR line text is not exact bytes")
            for key in ("x0", "y0", "x1", "y1", "conf"):
                value = line[key]
                if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
                    raise ValueError(f"{what}: OCR line coordinate/confidence accounting is malformed")
        for key in ("wall_s", "cpu_s"):
            if isinstance(row[key], bool) or not isinstance(row[key], (int, float)) or not math.isfinite(row[key]) or row[key] < 0:
                raise ValueError(f"{what}: {key} is not nonnegative numeric accounting")
        provenance = row["provenance"]
        if not isinstance(provenance, Mapping):
            raise ValueError(f"{what}: provenance is not an object")
        _exact_keys(provenance, OCR_PROVENANCE_KEYS, what + " provenance")
        for key in ("recorded_by", "recorder_version", "engine"):
            if not isinstance(provenance[key], str) or not provenance[key]:
                raise ValueError(f"{what}: provenance {key} is empty")
        if provenance["recorded_by"] != meta["recorded_by"] or provenance["recorder_version"] != meta["recorder_version"]:
            raise ValueError(f"{what}: recorder identity or version differs from the meta surface")
        if provenance["engine"] != meta["engine"]:
            raise ValueError(f"{what}: engine differs from the meta surface")
        if provenance["recording_contract"] != RECORDING_CONTRACT:
            raise ValueError(f"{what}: wrong recording contract")
        if provenance["evidence_role"] != "machine_capture":
            raise ValueError(f"{what}: evidence role is not machine capture")
        for key in ("measurement_bundle_sha256", "custody_sha256"):
            if not is_sha256(provenance[key]) or provenance[key] != meta[key]:
                raise ValueError(f"{what}: provenance {key} does not match the meta surface")
    for key, meta_key in (("cpu_s", "cpu_s_sum"), ("wall_s", "wall_s_sum")):
        observed = sum(float(row[key]) for row in rows if isinstance(row, Mapping))
        if not math.isclose(observed, float(meta[meta_key]), rel_tol=0.0, abs_tol=1e-9):
            raise ValueError(f"OCR meta {meta_key} does not equal the exact row accounting sum")
    return {"required_rows": len(tasks), "rows": len(rows), "complete": True,
            "missing": 0, "extra": 0, "unavailable": 0}


def require_model_inference(rows: Sequence[Mapping[str, Any]], what: str) -> None:
    """Refuse fixture rows as measurement evidence, even when schema-valid."""
    bad = [i for i, r in enumerate(rows)
           if isinstance(r, Mapping) and isinstance(r.get("provenance"), Mapping)
           and r["provenance"].get("evidence_role") != "model_inference"]
    if bad:
        raise ValueError(f"{what}: fixture or non-inference rows are not measurement evidence (first row {bad[0]})")
