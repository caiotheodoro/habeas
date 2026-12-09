"""Answer metrics and bootstrap helpers for F-KV."""
from __future__ import annotations

import random

from .funsd_items import ANLS_THRESHOLD, alnum, norm_answer


def levenshtein(a: str, b: str) -> int:
    if a == b:
        return 0
    if not a or not b:
        return len(a) + len(b)
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb)))
        prev = cur
    return prev[-1]


def anls(pred: str, gold: str) -> float:
    """1 - normalised edit distance on `norm_answer` strings, 0 at or past the
    threshold. An empty prediction scores 0 against a non-empty gold."""
    p, g = norm_answer(pred), norm_answer(gold)
    if not g:
        raise ValueError("anls is defined for answered items only")
    if not p:
        return 0.0
    nld = levenshtein(p, g) / max(len(p), len(g))
    return 1.0 - nld if nld < ANLS_THRESHOLD else 0.0


def exact(pred: str, gold: str) -> bool:
    """Equal after removing everything but letters and digits."""
    return alnum(pred) == alnum(gold) and bool(alnum(gold))


def clean_completion(text: str) -> str:
    """The first line of a model completion, with surrounding quotes and one
    trailing full stop removed. Nothing else is repaired."""
    line = text.strip().splitlines()[0].strip() if text.strip() else ""
    line = line.strip("\"'` ")
    return line[:-1].rstrip() if line.endswith(".") else line


def is_fill(pred: str) -> bool:
    return bool(alnum(pred))


def cluster_bootstrap(values_by_form: dict[str, list[float]], B: int, seed: int) -> list[float]:
    """Percentile 95% interval for the item mean, resampling forms."""
    rng = random.Random(seed)
    forms = sorted(values_by_form)
    sums = [(sum(values_by_form[f]), len(values_by_form[f])) for f in forms]
    stats = []
    for _ in range(B):
        s = n = 0.0
        for _ in forms:
            a, b = sums[rng.randrange(len(sums))]
            s, n = s + a, n + b
        stats.append(s / n if n else 0.0)
    stats.sort()
    return [round(stats[int(0.025 * B)], 4), round(stats[min(B - 1, int(0.975 * B))], 4)]


def paired_bootstrap(a_by_form: dict[str, list[float]], b_by_form: dict[str, list[float]],
                     B: int, seed: int) -> list[float]:
    """Percentile 95% interval for mean(a) - mean(b) over the same items,
    resampling forms."""
    diff = {f: [x - y for x, y in zip(a_by_form[f], b_by_form[f], strict=False)] for f in a_by_form}
    return cluster_bootstrap(diff, B, seed)
