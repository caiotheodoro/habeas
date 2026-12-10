"""Kappa statistics for the deterministic oracle-review scorer."""
from __future__ import annotations

import random

BOOTSTRAP_SEED = 0


def cohens_kappa(paired: list[tuple[list[int], list[int]]]) -> float | None:
    """Cohen's kappa over paired binary cells grouped by form."""
    gold = [bit for row, _ in paired for bit in row]
    pred = [bit for _, row in paired for bit in row]
    n = len(gold)
    if not n:
        raise ValueError("no cells to score")
    po = sum(g == p for g, p in zip(gold, pred, strict=True)) / n
    gp, pp = sum(gold) / n, sum(pred) / n
    pe = gp * pp + (1.0 - gp) * (1.0 - pp)
    return None if pe == 1.0 else (po - pe) / (1.0 - pe)


def bootstrap_kappa(paired: list[tuple[list[int], list[int]]], replicates: int,
                    seed: int = BOOTSTRAP_SEED) -> list[float | None]:
    """Percentile interval for kappa, resampling whole forms with replacement."""
    rng = random.Random(seed)
    stats = []
    for _ in range(replicates):
        draw = [paired[rng.randrange(len(paired))] for _ in paired]
        value = cohens_kappa(draw)
        if value is not None:
            stats.append(value)
    if not stats:
        return [None, None]
    stats.sort()
    return [round(stats[int(0.025 * (len(stats) - 1))], 6),
            round(stats[int(0.975 * (len(stats) - 1))], 6)]
