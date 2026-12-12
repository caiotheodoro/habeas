"""Pure paired-comparison helpers for the planned head-to-head.

This module contains no provider, model, network, credential, or outcome-writing
logic. It exists so a future registered head-to-head can use exact arithmetic
and fail closed now: absent arms are explicit ``not run`` rows, never zeroes,
and fixture records must carry consistent registered constants and the same
system prompt before they are compared.
"""

from __future__ import annotations

import datetime as dt
import hashlib
import json
import os
import re
from collections.abc import Mapping
from math import comb
from typing import Any

import click
from habeas_forge.score import exact_binomial_ci

NOT_RUN = "not run"
MEASURED = "measured"


def mcnemar_exact(b: int, c: int) -> float:
    """Two-sided exact McNemar: binomial test of b against b + c at 1/2.

    This is the exact arithmetic specified in the I9-IMG 2 issue text. ``b``
    is the number of paired units where the first arm is correct and the second
    is wrong; ``c`` is the reverse discordant count.
    """
    if isinstance(b, bool) or isinstance(c, bool) or not isinstance(b, int) or not isinstance(c, int):
        raise TypeError("mcnemar_exact counts must be integers")
    if b < 0 or c < 0:
        raise ValueError("mcnemar_exact counts must be nonnegative")
    n = b + c
    if n == 0:
        return 1.0
    tail = sum(comb(n, i) for i in range(0, min(b, c) + 1)) / 2 ** n
    return min(1.0, 2 * tail)


def check_registered_constants(registered: Mapping[str, Any], observed: Mapping[str, Any], *, context: str = "record") -> list[str]:
    """Return every missing or inconsistent registered constant.

    The comparison is exact equality. Callers pass the protocol constants they
    are authorized to use; this helper never imports or mutates a protocol
    module and therefore cannot bless constants by itself.
    """
    errors: list[str] = []
    for key, want in registered.items():
        if key not in observed:
            errors.append(f"{context}: missing registered constant {key}")
        elif observed[key] != want:
            errors.append(f"{context}: registered constant {key} is {observed[key]!r}, expected {want!r}")
    return errors


def require_registered_constants(registered: Mapping[str, Any], observed: Mapping[str, Any], *, context: str = "record") -> None:
    """Raise unless every registered constant is present and exactly equal."""
    errors = check_registered_constants(registered, observed, context=context)
    if errors:
        raise ValueError("; ".join(errors))


def check_same_system_prompt(records: Mapping[str, Mapping[str, Any]]) -> list[str]:
    """Return errors unless every record carries one identical system prompt."""
    errors: list[str] = []
    prompts: dict[str, str] = {}
    for arm, record in records.items():
        prompt = record.get("system_prompt")
        if not isinstance(prompt, str) or not prompt:
            errors.append(f"{arm}: missing non-empty system_prompt")
        else:
            prompts[arm] = prompt
    if len(errors) != 0:
        return errors
    values = set(prompts.values())
    if len(values) > 1:
        digest = {arm: hashlib.sha256(prompt.encode()).hexdigest() for arm, prompt in prompts.items()}
        errors.append(f"system_prompt differs across arms: {digest}")
    return errors


def require_same_system_prompt(records: Mapping[str, Mapping[str, Any]]) -> None:
    errors = check_same_system_prompt(records)
    if errors:
        raise ValueError("; ".join(errors))


def _entry_date(entry_date: str) -> str:
    if not isinstance(entry_date, str) or len(entry_date) != 10:
        raise ValueError("entry_date must be an ISO YYYY-MM-DD date supplied by the caller")
    try:
        dt.date.fromisoformat(entry_date)
    except ValueError as exc:
        raise ValueError("entry_date must be an ISO YYYY-MM-DD date supplied by the caller") from exc
    return entry_date


def not_run_row(reason: str, *, entry_date: str) -> dict[str, Any]:
    """Explicit missing-arm row. It deliberately carries no numeric score fields."""
    if not reason:
        raise ValueError("a not-run row needs a reason")
    return {"status": NOT_RUN, "reason": reason, "entry_date": _entry_date(entry_date)}


def _correct_map(record: Mapping[str, Any], arm: str) -> dict[str, bool]:
    raw = record.get("correct")
    if not isinstance(raw, Mapping):
        raise ValueError(f"{arm}: record has no correctness mapping")
    out: dict[str, bool] = {}
    for key, value in raw.items():
        if not isinstance(key, str) or not key:
            raise ValueError(f"{arm}: correctness keys must be non-empty strings")
        if not isinstance(value, bool):
            raise ValueError(f"{arm}: correctness for {key} is not a boolean")
        out[key] = value
    if not out:
        raise ValueError(f"{arm}: correctness mapping is empty")
    return out


def paired_binary_comparison(left: Mapping[str, bool], right: Mapping[str, bool]) -> dict[str, Any]:
    """Exact paired correctness comparison over the shared item ids.

    Missing items are never imputed. The returned ``difference`` is the paired
    exact-rate difference ``left minus right`` on the shared denominator.
    """
    shared = sorted(set(left) & set(right))
    if not shared:
        raise ValueError("paired comparison has no shared item ids")
    both_correct = sum(1 for item in shared if left[item] and right[item])
    left_only = sum(1 for item in shared if left[item] and not right[item])
    right_only = sum(1 for item in shared if not left[item] and right[item])
    both_wrong = sum(1 for item in shared if not left[item] and not right[item])
    n = len(shared)
    return {
        "unit": "item",
        "n_shared": n,
        "left_n": len(left),
        "right_n": len(right),
        "both_correct": both_correct,
        "left_only_correct": left_only,
        "right_only_correct": right_only,
        "both_wrong": both_wrong,
        "left_exact": (both_correct + left_only) / n,
        "right_exact": (both_correct + right_only) / n,
        "difference": (left_only - right_only) / n,
        "mcnemar_b": left_only,
        "mcnemar_c": right_only,
        "mcnemar_exact_p": mcnemar_exact(left_only, right_only),
    }


def _is_missing(record: Mapping[str, Any] | None) -> bool:
    return record is None or record.get("status") == NOT_RUN


def compare_arm_records(left_name: str, left: Mapping[str, Any] | None,
                        right_name: str, right: Mapping[str, Any] | None,
                        *, entry_date: str,
                        registered_constants: Mapping[str, Any] | None = None) -> dict[str, Any]:
    """Compare two fixture-like arm records or return an explicit not-run row.

    Required record shape for this pure harness is intentionally small:
    ``correct`` maps item id to boolean exactness, ``system_prompt`` is the exact
    prompt string, and optional ``registered_constants`` is a mapping. If one
    arm supplies constants and the other does not, or if those constants differ,
    the comparison fails closed instead of guessing which registration applies.
    Passing ``registered_constants`` additionally requires both records to match
    that caller-supplied registration exactly.
    """
    missing = []
    if _is_missing(left):
        missing.append(left_name)
    if _is_missing(right):
        missing.append(right_name)
    if missing:
        row = not_run_row("missing arm record(s): " + ", ".join(missing), entry_date=entry_date)
        row["missing_arms"] = missing
        return row

    assert left is not None and right is not None  # narrow after _is_missing
    records = {left_name: left, right_name: right}
    require_same_system_prompt(records)
    left_constants = left.get("registered_constants")
    right_constants = right.get("registered_constants")
    if (left_constants is None) != (right_constants is None):
        raise ValueError("one arm carries registered_constants and the other does not")
    if left_constants is not None:
        if not isinstance(left_constants, Mapping) or not isinstance(right_constants, Mapping):
            raise ValueError("registered_constants must be mappings")
        require_registered_constants(left_constants, right_constants, context=right_name)
    if registered_constants is not None:
        if not isinstance(left_constants, Mapping):
            raise ValueError(f"{left_name}: missing registered_constants required by the comparison")
        if not isinstance(right_constants, Mapping):
            raise ValueError(f"{right_name}: missing registered_constants required by the comparison")
        require_registered_constants(registered_constants, left_constants, context=left_name)
        require_registered_constants(registered_constants, right_constants, context=right_name)

    paired = paired_binary_comparison(_correct_map(left, left_name), _correct_map(right, right_name))
    prompt = str(left["system_prompt"])
    return {
        "status": MEASURED,
        "left_arm": left_name,
        "right_arm": right_name,
        "contrast": f"{left_name} minus {right_name}",
        "system_prompt_sha256": hashlib.sha256(prompt.encode()).hexdigest(),
        "paired": paired,
    }

# --- strict admission and offline artifact machinery -------------------------

H2H_INPUT_SCHEMA = "habeas.h2h-input/v2"
H2H_ARTIFACT_SCHEMA = "habeas.h2h-artifact/v2"
H2H_RECORD_SCHEMA = "habeas.h2h-arm-record/v2"
H2H_RECORD_KEYS = {
    "schema", "arm", "dataset", "model", "revision", "system_prompt", "prompt_sha256",
    "input_hashes", "correct", "correctness_evidence", "provenance",
}
H2H_PROVENANCE_KEYS = {
    "recorded_by", "evidence_role", "measurement_bundle_sha256", "custody_sha256",
    "entry_date", "provider_kind", "frontier_trigger",
}
H2H_CORRECTNESS_KEYS = {
    "raw_completion_sha256", "oracle_label_sha256", "scorer", "scorer_version",
    "scorer_sha256", "metric", "capture_event", "measurement_bundle_sha256",
}
H2H_PIN_KEYS = {"model", "revision", "prompt_sha256", "system_prompt_sha256", "provider_kind"}
_SHA256 = re.compile(r"^[0-9a-f]{64}$")
FLOOR_ARMS = ("pass_always", "flag_every_type", "prompt_text_to_oracle")
FLOOR_TO_BASELINE = {"pass_always": "always_pass", "flag_every_type": "flag_every_type",
                     "prompt_text_to_oracle": "prompt_text_to_oracle"}
PROVIDER_KINDS = ("local_open", "frontier_api")
GOVERNED_H2H_PIN_SHA256S: frozenset[str] = frozenset()
GOVERNED_SCORER = "habeas_forge.score.score_predictions"
GOVERNED_SCORER_VERSION = "corrected-instance-multiset/v1"
GOVERNED_SCORER_SHA256 = "593e56982ad88e4f59e100f8950c2f6c6ff1746763cf6fd2a72db233439dfe22"
GOVERNED_METRIC = "exact_instance_multiset"
CAPTURE_EVENTS = ("completed", "empty_capture", "explicit_abstention", "unavailable")


def canonical_json_sha256(obj: Any) -> str:
    """SHA-256 of deterministic JSON bytes used for governed pins/bindings."""
    text = json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False)
    return hashlib.sha256(text.encode("utf-8")).hexdigest()

def _sha(value: Any) -> bool:
    return isinstance(value, str) and bool(_SHA256.fullmatch(value))


def h2h_record_errors(record: Mapping[str, Any], *, dataset: str, item_ids: list[str],
                      input_hashes: Mapping[str, str], system_prompt: str | None = None,
                      image_input: bool = False, provider_kind: str | None = None,
                      oracle_label_hashes: Mapping[str, str] | None = None) -> list[str]:
    """Compatibility wrapper for strict recorded-arm admission."""
    from .h2h_admission import h2h_record_errors as impl
    return impl(record, dataset=dataset, item_ids=item_ids, input_hashes=input_hashes,
                system_prompt=system_prompt, image_input=image_input, provider_kind=provider_kind,
                oracle_label_hashes=oracle_label_hashes)


def require_h2h_record(record: Mapping[str, Any], *, dataset: str, item_ids: list[str],
                       input_hashes: Mapping[str, str], system_prompt: str | None = None,
                       image_input: bool = False, provider_kind: str | None = None,
                       oracle_label_hashes: Mapping[str, str] | None = None) -> None:
    """Compatibility wrapper for strict recorded-arm admission."""
    from .h2h_admission import require_h2h_record as impl
    impl(record, dataset=dataset, item_ids=item_ids, input_hashes=input_hashes,
         system_prompt=system_prompt, image_input=image_input, provider_kind=provider_kind,
         oracle_label_hashes=oracle_label_hashes)


def validate_h2h_input(obj: Mapping[str, Any], *, data_dir: str) -> dict[str, Any]:
    """Validate governed input after deriving hashes, oracle digests, and floors."""
    if not isinstance(obj, Mapping) or not isinstance(obj.get("datasets"), Mapping):
        raise ValueError("input has no dataset grid to derive")
    derived_data = derive_h2h_datasets(data_dir, obj["datasets"])
    from .h2h_admission import _validate_h2h_input as impl
    return impl(obj, derived_data=derived_data)

def derive_h2h_data(data_dir: str, dataset: str, items: list[str] | None = None) -> dict[str, Any]:
    """Compatibility wrapper for deterministic canonical-data derivation."""
    from .h2h_data import derive_h2h_data as impl
    return impl(data_dir, dataset, items)


def derive_h2h_datasets(data_dir: str, datasets: Mapping[str, Any]) -> dict[str, dict[str, Any]]:
    """Compatibility wrapper for deterministic canonical-data derivation."""
    from .h2h_data import derive_h2h_datasets as impl
    return impl(data_dir, datasets)

def floor_rows(floor_correct: Mapping[str, Mapping[str, bool]], items: list[str]) -> dict[str, Any]:
    """Deterministic floor rates beside a table, computed only from admitted input."""
    out = {}
    for name in FLOOR_ARMS:
        bits = [bool(floor_correct[name][item]) for item in items]
        k, n = sum(bits), len(bits)
        out[name] = {"k": k, "n": n, "exact_rate": k / n,
                     "clopper_pearson_ci95": exact_binomial_ci(k, n)}
    return out

def build_h2h_artifact(obj: Mapping[str, Any], *, data_dir: str) -> dict[str, Any]:
    """Build a deterministic artifact from admitted records only."""
    valid = validate_h2h_input(obj, data_dir=data_dir)
    entry_date = valid["entry_date"]
    out = {"schema": H2H_ARTIFACT_SCHEMA, "status": "admitted recorded rows only",
           "entry_date": entry_date, "arms": {}, "tables": {}}
    for arm in valid["arms"]:
        arm_records = valid["records"].get(arm)
        if not arm_records:
            out["arms"][arm] = not_run_row("no recorded complete-grid rows", entry_date=entry_date)
        else:
            out["arms"][arm] = {"status": "recorded", "datasets": sorted(arm_records)}
    for dataset, spec in valid["datasets"].items():
        floor_note = {"floors_reported_beside_table": list(FLOOR_ARMS),
                      "floor_rows": floor_rows(spec["floor_correct"], spec["items"]),
                      "text_channel_note": "prompt_text_to_oracle is the solved-text floor"
                      if spec["channel"] == "text" else "pass/flag floors apply to the image table"}
        comparisons = []
        measured = []
        for arm in valid["arms"]:
            record = valid["records"].get(arm, {}).get(dataset)
            if record is None:
                comparisons.append({"contrast": f"{arm} on {dataset}", **not_run_row(
                    "missing arm record", entry_date=entry_date), "missing_arms": [arm]})
            else:
                measured.append((arm, record))
        for i, (left_name, left) in enumerate(measured):
            for right_name, right in measured[i + 1:]:
                comparisons.append(compare_arm_records(left_name, left, right_name, right,
                                                       entry_date=entry_date))
        out["tables"][dataset] = {"unit": "item", "n_items": len(spec["items"]),
                                  "channel": spec["channel"],
                                  "canonical_tasks_sha256": spec["canonical_tasks_sha256"],
                                  "input_hashes_sha256": canonical_json_sha256(spec["input_hashes"]),
                                  "floor_derivation": {"method": "habeas-task-jsonl-floor-derivation/v1",
                                                        "scorer": GOVERNED_SCORER,
                                                        "scorer_version": GOVERNED_SCORER_VERSION,
                                                        "scorer_sha256": GOVERNED_SCORER_SHA256,
                                                        "metric": GOVERNED_METRIC},
                                  **floor_note, "comparisons": comparisons}
    return out


def _read_json(path: str | os.PathLike[str]) -> Any:
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def _write_json(path: str | os.PathLike[str], obj: Mapping[str, Any]) -> None:
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, indent=2, sort_keys=True, allow_nan=False)
        f.write("\n")


@click.group()
def cli() -> None:
    """Offline head-to-head machinery."""


@cli.command("run")
@click.option("--data", "data_dir", required=True, help="Canonical task JSONL directory used to derive input hashes, oracle digests, and floors.")
@click.option("--input", "input_path", default="../results/head-to-head-input.json")
@click.option("--out", default=None)
@click.option("--check", default=None)
def run(data_dir: str | None, input_path: str, out: str | None, check: str | None) -> None:
    """Offline head-to-head admission/replay. Calls no provider or model."""
    if check and not os.path.exists(check):
        raise click.ClickException(f"{check} is absent: head-to-head is NOT_RUN; no outcome is fabricated")
    if not os.path.exists(input_path):
        raise click.ClickException(f"{input_path} is absent: no recorded rows are admissible")
    try:
        obj = _read_json(input_path)
        if not isinstance(obj, Mapping) or not isinstance(obj.get("datasets"), Mapping):
            raise ValueError("input has no dataset grid to derive")
        artifact = build_h2h_artifact(obj, data_dir=data_dir)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        raise click.ClickException(f"head-to-head refuses inadmissible evidence: {exc}") from exc
    if check:
        want = _read_json(check)
        hard = [k for k in sorted(set(want) | set(artifact)) if want.get(k) != artifact.get(k)]
        if hard:
            raise click.ClickException(f"{check} differs on: {', '.join(hard)}")
        click.echo(f"ok: {check} matches admitted recorded rows on the complete deterministic artifact")
    elif out:
        _write_json(out, artifact)
        click.echo(f"wrote {out}")
    else:
        click.echo(json.dumps(artifact, indent=2, sort_keys=True, allow_nan=False))


if __name__ == "__main__":
    cli()
