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
from collections.abc import Mapping
from math import comb
from typing import Any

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
