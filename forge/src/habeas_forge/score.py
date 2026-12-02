"""Scoring per CONTRACTS.md §2.

Two scorers are reported side by side (docs/DECISIONS.md, 2026-12-01):

- ``score_predictions`` — the **strict** scorer. A violation is caught only
  when type *and* severity both match, for every class. A right type with a
  wrong severity is counted twice: once as a miss, once as a false positive.
  Every model number published before 2026-12-01 used this scorer.
- ``score_contract`` — the scorer CONTRACTS.md §2 originally described:
  non-HIGH classes match on type alone, HIGH classes on type and severity.

Neither replaces the other; `summarize(..., scorer=...)` labels its output.

Under both, an unparsed prediction keeps its expected weight in the recall
denominator (docs/DECISIONS.md, 2026-12-02). A row published before that
date with parse rate below 1.000 was scored with that weight dropped.
"""

from __future__ import annotations

import random
from collections.abc import Hashable, Sequence

from .schema import SEVERITY_WEIGHTS, Severity, ViolationType, Verdict
from .verify import types_of


def _unparsed(expected: Verdict) -> dict[str, float]:
    """An unparsed prediction is a miss on everything expected (CONTRACTS.md
    §2, §6). Its expected weight stays in the recall denominator: before
    2026-12-02 it was dropped, so a provider that abstained on hard tasks
    raised its recall, and one that never parsed scored 1.0."""
    exp = {(v.type, v.severity) for v in expected.violations}
    total = sum(SEVERITY_WEIGHTS[s] for _, s in exp)
    return {"caught": 0.0, "total": total, "fp": 0.0, "parsed": 0.0,
            "verdict_correct": 0.0, "cfr_correct": 0.0, "cfr_total": 0.0}


def score_predictions(expected: Verdict, predicted: Verdict | None) -> dict[str, float]:
    if predicted is None:
        return _unparsed(expected)
    exp = {(v.type, v.severity) for v in expected.violations}
    pred = {(v.type, v.severity) for v in predicted.violations}
    total = sum(SEVERITY_WEIGHTS[s] for _, s in exp)
    caught = sum(SEVERITY_WEIGHTS[s] for t, s in exp if (t, s) in pred)
    fp = sum(1 for t, s in pred if (t, s) not in exp)
    # Citation exact-match (README.md's promotion gate target, >95%):
    # among the violation *instances* the model actually caught (correct
    # type+severity — a miss or a false positive can't be "cited
    # correctly," there's nothing to compare), does its `cfr` string match
    # the oracle's exactly? Denominator is instance count, not
    # severity-weighted, since citation correctness is a per-instance
    # binary property, not a recall-style weighted quantity.
    pred_cfr = {(v.type, v.severity): v.cfr for v in predicted.violations}
    caught_instances = [v for v in expected.violations if (v.type, v.severity) in pred]
    cfr_total = float(len(caught_instances))
    cfr_correct = sum(1.0 for v in caught_instances
                      if pred_cfr.get((v.type, v.severity)) == v.cfr)
    # Violation-instance overlap (caught/total/fp) says nothing about
    # whether the top-level verdict string itself is right or even
    # self-consistent (e.g. "PASS" with violations listed, or "FLAG" with
    # none) — track that separately so callers don't have to infer it.
    verdict_correct = 1.0 if predicted.verdict == expected.verdict else 0.0
    return {"caught": caught, "total": total, "fp": fp, "parsed": 1.0,
            "verdict_correct": verdict_correct, "cfr_correct": cfr_correct,
            "cfr_total": cfr_total}


def score_contract(expected: Verdict, predicted: Verdict | None) -> dict[str, float]:
    """CONTRACTS.md §2 matching: a non-HIGH expected violation is caught when
    its type is predicted at any severity; a HIGH one needs type and
    severity. A predicted (type, severity) pair is a false positive only when
    it matches no expected violation under that rule. Same output keys as
    `score_predictions`, so `summarize` and `bootstrap_ci` take either.
    """
    if predicted is None:
        return _unparsed(expected)
    exp = {(v.type, v.severity) for v in expected.violations}
    pred = {(v.type, v.severity) for v in predicted.violations}
    pred_types = {t for t, _ in pred}

    def caught_(t: ViolationType, s: Severity) -> bool:
        return (t, s) in pred if s == Severity.HIGH else t in pred_types

    lenient_types = {t for t, s in exp if s != Severity.HIGH}
    total = sum(SEVERITY_WEIGHTS[s] for _, s in exp)
    caught = sum(SEVERITY_WEIGHTS[s] for t, s in exp if caught_(t, s))
    fp = sum(1 for t, s in pred if (t, s) not in exp and t not in lenient_types)
    pred_cfr_by_pair = {(v.type, v.severity): v.cfr for v in predicted.violations}
    pred_cfr_by_type = {v.type: v.cfr for v in predicted.violations}
    caught_instances = [v for v in expected.violations if caught_(v.type, v.severity)]
    cfr_correct = 0.0
    for v in caught_instances:
        got = pred_cfr_by_pair.get((v.type, v.severity), pred_cfr_by_type.get(v.type))
        cfr_correct += 1.0 if got == v.cfr else 0.0
    return {"caught": caught, "total": total, "fp": float(fp), "parsed": 1.0,
            "verdict_correct": 1.0 if predicted.verdict == expected.verdict else 0.0,
            "cfr_correct": cfr_correct, "cfr_total": float(len(caught_instances))}


SCORERS = {"strict": score_predictions, "contract": score_contract}


def summarize(results: list[dict[str, float]], scorer: str | None = None) -> dict:
    """Aggregate per-task score dicts. When `scorer` is given ("strict" or
    "contract") it is recorded under a `scorer` key so a summary can never be
    read without knowing which matching rule produced it."""
    n = len(results)
    if not n:
        return {}
    if scorer is not None:
        if scorer not in SCORERS:
            raise ValueError(f"unknown scorer {scorer!r}")
        return {"scorer": scorer, **summarize(results)}
    total_w = sum(r["total"] for r in results)
    cfr_total = sum(r.get("cfr_total", 0.0) for r in results)
    return {
        "n_tasks": float(n),
        "parse_rate": sum(r["parsed"] for r in results) / n,
        "severity_weighted_recall": sum(r["caught"] for r in results) / total_w
        if total_w else 1.0,
        "n_violation_tasks": float(sum(1 for r in results if r["total"] > 0)),
        "false_positives_per_task": sum(r["fp"] for r in results) / n,
        "verdict_accuracy": sum(r["verdict_correct"] for r in results) / n,
        "citation_exact_match": sum(r.get("cfr_correct", 0.0) for r in results) / cfr_total
        if cfr_total else 1.0,
    }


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
    for g, r in zip(groups, results):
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
            c += u[0]; t += u[1]; f += u[2]; v += u[3]; n += u[4]
        recall.append(c / t if t else 1.0)
        fp.append(f / n)
        acc_.append(v / n)

    def ci(xs: list[float]) -> list[float]:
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
    for g, ra, rb in zip(groups, a, b):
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
            d += u[0]; t += u[1]
        diffs.append(d / t if t else 0.0)
    diffs.sort()
    return {"n_units": k, "n_tasks": len(a), "B": B, "seed": seed, "level": 1 - alpha,
            "discordant_tasks": discordant,
            "recall_diff": round(sum(u[0] for u in units) / total if total else 0.0, 6),
            "ci": [round(_percentile(diffs, alpha / 2), 6),
                   round(_percentile(diffs, 1 - alpha / 2), 6)]}


def reward(expected: Verdict, predicted: Verdict | None,
          fp_penalty: float = 0.3, verdict_bonus: float = 0.2,
          unparseable_reward: float = -1.0) -> float:
    """Scalar RLVR reward — unbounded below via fp_penalty*fp (an
    over-flagging model on a clean-PASS task can score below -1.0; there is
    no floor beyond `unparseable_reward` -1.0 minus fp penalties), bounded
    above at 1.0 + verdict_bonus. Outcome-verifier-only, no PRM,
    no PRM, per docs/methodology.md §3.2. Pure function of (expected,
    predicted); never takes raw text (that's a habeas_model-layer concern,
    see habeas_model.benchmark_eval.to_forge_verdict).

    Unparseable output scores worst (no partial credit for malformed JSON).
    A clean expected PASS (total == 0) has no caught/total ratio to reward,
    so it's scored purely on verdict correctness. Every other case rewards
    severity-weighted recall, penalizes false positives, and adds/subtracts
    a verdict_bonus for whether the top-level PASS|FLAG call itself was
    right — closes the gap where instance-level recall could be perfect
    while the verdict string contradicts it (or the oracle).
    """
    r = score_predictions(expected, predicted)
    if not r["parsed"]:
        return unparseable_reward
    if r["total"] == 0.0:
        return (1.0 if r["verdict_correct"] else -1.0) - fp_penalty * r["fp"]
    recall = r["caught"] / r["total"]
    bonus = verdict_bonus if r["verdict_correct"] else -verdict_bonus
    return recall - fp_penalty * r["fp"] + bonus


def class_recall(expected: list[Verdict], predicted: list[Verdict | None],
                 cls: ViolationType) -> float:
    denom = caught = 0
    for e, p in zip(expected, predicted):
        if cls in types_of(e):
            denom += 1
            if p is not None and cls in types_of(p):
                caught += 1
    return caught / denom if denom else 1.0