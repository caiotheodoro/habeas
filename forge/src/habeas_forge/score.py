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


def oracle_cause(v) -> str:
    """Canonical cause of an oracle row.

    Rows produced in memory by the corrected oracle already carry an explicit
    cause. Frozen pre-round-13 oracle rows do not, so only for those rows we
    apply the deterministic oracle-visible fallback over the structured field
    and frozen oracle wording. This function is never the prediction-row rule:
    free text in a prediction is evidence/provenance, not semantic identity.
    """
    if getattr(v, "cause", ""):
        return v.cause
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


def prediction_cause(v) -> str:
    """Cause identity of a new prediction row: the explicit field only.

    There is deliberately no substring fallback here. A sentence that merely
    mentions `enroll`, `copies`, or a document name cannot manufacture exact
    cause-aware identity, and an ambiguous sentence mentioning both sides of
    a distinction stays underspecified unless `cause` is stated explicitly.
    """
    return getattr(v, "cause", "") or ""


def _cause(v) -> str:
    """Backward-compatible name for `oracle_cause`; oracle rows only."""
    return oracle_cause(v)


def _generic_key(v) -> tuple:
    return (v.type, v.severity)


def _compatible(ev, pv, lenient_non_high: bool) -> bool:
    """Whether one predicted instance may cover one expected instance.

    A stated conflicting cause is never compatible. An unstated cause is
    lenient *coverage* only: it can contribute recall, but it is not an exact
    cause-aware match (see `_exact_semantic_multiset`).
    """
    if ev.type != pv.type:
        return False
    if lenient_non_high and ev.severity != Severity.HIGH:
        pass
    elif ev.severity != pv.severity:
        return False
    ec, pc = oracle_cause(ev), prediction_cause(pv)
    return not (ec and pc and ec != pc)


def _edge_reward(ev, pv) -> int:
    """Order-independent assignment objective. Reward is lexicographically
    encoded: cardinality (1000) first, cause specificity second, exact severity
    third, and citation agreement last. No term depends on list position."""
    ec, pc = oracle_cause(ev), prediction_cause(pv)
    if ec and pc:
        cause = 3
    elif not ec and not pc:
        cause = 2
    else:
        cause = 1
    return (1000 + 10 * cause
            + (2 if ev.severity == pv.severity else 0)
            + (1 if ev.cfr == pv.cfr else 0))


def _max_weight_assignment(n_exp: int, n_pred: int, edges: dict[tuple[int, int], int]) -> list[tuple[int, int]]:
    """Maximum-cardinality, then maximum-reward bipartite assignment.

    Implemented as min-cost max-flow over the small instance graph. The input
    edge set contains only compatible pairs. Because every edge reward is at
    least 1000 and the within-edge tie-break is below 100, one additional
    covered instance always dominates any reassignment of coverage quality.
    The returned objective depends only on the multiset of semantic rows, not
    on their list order.
    """
    if not n_exp or not n_pred or not edges:
        return []
    source = 0
    e0 = 1
    p0 = e0 + n_exp
    sink = p0 + n_pred
    graph: list[list[list[int]]] = [[] for _ in range(sink + 1)]

    def add(u: int, v: int, cap: int, cost: int):
        graph[u].append([v, cap, cost, len(graph[v])])
        graph[v].append([u, 0, -cost, len(graph[u]) - 1])

    for i in range(n_exp):
        add(source, e0 + i, 1, 0)
    for j in range(n_pred):
        add(p0 + j, sink, 1, 0)
    for (i, j), reward in edges.items():
        add(e0 + i, p0 + j, 1, -reward)

    total_flow = 0
    while True:
        dist = [10**18] * (sink + 1)
        parent: list[tuple[int, int] | None] = [None] * (sink + 1)
        inq = [False] * (sink + 1)
        dist[source] = 0
        q = [source]
        inq[source] = True
        for u in q:  # SPFA; this graph is tiny and acyclic before residuals
            inq[u] = False
            for ei, e in enumerate(graph[u]):
                if e[1] > 0 and dist[u] + e[2] < dist[e[0]]:
                    dist[e[0]] = dist[u] + e[2]
                    parent[e[0]] = (u, ei)
                    if not inq[e[0]]:
                        q.append(e[0])
                        inq[e[0]] = True
        if parent[sink] is None:
            break
        v = sink
        while v != source:
            u, ei = parent[v]
            e = graph[u][ei]
            e[1] -= 1
            graph[v][e[3]][1] += 1
            v = u
        total_flow += 1
        if total_flow >= min(n_exp, n_pred):
            break

    out = []
    for i in range(n_exp):
        for e in graph[e0 + i]:
            if p0 <= e[0] < p0 + n_pred and e[1] == 0 and (i, e[0] - p0) in edges:
                out.append((i, e[0] - p0))
    return out


def _match_instances(expected: Verdict, predicted: Verdict,
                     lenient_non_high: bool = False) -> tuple[list, list, list]:
    """One-to-one expected/predicted instance matching, independent of row order.

    The matcher maximizes (1) number of covered expected instances, (2) cause
    specificity, (3) exact severity, and (4) citation agreement. Generic rows
    may cover an instance for recall, but never satisfy exact cause-aware
    equality. Returns (matches, missed, false_positives), where matches are
    (expected, predicted) pairs.
    """
    exp = list(expected.violations)
    pred = list(predicted.violations)
    edges = {}
    for ei, ev in enumerate(exp):
        for pi, pv in enumerate(pred):
            if _compatible(ev, pv, lenient_non_high):
                edges[(ei, pi)] = _edge_reward(ev, pv)
    pairs = _max_weight_assignment(len(exp), len(pred), edges)
    matches = [(exp[ei], pred[pi]) for ei, pi in pairs]
    used_exp = {ei for ei, _ in pairs}
    used_pred = {pi for _, pi in pairs}
    missed = [ev for ei, ev in enumerate(exp) if ei not in used_exp]
    fps = [pv for pi, pv in enumerate(pred) if pi not in used_pred]
    return matches, missed, fps


def _oracle_semantic_key(v) -> tuple:
    return (v.type, v.severity, oracle_cause(v))


def _prediction_semantic_key(v) -> tuple:
    return (v.type, v.severity, prediction_cause(v))


def _exact_semantic_multiset(expected: Verdict, predicted: Verdict) -> float:
    """Exact cause-aware instance equality (1 or 0).

    Rows are compared as a multiset of `(type, severity, cause)`. An empty
    predicted cause is therefore *not* exact when the oracle row exposes a
    cause, even though that row may count as covered in recall. Other text
    fields remain evidence/provenance, not identity.
    """
    from collections import Counter
    return float(Counter(map(_oracle_semantic_key, expected.violations))
                 == Counter(map(_prediction_semantic_key, predicted.violations)))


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
    exact = _exact_semantic_multiset(expected, predicted)
    return {"caught": caught, "total": total, "fp": float(len(fps)), "parsed": 1.0,
            "verdict_correct": 1.0 if predicted.verdict == expected.verdict else 0.0,
            "cfr_correct": cfr_correct, "cfr_total": float(len(matches)),
            "exact_instance_multiset": exact}


def score_predictions(expected: Verdict, predicted: Verdict | None) -> dict[str, float]:
    """Primary strict scorer: cause-aware violation-instance multiset.

    Type and severity must match for every class. When several violations
    share that pair, oracle causes are canonicalized by `oracle_cause`
    (explicit cause first, frozen-row fallback second) while predictions use
    only their explicit `cause`; an underspecified prediction can match only one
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
    read without knowing which matching rule produced it.

    Ratio metrics with an empty denominator are mathematically undefined and
    are reported as None, never as a perfect 1.0: a run over only clean-PASS
    tasks has no violations to recall, and a run in which nothing was caught
    has no citations to check. Printing 1.0 there scored an undefined metric
    as flawless (corrected 2026-12-08; no published row had a zero
    denominator, so no frozen artifact is affected)."""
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
        if total_w else None,
        "n_violation_tasks": float(sum(1 for r in results if r["total"] > 0)),
        "false_positives_per_task": sum(r["fp"] for r in results) / n,
        "verdict_accuracy": sum(r["verdict_correct"] for r in results) / n,
        "citation_exact_match": sum(r.get("cfr_correct", 0.0) for r in results) / cfr_total
        if cfr_total else None,
    }


VACUOUS_RATIO_LEAVES = ("citation_exact_match", "severity_weighted_recall")


def frozen_divergence(got: dict, want: dict,
                      keys: Sequence[str] | None = None) -> tuple[list[str], list[str]]:
    """Cell-level comparison of a regenerated result against a frozen artifact.

    Returns (hard, legacy). `hard` paths are true mismatches. `legacy` paths
    are exactly the cells where the frozen byte is the pre-2026-12-08 vacuous
    encoding of a mathematically undefined ratio — a perfect 1.0 printed for
    a zero-denominator metric — and the corrected recompute is None. The
    tolerance is sound for any cell: when the recompute is None the
    denominator is zero, and a zero denominator has no other value the frozen
    1.0 could legitimately encode. Frozen artifacts are never rewritten, so a
    replay gate must fail on any `hard` cell and pin the `legacy` list
    explicitly rather than treating the corrected None as a mismatch or the
    frozen 1.0 as correct. A missing key is a hard divergence even when the
    other side holds an explicit null: absence and undefined are different
    bytes.
    """
    hard: list[str] = []
    legacy: list[str] = []

    def walk(g, w, path: str) -> None:
        if isinstance(g, dict) and isinstance(w, dict):
            for k in sorted(set(g) | set(w)):
                if k not in g or k not in w:
                    hard.append(f"{path}/{k}")
                else:
                    walk(g[k], w[k], f"{path}/{k}")
        elif isinstance(g, list) and isinstance(w, list) and len(g) == len(w):
            for i, (x, y) in enumerate(zip(g, w)):
                walk(x, y, f"{path}[{i}]")
        elif g != w:
            leaf = path.rsplit("/", 1)[-1].split("[")[0]
            if w == 1.0 and g is None and leaf in VACUOUS_RATIO_LEAVES:
                legacy.append(path)
            else:
                hard.append(path)

    if keys is None:
        walk(got, want, "")
    else:
        for key in keys:
            walk(got.get(key), want.get(key), key)
    return hard, legacy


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

    def ci(xs: list[float]) -> list[float]:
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
                 cls: ViolationType) -> float | None:
    """Per-class recall, or None when no expected task carries the class:
    with zero denominator the ratio is mathematically undefined, and a
    perfect 1.0 there would rank a class the corpus never tested as
    flawlessly detected (corrected 2026-12-08)."""
    denom = caught = 0
    for e, p in zip(expected, predicted):
        if cls in types_of(e):
            denom += 1
            if p is not None and cls in types_of(p):
                caught += 1
    return caught / denom if denom else None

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
