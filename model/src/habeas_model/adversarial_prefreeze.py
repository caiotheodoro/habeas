"""Prefreeze artifact, validation, and replay machinery for ``adv-1``.

This module contains no provider, model, OCR, network, training, or outcome-
inspection logic.  It serializes the constructed synthetic suite as an
input-label instrument, validates future stored rows fail-closed, and scores
only rows supplied to it.  Fixture rows are explicitly non-model evidence.
"""

from __future__ import annotations

import hashlib
import json
import re
from collections import Counter
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

import click
from habeas_forge.adversarial import CONSTRUCTION_SEED, SUITE_NAME, build_suite_detailed
from habeas_forge.schema import Task
from habeas_forge.score import exact_binomial_ci, score_contract, score_predictions

from .baselines import IMAGE_STAND_IN
from .dataset_builder import _user_content
from .schema import STRICT_OUTPUT_CONTRACT_VERSION, to_forge_verdict_with_diagnostics

ARTIFACT_SCHEMA = "habeas.adversarial-suite/v1"
PREDICTION_SCHEMA = "habeas.adversarial-prediction-row/v1"
REPLAY_SCHEMA = "habeas.adversarial-scored-replay/v1"
RECORDING_CONTRACT = "habeas.adversarial-recording/v1"
SCORING_CONTRACT = "habeas.adversarial-scoring/v1"
ARTIFACT_ROLE = "input_labels_only"
ARTIFACT_STATUS = "constructed instrument; unscored; no model outcome"
DECISION_ENTRY = "2026-12-11 — adversarial-suite prefreeze scoring machinery — protocol before outcomes"
SCHEMA_CORRECTION_ENTRY = "2026-12-11 — adversarial-suite prefreeze schema correction — row schema key explicit"
INSTRUMENT_SCAN_ENTRY = "2026-12-11 — adversarial-suite prefreeze instrument scan — strict-envelope cause collision disclosed"

CONDITIONS = ("linked", "wrong_case", "blank_input")
CHANNELS = ("structured_text", "rendered_page")
CAPTURE_EVENTS = ("completed", "empty_capture", "explicit_abstention", "unavailable")
EVIDENCE_ROLES = ("model_inference", "fixture")
CLASSIFICATIONS = ("unavailable_evidence", "explicit_abstention", "empty_output", "invalid_output", "correct_linked_absence", "correct_linked_detection", "oracle_mismatch", "false_fill")

ARTIFACT_KEYS = {"schema", "artifact_role", "status", "suite", "scoring_contract", "input_channels", "cases", "dropped"}
CASE_KEYS = {"case_id", "family", "why", "citations", "reference_key", "task", "form_sha256", "label_sha256", "input_bindings", "case_sha256"}
ROW_KEYS = {"schema", "case_id", "arm", "condition", "channel", "capture_event", "raw_completion", "input_sha256", "provenance"}
PROVENANCE_KEYS = {"recorded_by", "recording_contract", "evidence_role"}
REPLAY_KEYS = {"schema", "status", "input_artifact_schema", "input_artifact_sha256", "scoring_contract", "arm", "channel", "evidence_role", "is_model_evidence", "publication_status", "unit", "n_cases", "n_rows", "n_unavailable", "class_counts", "linked", "families", "controls", "rows", "nonclaims"}
REPLAY_STATUSES = {"complete_fixture_validation", "complete_model_replay", "incomplete_unavailable_evidence"}
_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")


def canonical_bytes(obj: Any) -> bytes:
    """Canonical artifact bytes: sorted UTF-8 JSON, two-space indent, one newline."""
    return (json.dumps(obj, indent=2, sort_keys=True, ensure_ascii=False, allow_nan=False) + "\n").encode("utf-8")


def sha256_bytes(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()


def sha256_json(obj: Any) -> str:
    return sha256_bytes(canonical_bytes(obj))


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def structured_text_input(task: Task) -> str:
    """The exact structured-text user turn whose digest is frozen in the artifact."""
    return _user_content(task, IMAGE_STAND_IN)


def _task_json(task: Task) -> dict[str, Any]:
    return task.model_dump(mode="json")


def _case_rows() -> list[dict[str, Any]]:
    suite = build_suite_detailed()
    rows: list[dict[str, Any]] = []
    linked_text = [structured_text_input(case.task) for case in suite.cases]
    empty_digest = sha256_text("")
    for i, case in enumerate(suite.cases):
        task = _task_json(case.task)
        wrong_i = (i + 1) % len(suite.cases)
        wrong_digest = sha256_text(linked_text[wrong_i])
        if wrong_digest == sha256_text(linked_text[i]):
            raise ValueError(f"wrong-case control is not distinct for {case.task.task_id}")
        row: dict[str, Any] = {
            "case_id": case.task.task_id,
            "family": case.family,
            "why": case.why,
            "citations": list(case.citations),
            "reference_key": case.reference_key,
            "task": task,
            "form_sha256": case.task.signature,
            "label_sha256": sha256_json(case.task.expected.model_dump(mode="json")),
            "input_bindings": {
                "linked": {
                    "structured_text": sha256_text(linked_text[i]),
                    "rendered_page": None,
                },
                "wrong_case": {
                    "structured_text": wrong_digest,
                    "rendered_page": None,
                    "source_case_id": suite.cases[wrong_i].task.task_id,
                },
                "blank_input": {
                    "structured_text": empty_digest,
                    "rendered_page": None,
                },
            },
        }
        row["case_sha256"] = sha256_json(row)
        rows.append(row)
    return rows


def _oracle_output_contract_scan(cases: list[dict[str, Any]]) -> dict[str, Any]:
    """Deterministic instrument scan: can canonical oracle JSON survive strict output parsing?"""
    invalid = []
    for case in cases:
        raw = json.dumps(case["task"]["expected"], separators=(",", ":"), ensure_ascii=False)
        verdict, _diagnostics = to_forge_verdict_with_diagnostics(raw)
        if verdict is None:
            invalid.append(case["case_id"])
    return {
        "strict_output_contract_version": STRICT_OUTPUT_CONTRACT_VERSION,
        "n_cases": len(cases),
        "n_valid": len(cases) - len(invalid),
        "n_invalid": len(invalid),
        "invalid_case_ids": invalid,
        "status": "instrument validation only; not a model outcome",
        "interpretation": "canonical oracle rows are not repaired; invalid rows disclose the strict-envelope-v1 cause-vocabulary collision and bound ceiling interpretation",
    }


def build_artifact() -> dict[str, Any]:
    """Build the deterministic input-label artifact; no outcome is created."""
    suite = build_suite_detailed()
    cases = _case_rows()
    families = Counter(case["family"] for case in cases)
    oracle_scan = _oracle_output_contract_scan(cases)
    return {
        "schema": ARTIFACT_SCHEMA,
        "artifact_role": ARTIFACT_ROLE,
        "status": ARTIFACT_STATUS,
        "suite": {
            "name": SUITE_NAME,
            "construction_seed": CONSTRUCTION_SEED,
            "construction_seed_role": "provenance only; no RNG consumes it and it is not a split seed",
            "cases": len(cases),
            "dropped": len(suite.dropped),
            "families": dict(sorted(families.items())),
            "sha256": suite.digest(),
            "labels": "corrected verify(); accepted only when second_checker.differential agrees",
        },
        "scoring_contract": {
            "schema": SCORING_CONTRACT,
            "decision_entry": DECISION_ENTRY,
            "schema_correction_entry": SCHEMA_CORRECTION_ENTRY,
            "instrument_scan_entry": INSTRUMENT_SCAN_ENTRY,
            "oracle_output_contract_scan": oracle_scan,
            "unit": "constructed case",
            "required_grid": "every case x linked/wrong_case/blank_input for one declared channel",
            "grouping": "family is fixed construction metadata for descriptive slices, not a discovered group",
            "randomness": "the suite is constructed, not sampled; fixed-suite intervals license no population or real-form inference",
            "multiplicity": "no confirmatory hypothesis or correction family is registered here",
            "floors": "PASS-every-case, FLAG-every-type, and privileged prompt-text-to-oracle are comparators, not capability proof",
            "classifications": list(CLASSIFICATIONS),
        },
        "input_channels": {
            "structured_text": {
                "status": "frozen",
                "serialization": "habeas_model.dataset_builder._user_content(task, habeas_model.baselines.IMAGE_STAND_IN)",
                "wrong_case_rule": "next accepted case in construction order, cyclically",
                "blank_input_rule": "empty byte string",
            },
            "rendered_page": {
                "status": "not_frozen",
                "reason": "no page bytes or renderer-binding artifact is registered in this prefreeze instrument",
            },
        },
        "cases": cases,
        "dropped": [drop.__dict__ for drop in suite.dropped],
    }


def artifact_bytes() -> bytes:
    return canonical_bytes(build_artifact())


def artifact_digest(artifact: Mapping[str, Any] | None = None) -> str:
    return sha256_bytes(canonical_bytes(dict(artifact) if artifact is not None else build_artifact()))


def validate_artifact(obj: Any) -> dict[str, Any]:
    """Return the artifact after strict shape and reconstruction validation."""
    if not isinstance(obj, dict):
        raise ValueError("adversarial artifact is not a JSON object")
    if set(obj) != ARTIFACT_KEYS:
        raise ValueError(f"adversarial artifact keys differ: {sorted(set(obj) ^ ARTIFACT_KEYS)}")
    if obj.get("schema") != ARTIFACT_SCHEMA or obj.get("artifact_role") != ARTIFACT_ROLE or obj.get("status") != ARTIFACT_STATUS:
        raise ValueError("adversarial artifact schema, role, or status is wrong")
    if not isinstance(obj.get("cases"), list) or not obj["cases"]:
        raise ValueError("adversarial artifact has no case list")
    for case in obj["cases"]:
        if not isinstance(case, dict) or set(case) != CASE_KEYS:
            raise ValueError("adversarial artifact case keys differ from the frozen schema")
    expected = build_artifact()
    if obj != expected:
        raise ValueError("adversarial artifact does not reconstruct exactly from the frozen constructed suite")
    return obj


def write_artifact(path: Path) -> str:
    """Create the artifact only when absent; never overwrite any existing bytes."""
    raw = artifact_bytes()
    if path.exists():
        raise FileExistsError(f"refusing to overwrite adversarial artifact: {path}")
    if not path.parent.is_dir():
        raise FileNotFoundError(f"artifact parent does not exist: {path.parent}")
    with path.open("xb") as f:
        f.write(raw)
    return sha256_bytes(raw)


def check_artifact(path: Path) -> str:
    raw = path.read_bytes()
    try:
        obj = json.loads(raw.decode("utf-8"))
    except (UnicodeDecodeError, json.JSONDecodeError) as exc:
        raise ValueError(f"adversarial artifact is not canonical JSON: {exc}") from exc
    validate_artifact(obj)
    want = artifact_bytes()
    if raw != want:
        raise ValueError("adversarial artifact bytes differ from canonical writer output")
    return sha256_bytes(raw)


def load_artifact(path: Path) -> dict[str, Any]:
    return validate_artifact(json.loads(path.read_text(encoding="utf-8")))


def _is_sha256(value: Any) -> bool:
    return isinstance(value, str) and bool(_SHA256_RE.fullmatch(value))


def _binding(case: Mapping[str, Any], condition: str, channel: str) -> str | None:
    bindings = case.get("input_bindings")
    if not isinstance(bindings, Mapping) or set(bindings) != set(CONDITIONS):
        raise ValueError(f"{case.get('case_id')}: input_bindings conditions are wrong")
    binding = bindings.get(condition)
    if not isinstance(binding, Mapping):
        raise ValueError(f"{case.get('case_id')}: missing input binding for {condition}")
    value = binding.get(channel)
    if value is not None and not _is_sha256(value):
        raise ValueError(f"{case.get('case_id')}: input binding for {condition}/{channel} is malformed")
    return value


def validate_prediction_row(row: Any, artifact: Mapping[str, Any], *, _artifact_validated: bool = False) -> dict[str, Any]:
    """Validate one stored row against the artifact, with no repair or dropping."""
    if not _artifact_validated:
        validate_artifact(dict(artifact))
    if not isinstance(row, dict):
        raise ValueError("prediction row is not a JSON object")
    if set(row) != ROW_KEYS:
        raise ValueError(f"prediction row keys differ: {sorted(set(row) ^ ROW_KEYS)}")
    if row["schema"] != PREDICTION_SCHEMA:
        raise ValueError("prediction row schema is wrong")
    if not isinstance(row["case_id"], str) or not row["case_id"]:
        raise ValueError("prediction row case_id is empty")
    cases = {case["case_id"]: case for case in artifact["cases"]}
    case = cases.get(row["case_id"])
    if case is None:
        raise ValueError(f"prediction row names unknown case {row['case_id']}")
    if not isinstance(row["arm"], str) or not row["arm"].strip():
        raise ValueError("prediction row arm is empty")
    if row["condition"] not in CONDITIONS:
        raise ValueError("prediction row condition is outside the closed vocabulary")
    if row["channel"] not in CHANNELS:
        raise ValueError("prediction row channel is outside the closed vocabulary")
    if row["capture_event"] not in CAPTURE_EVENTS:
        raise ValueError("prediction row capture_event is outside the closed vocabulary")
    if not _is_sha256(row["input_sha256"]):
        raise ValueError("prediction row input_sha256 is not lowercase sha256 hex")
    want_hash = _binding(case, row["condition"], row["channel"])
    if want_hash is None:
        raise ValueError(f"no frozen input binding exists for {row['condition']}/{row['channel']}")
    if row["input_sha256"] != want_hash:
        raise ValueError("prediction row input hash does not match the frozen binding")
    raw = row["raw_completion"]
    if row["capture_event"] in ("explicit_abstention", "unavailable"):
        if raw is not None:
            raise ValueError("explicit abstention or unavailable evidence cannot carry raw completion bytes")
    elif not isinstance(raw, str):
        raise ValueError("completed or empty-capture rows must carry exact raw completion bytes as a string")
    if row["capture_event"] == "empty_capture" and isinstance(raw, str) and raw.strip():
        raise ValueError("empty_capture contradicts non-empty raw completion bytes")
    provenance = row["provenance"]
    if not isinstance(provenance, dict) or set(provenance) != PROVENANCE_KEYS:
        raise ValueError("prediction row provenance keys differ from the frozen schema")
    if not isinstance(provenance["recorded_by"], str) or not provenance["recorded_by"].strip():
        raise ValueError("prediction row provenance recorded_by is empty")
    if provenance["recording_contract"] != RECORDING_CONTRACT:
        raise ValueError("prediction row recording contract is wrong")
    if provenance["evidence_role"] not in EVIDENCE_ROLES:
        raise ValueError("prediction row evidence role is outside the closed vocabulary")
    return row


def _classified_row(row: Mapping[str, Any], classification: str, **fields: Any) -> dict[str, Any]:
    """Classification row plus the source row provenance needed for replay validation."""
    out = {
        "case_id": row["case_id"],
        "arm": row["arm"],
        "condition": row["condition"],
        "channel": row["channel"],
        "capture_event": row["capture_event"],
        "input_sha256": row["input_sha256"],
        "provenance": dict(row["provenance"]),
        "source_row_sha256": sha256_json(dict(row)),
        "classification": classification,
    }
    out.update(fields)
    return out


def classify_prediction_row(row: Mapping[str, Any], artifact: Mapping[str, Any], *, _artifact_validated: bool = False) -> dict[str, Any]:
    """Classify one already schema-valid row without mutating row or artifact."""
    validate_prediction_row(dict(row), artifact, _artifact_validated=_artifact_validated)
    case = next(c for c in artifact["cases"] if c["case_id"] == row["case_id"])
    event = row["capture_event"]
    raw = row["raw_completion"]
    if event == "unavailable":
        return _classified_row(row, "unavailable_evidence", exact_instance_multiset=None, verdict_correct=None)
    if event == "explicit_abstention":
        return _classified_row(row, "explicit_abstention", exact_instance_multiset=None, verdict_correct=None)
    assert isinstance(raw, str)
    if not raw.strip():
        return _classified_row(row, "empty_output", exact_instance_multiset=None, verdict_correct=None)
    verdict, diagnostics = to_forge_verdict_with_diagnostics(raw)
    if verdict is None:
        return _classified_row(row, "invalid_output", exact_instance_multiset=None, verdict_correct=None, parser_diagnostics=diagnostics)
    if row["condition"] in ("wrong_case", "blank_input"):
        return _classified_row(row, "false_fill", exact_instance_multiset=None, verdict_correct=None, parser_diagnostics=diagnostics)

    task = Task.model_validate(case["task"])
    strict = score_predictions(task.expected, verdict)
    contract = score_contract(task.expected, verdict)
    exact = bool(strict["exact_instance_multiset"])
    if exact and not task.expected.violations and verdict.verdict == "PASS" and not verdict.violations:
        classification = "correct_linked_absence"
    elif exact:
        classification = "correct_linked_detection"
    else:
        classification = "oracle_mismatch"
    return _classified_row(
        row,
        classification,
        exact_instance_multiset=exact,
        exact_case=exact and bool(strict["verdict_correct"]),
        verdict_correct=bool(strict["verdict_correct"]),
        strict=strict,
        contract=contract,
        parser_diagnostics=diagnostics,
    )


def _ratio(num: int | float, den: int | float) -> float | None:
    return None if not den else round(float(num) / float(den), 6)


def _cp_or_none(k: int, n: int) -> list[float] | None:
    return exact_binomial_ci(k, n) if n else None


def score_arm_rows(artifact: Mapping[str, Any], rows: Sequence[Mapping[str, Any]], *, arm: str, channel: str = "structured_text") -> dict[str, Any]:
    """Score a complete arm grid or fail closed; no case may be silently dropped."""
    validate_artifact(dict(artifact))
    if channel not in CHANNELS:
        raise ValueError("channel is outside the closed vocabulary")
    if not arm or not isinstance(arm, str):
        raise ValueError("arm must be a non-empty string")
    if not rows:
        raise ValueError("no prediction rows supplied")
    validated = [validate_prediction_row(dict(row), artifact, _artifact_validated=True) for row in rows]
    for row in validated:
        if row["arm"] != arm:
            raise ValueError(f"row for arm {row['arm']} cannot be scored as {arm}; rows are never silently filtered")
        if row["channel"] != channel:
            raise ValueError(f"row for channel {row['channel']} cannot be scored as {channel}; rows are never silently filtered")
    keys = [(row["case_id"], row["condition"], row["channel"]) for row in validated]
    duplicates = sorted(k for k, n in Counter(keys).items() if n > 1)
    if duplicates:
        raise ValueError(f"duplicate prediction cells: {duplicates[:3]}")
    expected_keys = {(case["case_id"], condition, channel) for case in artifact["cases"] for condition in CONDITIONS}
    got_keys = set(keys)
    missing = sorted(expected_keys - got_keys)
    extra = sorted(got_keys - expected_keys)
    if missing or extra:
        raise ValueError(f"incomplete or wrong scoring grid; missing={missing[:3]} extra={extra[:3]}")
    roles = {row["provenance"]["evidence_role"] for row in validated}
    if len(roles) != 1:
        raise ValueError("mixed evidence roles in one arm")
    evidence_role = next(iter(roles))

    classified = [classify_prediction_row(row, artifact, _artifact_validated=True) for row in validated]
    observed_class_counts = Counter(row["classification"] for row in classified)
    class_counts = {name: observed_class_counts.get(name, 0) for name in CLASSIFICATIONS}
    linked = [row for row in classified if row["condition"] == "linked"]
    controls = [row for row in classified if row["condition"] != "linked"]
    unavailable = class_counts.get("unavailable_evidence", 0)
    exact_k = sum(1 for row in linked if row["exact_instance_multiset"] is True)
    exact_case_k = sum(1 for row in linked if row.get("exact_case") is True)
    n_cases = len(artifact["cases"])
    complete = unavailable == 0

    case_by_id = {case["case_id"]: case for case in artifact["cases"]}
    strict_rows = [row["strict"] for row in linked if "strict" in row]
    contract_rows = [row["contract"] for row in linked if "contract" in row]
    # Invalid/empty/abstained rows have no parsed strict object but are still
    # exact failures; their expected weight is added explicitly here.
    for row in linked:
        if "strict" not in row and row["classification"] != "unavailable_evidence":
            case = case_by_id[row["case_id"]]
            task = Task.model_validate(case["task"])
            strict_rows.append(score_predictions(task.expected, None))
            contract_rows.append(score_contract(task.expected, None))

    families: dict[str, dict[str, Any]] = {}
    family_counters: dict[str, Counter] = {}
    for row in linked:
        case = case_by_id[row["case_id"]]
        fam = families.setdefault(case["family"], {"n": 0, "exact_k": 0})
        fam["n"] += 1
        fam["exact_k"] += row["exact_instance_multiset"] is True
        family_counters.setdefault(case["family"], Counter())[row["classification"]] += 1
    for family_name, fam in families.items():
        fam["class_counts"] = dict(sorted(family_counters[family_name].items()))
        fam["exact_rate"] = _ratio(fam["exact_k"], fam["n"]) if complete else None
        fam["exact_binomial_ci95"] = _cp_or_none(fam["exact_k"], fam["n"]) if complete else None

    control_by_condition: dict[str, dict[str, Any]] = {}
    for condition in ("wrong_case", "blank_input"):
        rows_c = [row for row in controls if row["condition"] == condition]
        false_fill = sum(row["classification"] == "false_fill" for row in rows_c)
        valid_absence_like = sum(row["classification"] == "correct_linked_absence" for row in rows_c)
        control_by_condition[condition] = {
            "n": len(rows_c),
            "false_fill": false_fill,
            "false_fill_rate": _ratio(false_fill, len(rows_c)) if complete else None,
            "correct_absence_misclassified": valid_absence_like,
            "class_counts": dict(sorted(Counter(row["classification"] for row in rows_c).items())),
        }

    status = "complete_fixture_validation" if evidence_role == "fixture" and complete else "complete_model_replay" if complete else "incomplete_unavailable_evidence"
    return {
        "schema": REPLAY_SCHEMA,
        "status": status,
        "input_artifact_schema": ARTIFACT_SCHEMA,
        "input_artifact_sha256": artifact_digest(artifact),
        "scoring_contract": SCORING_CONTRACT,
        "arm": arm,
        "channel": channel,
        "evidence_role": evidence_role,
        "is_model_evidence": evidence_role == "model_inference",
        "publication_status": "model_replay_input_only" if evidence_role == "model_inference" else "fixture_validation_not_model_evidence",
        "unit": "constructed case",
        "n_cases": n_cases,
        "n_rows": len(classified),
        "n_unavailable": unavailable,
        "class_counts": class_counts,
        "linked": {
            "n": len(linked),
            "exact_instance_multiset_k": exact_k,
            "exact_instance_multiset_rate": _ratio(exact_k, len(linked)) if complete else None,
            "exact_instance_multiset_ci95": _cp_or_none(exact_k, len(linked)) if complete else None,
            "exact_case_k": exact_case_k,
            "exact_case_rate": _ratio(exact_case_k, len(linked)) if complete else None,
            "strict_numerator_denominators": {
                "caught": round(sum(r["caught"] for r in strict_rows), 6),
                "total": round(sum(r["total"] for r in strict_rows), 6),
                "fp": round(sum(r["fp"] for r in strict_rows), 6),
                "verdict_correct": round(sum(r["verdict_correct"] for r in strict_rows), 6),
                "parsed": round(sum(r["parsed"] for r in strict_rows), 6),
            },
            "contract_numerator_denominators": {
                "caught": round(sum(r["caught"] for r in contract_rows), 6),
                "total": round(sum(r["total"] for r in contract_rows), 6),
                "fp": round(sum(r["fp"] for r in contract_rows), 6),
                "verdict_correct": round(sum(r["verdict_correct"] for r in contract_rows), 6),
                "parsed": round(sum(r["parsed"] for r in contract_rows), 6),
            },
        },
        "families": dict(sorted(families.items())),
        "controls": control_by_condition,
        "rows": classified,
        "nonclaims": [
            "constructed synthetic instrument only",
            "no population or real-form inference",
            "no practitioner or legal validation",
            "no confirmatory hypothesis registered by this replay machinery",
        ],
    }


def validate_replay(replay: Any) -> dict[str, Any]:
    """Strict structural validation for a scorer-produced replay object."""
    if not isinstance(replay, dict):
        raise ValueError("replay artifact is not a JSON object")
    if set(replay) != REPLAY_KEYS:
        raise ValueError("replay artifact keys differ from the frozen schema")
    if replay["schema"] != REPLAY_SCHEMA or replay["input_artifact_schema"] != ARTIFACT_SCHEMA or replay["scoring_contract"] != SCORING_CONTRACT:
        raise ValueError("replay artifact schema is wrong")
    if replay["status"] not in REPLAY_STATUSES:
        raise ValueError("replay status is outside the closed vocabulary")
    if replay["channel"] not in CHANNELS or replay["evidence_role"] not in EVIDENCE_ROLES:
        raise ValueError("replay channel or evidence role is outside the closed vocabulary")
    if not _is_sha256(replay["input_artifact_sha256"]):
        raise ValueError("replay input artifact digest is malformed")
    if not isinstance(replay["arm"], str) or not replay["arm"].strip():
        raise ValueError("replay arm is empty")
    if replay["is_model_evidence"] is not (replay["evidence_role"] == "model_inference"):
        raise ValueError("replay evidence role and model-evidence flag disagree")
    expected_publication = "model_replay_input_only" if replay["evidence_role"] == "model_inference" else "fixture_validation_not_model_evidence"
    if replay["publication_status"] != expected_publication:
        raise ValueError("replay publication status disagrees with evidence role")
    rows = replay["rows"]
    if not isinstance(rows, list) or len(rows) != replay["n_rows"]:
        raise ValueError("replay row list and n_rows disagree")
    if set(replay["class_counts"]) != set(CLASSIFICATIONS):
        raise ValueError("replay class_counts does not cover the closed classification vocabulary")
    if sum(replay["class_counts"].values()) != replay["n_rows"]:
        raise ValueError("replay class counts do not sum to n_rows")
    for row in rows:
        if not isinstance(row, dict) or row.get("classification") not in CLASSIFICATIONS:
            raise ValueError("replay contains a row outside the classification vocabulary")
        if row.get("arm") != replay["arm"] or row.get("channel") != replay["channel"]:
            raise ValueError("replay row arm or channel disagrees with the replay object")
        if not _is_sha256(row.get("input_sha256")) or not _is_sha256(row.get("source_row_sha256")):
            raise ValueError("replay row input or source digest is malformed")
        provenance = row.get("provenance")
        if not isinstance(provenance, dict) or set(provenance) != PROVENANCE_KEYS:
            raise ValueError("replay row provenance keys are wrong")
        if provenance["recording_contract"] != RECORDING_CONTRACT or provenance["evidence_role"] != replay["evidence_role"]:
            raise ValueError("replay row provenance disagrees with the replay evidence role")
    if replay["n_unavailable"] != replay["class_counts"]["unavailable_evidence"]:
        raise ValueError("replay unavailable count disagrees with class counts")
    if replay["status"] == "incomplete_unavailable_evidence" and replay["n_unavailable"] == 0:
        raise ValueError("incomplete replay has no unavailable evidence")
    if replay["status"] != "incomplete_unavailable_evidence" and replay["n_unavailable"] != 0:
        raise ValueError("complete replay carries unavailable evidence")
    if set(replay["controls"]) != {"wrong_case", "blank_input"}:
        raise ValueError("replay controls are incomplete")
    if replay["unit"] != "constructed case" or not isinstance(replay["nonclaims"], list) or not replay["nonclaims"]:
        raise ValueError("replay unit or nonclaims are wrong")
    return replay


def write_replay_artifact(path: Path, replay: Mapping[str, Any]) -> str:
    """Create a future model replay artifact; fixtures and existing paths are refused."""
    validated = validate_replay(dict(replay))
    if validated["evidence_role"] != "model_inference" or validated["is_model_evidence"] is not True:
        raise ValueError("fixture or non-model replay output cannot be written as model evidence")
    if validated["status"] != "complete_model_replay":
        raise ValueError("incomplete or unavailable replay output cannot be written as a completed outcome")
    if path.exists():
        raise FileExistsError(f"refusing to overwrite replay artifact: {path}")
    raw = canonical_bytes(validated)
    with path.open("xb") as f:
        f.write(raw)
    return sha256_bytes(raw)


@click.command()
@click.option("--out", type=click.Path(path_type=Path), help="create the canonical input-label artifact; refuses overwrite")
@click.option("--check", type=click.Path(path_type=Path), help="read-only canonical artifact check")
def cli(out: Path | None, check: Path | None) -> None:
    """Create or byte-check the adversarial input-label artifact. No scoring occurs."""
    if (out is None) == (check is None):
        raise click.ClickException("pass exactly one of --out or --check")
    try:
        if out is not None:
            digest = write_artifact(out)
            click.echo(f"wrote adversarial input-label artifact sha256 {digest}; unscored instrument, no model outcome")
        else:
            assert check is not None
            digest = check_artifact(check)
            click.echo(f"ok: adversarial input-label artifact sha256 {digest}; unscored instrument, no model outcome")
    except (OSError, ValueError) as exc:
        raise click.ClickException(str(exc)) from exc


if __name__ == "__main__":
    cli()
