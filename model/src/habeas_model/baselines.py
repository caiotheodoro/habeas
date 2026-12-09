"""Floors and ceiling for the benchmark, with no model anywhere.

Every arm is a short deterministic program scored by the same
`habeas_forge.score` code a model row is scored by. A model row means
nothing until it is read beside these.

Arms
----
- ``always_pass`` / ``always_flag``: the constant verdicts, no violations.
- ``flag_every_type``: FLAG with every violation type at its table severity.
  Recall 1.0 by construction; the false-positive column is its price.
- ``train_template_lookup``: a dict from the structural signature
  (`habeas_forge.contamination.structural_signature`) of each *training* task
  to its expected verdict. Unseen template -> FLAG with no violations. No
  rules, no model; it measures how much of the evaluation set is a repeat.
- ``prompt_text_to_oracle``: parse the form back out of the exact user turn
  a model receives (`dataset_builder._user_content`) with regular
  expressions and hand it to the repo's own `verify()`. No training data.
  This is the decisive arm: while it scores 1.0, the benchmark is solved
  from the prompt text and a model result cannot show that anything was read
  from the image.
- ``never_parses``: no prediction for any task. The floor of the scorer: it
  must be recall 0, and before 2026-12-02 it was 1.
- ``oracle``: the expected verdict. The ceiling, and a check on the scorer.

The leakage harness (``leakage_harness`` in the result) scores the lookup,
the regex arm, a trained token tree and its label-shuffled control on four
sets: val, golden, the template-disjoint part of golden, and golden under a
label-preserving mutation (`habeas_model.leakage`; protocol in
docs/DECISIONS.md, 2026-12-02).

``scorer_probe`` is not a floor. It emits the right types with the three
severity inversions docs/DECISIONS.md attributes to the SFT checkpoint
(Phase 0 root-cause entry), to show how far the strict and contract scorers
disagree on one fixed prediction set.

Usage (from ``model/``, with ``forge/src`` and ``model/src`` importable)::

    python -m habeas_model.baselines run --out ../results/floors-golden-seed777.json
    python -m habeas_model.baselines run --check ../results/floors-golden-seed777.json
    python -m habeas_model.baselines table --results ../results/floors-golden-seed777.json
"""

from __future__ import annotations

import json
import os
import platform
import re
import resource
import subprocess
import time
from collections.abc import Callable
from importlib import metadata

import click

from habeas_forge.contamination import structural_signature
from habeas_forge.schema import (FormI9, PresentedDoc, Severity, Task, Verdict,
                                 Violation, ViolationType)
from habeas_forge.score import (SCORERS, bootstrap_ci, frozen_divergence,
                                paired_recall_diff_ci, summarize)
from habeas_forge.verify import _SEV, TYPE_CFR, verify, verify_pre_round82

from . import leakage
from .dataset_builder import _user_content

Arm = Callable[[Task], Verdict | None]

_PASS = Verdict(verdict="PASS", violations=[])
_FLAG_EMPTY = Verdict(verdict="FLAG", violations=[])

# Severity inversions reported for the SFT checkpoint in docs/DECISIONS.md
# ("Root-cause analysis + rules-reference prompt fix").
SEVERITY_INVERSIONS = {
    ViolationType.CATEGORY_MISMATCH: Severity.HIGH,
    ViolationType.FIELD_INCOMPLETE: Severity.HIGH,
    ViolationType.DATA_INCONSISTENT: Severity.MEDIUM,
}


def _load(path: str) -> list[Task]:
    out = []
    with open(path) as f:
        for line in f:
            if line.strip():
                out.append(Task.model_validate_json(line))
    return out


def _sha256(path: str) -> str:
    import hashlib
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _verdict_of_types(types: list[ViolationType]) -> Verdict:
    vs = [Violation(type=t, severity=_SEV[t], field="", observed="", expected="",
                    cfr=TYPE_CFR[t], correction="") for t in types]
    return Verdict(verdict="FLAG" if vs else "PASS", violations=vs)


def parse_prompt(text: str) -> FormI9:
    """Recover the FormI9 from the user turn written by
    `dataset_builder._user_content`. Raises if the layout changes — which is
    the point: the day the field dump leaves the prompt, this arm dies."""

    def g(pattern: str) -> str:
        m = re.search(pattern, text)
        if m is None:
            raise ValueError(f"prompt has no match for {pattern!r}")
        return m.group(1)

    docs = []
    doc_line = g(r"Presented documents: (.*)")
    if doc_line != "none":
        for part in doc_line.split("; "):
            m = re.fullmatch(r"List (\S+): (\S+) #(\S+) exp (\S+)", part)
            if m is None:
                raise ValueError(f"unparseable document {part!r}")
            docs.append(PresentedDoc(
                list_type=m.group(1), doc_type=m.group(2), number=m.group(3),
                expiration=None if m.group(4) == "n/a" else m.group(4)))
    m1 = re.search(r"Section 1 name/DOB: (.*) / (\S+)", text)
    m2 = re.search(r"Section 2 name/DOB: (.*) / (\S+)", text)
    if m1 is None or m2 is None:
        raise ValueError("prompt has no name/DOB lines")
    work_auth = g(r"Work auth expiration: (\S+)")
    remote = re.search(
        r"Remote examination: E-Verify enrolled (\w+), copies retained (\w+)", text)
    return FormI9(
        edition=g(r"Form I-9 edition: (\S+)"),
        hire_date=g(r"Hire date: (\S+)"),
        section2_date=g(r"Section 2 date: (\S+)"),
        section1_complete=g(r"Section 1 complete: (\w+)") == "True",
        # Parses the frozen prompt label verbatim (see dataset_builder.py).
        habeasation_category=g(r"Habeasation category: (\S+)"),
        documents=docs,
        reverified=g(r"Reverified: (\w+)") == "True",
        work_auth_expiration=None if work_auth == "n/a" else work_auth,
        name_section1=m1.group(1), name_section2=m2.group(1),
        dob_section1=m1.group(2), dob_section2=m2.group(2),
        audit_date=g(r"Audit date: (\S+)"),
        remote_examination=remote is not None,
        everify_enrolled=remote is not None and remote.group(1) == "True",
        remote_copies_retained=remote.group(2) == "True" if remote else True,
    )


# The user turn ends with "[document page image, base64 PNG, N chars omitted]":
# the image contributes its length and nothing else. A rendered page is a few
# hundred thousand base64 characters, so the arm is fed a stand-in of that
# size; test_baselines.py checks the parse against really rendered pages.
IMAGE_STAND_IN = "A" * 300_000


def prompt_text_to_oracle(task: Task, verify_fn=verify) -> Verdict:
    return verify_fn(parse_prompt(_user_content(task, IMAGE_STAND_IN)))


def build_lookup(train: list[Task]) -> dict[str, Verdict]:
    table: dict[str, Verdict] = {}
    for t in train:
        table.setdefault(structural_signature(t.form), t.expected)
    return table


def _severity_inverted(task: Task) -> Verdict:
    vs = [v.model_copy(update={"severity": SEVERITY_INVERSIONS.get(v.type, v.severity)})
          for v in task.expected.violations]
    return Verdict(verdict=task.expected.verdict, violations=vs)


ARM_INFO: dict[str, dict] = {
    "always_pass": {"label": "Always PASS", "needs": "nothing", "constant": True},
    "always_flag": {"label": "Always FLAG, no violations", "needs": "nothing",
                    "constant": True},
    "never_parses": {"label": "Never parses", "needs": "nothing", "constant": True},
    "flag_every_type": {"label": "Flag every type", "needs": "the taxonomy",
                        "constant": True},
    "train_template_lookup": {"label": "Train-template lookup (unseen → FLAG)",
                              "needs": "train split; no rules, no model"},
    "prompt_text_to_oracle": {"label": "Prompt text → regex → `verify()`",
                              "needs": "the user turn; no training data, no image"},
    "oracle": {"label": "Oracle (ceiling)", "needs": "ground truth", "constant": True},
}

HARNESS_ARM_INFO: dict[str, dict] = {
    "train_template_lookup": {"label": "Train-template lookup", "constant": False},
    "token_tree_labels_shuffled": {"label": "Token tree, train labels shuffled (control)",
                                   "constant": False},
    "token_tree": {"label": "Token tree, trained", "constant": False},
    "prompt_text_to_oracle": {"label": "Prompt text → regex → `verify()`",
                              "constant": False},
    "never_parses": {"label": "Never parses", "constant": True},
    "oracle": {"label": "Oracle (ceiling)", "constant": True},
}
HARNESS_SETS = {"dev_val": "Dev (val)", "G0": "G0 golden",
                "G_disjoint": "G-disjoint", "G_M5": "G-M5 mutated"}
REFERENCE_ARM = "prompt_text_to_oracle"


def make_arms(train: list[Task], verify_fn=verify) -> dict[str, Arm]:
    lookup = build_lookup(train)
    every = _verdict_of_types(list(ViolationType))
    return {
        "always_pass": lambda t: _PASS,
        "always_flag": lambda t: _FLAG_EMPTY,
        "never_parses": lambda t: None,
        "flag_every_type": lambda t: every,
        "train_template_lookup":
            lambda t: lookup.get(structural_signature(t.form), _FLAG_EMPTY),
        "prompt_text_to_oracle": lambda t: prompt_text_to_oracle(t, verify_fn),
        "oracle": lambda t: t.expected,
    }


_METRICS = ("severity_weighted_recall", "verdict_accuracy", "false_positives_per_task",
            "citation_exact_match", "parse_rate")


def _round(summary: dict) -> dict:
    return {k: (round(v, 6) if isinstance(v, float) else v) for k, v in summary.items()}


def evaluate_arm(arm: Arm, tasks: list[Task], templates: list[str] | None = None,
                 B: int = 2000, seed: int = 0, keep: dict | None = None) -> dict:
    """Score one arm under both scorers; with `templates`, add 95% bootstrap
    intervals on the strict scorer resampling tasks and resampling templates.
    `keep`, when given, receives the per-task score rows per scorer."""
    preds = [arm(t) for t in tasks]
    out: dict = {}
    per_scorer = {}
    for name, fn in SCORERS.items():
        per_scorer[name] = [fn(t.expected, p) for t, p in zip(tasks, preds)]
        s = summarize(per_scorer[name], scorer=name)
        out[name] = _round({k: s[k] for k in ("scorer",) + _METRICS})
    if keep is not None:
        keep.update(per_scorer)
    if templates is not None:
        out["ci95_strict"] = {
            "by_task": bootstrap_ci(per_scorer["strict"], None, B=B, seed=seed),
            "by_template": bootstrap_ci(per_scorer["strict"], templates, B=B, seed=seed),
        }
    return out


def _file_info(path: str, tasks: list[Task]) -> dict:
    return {"file": os.path.basename(path), "sha256": _sha256(path),
            "n_tasks": len(tasks),
            "n_flag": sum(1 for t in tasks if t.expected.verdict == "FLAG"),
            "generator_seeds": sorted({t.seed for t in tasks})}


def _git() -> dict:
    def run(*args: str) -> str:
        return subprocess.run(["git", *args], capture_output=True, text=True,
                              cwd=os.path.dirname(os.path.abspath(__file__))).stdout.strip()
    rev = run("rev-parse", "HEAD")
    return {"revision": rev or None,
            "dirty": bool(run("status", "--porcelain")) if rev else None,
            "note": "revision of the tree the script ran in; a committed "
                    "artifact necessarily names the commit before its own"}


def _set_info(tasks: list[Task], train_sigs: set[str], definition: str) -> dict:
    sigs = [structural_signature(t.form) for t in tasks]
    pass_templates = {s for s, t in zip(sigs, tasks) if t.expected.verdict == "PASS"}
    info = {
        "definition": definition,
        "n_tasks": len(tasks),
        "n_flag": sum(1 for t in tasks if t.expected.verdict == "FLAG"),
        "n_templates": len(set(sigs)),
        "n_pass_templates": len(pass_templates),
        "tasks_sharing_template_with_train": sum(s in train_sigs for s in sigs),
    }
    # With zero errors on k independent PASS templates, the largest
    # per-template error rate not rejected at 5% is 1 - 0.05**(1/k).
    info["pass_template_error_rate_upper95_given_zero_errors"] = (
        round(1 - 0.05 ** (1 / len(pass_templates)), 6) if pass_templates else None)
    return info


def leakage_harness(golden: list[Task], train: list[Task], val: list[Task],
                    B: int = 2000, seed: int = 0, effort: dict | None = None,
                    verify_fn=verify) -> dict:
    """Lookup, regex -> verify(), a trained token tree and its shuffled-label
    control on dev, G0, G-disjoint and G-M5. Fit on `train` only."""
    train_sigs = {structural_signature(t.form) for t in train}
    mutated = leakage.mutate_label_preserving(golden, verify_fn=verify_fn)
    sets = {
        "dev_val": (val, "val split of the seed-7 pool; same generator seed as train"),
        "G0": (golden, "golden, unmutated"),
        "G_disjoint": ([t for t in golden if structural_signature(t.form) not in train_sigs],
                       "golden tasks whose structural template is absent from train"),
        "G_M5": (mutated, "golden under the label-preserving mutation; labels "
                          "recomputed by verify() and asserted unchanged on every task"),
    }

    texts = [leakage.prompt_text(t) for t in train]
    Y = leakage.label_matrix(train)
    t0, c0 = time.perf_counter(), time.process_time()
    tree = leakage.TokenTree().fit(texts, Y)
    fit_wall, fit_cpu = time.perf_counter() - t0, time.process_time() - c0
    control = leakage.TokenTree().fit(texts, leakage.shuffled_labels(Y, seed=0))

    def tree_arm(model: leakage.TokenTree) -> Arm:
        return lambda t: _verdict_of_types(model.predict_types(leakage.prompt_text(t)))

    base = make_arms(train, verify_fn=verify_fn)
    arms: dict[str, Arm] = {
        "train_template_lookup": base["train_template_lookup"],
        "token_tree_labels_shuffled": tree_arm(control),
        "token_tree": tree_arm(tree),
        "prompt_text_to_oracle": base["prompt_text_to_oracle"],
        "never_parses": base["never_parses"],
        "oracle": base["oracle"],
    }
    assert list(arms) == list(HARNESS_ARM_INFO)

    out: dict = {
        "what": "Leakage harness. Post hoc; seed 777 is a development set. "
                "Protocol and predictions: docs/DECISIONS.md, 2026-12-02.",
        "sets": {k: _set_info(v, train_sigs, d) for k, (v, d) in sets.items()},
        "mutation": {"seed": leakage.MUTATION_SEED, "parts": list(leakage.MUTATION_PARTS),
                     "n_tasks": len(mutated), "labels_changed": 0,
                     "forms_changed": sum(a.form != b.form for a, b in zip(golden, mutated)),
                     "channel": "text only; image_form_sha256 of a mutated task is stale"},
        "learner": {
            "kind": "one binary decision tree per violation type; binary presence of "
                    "whitespace-token unigrams and bigrams of the user turn without "
                    "its image placeholder line; Gini; ties to token order",
            "fit_on": "train", "n_train": tree.n_train, "n_classes": len(leakage.TYPES),
            "min_count": tree.min_count, "max_depth": tree.max_depth,
            "tuned_hyperparameters": 0, "n_features": len(tree.vocab),
            "n_nodes": tree.n_nodes, "rules": tree.rules(),
            "control": {"what": "same fit, train label rows permuted with "
                                "random.Random(0)", "n_nodes": control.n_nodes},
            "severity_and_citation": "from the fixed type tables, not learned",
        },
        "reference_arm": REFERENCE_ARM,
        "arms": {name: {} for name in arms},
        "paired_recall_diff_vs_reference": {},
    }
    for set_name, (tasks, _) in sets.items():
        templates = [structural_signature(t.form) for t in tasks]
        rows: dict[str, dict] = {}
        for name, arm in arms.items():
            rows[name] = {}
            out["arms"][name][set_name] = evaluate_arm(arm, tasks, templates, B, seed,
                                                       keep=rows[name])
        for name in ("train_template_lookup", "token_tree", "token_tree_labels_shuffled"):
            out["paired_recall_diff_vs_reference"].setdefault(name, {})[set_name] = {
                scorer: paired_recall_diff_ci(rows[name][scorer], rows[REFERENCE_ARM][scorer],
                                              templates, B=B, seed=seed)
                for scorer in SCORERS}
    if effort is not None:
        effort["token_tree_fit"] = {
            "wall_s": round(fit_wall, 3), "cpu_s": round(fit_cpu, 3),
            "rows": tree.n_train, "input_bytes": sum(len(t.encode()) for t in texts),
            "n_features": len(tree.vocab), "n_nodes": tree.n_nodes}
    return out


def compute(tasks_path: str, train_path: str, val_path: str | None,
            B: int = 2000, seed: int = 0) -> dict:
    wall0, cpu0 = time.perf_counter(), time.process_time()
    tasks, train = _load(tasks_path), _load(train_path)
    # These committed floors replay frozen pre-round-82 labels and oracle
    # semantics. New tasks should use verify() through make_arms directly.
    arms = make_arms(train, verify_fn=verify_pre_round82)
    templates = [structural_signature(t.form) for t in tasks]
    out: dict = {
        "what": "No-model floors and ceiling on the evaluation file, scored by "
                "habeas_forge.score under both scorers. Regenerate with `make bench`.",
        "inputs": {"eval": _file_info(tasks_path, tasks),
                   "train": _file_info(train_path, train)},
        "bootstrap": {"B": B, "seed": seed, "level": 0.95, "method": "percentile",
                      "units": {"by_task": len(tasks),
                                "by_template": len(set(templates))}},
        "arms": {name: evaluate_arm(arm, tasks, templates, B, seed)
                 for name, arm in arms.items()},
        "scorer_probe": {
            "what": "expected types with the severity inversions "
                    "CATEGORY_MISMATCH->HIGH, FIELD_INCOMPLETE->HIGH, "
                    "DATA_INCONSISTENT->MEDIUM; one prediction set, two scorers",
            "severity_inverted": evaluate_arm(_severity_inverted, tasks),
        },
    }
    if val_path:
        val = _load(val_path)
        out["inputs"]["val"] = _file_info(val_path, val)
        out["val_arms"] = {name: evaluate_arm(arms[name], val)
                           for name in ("train_template_lookup", "prompt_text_to_oracle")}
        effort: dict = {}
        out["leakage_harness"] = leakage_harness(
            tasks, train, val, B, seed, effort, verify_fn=verify_pre_round82)
        # Observed on the machine that wrote the file; never compared by --check.
        out["effort"] = {
            "what": "observed, this run, single process; not compared by --check",
            **effort,
            "whole_run": {
                "wall_s": round(time.perf_counter() - wall0, 3),
                "cpu_s": round(time.process_time() - cpu0, 3),
                "peak_rss_kb": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                "rows": {"eval": len(tasks), "train": len(train), "val": len(val)},
                "bytes": {"eval": os.path.getsize(tasks_path),
                          "train": os.path.getsize(train_path),
                          "val": os.path.getsize(val_path)},
                "gpu": "none", "external_cost_usd": 0, "cpu_count": os.cpu_count(),
                "platform": platform.platform()},
        }
    out["provenance"] = {
        "git": _git(),
        "python": platform.python_version(),
        "packages": {p: metadata.version(p) for p in ("pydantic", "pillow", "numpy", "click")},
    }
    return out


COMPARED_KEYS = ("inputs", "bootstrap", "arms", "scorer_probe", "val_arms",
                 "leakage_harness")


def _interval(arm: dict, constant: bool, n_units: int) -> str:
    """A zero-width bootstrap interval carries no information; say what it is."""
    lo, hi = arm["ci95_strict"]["by_template"]["severity_weighted_recall"]
    if constant:
        return "constant by construction"
    if lo == hi:
        return f"degenerate: same on all {n_units} templates"
    return f"[{lo:.3f}, {hi:.3f}]"


def render_table(result: dict) -> str:
    """The floors table for docs/BENCHMARK.md, generated — never typed."""
    n_t = result["bootstrap"]["units"]["by_template"]
    lines = [
        f"| Arm | Needs | Sev-weighted recall | 95% CI, {n_t} templates | "
        "Verdict accuracy | FP / task |",
        "|---|---|---|---|---|---|",
    ]
    for name, info in ARM_INFO.items():
        a = result["arms"][name]
        s, c = a["strict"], a["contract"]
        for k in ("severity_weighted_recall", "verdict_accuracy", "false_positives_per_task"):
            if s[k] != c[k]:
                raise ValueError(f"{name}: scorers disagree on {k}; the table assumes they do not")
        lines.append(
            f"| {info['label']} | {info['needs']} | {s['severity_weighted_recall']:.3f} | "
            f"{_interval(a, info.get('constant', False), n_t)} | {s['verdict_accuracy']:.3f} | "
            f"{s['false_positives_per_task']:.2f} |")
    return "\n".join(lines)


def render_harness_table(result: dict) -> str:
    """The leakage-harness table for docs/BENCHMARK.md, generated — never typed.
    One row per arm and set: recall, its template interval, verdict accuracy,
    FP/task, parse rate, and the paired recall difference to the regex arm."""
    h = result["leakage_harness"]
    lines = [
        "| Arm | Set | Tasks / templates | Sev-weighted recall | 95% CI by template | "
        "Verdict accuracy | FP / task | Parse | Recall − regex arm, 95% CI |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for name, info in HARNESS_ARM_INFO.items():
        for set_name, set_label in HARNESS_SETS.items():
            a, meta = h["arms"][name][set_name], h["sets"][set_name]
            s, c = a["strict"], a["contract"]
            for k in ("severity_weighted_recall", "verdict_accuracy",
                      "false_positives_per_task"):
                if s[k] != c[k]:
                    raise ValueError(f"{name}/{set_name}: scorers disagree on {k}")
            paired = h["paired_recall_diff_vs_reference"].get(name, {}).get(set_name)
            if paired is None:
                diff = "—"
            else:
                p = paired["strict"]
                if p != {**paired["contract"]}:
                    raise ValueError(f"{name}/{set_name}: scorers disagree on the paired diff")
                diff = f"{p['recall_diff']:+.3f} [{p['ci'][0]:+.3f}, {p['ci'][1]:+.3f}]"
            lines.append(
                f"| {info['label']} | {set_label} | {meta['n_tasks']} / {meta['n_templates']} | "
                f"{s['severity_weighted_recall']:.3f} | "
                f"{_interval(a, info['constant'], meta['n_templates'])} | "
                f"{s['verdict_accuracy']:.3f} | {s['false_positives_per_task']:.2f} | "
                f"{s['parse_rate']:.3f} | {diff} |")
    return "\n".join(lines)


@click.group()
def cli():
    pass


@cli.command()
@click.option("--tasks", "tasks_path", default="../forge/data/golden.jsonl")
@click.option("--train", "train_path", default="../forge/data/train.jsonl")
@click.option("--val", "val_path", default="../forge/data/val.jsonl")
@click.option("--out", default=None, help="Write the result JSON here.")
@click.option("--check", default=None,
              help="Fail unless this committed result matches the measured one.")
@click.option("--bootstrap", "B", default=2000)
@click.option("--seed", default=0)
def run(tasks_path: str, train_path: str, val_path: str, out: str | None,
        check: str | None, B: int, seed: int) -> None:
    result = compute(tasks_path, train_path, val_path, B=B, seed=seed)
    click.echo(render_table(result))
    if "leakage_harness" in result:
        click.echo("")
        click.echo(render_harness_table(result))
    if check:
        with open(check) as f:
            committed = json.load(f)
        hard, legacy = frozen_divergence(result, committed, COMPARED_KEYS)
        if hard:
            for cell in hard[:5]:
                click.echo(f"MISMATCH {cell}", err=True)
            raise SystemExit(f"{check}: regenerated floors differ from the committed artifact "
                             f"on {len(hard)} cell(s), first: {hard[0]}")
        click.echo(f"ok: {check} matches on {', '.join(COMPARED_KEYS)}")
        if legacy:
            click.echo(f"note: {len(legacy)} frozen cell(s) are the pre-2026-12-08 vacuous "
                       "perfect-1.0 encoding of zero-denominator ratios and recompute as "
                       f"null under the corrected scorer (frozen bytes unchanged): "
                       f"{', '.join(legacy)}")
    if out:
        os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
        with open(out, "w") as f:
            json.dump(result, f, indent=2, sort_keys=True)
            f.write("\n")
        click.echo(f"wrote {out}")


@cli.command()
@click.option("--results", default="../results/floors-golden-seed777.json")
@click.option("--harness", is_flag=True, help="Print the leakage-harness table instead.")
def table(results: str, harness: bool) -> None:
    with open(results) as f:
        result = json.load(f)
    click.echo(render_harness_table(result) if harness else render_table(result))


if __name__ == "__main__":
    cli()
