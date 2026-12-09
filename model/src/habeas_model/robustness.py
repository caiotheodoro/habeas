"""Robustness study of the leakage harness, and the open-model row.

Protocol and predictions: docs/DECISIONS.md, 2026-12-02 ("Robustness study
and first open-model row"), committed before this module existed. Post hoc;
seed 777 is a development set; seed 1009 is not generated here.

No model is called. The open-model row replays committed raw completions
(`habeas_model.open_model record` wrote them) through `to_forge_verdict`
and the two scorers, after checking that each completion was produced for
the exact system and user turn this tree builds for that task.

    python -m habeas_model.robustness run --out ../results/robustness-study.json
    python -m habeas_model.robustness run --check ../results/robustness-study.json
    python -m habeas_model.robustness table --results ../results/robustness-study.json
"""

from __future__ import annotations

import json
import os
import platform
import re
import resource
import statistics
import time

import click
import numpy as np

from habeas_forge.cli import make_tasks, split_tasks
from habeas_forge.contamination import structural_signature
from habeas_forge.generate import INJECTION_LEGACY_WITH_REPLACEMENT
from habeas_forge.verify import verify_pre_round82
from habeas_forge.schema import Task, Verdict, ViolationType
from habeas_forge.score import (SCORERS, frozen_divergence, paired_recall_diff_ci,
                                summarize)
from habeas_forge.verify import verify

from . import leakage
from .baselines import (Arm, _git, _load, _sha256, _verdict_of_types, evaluate_arm,
                        make_arms, parse_prompt)
from .open_model import sha256_text
from .schema import SYSTEM_PROMPT, empty_output_diagnostics, to_forge_verdict_with_diagnostics


TYPES = list(ViolationType)
COMMITTED_PAIR = (7, 777)
NEW_PAIRS = ((101, 1101), (102, 1102), (103, 1103), (104, 1104), (105, 1105))
N_POOL, N_EVAL = 2000, 1000
SHUFFLE_SEEDS = tuple(range(20))
OPEN_MODEL_N = 60
RECALL = "severity_weighted_recall"


# ---- prompt-format suite ------------------------------------------------------

KEY_RENAMES = (("Hire date:", "Date of hire:"),
               ("Presented documents:", "Documents presented:"),
               ("Work auth expiration:", "Work authorization expires:"))


def _key_rename(text: str) -> str:
    for old, new in KEY_RENAMES:
        text = text.replace(old, new)
    return text


def _us_dates(text: str) -> str:
    return re.sub(r"\b(\d{4})-(\d{2})-(\d{2})\b", r"\2/\3/\1", text)


REWRITES = {
    "key_rename": _key_rename,
    "us_dates": _us_dates,
    "lower_case": str.lower,
    "line_order": lambda text: "\n".join(reversed(text.split("\n"))),
    "separator": lambda text: text.replace(": ", " = "),
}
REWRITE_INFO = {
    "key_rename": "three keys renamed: " + "; ".join(f"'{a}' -> '{b}'" for a, b in KEY_RENAMES),
    "us_dates": "every YYYY-MM-DD written MM/DD/YYYY",
    "lower_case": "the whole user turn lower-cased",
    "line_order": "lines in reverse order",
    "separator": "': ' replaced by ' = '",
}

_CANON_KEYS = ("Form I-9 edition", "Hire date", "Section 2 date", "Section 1 complete",
               # Frozen prompt-serialization keys (see dataset_builder.py).
               "Habeasation category", "Section 1 name/DOB", "Section 2 name/DOB",
               "Presented documents", "Reverified", "Work auth expiration",
               "Remote examination", "E-Verify enrolled", "copies retained", "Audit date")
_ALIASES = {"date of hire": "Hire date", "documents presented": "Presented documents",
            "work authorization expires": "Work auth expiration"}


def canonicalise(text: str) -> str:
    """Undo the five rewrites of the suite: separators, date order, key
    aliases, letter case of keys and booleans, line order. Written knowing
    the rewrites; it is an existence proof, not a general parser."""
    text = text.replace(" = ", ": ")
    text = re.sub(r"\b(\d{2})/(\d{2})/(\d{4})\b", r"\3-\1-\2", text)
    for alias, key in _ALIASES.items():
        text = re.sub(re.escape(alias), key, text, flags=re.IGNORECASE)
    for key in _CANON_KEYS:
        text = re.sub(re.escape(key), key, text, flags=re.IGNORECASE)
    text = re.sub(r"\btrue\b", "True", text, flags=re.IGNORECASE)
    text = re.sub(r"\bfalse\b", "False", text, flags=re.IGNORECASE)
    text = re.sub(r"\blist ([abc]):", lambda m: f"List {m.group(1).upper()}:", text,
                  flags=re.IGNORECASE)
    return text


def _text_arm(fn, rewrite) -> Arm:
    """An arm that sees only the rewritten user turn. Raising is not parsing."""
    def arm(task: Task) -> Verdict | None:
        try:
            return fn(rewrite(leakage.prompt_text(task)))
        except (ValueError, AssertionError):
            return None
    return arm


# ---- per-class recall and precision ------------------------------------------

def per_class(tasks: list[Task], preds: list[Verdict | None], templates: list[str],
              B: int = 2000, seed: int = 0) -> dict:
    """Type-level recall and precision per violation type (a type counts once
    per task; severity is not consulted), with percentile bootstrap intervals
    over templates at 95% and at the Bonferroni level for len(TYPES) classes.
    No expected instance -> recall None; never predicted -> precision None."""
    exp = np.array([[t in {v.type for v in task.expected.violations} for t in TYPES]
                    for task in tasks], dtype=float)
    got = np.array([[p is not None and t in {v.type for v in p.violations} for t in TYPES]
                    for p in preds], dtype=float)
    units = sorted(set(templates))
    row = {u: i for i, u in enumerate(units)}
    agg = np.zeros((3, len(units), len(TYPES)))
    for i, tpl in enumerate(templates):
        agg[0, row[tpl]] += exp[i] * got[i]
        agg[1, row[tpl]] += exp[i]
        agg[2, row[tpl]] += got[i]
    draws = np.random.RandomState(seed).randint(0, len(units), size=(B, len(units)))
    counts = np.zeros((B, len(units)))
    for b in range(B):
        counts[b] = np.bincount(draws[b], minlength=len(units))
    boot = np.einsum("bu,kuc->kbc", counts, agg)       # 3 x B x classes
    out = {}
    levels = {"ci95": 0.05, "ci_bonferroni": 0.05 / len(TYPES)}
    for c, vtype in enumerate(TYPES):
        tp, n_exp, n_pred = (float(agg[k, :, c].sum()) for k in range(3))
        entry = {"n_expected": int(n_exp), "n_predicted": int(n_pred), "true_positive": int(tp)}
        for name, den, k in (("recall", n_exp, 1), ("precision", n_pred, 2)):
            if den == 0:
                entry[name] = None
                continue
            entry[name] = round(tp / den, 6)
            with np.errstate(divide="ignore", invalid="ignore"):
                ratio = boot[0, :, c] / boot[k, :, c]
            ratio = ratio[np.isfinite(ratio)]
            for label, alpha in levels.items():
                entry[f"{name}_{label}"] = [
                    round(float(np.quantile(ratio, alpha / 2)), 6),
                    round(float(np.quantile(ratio, 1 - alpha / 2)), 6)]
        out[vtype.value] = entry
    return out


# ---- one seed pair ------------------------------------------------------------

def _point(arm: Arm, tasks: list[Task]) -> dict | None:
    """Strict-scorer point values; None for an empty set (no 1.0 by default)."""
    if not tasks:
        return None
    rows = [SCORERS["strict"](t.expected, arm(t)) for t in tasks]
    if not sum(r["total"] for r in rows):
        return None
    s = summarize(rows)
    return {k: round(s[k], 6) for k in (RECALL, "verdict_accuracy",
                                        "false_positives_per_task", "parse_rate")}


def _tree_arm(model: leakage.TokenTree) -> Arm:
    return lambda t: _verdict_of_types(model.predict_types(leakage.prompt_text(t)))


def _fit(train: list[Task], shuffle_seed: int | None = None) -> leakage.TokenTree:
    Y = leakage.label_matrix(train)
    if shuffle_seed is not None:
        Y = leakage.shuffled_labels(Y, seed=shuffle_seed)
    return leakage.TokenTree().fit([leakage.prompt_text(t) for t in train], Y)


def study_pair(train: list[Task], golden: list[Task], B: int, seed: int,
               with_ablation: bool, verify_fn=verify) -> dict:
    train_sigs = {structural_signature(t.form) for t in train}
    mutated = leakage.mutate_label_preserving(golden, verify_fn=verify_fn)
    disjoint = [t for t in golden if structural_signature(t.form) not in train_sigs]
    sets = {"G0": golden, "G_disjoint": disjoint, "G_M5": mutated}
    base = make_arms(train, verify_fn=verify_fn)
    tree = _fit(train)
    arms = {"train_template_lookup": base["train_template_lookup"],
            "token_tree": _tree_arm(tree),
            "prompt_text_to_oracle": base["prompt_text_to_oracle"]}
    out: dict = {
        "n_train": len(train), "n_eval": len(golden), "n_disjoint": len(disjoint),
        "n_templates_eval": len({structural_signature(t.form) for t in golden}),
        "arms": {a: {s: _point(arm, tasks) for s, tasks in sets.items()}
                 for a, arm in arms.items()},
    }
    shuffled = [_tree_arm(_fit(train, s)) for s in SHUFFLE_SEEDS]

    def control_on(tasks: list[Task]) -> dict | None:
        if not tasks:
            return None
        recall = [_point(arm, tasks)[RECALL] for arm in shuffled]
        return {"seeds": list(SHUFFLE_SEEDS), "recall": recall, "max": max(recall),
                "mean": round(statistics.fmean(recall), 6), "min": min(recall)}

    out["control_shuffle_seeds_G0"] = control_on(golden)
    # Not in the predictions: the same 20 trees on the two other sets, because
    # the sentence this study replaces said "on any set".
    out["control_shuffle_seeds_other_sets"] = {
        "G_disjoint": control_on(disjoint), "G_M5": control_on(mutated)}
    seen_tree = _fit(leakage.mutate_label_preserving(train, verify_fn=verify_fn))
    out["token_tree_seen_mutation"] = {
        "what": "tree fitted on mutated train, scored on G_M5 and on G0",
        "G_M5": _point(_tree_arm(seen_tree), mutated),
        "G0": _point(_tree_arm(seen_tree), golden)}
    templates = {"G0": [structural_signature(t.form) for t in golden],
                 "G_M5": [structural_signature(t.form) for t in mutated]}
    out["per_class"] = {
        a: {s: per_class(sets[s], [arms[a](t) for t in sets[s]], templates[s], B, seed)
            for s in ("G0", "G_M5")}
        for a in ("train_template_lookup", "token_tree")}
    if with_ablation:
        abl = {}
        for part in leakage.PART_NAMES:
            only = leakage.mutate_label_preserving(
                golden, parts=frozenset({part}), verify_fn=verify_fn)
            rest = leakage.mutate_label_preserving(
                golden, parts=leakage.ALL_PARTS - {part}, verify_fn=verify_fn)
            abl[part] = {
                "forms_changed_alone": sum(a.form != b.form for a, b in zip(golden, only)),
                "alone": _point(arms["token_tree"], only),
                "all_but": _point(arms["token_tree"], rest),
                "regex_alone": _point(arms["prompt_text_to_oracle"], only)[RECALL]}
        out["mutation_ablation_token_tree"] = abl
    return out


# ---- the open-model row -------------------------------------------------------

def open_model_row(completions_path: str, golden: list[Task], train: list[Task],
                   B: int, seed: int, verify_fn=verify) -> dict:
    with open(completions_path) as f:
        rows = [json.loads(line) for line in f if line.strip()]
    with open(completions_path + ".meta.json") as f:
        meta = json.load(f)
    tasks = golden[:OPEN_MODEL_N]
    if [r["task_id"] for r in rows] != [t.task_id for t in tasks]:
        raise SystemExit(f"{completions_path}: not the first {OPEN_MODEL_N} golden tasks, in order")
    system_sha = sha256_text(SYSTEM_PROMPT)
    preds, diag_sum = {}, empty_output_diagnostics()
    for r, t in zip(rows, tasks):
        if r["system_sha256"] != system_sha or \
                r["user_sha256"] != sha256_text(leakage.prompt_text(t)):
            raise SystemExit(f"{t.task_id}: completion was not produced for this tree's prompt")
        verdict, diag = to_forge_verdict_with_diagnostics(r["raw"])
        preds[t.task_id] = verdict
        for k in diag_sum:
            diag_sum[k] += diag[k]
    base = make_arms(train, verify_fn=verify_fn)
    tree = _fit(train)
    arms: dict[str, Arm] = {
        "open_model": lambda t: preds[t.task_id],
        "always_pass": base["always_pass"],
        "flag_every_type": base["flag_every_type"],
        "train_template_lookup": base["train_template_lookup"],
        "token_tree": _tree_arm(tree),
        "prompt_text_to_oracle": base["prompt_text_to_oracle"],
    }
    templates = [structural_signature(t.form) for t in tasks]
    kept: dict[str, dict] = {a: {} for a in arms}
    out = {
        "what": "One open-weight model, zero-shot, text channel, first "
                f"{OPEN_MODEL_N} golden tasks; floors rescored on the same tasks. "
                "Post hoc; a development set; not the withdrawn fine-tune.",
        "model": {k: meta[k] for k in ("model_repo", "model_file", "gguf_sha256",
                                       "runtime", "decoding")},
        "completions": {"file": os.path.basename(completions_path),
                        "sha256": _sha256(completions_path), "n": len(rows),
                        "system_prompt_sha256": system_sha},
        "tasks": {"n": len(tasks), "n_flag": sum(t.expected.verdict == "FLAG" for t in tasks),
                  "n_templates": len(set(templates))},
        "output_hygiene": diag_sum,
        "arms": {a: evaluate_arm(arm, tasks, templates, B, seed, keep=kept[a])
                 for a, arm in arms.items()},
        "per_class_open_model": per_class(tasks, [preds[t.task_id] for t in tasks],
                                          templates, B, seed),
        "paired_recall_diff_open_model_minus": {
            ref: {s: paired_recall_diff_ci(kept["open_model"][s], kept[ref][s], templates,
                                           B=B, seed=seed) for s in SCORERS}
            for ref in ("train_template_lookup", "prompt_text_to_oracle", "always_pass")},
    }
    out["effort_observed"] = {
        "what": "observed while recording; not compared by --check",
        "wall_s": round(sum(r["wall_s"] for r in rows), 1),
        "cpu_s": round(sum(r["cpu_s"] for r in rows), 1),
        "prompt_tokens": sum(r["usage"].get("prompt_tokens", 0) for r in rows),
        "completion_tokens": sum(r["usage"].get("completion_tokens", 0) for r in rows),
        **{k: meta[k] for k in ("threads", "cpu_count", "platform", "peak_rss_kb", "gpu",
                                "external_cost_usd", "resumed_rows")}}
    return out


# ---- predictions --------------------------------------------------------------

def _ordered(pairs: dict) -> dict:
    """Seed pairs by pool seed, so a value list reads the same whether the
    dict came from `compute` or from the key-sorted JSON file."""
    return dict(sorted(pairs.items(), key=lambda kv: int(kv[0].split("/")[0])))


def _predictions(r: dict) -> list[dict]:
    pairs = _ordered(r["seed_pairs"])
    committed = pairs["7/777"]

    def rec(p, arm, s):
        cell = p["arms"][arm][s]
        return None if cell is None else cell[RECALL]

    P = []

    def add(name, predicted, observed, met):
        P.append({"quantity": name, "predicted": predicted, "observed": observed,
                  "met": bool(met)})

    for s in ("G0", "G_disjoint", "G_M5"):
        v = [rec(p, "prompt_text_to_oracle", s) for p in pairs.values()]
        add(f"regex -> verify(), {s}, all pairs", "1.000", v,
            all(x is None or x == 1.0 for x in v))
    v = [rec(p, "train_template_lookup", "G0") for p in pairs.values()]
    add("lookup, G0, each pair", "in [0.75, 0.90]", v, all(0.75 <= x <= 0.90 for x in v))
    for s in ("G_disjoint", "G_M5"):
        v = [rec(p, "train_template_lookup", s) for p in pairs.values()]
        add(f"lookup, {s}, each pair", "0.000", v, all(x is None or x == 0.0 for x in v))
    v = [rec(p, "token_tree", "G0") for p in pairs.values()]
    add("tree, G0, each pair", ">= 0.98", v, all(x >= 0.98 for x in v))
    v = [rec(p, "token_tree", "G_disjoint") for p in pairs.values()]
    add("tree, G-disjoint, each pair with a non-empty set", ">= 0.90", v,
        all(x is None or x >= 0.90 for x in v))
    v = [rec(p, "token_tree", "G_M5") for p in pairs.values()]
    add("tree, G-M5 unseen, each pair", "<= 0.45", v, all(x <= 0.45 for x in v))
    v = [p["token_tree_seen_mutation"]["G_M5"][RECALL] for p in pairs.values()]
    add("tree, G-M5, seen condition, each pair", ">= 0.95", v, all(x >= 0.95 for x in v))
    v = [p["control_shuffle_seeds_G0"]["max"] for p in pairs.values()]
    add("control, max over 20 shuffle seeds, G0, each pair", "<= 0.10", v,
        all(x <= 0.10 for x in v))
    abl = committed["mutation_ablation_token_tree"]
    x = abl["literals"]["alone"][RECALL]
    add("ablation, committed pair: literals alone", "in [0.40, 0.60]", x, 0.40 <= x <= 0.60)
    x = abl["synonyms"]["alone"][RECALL]
    add("ablation, committed pair: synonyms alone", "in [0.75, 0.90]", x, 0.75 <= x <= 0.90)
    fs = r["format_suite"]["arms"]
    for name in ("key_rename", "us_dates", "lower_case", "separator"):
        x = fs["prompt_text_to_oracle"][name]
        add(f"regex under {name}", "0.000 (unparsed)", x,
            x[RECALL] == 0.0 and x["parse_rate"] == 0.0)
    x = fs["prompt_text_to_oracle"]["line_order"][RECALL]
    add("regex under line_order", "1.000", x, x == 1.0)
    v = [fs["tolerant_parser"][name][RECALL] for name in REWRITES]
    add("tolerant parser, all five rewrites", "1.000", v, all(x == 1.0 for x in v))
    om = r.get("open_model")
    if om:
        m = om["arms"]["open_model"]["strict"]
        lk = om["arms"]["train_template_lookup"]["strict"][RECALL]
        obs = {"recall": m[RECALL], "lookup_same_tasks": lk, "parse_rate": m["parse_rate"]}
        add("Qwen2.5-1.5B zero-shot, 60 tasks",
            "recall < 0.50 and below the lookup on the same tasks; parse rate >= 0.90",
            obs, m[RECALL] < 0.50 and m[RECALL] < lk and m["parse_rate"] >= 0.90)
    return P


def _across(pairs: dict) -> dict:
    out = {}
    for arm in ("train_template_lookup", "token_tree", "prompt_text_to_oracle"):
        for s in ("G0", "G_disjoint", "G_M5"):
            v = [p["arms"][arm][s][RECALL] for p in pairs.values()
                 if p["arms"][arm][s] is not None]
            out[f"{arm}/{s}"] = {"n_pairs": len(v), "min": min(v), "max": max(v),
                                 "mean": round(statistics.fmean(v), 6),
                                 "sd": round(statistics.stdev(v), 6) if len(v) > 1 else None}
    v = [p["token_tree_seen_mutation"]["G_M5"][RECALL] for p in pairs.values()]
    out["token_tree_seen/G_M5"] = {"n_pairs": len(v), "min": min(v), "max": max(v),
                                   "mean": round(statistics.fmean(v), 6),
                                   "sd": round(statistics.stdev(v), 6)}
    v = [x for p in pairs.values() for x in p["control_shuffle_seeds_G0"]["recall"]]
    out["control/G0 (pairs x shuffle seeds)"] = {
        "n": len(v), "min": min(v), "max": max(v), "mean": round(statistics.fmean(v), 6),
        "sd": round(statistics.stdev(v), 6)}
    for s in ("G_disjoint", "G_M5"):
        v = [x for p in pairs.values()
             if p["control_shuffle_seeds_other_sets"][s]
             for x in p["control_shuffle_seeds_other_sets"][s]["recall"]]
        out[f"control/{s} (pairs x shuffle seeds)"] = {
            "n": len(v), "min": min(v), "max": max(v),
            "mean": round(statistics.fmean(v), 6), "sd": round(statistics.stdev(v), 6)}
    return out


def compute(golden_path: str, train_path: str, completions: str | None,
            B: int = 2000, seed: int = 0) -> dict:
    wall0, cpu0 = time.perf_counter(), time.process_time()
    golden, train = _load(golden_path), _load(train_path)
    pairs = {"7/777": {"rendered": True,
                       **study_pair(train, golden, B, seed, with_ablation=True,
                                    verify_fn=verify_pre_round82)}}
    gen_cpu = 0.0
    for pool_seed, eval_seed in NEW_PAIRS:
        g0 = time.process_time()
        tr, _ = split_tasks(make_tasks(pool_seed, N_POOL, render=False,
                                       verify_fn=verify_pre_round82,
                                       injection_mode=INJECTION_LEGACY_WITH_REPLACEMENT))
        ev = make_tasks(eval_seed, N_EVAL, render=False,
                        verify_fn=verify_pre_round82,
                        injection_mode=INJECTION_LEGACY_WITH_REPLACEMENT)
        gen_cpu += time.process_time() - g0
        pairs[f"{pool_seed}/{eval_seed}"] = {
            "rendered": False, **study_pair(tr, ev, B, seed, with_ablation=False,
                                             verify_fn=verify_pre_round82)}

    tree = _fit(train)
    suite_arms = {
        "prompt_text_to_oracle": lambda text: verify_pre_round82(parse_prompt(text + "\n")),
        "tolerant_parser": lambda text: verify_pre_round82(parse_prompt(canonicalise(text) + "\n")),
        "token_tree": lambda text: _verdict_of_types(tree.predict_types(text)),
    }
    identity = {"unchanged": lambda text: text, **REWRITES}
    out: dict = {
        "what": "Robustness study of the leakage harness. Post hoc; text channel; "
                "no model is called. Protocol and predictions: docs/DECISIONS.md, "
                "2026-12-02.",
        "inputs": {"golden_sha256": _sha256(golden_path), "train_sha256": _sha256(train_path),
                   "new_pairs": [list(p) for p in NEW_PAIRS], "n_pool": N_POOL,
                   "n_eval": N_EVAL,
                   "new_pairs_generated": "in memory, render=False; not the task lists "
                                          "the rendered generator gives for these seeds"},
        "bootstrap": {"B": B, "seed": seed, "unit": "structural template",
                      "method": "percentile", "levels": {
                          "ci95": 0.95, "ci_bonferroni": round(1 - 0.05 / len(TYPES), 6)}},
        "seed_pairs": pairs,
        "across_seed_pairs": _across(pairs),
        "format_suite": {
            "what": "committed pair, golden; form and label untouched, user turn rewritten; "
                    "tree fitted on unrewritten train",
            "rewrites": REWRITE_INFO,
            "tolerant_parser": "written knowing the five rewrites; existence proof only",
            "arms": {a: {name: _point(_text_arm(fn, rw), golden)
                         for name, rw in identity.items()}
                     for a, fn in suite_arms.items()}},
    }
    if completions:
        out["open_model"] = open_model_row(
            completions, golden, train, B, seed, verify_fn=verify_pre_round82)
    out["predictions"] = _predictions(out)
    out["effort"] = {
        "what": "observed, this run, single process; not compared by --check",
        "wall_s": round(time.perf_counter() - wall0, 3),
        "cpu_s": round(time.process_time() - cpu0, 3),
        "generation_cpu_s": round(gen_cpu, 3),
        "tasks_generated_unrendered": len(NEW_PAIRS) * (N_POOL + N_EVAL),
        "tree_fits": (len(SHUFFLE_SEEDS) + 2) * (len(NEW_PAIRS) + 1) + 1,
        "peak_rss_kb": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        "gpu": "none", "external_cost_usd": 0, "labels": "all from verify(); 0 human",
        "cpu_count": os.cpu_count(), "platform": platform.platform()}
    out["provenance"] = {"git": _git(), "python": platform.python_version()}
    return json.loads(json.dumps(out))


COMPARED_KEYS = ("inputs", "bootstrap", "seed_pairs", "across_seed_pairs", "format_suite",
                 "open_model", "predictions")


def _strip(x):
    """Drop observed-effort blocks before comparing."""
    if isinstance(x, dict):
        return {k: _strip(v) for k, v in x.items() if k != "effort_observed"}
    return x


def render_tables(r: dict) -> str:
    """The robustness tables for docs/BENCHMARK.md, generated — never typed."""
    def f(x):
        return "—" if x is None else f"{x:.3f}"
    L = ["| Pool / eval seed | Rendered | Lookup G0 | Tree G0 | Tree G-disjoint (n) | "
         "Tree G-M5 unseen | Tree G-M5 seen | Regex G0 / G-M5 | "
         "Control, max of 20: G0 / G-disjoint / G-M5 |",
         "|---|---|---|---|---|---|---|---|---|"]
    for name, p in _ordered(r["seed_pairs"]).items():
        a, o = p["arms"], p["control_shuffle_seeds_other_sets"]
        g = lambda arm, s: None if a[arm][s] is None else a[arm][s][RECALL]  # noqa: E731
        L.append(
            f"| {name} | {'yes' if p['rendered'] else 'no'} | "
            f"{f(g('train_template_lookup', 'G0'))} | {f(g('token_tree', 'G0'))} | "
            f"{f(g('token_tree', 'G_disjoint'))} ({p['n_disjoint']}) | "
            f"{f(g('token_tree', 'G_M5'))} | "
            f"{f(p['token_tree_seen_mutation']['G_M5'][RECALL])} | "
            f"{f(g('prompt_text_to_oracle', 'G0'))} / {f(g('prompt_text_to_oracle', 'G_M5'))} | "
            f"{f(p['control_shuffle_seeds_G0']['max'])} / "
            f"{f((o['G_disjoint'] or {}).get('max'))} / {f(o['G_M5']['max'])} |")
    L += ["", "| Mutation part (committed pair) | Forms changed | Tree, part alone | "
              "Tree, all but this part |", "|---|---|---|---|"]
    for part, x in r["seed_pairs"]["7/777"]["mutation_ablation_token_tree"].items():
        L.append(f"| {part} | {x['forms_changed_alone']} | {f(x['alone'][RECALL])} | "
                 f"{f(x['all_but'][RECALL])} |")
    L += ["", "| Class (tree, committed pair) | Expected G0 | Recall G0 | Precision G0 | "
              "Recall G-M5 | Bonferroni interval | Precision G-M5 |", "|---|---|---|---|---|---|---|"]
    pc = r["seed_pairs"]["7/777"]["per_class"]["token_tree"]
    for t in pc["G0"]:
        a, b = pc["G0"][t], pc["G_M5"][t]
        ci = b.get("recall_ci_bonferroni")
        L.append(f"| {t} | {a['n_expected']} | {f(a['recall'])} | {f(a['precision'])} | "
                 f"{f(b['recall'])} | "
                 f"{'—' if ci is None else f'[{ci[0]:.3f}, {ci[1]:.3f}]'} | "
                 f"{f(b['precision'])} |")
    fs = r["format_suite"]["arms"]
    L += ["", "| Prompt rewrite | Regex → `verify()` recall (parse) | Tolerant parser | "
              "Token tree recall (FP / task) |", "|---|---|---|---|"]
    for name in fs["prompt_text_to_oracle"]:
        x, y, z = (fs[a][name] for a in ("prompt_text_to_oracle", "tolerant_parser",
                                         "token_tree"))
        L.append(f"| {name} | {f(x[RECALL])} ({f(x['parse_rate'])}) | {f(y[RECALL])} | "
                 f"{f(z[RECALL])} ({z['false_positives_per_task']:.2f}) |")
    om = r.get("open_model")
    if om:
        L += ["", f"| Arm, first {om['tasks']['n']} golden tasks "
                  f"({om['tasks']['n_templates']} templates) | Sev-weighted recall | "
                  "95% CI by template | Verdict accuracy | FP / task | Parse |",
              "|---|---|---|---|---|---|"]
        labels = {"open_model": f"{om['model']['model_file']}, zero-shot",
                  "always_pass": "Always PASS", "flag_every_type": "Flag every type",
                  "train_template_lookup": "Train-template lookup",
                  "token_tree": "Token tree, trained",
                  "prompt_text_to_oracle": "Prompt text → regex → `verify()`"}
        for a, label in labels.items():
            s = om["arms"][a]["strict"]
            lo, hi = om["arms"][a]["ci95_strict"]["by_template"][RECALL]
            L.append(f"| {label} | {s[RECALL]:.3f} | [{lo:.3f}, {hi:.3f}] | "
                     f"{s['verdict_accuracy']:.3f} | {s['false_positives_per_task']:.2f} | "
                     f"{s['parse_rate']:.3f} |")
    return "\n".join(L)


def render_predictions(r: dict) -> str:
    L = ["| Quantity | Predicted | Met |", "|---|---|---|"]
    for p in r["predictions"]:
        L.append(f"| {p['quantity']} | {p['predicted']} | {'yes' if p['met'] else '**no**'} |")
    return "\n".join(L)


@click.group()
def cli():
    pass


@cli.command()
@click.option("--tasks", "golden_path", default="../forge/data/golden.jsonl")
@click.option("--train", "train_path", default="../forge/data/train.jsonl")
@click.option("--completions",
              default="../results/open-model-qwen2.5-1.5b-q4km-golden60.jsonl")
@click.option("--out", default=None)
@click.option("--check", default=None)
@click.option("--bootstrap", "B", default=2000)
@click.option("--seed", default=0)
def run(golden_path, train_path, completions, out, check, B, seed):
    if completions and not os.path.exists(completions):
        raise SystemExit(f"{completions}: no completions file; pass --completions '' "
                         "to run the study without the open-model row")
    result = compute(golden_path, train_path, completions or None, B=B, seed=seed)
    click.echo(render_tables(result))
    click.echo("")
    click.echo(render_predictions(result))
    if check:
        with open(check) as f:
            committed = json.load(f)
        stripped_result = {k: _strip(result.get(k)) for k in COMPARED_KEYS}
        stripped_committed = {k: _strip(committed.get(k)) for k in COMPARED_KEYS}
        hard, legacy = frozen_divergence(stripped_result, stripped_committed)
        if hard:
            raise SystemExit(f"{check}: regenerated study differs on {len(hard)} cell(s), "
                             f"first: {hard[0]}")
        click.echo(f"ok: {check} matches on {', '.join(COMPARED_KEYS)}")
        if legacy:
            click.echo(f"note: {len(legacy)} frozen cell(s) are the pre-2026-12-08 vacuous "
                       "perfect-1.0 encoding of zero-denominator ratios and recompute as "
                       f"null under the corrected scorer (frozen bytes unchanged): "
                       f"{', '.join(legacy)}")
    if out:
        with open(out, "w") as f:
            json.dump(result, f, indent=2, sort_keys=True)
            f.write("\n")
        click.echo(f"wrote {out}")


@cli.command()
@click.option("--results", default="../results/robustness-study.json")
@click.option("--predictions", is_flag=True)
def table(results, predictions):
    with open(results) as f:
        r = json.load(f)
    click.echo(render_predictions(r) if predictions else render_tables(r))


if __name__ == "__main__":
    cli()
