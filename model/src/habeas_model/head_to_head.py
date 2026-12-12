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

H2H_INPUT_SCHEMA = "habeas.h2h-input/v1"
H2H_ARTIFACT_SCHEMA = "habeas.h2h-artifact/v1"
H2H_RECORD_SCHEMA = "habeas.h2h-arm-record/v1"
H2H_RECORD_KEYS = {
    "schema", "arm", "dataset", "model", "revision", "system_prompt", "prompt_sha256",
    "input_hashes", "correct", "provenance",
}
H2H_PROVENANCE_KEYS = {
    "recorded_by", "evidence_role", "measurement_bundle_sha256", "custody_sha256",
    "entry_date", "provider_kind", "frontier_trigger",
}
_SHA256 = re.compile(r"^[0-9a-f]{64}$")
FLOOR_ARMS = ("pass_always", "flag_every_type", "prompt_text_to_oracle")


def _sha(value: Any) -> bool:
    return isinstance(value, str) and bool(_SHA256.fullmatch(value))


def h2h_record_errors(record: Mapping[str, Any], *, dataset: str, item_ids: list[str],
                      input_hashes: Mapping[str, str], system_prompt: str | None = None,
                      image_input: bool = False) -> list[str]:
    """Strict admission errors for one recorded arm. Missing evidence is a
    failure of admission, never a zero outcome."""
    errors: list[str] = []
    if not isinstance(record, Mapping):
        return ["record is not an object"]
    if set(record) != H2H_RECORD_KEYS:
        errors.append("record keys differ from the exact schema")
    if record.get("schema") != H2H_RECORD_SCHEMA:
        errors.append("record schema is wrong")
    if record.get("dataset") != dataset:
        errors.append("record dataset does not match the table grid")
    if not record.get("arm") or not isinstance(record.get("arm"), str):
        errors.append("record arm is empty")
    for key in ("model", "revision"):
        if not isinstance(record.get(key), str) or not record[key]:
            errors.append(f"record {key} is empty")
    if not isinstance(record.get("system_prompt"), str) or not record["system_prompt"]:
        errors.append("record system_prompt is empty")
    elif system_prompt is not None and record["system_prompt"] != system_prompt:
        errors.append("record system_prompt differs from the registered table prompt")
    if not _sha(record.get("prompt_sha256")):
        errors.append("record prompt_sha256 is absent or malformed")
    ih, correct = record.get("input_hashes"), record.get("correct")
    if not isinstance(ih, Mapping) or not isinstance(correct, Mapping):
        errors.append("record input_hashes/correct are not mappings")
    else:
        want = set(item_ids)
        if set(ih) != want:
            errors.append("input-hash grid is incomplete or has extra rows")
        elif list(ih) != item_ids:
            errors.append("input-hash grid is reordered")
        if set(correct) != want:
            errors.append("correctness grid is incomplete or has extra rows")
        elif list(correct) != item_ids:
            errors.append("correctness grid is reordered")
        for item in item_ids:
            if item in ih and ih[item] != input_hashes[item]:
                errors.append(f"input hash mismatch for {item}")
            if item in correct and not isinstance(correct[item], bool):
                errors.append(f"correctness for {item} is not boolean")
    provenance = record.get("provenance")
    if not isinstance(provenance, Mapping):
        errors.append("record provenance is not an object")
    else:
        if set(provenance) != H2H_PROVENANCE_KEYS:
            errors.append("provenance keys differ from the exact schema")
        if provenance.get("evidence_role") != "model_inference":
            errors.append("record provenance is not real model-inference evidence")
        for key in ("measurement_bundle_sha256", "custody_sha256"):
            if not _sha(provenance.get(key)):
                errors.append(f"provenance {key} is absent or malformed")
        try:
            _entry_date(str(provenance.get("entry_date")))
        except ValueError as exc:
            errors.append(str(exc))
        kind = provenance.get("provider_kind")
        if kind == "frontier_api":
            from .api_provider import authorization_errors
            trigger = provenance.get("frontier_trigger")
            errors.extend(authorization_errors(trigger, image_input=image_input))
        elif provenance.get("frontier_trigger") is not None:
            errors.append("non-frontier record cannot carry frontier trigger evidence")
    return errors


def require_h2h_record(record: Mapping[str, Any], *, dataset: str, item_ids: list[str],
                       input_hashes: Mapping[str, str], system_prompt: str | None = None,
                    image_input: bool = False) -> None:
    errors = h2h_record_errors(record, dataset=dataset, item_ids=item_ids,
                               input_hashes=input_hashes, system_prompt=system_prompt, image_input=image_input)
    if errors:
        raise ValueError("; ".join(errors))


def validate_h2h_input(obj: Mapping[str, Any]) -> dict[str, Any]:
    """Validate the offline input bundle. No arm is silently removed."""
    if not isinstance(obj, Mapping) or obj.get("schema") != H2H_INPUT_SCHEMA:
        raise ValueError("head-to-head input schema is wrong")
    if set(obj) != {"schema", "entry_date", "datasets", "arms", "registered", "records"}:
        raise ValueError("head-to-head input keys differ from the exact schema")
    _entry_date(obj["entry_date"])
    datasets, records = obj["datasets"], obj["records"]
    arms = obj["arms"]
    if not isinstance(datasets, Mapping) or not datasets:
        raise ValueError("input has no datasets")
    if not isinstance(arms, list) or not arms or len(set(arms)) != len(arms):
        raise ValueError("declared arms are empty or duplicated")
    if not isinstance(records, Mapping):
        raise ValueError("input records are not a mapping")
    registered = obj["registered"]
    if not isinstance(registered, Mapping) or set(registered) != set(arms):
        raise ValueError("registered model pins do not exactly cover the declared arms")
    for arm, pin in registered.items():
        if not isinstance(pin, Mapping) or set(pin) != {"model", "revision", "prompt_sha256"}:
            raise ValueError(f"{arm}: registered pin keys differ from the exact schema")
        if not isinstance(pin["model"], str) or not pin["model"]:
            raise ValueError(f"{arm}: registered model is empty")
        if not isinstance(pin["revision"], str) or not pin["revision"]:
            raise ValueError(f"{arm}: registered revision is empty")
        if not _sha(pin["prompt_sha256"]):
            raise ValueError(f"{arm}: registered prompt hash is malformed")
    extra_records = set(records) - set(arms)
    if extra_records:
        raise ValueError("records exist for undeclared arms: " + ", ".join(sorted(extra_records)))
    for dataset, spec in datasets.items():
        if not isinstance(spec, Mapping) or set(spec) != {"items", "input_hashes", "system_prompt", "channel", "floor_correct"}:
            raise ValueError(f"{dataset}: dataset keys differ from the exact schema")
        items, hashes = spec["items"], spec["input_hashes"]
        if not isinstance(items, list) or not items or len(set(items)) != len(items):
            raise ValueError(f"{dataset}: item grid is empty or duplicated")
        if not isinstance(hashes, Mapping) or set(hashes) != set(items):
            raise ValueError(f"{dataset}: canonical input hashes do not exactly cover the grid")
        if any(not _sha(hashes[i]) for i in items):
            raise ValueError(f"{dataset}: canonical input hash is malformed")
        floors = spec["floor_correct"]
        if not isinstance(floors, Mapping) or set(floors) != set(FLOOR_ARMS):
            raise ValueError(f"{dataset}: floor correctness does not exactly cover the registered trivial floors")
        for floor, bits in floors.items():
            if not isinstance(bits, Mapping) or set(bits) != set(items):
                raise ValueError(f"{dataset}: floor {floor} grid is incomplete or has extra rows")
            if list(bits) != items:
                raise ValueError(f"{dataset}: floor {floor} grid is reordered")
            if any(not isinstance(bits[i], bool) for i in items):
                raise ValueError(f"{dataset}: floor {floor} correctness is not boolean")
        if not isinstance(spec["system_prompt"], str) or not spec["system_prompt"]:
            raise ValueError(f"{dataset}: system prompt is empty")
        if spec["channel"] not in ("text", "image"):
            raise ValueError(f"{dataset}: channel outside text/image")
    for arm in arms:
        arm_records = records.get(arm, {})
        if arm_records is None:
            continue
        if not isinstance(arm_records, Mapping):
            raise ValueError(f"{arm}: records are not a mapping")
        for dataset, record in arm_records.items():
            if dataset not in datasets:
                raise ValueError(f"{arm}: record names undeclared dataset {dataset}")
            spec = datasets[dataset]
            pin = registered[arm]
            for key in ("model", "revision", "prompt_sha256"):
                if record.get(key) != pin[key]:
                    raise ValueError(f"{arm}: record {key} does not exactly match the registered pin")
            require_h2h_record(record, dataset=dataset, item_ids=spec["items"],
                               input_hashes=spec["input_hashes"], system_prompt=spec["system_prompt"],
                               image_input=spec["channel"] == "image")
    return dict(obj)


def floor_rows(floor_correct: Mapping[str, Mapping[str, bool]], items: list[str]) -> dict[str, Any]:
    """Deterministic floor rates beside a table, computed only from admitted input."""
    out = {}
    for name in FLOOR_ARMS:
        bits = [bool(floor_correct[name][item]) for item in items]
        k, n = sum(bits), len(bits)
        out[name] = {"k": k, "n": n, "exact_rate": k / n,
                     "clopper_pearson_ci95": exact_binomial_ci(k, n)}
    return out

def build_h2h_artifact(obj: Mapping[str, Any]) -> dict[str, Any]:
    """Build a deterministic artifact from admitted records only."""
    valid = validate_h2h_input(obj)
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
                                  "channel": spec["channel"], **floor_note,
                                  "comparisons": comparisons}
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
@click.option("--data", "data_dir", default=None, help="Accepted for command compatibility; records are input artifacts.")
@click.option("--input", "input_path", default="../results/head-to-head-input.json")
@click.option("--out", default=None)
@click.option("--check", default=None)
def run(data_dir: str | None, input_path: str, out: str | None, check: str | None) -> None:
    """Offline head-to-head admission/replay. Calls no provider or model."""
    del data_dir
    if check and not os.path.exists(check):
        raise click.ClickException(f"{check} is absent: head-to-head is NOT_RUN; no outcome is fabricated")
    if not os.path.exists(input_path):
        raise click.ClickException(f"{input_path} is absent: no recorded rows are admissible")
    try:
        artifact = build_h2h_artifact(_read_json(input_path))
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
