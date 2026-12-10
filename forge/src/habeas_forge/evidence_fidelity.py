"""Construct-honest evidence-localization helpers.

The frozen scorer's `exact_instance_multiset` cell is identity exactness over
`(type, severity, cause)`. It is not a measure of correct audit-report prose:
`field`, `observed`, `expected`, and `correction` remain evidence/provenance
in the existing contract and are not inspected there.

This module adds the one narrower evidence construct that is machine-checkable
without free-text similarity, oracle-template imitation, or a model judge:
whether the `field` locator on a matched violation instance is exactly the
same normalized path as the oracle row's locator. It deliberately does not
measure observed/expected/correction fidelity. Those require the pre-freeze
structured-evidence output contract sketched in docs/EVIDENCE-FIDELITY.md.
"""

from __future__ import annotations

from typing import Any

from .schema import Verdict
from .score import (
    _compatible,
    _edge_reward,
    _exact_semantic_multiset,
    _max_weight_assignment,
)


def normalize_field_path(value: str) -> str:
    """Normalize a controlled field path for exact comparison.

    The only normalization is removal of leading/trailing whitespace plus
    case normalization through `str.upper()`. No synonyms,
    punctuation rewriting, token overlap, substring matching, or prose
    canonicalization is applied: those would measure imitation or similarity,
    not exact localization. An empty path is not a valid localization.
    """
    return value.strip().upper()


def _localized_pair(expected_violation, predicted_violation) -> bool:
    expected_path = normalize_field_path(expected_violation.field)
    return bool(expected_path and expected_path == normalize_field_path(predicted_violation.field))


def _localization_matches(expected: Verdict, predicted: Verdict,
                          lenient_non_high: bool) -> list[tuple]:
    """Maximum semantic assignment with localization as only the final tie-break.

    The semantic objective is exactly the existing scorer's: cardinality,
    cause specificity, exact severity, then citation agreement. Localization
    is encoded only after multiplying the integer semantic reward by one more
    than the maximum possible number of matched pairs. One semantic point
    therefore dominates every possible localization swing, so localization can
    choose only among otherwise tied assignments. This keeps the measurement
    independent of row order without letting narrative text manufacture
    identity, recall coverage, or fewer false positives.
    """
    exp = list(expected.violations)
    pred = list(predicted.violations)
    edges = {}
    semantic_scale = min(len(exp), len(pred)) + 1
    for ei, ev in enumerate(exp):
        for pi, pv in enumerate(pred):
            if _compatible(ev, pv, lenient_non_high):
                edges[(ei, pi)] = (
                    semantic_scale * _edge_reward(ev, pv) + int(_localized_pair(ev, pv))
                )
    pairs = _max_weight_assignment(len(exp), len(pred), edges)
    return [(exp[ei], pred[pi]) for ei, pi in pairs]


def identity_exact_multiset(expected: Verdict, predicted: Verdict | None) -> float:
    """Identity exactness over `(type, severity, cause)`, with failure closed.

    This is the honest name for the construct the frozen scorer exposes as
    `exact_instance_multiset`. An unparsed or otherwise absent prediction is
    always 0.0 here, including on a clean-PASS task: failing to emit a valid
    prediction is not evidence of correct identity equality.
    """
    if predicted is None:
        return 0.0
    return _exact_semantic_multiset(expected, predicted)


def field_localization_row(expected: Verdict, predicted: Verdict | None,
                           scorer: str = "strict") -> dict[str, float | None]:
    """Score normalized field-path localization among matched instances.

    Matching uses exactly the existing cause-aware violation-instance
    semantic objective. The explicit `scorer` label is "strict" for strict
    severity matching or "contract" for the existing lenient-non-HIGH coverage
    rule. Correct localization is only a final tie-break among otherwise
    semantically equal assignments; it cannot change compatibility, recall
    coverage, matched cardinality, or the false-positive count. The
    localization denominator is the number of matched expected/predicted
    instance pairs. Unmatched expected rows and unmatched predicted rows have
    no counterpart pair and therefore no localization denominator; false
    positives remain penalized by the main scorer's `fp` cell rather than by
    this auxiliary construct.

    A matched pair receives credit only when both normalized field paths are
    non-empty and exactly equal. The returned ratio is None when the matched-
    instance denominator is zero. It is never fabricated as 1.0.
    """
    if scorer == "strict":
        lenient_non_high = False
    elif scorer == "contract":
        lenient_non_high = True
    else:
        raise ValueError(f"unknown scorer {scorer!r}")
    identity = identity_exact_multiset(expected, predicted)
    if predicted is None:
        correct = 0.0
        total = 0.0
    else:
        matches = _localization_matches(expected, predicted, lenient_non_high)
        correct = float(sum(1.0 for ev, pv in matches if _localized_pair(ev, pv)))
        total = float(len(matches))
    return {
        "identity_exact_multiset": identity,
        "field_localization_correct": correct,
        "field_localization_total": total,
        "field_localization_accuracy": correct / total if total else None,
    }


def summarize_field_localization(rows: list[dict[str, Any]],
                                 scorer: str | None = None) -> dict[str, float | None | str]:
    """Aggregate field-localization rows without inventing empty denominators.

    `identity_exact_multiset_rate` has one binary contribution per task, so
    its denominator is the number of tasks. `field_localization_accuracy` is
    pooled over matched instances, not averaged over tasks; a task with no
    matched instance contributes nothing to that denominator. Both ratios are
    None when their denominators are empty. `scorer` may be the explicit label
    "strict" or "contract" and is otherwise rejected.
    """
    if scorer is not None and scorer not in {"strict", "contract"}:
        raise ValueError(f"unknown scorer {scorer!r}")
    n = len(rows)
    correct = sum(float(r["field_localization_correct"]) for r in rows)
    total = sum(float(r["field_localization_total"]) for r in rows)
    out: dict[str, float | None | str] = {
        "n_tasks": float(n),
        "identity_exact_multiset_rate": sum(
            float(r["identity_exact_multiset"]) for r in rows) / n if n else None,
        "field_localization_correct": correct,
        "field_localization_total": total,
        "field_localization_accuracy": correct / total if total else None,
    }
    if scorer is not None:
        return {"scorer": scorer, **out}
    return out
