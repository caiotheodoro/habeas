"""Scoring per CONTRACTS.md §2.

The primary strict scorer is cause-aware and
instance-multiset based: duplicate violations are distinct instances, and one
predicted row can catch at most one expected instance. The legacy scorer that
collapsed instances into `(type, severity)` sets is retained only under the
explicit name `score_type_severity_coarse` for replaying historical artifacts.

Under both, an unparsed prediction keeps its expected weight in the recall
denominator (docs/DECISIONS.md, 2026-12-02). A row published before that
date with parse rate below 1.000 was scored with that weight dropped.
"""

from __future__ import annotations

import math
import random
from collections.abc import Hashable, Sequence

from .schema import SEVERITY_WEIGHTS, Severity, ViolationType, Verdict
from .verify import types_of


def _cause(v) -> str:
    """A coarse semantic discriminator for violations that share type and
    severity. It is deliberately limited to structure the oracle itself
    emits; it is not a natural-language entailment model."""
    text = " ".join((v.field, v.observed, v.expected, v.correction)).lower()
    if v.type == ViolationType.REMOTE_EXAM_INVALID:
        if "e-verify" in text or "everify" in text or "enroll" in text:
            return "remote:enrollment"
        if "cop" in text or "retain" in text:
            return "remote:copies"
    if v.type in (ViolationType.DOC_EXPIRED, ViolationType.DOC_INVALID):
        if v.field.upper().startswith("SECTION2."):
            return f"document:{v.field.split('.', 1)[1].strip().lower()}"
    if v.type == ViolationType.FIELD_INCOMPLETE:
        if "expiration" in text and v.field.upper().startswith("SECTION2."):
            return f"missing-expiration:{v.field.split('.', 1)[1].strip().lower()}"
        if v.field.upper().startswith("SECTION1"):
            return "section1"
    return ""


def _specific_key(v) -> tuple:
    return (v.type, v.severity, _cause(v))


def _generic_key(v) -> tuple:
    return (v.type, v.severity)


def _match_instances(expected: Verdict, predicted: Verdict,
                     lenient_non_high: bool = False) -> tuple[list, list, list]:
    """One-to-one expected/predicted instance matching.

    Cause-specific matches are consumed first. A prediction that does not
    state the cause can still match at type+severity (or type alone for a
    non-HIGH class under the contract rule), but it consumes exactly one
    instance. Thus two expected remote-examination causes are never both
    satisfied by one predicted row. Returns (matches, missed, false_positives),
    where matches are (expected, predicted) pairs.
    """
    exp = list(expected.violations)
    pred = list(predicted.violations)
    used_pred: set[int] = set()
    used_exp: set[int] = set()
    matches: list[tuple[object, object]] = []

    def compatible(ev, pv, specific: bool) -> bool:
        if specific:
            if _specific_key(ev) != _specific_key(pv):
                return False
        elif ev.type != pv.type:
            return False
        # A row that states a different non-empty cause is a conflicting
        # cause, not an underspecified row: it must not catch the unmatched
        # instance generically. Extra detail is allowed only when the oracle
        # row exposes no cause discriminator.
        ec, pc = _cause(ev), _cause(pv)
        if ec and pc and ec != pc:
            return False
        if lenient_non_high and ev.severity != Severity.HIGH:
            return True
        return ev.severity == pv.severity

    # A specific-cause match wins over a generic one. Empty causes can only
    # match empty causes here; the generic pass below handles underspecified
    # predictions without collapsing multiplicity. Matching is index-based:
    # two identical rows are still two instances.
    for pass_specific in (True, False):
        for ei, ev in enumerate(exp):
            if ei in used_exp:
                continue
            hit = next((pi for pi, pv in enumerate(pred)
                        if pi not in used_pred and compatible(ev, pv, pass_specific)), None)
            if hit is not None:
                used_pred.add(hit)
                used_exp.add(ei)
                matches.append((ev, pred[hit]))
    missed = [ev for ei, ev in enumerate(exp) if ei not in used_exp]
    fps = [pv for i, pv in enumerate(pred) if i not in used_pred]
    return matches, missed, fps


def _instance_row(expected: Verdict, predicted: Verdict | None,
                  lenient_non_high: bool = False) -> dict[str, float]:
    if predicted is None:
        total = sum(SEVERITY_WEIGHTS[v.severity] for v in expected.violations)
        return {"caught": 0.0, "total": total, "fp": 0.0, "parsed": 0.0,
                "verdict_correct": 0.0, "cfr_correct": 0.0, "cfr_total": 0.0,
                "exact_instance_multiset": 0.0}
    matches, missed, fps = _match_instances(expected, predicted, lenient_non_high)
    total = sum(SEVERITY_WEIGHTS[v.severity] for v in expected.violations)
    caught = sum(SEVERITY_WEIGHTS[ev.severity] for ev, _ in matches)
    cfr_correct = sum(1.0 for ev, pv in matches if pv.cfr == ev.cfr)
    exact = float(not missed and not fps and bool(expected.violations) == bool(predicted.violations))
    return {"caught": caught, "total": total, "fp": float(len(fps)), "parsed": 1.0,
            "verdict_correct": 1.0 if predicted.verdict == expected.verdict else 0.0,
            "cfr_correct": cfr_correct, "cfr_total": float(len(matches)),
            "exact_instance_multiset": exact}


def score_predictions(expected: Verdict, predicted: Verdict | None) -> dict[str, float]:
    """Primary strict scorer: cause-aware violation-instance multiset.

    Type and severity must match for every class. When several violations
    share that pair, causes are first matched by the oracle-visible cause
    discriminator (`_cause`); an underspecified prediction can match only one
    remaining instance generically. The historical scorer that collapsed all
    instances into a set of `(type, severity)` pairs is available only as
    `score_type_severity_coarse`.
    """
    return _instance_row(expected, predicted, lenient_non_high=False)


def score_contract(expected: Verdict, predicted: Verdict | None) -> dict[str, float]:
    """CONTRACTS.md §2 matching over the same one-to-one instance multiset:
    a non-HIGH expected violation is caught when its type is predicted at any
    severity; a HIGH one needs type and severity."""
    return _instance_row(expected, predicted, lenient_non_high=True)


def score_type_severity_coarse(expected: Verdict, predicted: Verdict | None) -> dict[str, float]:
    """Legacy coarse scorer, retained only for replaying pre-round-13 artifacts.

    It collapses violation instances into sets of `(type, severity)` pairs.
    Do not use it for new claims: duplicate instances and distinct causes
    under one pair are invisible to it.
    """
    if predicted is None:
        return _unparsed(expected)
    exp = {(v.type, v.severity) for v in expected.violations}
    pred = {(v.type, v.severity) for v in predicted.violations}
    total = sum(SEVERITY_WEIGHTS[s] for _, s in exp)
    caught = sum(SEVERITY_WEIGHTS[s] for t, s in exp if (t, s) in pred)
    fp = sum(1 for t, s in pred if (t, s) not in exp)
    pred_cfr = {(v.type, v.severity): v.cfr for v in predicted.violations}
    caught_instances = [v for v in expected.violations if (v.type, v.severity) in pred]
    cfr_total = float(len(caught_instances))
    cfr_correct = sum(1.0 for v in caught_instances
                      if pred_cfr.get((v.type, v.severity)) == v.cfr)
    verdict_correct = 1.0 if predicted.verdict == expected.verdict else 0.0
    return {"caught": caught, "total": total, "fp": fp, "parsed": 1.0,
            "verdict_correct": verdict_correct, "cfr_correct": cfr_correct,
            "cfr_total": cfr_total,
            "exact_type_severity_coarse": float(pred == exp)}


def score_contract_type_coarse(expected: Verdict, predicted: Verdict | None) -> dict[str, float]:
    """Legacy contract scorer for pre-round-13 artifact replay.

    This is the set-collapsed implementation used before instance-multiset
    scoring: non-HIGH types match at any severity, HIGH types require
    severity, and duplicate instances collapse into `(type,severity)` sets.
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


def instance_multiset_exact(expected: Verdict, predicted: Verdict | None) -> float:
    """Exact corrected-instance equality for one task (1.0 or 0.0)."""
    if predicted is None:
        return 0.0
    return score_predictions(expected, predicted)["exact_instance_multiset"]

def _unparsed(expected: Verdict) -> dict[str, float]:
    """Legacy coarse unparsed row: type/severity-set denominator."""
    exp = {(v.type, v.severity) for v in expected.violations}
    total = sum(SEVERITY_WEIGHTS[s] for _, s in exp)
    return {"caught": 0.0, "total": total, "fp": 0.0, "parsed": 0.0,
            "verdict_correct": 0.0, "cfr_correct": 0.0, "cfr_total": 0.0,
            "exact_type_severity_coarse": 0.0}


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
