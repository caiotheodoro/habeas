"""Boundary-aware interval objects for post hoc statistical analysis.

A percentile bootstrap that collapses to a zero-width interval at an
estimand boundary is a resampling degeneracy. It is not a finite-sample proof
that the underlying risk is exactly zero or one. This module keeps that
assessment separate from
exact Clopper-Pearson intervals, which are valid only for an explicitly
defined binary Bernoulli event and unit.
"""
from __future__ import annotations

import math
from collections.abc import Sequence
from typing import Any

from .score_ci import exact_binomial_ci

RATIO_ESTIMAND_KINDS = frozenset({"weighted_ratio", "ratio_of_sums", "count_rate"})


def _finite_number(x: float | int | None) -> float | None:
    if x is None or isinstance(x, bool) or not isinstance(x, (int, float)):
        return None
    value = float(x)
    return value if math.isfinite(value) else None


def boundary_side(value: float, lower_boundary: float | None = 0.0,
                  upper_boundary: float | None = 1.0,
                  tolerance: float = 1e-12) -> str | None:
    """Return whether a value is at its configured lower/upper estimand edge."""
    if lower_boundary is not None and abs(value - lower_boundary) <= tolerance:
        return "lower"
    if upper_boundary is not None and abs(value - upper_boundary) <= tolerance:
        return "upper"
    return None


def assess_bootstrap_interval(ci95: Sequence[float | int | None] | None,
                              lower_boundary: float | None = 0.0,
                              upper_boundary: float | None = 1.0,
                              tolerance: float = 1e-12) -> dict[str, Any]:
    """Assess whether a percentile bootstrap interval is boundary-degenerate.

    The function deliberately makes no coverage claim. A zero-width interval
    at a configured estimand boundary is labelled ``degenerate_boundary``;
    whether an exact bound is meaningful depends on the estimand and unit,
    which this assessment does not infer. Pass ``upper_boundary=None`` for a
    count rate or another estimand with no finite upper edge.
    """
    if ci95 is None or len(ci95) != 2:
        return {
            "status": "missing_or_malformed",
            "zero_width": False,
            "width": None,
            "boundary": None,
            "lower_boundary": lower_boundary,
            "upper_boundary": upper_boundary,
            "degenerate_boundary": False,
            "interpretation": "no finite two-sided bootstrap interval was available",
        }
    lo = _finite_number(ci95[0])
    hi = _finite_number(ci95[1])
    if lo is None or hi is None or lo > hi:
        return {
            "status": "missing_or_malformed",
            "zero_width": False,
            "width": None,
            "boundary": None,
            "lower_boundary": lower_boundary,
            "upper_boundary": upper_boundary,
            "degenerate_boundary": False,
            "interpretation": "no finite ordered two-sided bootstrap interval was available",
        }
    width = hi - lo
    zero_width = abs(width) <= tolerance
    boundary = boundary_side(lo, lower_boundary, upper_boundary, tolerance) if zero_width else None
    degenerate = zero_width and boundary is not None
    if degenerate:
        interpretation = ("zero-width bootstrap interval at an estimand boundary; "
                          "a resampling degeneracy, not a finite-sample confidence statement")
    elif zero_width:
        interpretation = ("zero-width bootstrap interval away from the configured estimand boundary; "
                          "inspect discreteness and resampling support before interpreting it")
    else:
        interpretation = "positive-width percentile bootstrap interval"
    return {
        "status": "degenerate_boundary" if degenerate else "assessed",
        "zero_width": zero_width,
        "width": width,
        "boundary": boundary,
        "lower_boundary": lower_boundary,
        "upper_boundary": upper_boundary,
        "degenerate_boundary": degenerate,
        "interpretation": interpretation,
    }


def normalized_interval(ci95: Sequence[float | int | None]) -> list[float | None]:
    """Return a two-endpoint interval as JSON-stable floats/nulls."""
    if len(ci95) != 2:
        raise ValueError("need exactly two interval endpoints")
    return [_finite_number(ci95[0]), _finite_number(ci95[1])]


def ratio_bootstrap_record(*, estimand: str, estimand_kind: str, unit: str,
                           value: float | int | None,
                           ci95: Sequence[float | int | None] | None,
                           level: float = 0.95,
                           lower_boundary: float | None = 0.0,
                           upper_boundary: float | None = 1.0) -> dict[str, Any]:
    """Boundary-aware bootstrap object for a ratio/rate estimand.

    This helper intentionally never attaches a Clopper-Pearson bound. A
    weighted ratio, ratio of repeated item counts, or count rate is not a
    Bernoulli proportion; giving it an exact binomial upper or lower bound
    would silently change the estimand.
    """
    if estimand_kind not in RATIO_ESTIMAND_KINDS:
        raise ValueError(f"not a ratio/rate estimand kind: {estimand_kind}")
    point = _finite_number(value)
    interval = None if ci95 is None else normalized_interval(ci95)
    return {
        "estimand": estimand,
        "estimand_kind": estimand_kind,
        "unit": unit,
        "value": point,
        "bootstrap_level": level,
        "bootstrap_ci95": interval,
        "bootstrap_assessment": assess_bootstrap_interval(interval, lower_boundary, upper_boundary),
        "exact_bound_status": f"not_defined_for_{estimand_kind}",
        "exact_bound_note": ("no exact Bernoulli upper or lower bound is reported for this "
                             "ratio/rate estimand; that would silently change the estimand"),
    }


def binary_proportion_bootstrap_record(*, estimand: str, unit: str,
                                       value: float | int | None,
                                       ci95: Sequence[float | int | None] | None,
                                       level: float = 0.95) -> dict[str, Any]:
    """Boundary-aware bootstrap object for a task-level binary proportion.

    A binary numerator/denominator unit does not by itself authorize a new
    post hoc exact interval in this artifact. Exact intervals are reserved for
    separately named audit events constructed by ``bernoulli_audit_bound``.
    """
    point = _finite_number(value)
    interval = None if ci95 is None else normalized_interval(ci95)
    return {
        "estimand": estimand,
        "estimand_kind": "binary_task_proportion",
        "unit": unit,
        "value": point,
        "bootstrap_level": level,
        "bootstrap_ci95": interval,
        "bootstrap_assessment": assess_bootstrap_interval(interval),
        "exact_bound_status": "not_newly_computed_for_this_metric",
        "exact_bound_note": ("exact intervals in this analysis are restricted to separately "
                             "named Bernoulli audit events with an explicit trial unit"),
    }


def bernoulli_audit_bound(*, event: str, definition: str, unit: str,
                          k_events: int, n_trials: int,
                          alpha: float = 0.05,
                          clustering_caveat: str) -> dict[str, Any]:
    """Exact Clopper-Pearson interval for one named binary audit event.

    The caller must define the binary event and its trial unit. The result is
    not a bound on any weighted-ratio, ratio-of-sums, or count-rate estimand.
    """
    if (isinstance(k_events, bool) or isinstance(n_trials, bool)
            or not isinstance(k_events, int) or not isinstance(n_trials, int)):
        raise TypeError("k_events and n_trials must be integer counts")
    if n_trials <= 0:
        raise ValueError("n_trials must be positive")
    if not 0 <= k_events <= n_trials:
        raise ValueError("need 0 <= k_events <= n_trials")
    return {
        "event": event,
        "definition": definition,
        "estimand": "Bernoulli probability of the named binary audit event",
        "estimand_kind": "binary_bernoulli_audit_event",
        "unit": unit,
        "k_events": k_events,
        "n_trials": n_trials,
        "observed_event_rate": round(k_events / n_trials, 6),
        "exact_clopper_pearson_level": 1.0 - alpha,
        "exact_clopper_pearson_ci95": exact_binomial_ci(k_events, n_trials, alpha),
        "relationship_to_ratio_metrics": ("distinct binary audit event; not an upper or lower "
                                          "bound on any weighted-ratio, ratio-of-sums, or count-rate estimand"),
        "clustering_caveat": clustering_caveat,
    }
