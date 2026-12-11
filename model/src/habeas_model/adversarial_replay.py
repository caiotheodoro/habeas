"""Complete-grid scoring and fail-closed replay writing for ``adv-1``.

This module contains no provider, model, OCR, network, training, or outcome-
inspection logic.  A replay artifact is never accepted as its own scientific
input: the writer recomputes the complete scoring product from the canonical
input-label artifact plus the original stored prediction rows.  Synthetic
fixture rows are validation evidence only, never model evidence.
"""

from __future__ import annotations

from collections import Counter
from collections.abc import Mapping, Sequence
from pathlib import Path
from typing import Any

from habeas_forge.schema import Task
from habeas_forge.score import exact_binomial_ci, score_contract, score_predictions

from .adversarial_prefreeze import (
    ARTIFACT_SCHEMA,
    CHANNELS,
    CLASSIFICATIONS,
    CONDITIONS,
    INPUT_ARTIFACT_SHA256,
    SCORING_CONTRACT,
    artifact_digest,
    canonical_bytes,
    classify_prediction_row,
    sha256_bytes,
    validate_artifact,
    validate_prediction_row,
)

REPLAY_SCHEMA = "habeas.adversarial-scored-replay/v1"
REPLAY_KEYS = {"schema", "status", "input_artifact_schema", "input_artifact_sha256", "scoring_contract", "arm", "channel", "evidence_role", "is_model_evidence", "publication_status", "unit", "n_cases", "n_rows", "n_unavailable", "class_counts", "linked", "families", "controls", "rows", "nonclaims"}
REPLAY_STATUSES = {"complete_fixture_validation", "complete_model_replay", "incomplete_unavailable_evidence"}

def _ratio(num: int | float, den: int | float) -> float | None:
    return None if not den else round(float(num) / float(den), 6)


def _cp_or_none(k: int, n: int) -> list[float] | None:
    return exact_binomial_ci(k, n) if n else None


def score_arm_rows(artifact: Mapping[str, Any], rows: Sequence[Mapping[str, Any]], *, arm: str, channel: str = "structured_text") -> dict[str, Any]:
    """Score a complete arm grid or fail closed; no case may be silently dropped."""
    artifact = validate_artifact(dict(artifact))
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
    if len(validated) != len(expected_keys) or len(got_keys) != len(expected_keys):
        raise ValueError(f"complete-grid cardinality is wrong; expected={len(expected_keys)} rows={len(validated)} unique_cells={len(got_keys)}")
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



def validate_replay(
    replay: Any,
    artifact: Mapping[str, Any],
    rows: Sequence[Mapping[str, Any]],
    *,
    arm: str,
    channel: str = "structured_text",
) -> dict[str, Any]:
    """Check a replay by exact recomputation from canonical inputs and original rows.

    The replay object is never trusted as a source of scientific aggregates.  Its
    key set is checked, then the complete object must equal the product rebuilt
    from the validated artifact and original prediction rows.  That exact
    comparison covers grid cardinality and uniqueness, artifact digest binding,
    row provenance and source hashes, class counts, exactness counts/rates,
    family/control slices, numerator/denominator totals, unavailable counts,
    status, and grid metadata.
    """
    if not isinstance(replay, dict):
        raise ValueError("replay artifact is not a JSON object")
    if set(replay) != REPLAY_KEYS:
        raise ValueError("replay artifact keys differ from the frozen schema")
    if replay.get("status") not in REPLAY_STATUSES:
        raise ValueError("replay status is outside the closed vocabulary")
    expected = score_arm_rows(artifact, rows, arm=arm, channel=channel)
    if replay != expected:
        raise ValueError("replay does not equal the scoring product recomputed from canonical inputs and original rows")
    return replay


def write_replay_artifact(
    path: Path,
    artifact: Mapping[str, Any],
    rows: Sequence[Mapping[str, Any]],
    *,
    arm: str,
    channel: str = "structured_text",
) -> str:
    """Recompute and create a future model replay artifact; never trust a replay object.

    ``rows`` must be the original stored prediction rows, including exact raw
    completion bytes whenever the capture event requires them.  Classified replay
    rows or hand-shaped summaries fail the prediction-row schema.  Fixture rows,
    incomplete grids, unavailable evidence, malformed provenance, and every
    pre-existing output path are refused.
    """
    artifact_obj = validate_artifact(dict(artifact))
    if path.exists():
        raise FileExistsError(f"refusing to overwrite replay artifact: {path}")
    replay = score_arm_rows(artifact_obj, rows, arm=arm, channel=channel)
    validate_replay(replay, artifact_obj, rows, arm=arm, channel=channel)
    canonical_digest = artifact_digest(artifact_obj)
    if canonical_digest != INPUT_ARTIFACT_SHA256 or replay["input_artifact_sha256"] != canonical_digest:
        raise ValueError("replay input artifact digest does not match the pinned canonical artifact")
    if replay["status"] == "incomplete_unavailable_evidence":
        raise ValueError("incomplete or unavailable replay output cannot be written as a completed outcome")
    if replay["evidence_role"] != "model_inference" or replay["is_model_evidence"] is not True:
        raise ValueError("fixture or non-model replay output cannot be written as model evidence")
    if replay["status"] != "complete_model_replay":
        raise ValueError("replay output status is not a completed model replay")
    raw = canonical_bytes(replay)
    with path.open("xb") as f:
        f.write(raw)
    return sha256_bytes(raw)
