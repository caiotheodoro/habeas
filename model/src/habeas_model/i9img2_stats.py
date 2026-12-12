"""Exact statistical machinery for the I9-IMG 2 prefreeze harness.

Pure functions only: no files, models, OCR, network, or outcomes. Every
missing value remains missing; no zero is fabricated.
"""

from __future__ import annotations

import random
from collections.abc import Iterable, Mapping, Sequence
from typing import Any

from habeas_forge.score import exact_binomial_ci

from .head_to_head import mcnemar_exact


def percentile(xs: Sequence[float], q: float) -> float:
    if not xs:
        raise ValueError("percentile of an empty sequence")
    vals = sorted(xs)
    i = q * (len(vals) - 1)
    lo, hi = int(i), min(int(i) + 1, len(vals) - 1)
    return vals[lo] + (vals[hi] - vals[lo]) * (i - lo)


def bootstrap_indices(n: int, B: int = 2000, seed: int = 0) -> list[list[int]]:
    if n <= 0 or B <= 0:
        raise ValueError("bootstrap needs positive n and B")
    rng = random.Random(seed)
    return [[rng.randrange(n) for _ in range(n)] for _ in range(B)]


def exact_rate_summary(bits: Sequence[bool], alpha: float = 0.05) -> dict[str, Any]:
    """Complete-case exact-rate summary; the input denominator is explicit."""
    if not bits:
        raise ValueError("exact-rate summary needs at least one scored page")
    if any(not isinstance(x, bool) for x in bits):
        raise TypeError("exact-rate entries must be booleans")
    k, n = sum(bits), len(bits)
    return {"n": n, "k": k, "value": k / n,
            "clopper_pearson_ci95": exact_binomial_ci(k, n, alpha)}


def _require_paired(left: Sequence[bool], right: Sequence[bool]) -> None:
    if len(left) != len(right) or not left:
        raise ValueError("paired vectors must be non-empty and equal length")
    if any(not isinstance(x, bool) for x in (*left, *right)):
        raise TypeError("paired exactness entries must be booleans")


def paired_bootstrap_difference(left: Sequence[bool], right: Sequence[bool],
                                B: int = 2000, seed: int = 0,
                                alpha: float = 0.05) -> dict[str, Any]:
    """Paired page bootstrap of left-minus-right exact rates."""
    _require_paired(left, right)
    n = len(left)
    point = sum(a != b for a, b in zip(left, right, strict=True) if a) / n - \
        sum(a != b for a, b in zip(left, right, strict=True) if b) / n
    vals = []
    for ix in bootstrap_indices(n, B, seed):
        vals.append(sum(left[i] for i in ix) / n - sum(right[i] for i in ix) / n)
    return {"n": n, "difference": point,
            "ci95": [percentile(vals, alpha / 2), percentile(vals, 1 - alpha / 2)],
            "bootstrap": {"B": B, "seed": seed, "unit": "page"}}


def mcnemar_from_paired(left: Sequence[bool], right: Sequence[bool]) -> dict[str, int | float]:
    _require_paired(left, right)
    b = sum(1 for a, z in zip(left, right, strict=True) if a and not z)
    c = sum(1 for a, z in zip(left, right, strict=True) if not a and z)
    return {"b": b, "c": c, "exact_p": mcnemar_exact(b, c)}


def sign_flip_p(differences: Sequence[float], draws: int = 10000, seed: int = 0) -> float:
    """Two-sided Monte-Carlo sign-flip p over paired per-page differences."""
    if not differences:
        raise ValueError("sign-flip test needs at least one difference")
    if draws <= 0:
        raise ValueError("sign-flip draws must be positive")
    obs = abs(sum(differences))
    rng = random.Random(seed)
    hit = sum(1 for _ in range(draws)
              if abs(sum(x if rng.random() < 0.5 else -x for x in differences)) >= obs - 1e-12)
    return (1 + hit) / (1 + draws)


def paired_sign_flip(left: Sequence[float], right: Sequence[float],
                     draws: int = 10000, seed: int = 0) -> float:
    if len(left) != len(right) or not left:
        raise ValueError("paired vectors must be non-empty and equal length")
    return sign_flip_p([a - b for a, b in zip(left, right, strict=True)], draws, seed)


def holm_adjust(pvalues: Mapping[str, float | None], order: Iterable[str]) -> dict[str, float | None]:
    """Holm-adjusted p-values in the caller's fixed family order.

    ``None`` means not evaluated and stays ``None``; it is neither 0 nor 1.
    """
    names = list(order)
    if set(names) != set(pvalues):
        raise ValueError("p-value mapping keys must exactly equal the Holm family")
    present = [(name, pvalues[name]) for name in names if pvalues[name] is not None]
    clean: list[tuple[str, float]] = []
    for name, p in present:
        if not isinstance(p, int | float) or not 0 <= p <= 1:
            raise ValueError(f"{name}: p-value outside [0, 1]")
        clean.append((name, float(p)))
    ranked = sorted((p, i, name) for i, (name, p) in enumerate(clean))
    m = len(ranked)
    adjusted: dict[str, float | None] = {name: None for name in names}
    running = 0.0
    for rank, (p, _i, name) in enumerate(ranked):
        running = max(running, min(1.0, (m - rank) * p))
        adjusted[name] = running
    return adjusted


def grid_accounting(required: Iterable[Any], observed: Iterable[Any],
                    unavailable: Iterable[Any] = ()) -> dict[str, Any]:
    """Exact complete/missing/extra/duplicate/unavailable accounting."""
    req = list(required)
    obs = list(observed)
    unavail = set(unavailable)
    req_set, obs_set = set(req), set(obs)
    if len(req_set) != len(req):
        raise ValueError("required grid itself contains duplicates")
    duplicates = sorted({x for x in obs if obs.count(x) > 1})
    missing = sorted(req_set - obs_set)
    extra = sorted(obs_set - req_set)
    unavailable_present = sorted((req_set & obs_set) & unavail)
    return {"required": len(req), "observed_rows": len(obs),
            "observed_unique": len(obs_set), "missing": missing,
            "extra": extra, "duplicates": duplicates,
            "unavailable": unavailable_present,
            "n_missing": len(missing), "n_extra": len(extra),
            "n_duplicates": len(duplicates), "n_unavailable": len(unavailable_present),
            "complete": not missing and not extra and not duplicates,
            "scorable": len((req_set & obs_set) - unavail)}
