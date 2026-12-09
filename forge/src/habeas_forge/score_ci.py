"""Bootstrap and exact intervals for habeas scorers."""
from __future__ import annotations

import math
import random
from collections.abc import Hashable, Sequence


def _percentile(sorted_xs: list[float], q: float) -> float:
    """Linear-interpolated percentile of an already sorted list."""
    pos = q * (len(sorted_xs) - 1)
    lo = int(pos)
    hi = min(lo + 1, len(sorted_xs) - 1)
    return sorted_xs[lo] + (sorted_xs[hi] - sorted_xs[lo]) * (pos - lo)


def bootstrap_ci(results: Sequence[dict[str, float]],
                 groups: Sequence[Hashable] | None = None,
                 B: int = 2000, seed: int = 0, alpha: float = 0.05) -> dict:
    """Percentile bootstrap intervals for the three headline metrics.

    `groups[i]` names the resampling unit of `results[i]`. Tasks generated
    from the same structural template are not independent draws, so pass the
    structural signature (`contamination.structural_signature`) to resample
    whole templates; `groups=None` resamples tasks and understates the
    interval whenever templates repeat. All three metrics are ratios of sums,
    so each replicate recomputes numerator and denominator from the resampled
    units (a cluster bootstrap of a ratio estimator), never a mean of
    per-task ratios.
    """
    if groups is None:
        groups = list(range(len(results)))
    if len(groups) != len(results):
        raise ValueError("groups and results differ in length")
    sums: dict[Hashable, list[float]] = {}
    for g, r in zip(groups, results, strict=False):
        acc = sums.setdefault(g, [0.0, 0.0, 0.0, 0.0, 0.0])
        acc[0] += r["caught"]
        acc[1] += r["total"]
        acc[2] += r["fp"]
        acc[3] += r["verdict_correct"]
        acc[4] += 1.0
    units = list(sums.values())
    if not units:
        return {}
    rng = random.Random(seed)
    k = len(units)
    recall, fp, acc_ = [], [], []
    for _ in range(B):
        c = t = f = v = n = 0.0
        for u in rng.choices(units, k=k):
            c += u[0]
            t += u[1]
            f += u[2]
            v += u[3]
            n += u[4]
        # A replicate that resamples zero violation weight has no recall to
        # define: skip it rather than scoring the undefined ratio as a
        # perfect 1.0 (corrected 2026-12-08). The interval is then conditional
        # on the replicate being defined; the output schema is unchanged so
        # seeded replays of corpora whose replicates all carry weight —
        # including every frozen artifact in results/ — are byte-identical.
        if t:
            recall.append(c / t)
        fp.append(f / n)
        acc_.append(v / n)

    def ci(xs: list[float]) -> list[float | None]:
        if not xs:
            return [None, None]
        xs = sorted(xs)
        return [round(_percentile(xs, alpha / 2), 6),
                round(_percentile(xs, 1 - alpha / 2), 6)]

    return {"n_units": k,
            "n_tasks": len(results), "B": B, "seed": seed, "level": 1 - alpha,
            "severity_weighted_recall": ci(recall),
            "verdict_accuracy": ci(acc_),
            "false_positives_per_task": ci(fp)}


def paired_recall_diff_ci(a: Sequence[dict[str, float]], b: Sequence[dict[str, float]],
                          groups: Sequence[Hashable] | None = None,
                          B: int = 2000, seed: int = 0, alpha: float = 0.05) -> dict:
    """Severity-weighted recall of `a` minus that of `b` on the same tasks,
    with a percentile interval from resampling the same units for both arms
    (`groups` as in `bootstrap_ci`). Both arms share the denominator, so the
    difference is (caught_a - caught_b) / total on each replicate."""
    if len(a) != len(b):
        raise ValueError("paired arms differ in length")
    if groups is None:
        groups = list(range(len(a)))
    if len(groups) != len(a):
        raise ValueError("groups and results differ in length")
    sums: dict[Hashable, list[float]] = {}
    discordant = 0
    for g, ra, rb in zip(groups, a, b, strict=False):
        if ra["total"] != rb["total"]:
            raise ValueError("paired arms were scored against different expectations")
        acc = sums.setdefault(g, [0.0, 0.0])
        acc[0] += ra["caught"] - rb["caught"]
        acc[1] += ra["total"]
        discordant += ra["caught"] != rb["caught"]
    units = list(sums.values())
    total = sum(u[1] for u in units)
    rng = random.Random(seed)
    k = len(units)
    diffs = []
    for _ in range(B):
        d = t = 0.0
        for u in rng.choices(units, k=k):
            d += u[0]
            t += u[1]
        # Zero resampled denominator: the difference is undefined for that
        # replicate. Skipping it (rather than fabricating 0.0) conditions
        # the interval on defined replicates; the output schema is unchanged,
        # so seeded replays of weighted corpora are byte-identical.
        if t:
            diffs.append(d / t)
    diffs.sort()
    return {"n_units": k, "n_tasks": len(a), "B": B, "seed": seed, "level": 1 - alpha,
            "discordant_tasks": discordant,
            "recall_diff": round(sum(u[0] for u in units) / total, 6) if total else None,
            "ci": ([round(_percentile(diffs, alpha / 2), 6),
                    round(_percentile(diffs, 1 - alpha / 2), 6)]
                   if diffs else [None, None])}


def exact_binomial_ci(k: int, n: int, alpha: float = 0.05) -> list[float]:
    """Clopper-Pearson interval for k successes in n independent trials.

    The percentile bootstrap prints a zero-width interval for a cell at 0 or
    1; this does not: 0 of n gives an upper bound of 1 - (alpha/2)**(1/n).
    It treats the n trials as independent, so it is for task-level
    proportions and is too narrow when tasks cluster in templates; the
    template bootstrap stays the interval for recall.
    """
    if not 0 <= k <= n or n == 0:
        raise ValueError("need 0 <= k <= n and n > 0")

    def pmf(i: int, p: float) -> float:
        if p <= 0.0:
            return 1.0 if i == 0 else 0.0
        if p >= 1.0:
            return 1.0 if i == n else 0.0
        return math.exp(math.lgamma(n + 1) - math.lgamma(i + 1) - math.lgamma(n - i + 1)
                        + i * math.log(p) + (n - i) * math.log1p(-p))

    def tail_ge(p: float) -> float:  # P(X >= k)
        return sum(pmf(i, p) for i in range(k, n + 1))

    def tail_le(p: float) -> float:  # P(X <= k)
        return sum(pmf(i, p) for i in range(0, k + 1))

    def solve(f, target: float, increasing: bool) -> float:
        lo, hi = 0.0, 1.0
        for _ in range(60):
            mid = (lo + hi) / 2
            if (f(mid) < target) == increasing:
                lo = mid
            else:
                hi = mid
        return (lo + hi) / 2

    lower = 0.0 if k == 0 else solve(tail_ge, alpha / 2, True)
    upper = 1.0 if k == n else solve(tail_le, alpha / 2, False)
    return [round(lower, 6), round(upper, 6)]
