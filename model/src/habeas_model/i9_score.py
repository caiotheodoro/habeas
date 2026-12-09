"""Per-task and contrast scoring helpers for I9-IMG."""
from __future__ import annotations

import random
from collections.abc import Callable
from typing import Any

from habeas_forge import i9_layout as L
from habeas_forge.schema import Task, Verdict
from habeas_forge.score import exact_binomial_ci, score_contract, score_predictions, score_type_severity_coarse, summarize

from . import i9_protocol as P
from .i9_read import MARK_KEYS, TEXT_KEYS, squash


def field_match(pred: str, truth: str) -> bool:
    return squash(pred) == squash(truth)


def task_row(task: Task, f: dict[str, str] | None, pred: Verdict | None,
             strict_scorer: Callable[..., dict] = score_predictions,
             contract_scorer: Callable[..., dict] = score_contract) -> dict:
    """Per-task numerators and denominators; every reported rate is a ratio of
    sums of these over tasks."""
    s = strict_scorer(task.expected, pred)
    c = contract_scorer(task.expected, pred)
    exp = {(v.type, v.severity) for v in task.expected.violations}
    got = None if pred is None else {(v.type, v.severity) for v in pred.violations}
    coarse_exact = float(got == exp)
    row = {"task_id": task.task_id, "strict": s, "contract": c,
           "exact_coarse_type_severity": coarse_exact,
           "one": 1.0,
           "caught": s["caught"], "total": s["total"], "fp": float(s["fp"]),
           "verdict_correct": s["verdict_correct"], "parsed": s["parsed"],
           "expected": sorted(t.value for t, _ in exp),
           "predicted": None if got is None else sorted(t.value for t, _ in got)}
    if "exact_instance_multiset" in s:
        row["exact_instance_multiset"] = float(s["exact_instance_multiset"])
    if strict_scorer is score_type_severity_coarse:
        # Historical artifact replay only. New rows use the explicit name above.
        row["exact_set"] = coarse_exact
    truth = L.fields(task.form)
    groups = {"all": L.FIELD_KEYS, "marks": MARK_KEYS,
              "filled": [k for k in TEXT_KEYS if truth[k]],
              "empty": [k for k in TEXT_KEYS if not truth[k]]}
    for g, keys in groups.items():
        row[f"n_{g}"] = float(len(keys))
        row[f"m_{g}"] = float(sum(field_match(f[k], truth[k]) for k in keys)) if f else 0.0
    row["field_hits"] = {k: bool(f and field_match(f[k], truth[k])) for k in L.FIELD_KEYS}
    return row


METRICS = (("exact_set", "exact_set", "one"),
           ("severity_weighted_recall", "caught", "total"),
           ("false_positives_per_task", "fp", "one"),
           ("verdict_accuracy", "verdict_correct", "one"),
           ("parse_rate", "parsed", "one"),
           ("field_match_all", "m_all", "n_all"),
           ("field_match_filled", "m_filled", "n_filled"),
           ("field_match_empty", "m_empty", "n_empty"),
           ("field_match_marks", "m_marks", "n_marks"))


def _ratio(rows: list[dict], num: str, den: str) -> float | None:
    d = sum(r[den] for r in rows)
    return sum(r[num] for r in rows) / d if d else None


def _pct(xs: list[float | None], q: float) -> float:
    vals: list[float] = sorted(x for x in xs if x is not None)
    i = q * (len(vals) - 1)
    lo, hi = int(i), min(int(i) + 1, len(vals) - 1)
    return vals[lo] + (vals[hi] - vals[lo]) * (i - lo)


def _resamples(n: int, B: int, seed: int) -> list[list[int]]:
    rng = random.Random(seed)
    return [[rng.randrange(n) for _ in range(n)] for _ in range(B)]


def _ci(vals: list[float | None]) -> list[float] | None:
    vals = [v for v in vals if v is not None]
    if not vals:
        return None
    return [round(_pct(vals, P.ALPHA / 2), 4), round(_pct(vals, 1 - P.ALPHA / 2), 4)]


def arm_summary(rows: list[dict], B: int, seed: int) -> dict:
    """Point values with percentile bootstrap intervals; tasks are resampled."""
    idx = _resamples(len(rows), B, seed)
    out: dict[str, Any] = {"n_tasks": len(rows)}
    exact_num = "exact_set" if rows and "exact_set" in rows[0] else "exact_instance_multiset"
    for name, num, den in METRICS:
        if name == "exact_set":
            name = num = exact_num
        v = _ratio(rows, num, den)
        out[name] = {"value": None if v is None else round(v, 4),
                     "ci95": _ci([_ratio([rows[i] for i in ix], num, den) for ix in idx])}
    k = int(sum(r[exact_num] for r in rows))
    out[exact_num]["k"] = k
    out[exact_num]["exact_binomial_ci95"] = [round(x, 4) for x in exact_binomial_ci(k, len(rows))]
    out["strict"] = {k2: round(v, 4) if isinstance(v, float) else v
                     for k2, v in summarize([r["strict"] for r in rows]).items()}
    out["contract"] = {k2: round(v, 4) if isinstance(v, float) else v
                       for k2, v in summarize([r["contract"] for r in rows]).items()}
    return out


def sign_flip_p(d: list[float], draws: int, seed: int) -> float:
    """Two-sided Monte Carlo sign-flip test of sum(d) == 0 over tasks."""
    obs = abs(sum(d))
    rng = random.Random(seed)
    hit = sum(1 for _ in range(draws)
              if abs(sum(x if rng.random() < 0.5 else -x for x in d)) >= obs - 1e-12)
    return round((1 + hit) / (1 + draws), 4)


def contrast(a: list[dict], b: list[dict], B: int, seed: int) -> dict:
    """a minus b on the same tasks, in the same order. The interval is a
    paired percentile bootstrap over tasks; the p-value is a sign-flip test on
    the per-task numerator differences (the denominators are the tasks')."""
    assert [r["task_id"] for r in a] == [r["task_id"] for r in b]
    idx = _resamples(len(a), B, seed)
    out: dict[str, Any] = {"n_tasks": len(a)}
    exact_num = "exact_set" if a and "exact_set" in a[0] else "exact_instance_multiset"
    for name, num, den in METRICS:
        if name == "exact_set":
            name = num = exact_num
        va, vb = _ratio(a, num, den), _ratio(b, num, den)
        if va is None or vb is None:
            out[name] = None
            continue
        diffs = []
        for ix in idx:
            ra, rb = _ratio([a[i] for i in ix], num, den), _ratio([b[i] for i in ix], num, den)
            diffs.append(None if ra is None or rb is None else ra - rb)
        out[name] = {"a": round(va, 4), "b": round(vb, 4), "diff": round(va - vb, 4),
                     "ci95": _ci(diffs),
                     "sign_flip_p": sign_flip_p([x[num] - y[num] for x, y in zip(a, b, strict=False)],
                                                P.SIGN_FLIP_DRAWS, seed)}
    return out


def by_class(tasks: list[Task], rows: list[dict]) -> dict:
    """Expected, caught and falsely predicted counts per violation type."""
    out: dict[str, dict[str, int]] = {}
    for _t, r in zip(tasks, rows, strict=False):
        pred = set(r["predicted"] or [])
        for v in r["expected"]:
            c = out.setdefault(v, {"expected": 0, "caught": 0, "false": 0})
            c["expected"] += 1
            c["caught"] += v in pred
        for v in pred - set(r["expected"]):
            out.setdefault(v, {"expected": 0, "caught": 0, "false": 0})["false"] += 1
    return dict(sorted(out.items()))


def by_field(rows: list[dict]) -> dict:
    return {k: round(sum(r["field_hits"][k] for r in rows) / len(rows), 4)
            for k in L.FIELD_KEYS}
