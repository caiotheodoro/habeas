"""Pure fixture tests for the planned head-to-head harness."""

from __future__ import annotations

import pytest

from habeas_model.head_to_head import (
    check_registered_constants,
    check_same_system_prompt,
    compare_arm_records,
    mcnemar_exact,
    not_run_row,
    paired_binary_comparison,
    require_registered_constants,
)

PROMPT = "synthetic fixture system prompt"
CONSTANTS = {"model": "fixture-only-model", "revision": "fixture-only-revision", "split_seed": "fixture-only"}


def _record(correct, prompt=PROMPT, constants=None):
    row = {"system_prompt": prompt, "correct": correct}
    if constants is not None:
        row["registered_constants"] = constants
    return row


def test_mcnemar_exact_matches_a_hand_computed_binomial():
    # n = 10; lower tail at 2 is (1 + 10 + 45) / 1024.
    assert mcnemar_exact(8, 2) == pytest.approx(2 * 56 / 1024)
    assert mcnemar_exact(0, 0) == 1.0
    assert mcnemar_exact(5, 0) == pytest.approx(2 / 32)
    with pytest.raises(ValueError):
        mcnemar_exact(-1, 0)


def test_paired_binary_comparison_uses_shared_items_and_exact_counts():
    row = paired_binary_comparison(
        {"a": True, "b": True, "c": False, "d": False, "left-only": True},
        {"a": True, "b": False, "c": True, "d": False, "right-only": False},
    )
    assert row["n_shared"] == 4
    assert row["mcnemar_b"] == 1
    assert row["mcnemar_c"] == 1
    assert row["difference"] == 0
    assert row["mcnemar_exact_p"] == 1.0


def test_registered_constants_are_exactly_consistent():
    assert check_registered_constants(CONSTANTS, dict(CONSTANTS)) == []
    errors = check_registered_constants(CONSTANTS, {"model": "fixture-only-model", "revision": "other"}, context="fixture")
    assert any("missing registered constant split_seed" in e for e in errors)
    assert any("revision" in e and "expected" in e for e in errors)
    with pytest.raises(ValueError, match="registered constant"):
        require_registered_constants(CONSTANTS, {"model": "fixture-only-model"}, context="fixture")


def test_every_auditor_gets_the_same_system_prompt():
    assert check_same_system_prompt({"a": _record({"x": True}), "b": _record({"x": False})}) == []
    errors = check_same_system_prompt({"a": _record({"x": True}), "b": _record({"x": False}, prompt="other")})
    assert errors and "system_prompt differs" in errors[0]
    left = _record({"x": True})
    right = _record({"x": False}, prompt="other")
    with pytest.raises(ValueError, match="system_prompt differs"):
        compare_arm_records("left", left, "right", right, entry_date="2026-12-10")


def test_a_missing_arm_is_not_run_not_zero():
    row = compare_arm_records("base", None, "sft", _record({"x": True}), entry_date="2026-12-10")
    assert row["status"] == "not run"
    assert row["missing_arms"] == ["base"]
    assert "entry_date" in row
    assert not any(key in row for key in ("rate", "exact", "difference", "paired"))
    explicit = not_run_row("GPU evaluator absent", entry_date="2026-12-10")
    assert explicit["status"] == "not run"
    with pytest.raises(ValueError):
        not_run_row("missing date is not acceptable", entry_date="not-a-date")
    with pytest.raises(ValueError, match="no correctness mapping"):
        compare_arm_records("base", {"system_prompt": PROMPT}, "sft", _record({"x": True}), entry_date="2026-12-10")


def test_compare_arm_records_checks_constants_and_returns_exact_arithmetic():
    correct_left = {"a": True, "b": True, "c": False, "d": False}
    correct_right = {"a": True, "b": False, "c": True, "d": False}
    row = compare_arm_records(
        "left", _record(correct_left, constants=CONSTANTS),
        "right", _record(correct_right, constants=dict(CONSTANTS)),
        entry_date="2026-12-10", registered_constants=CONSTANTS,
    )
    assert row["status"] == "measured"
    assert row["paired"]["mcnemar_b"] == 1
    assert row["paired"]["mcnemar_c"] == 1
    assert row["paired"]["mcnemar_exact_p"] == 1.0

    mismatched = dict(CONSTANTS, revision="wrong-fixture-revision")
    with pytest.raises(ValueError, match="revision"):
        compare_arm_records(
            "left", _record(correct_left, constants=CONSTANTS),
            "right", _record(correct_right, constants=mismatched),
            entry_date="2026-12-10",
        )
    both_consistent_but_unregistered = dict(CONSTANTS, revision="not-the-registration")
    with pytest.raises(ValueError, match="not-the-registration"):
        compare_arm_records(
            "left", _record(correct_left, constants=both_consistent_but_unregistered),
            "right", _record(correct_right, constants=both_consistent_but_unregistered),
            entry_date="2026-12-10", registered_constants=CONSTANTS,
        )
