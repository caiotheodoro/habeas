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
- ``oracle``: the expected verdict. The ceiling, and a check on the scorer.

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
import subprocess
from collections.abc import Callable
from importlib import metadata

import click

from habeas_forge.contamination import structural_signature
from habeas_forge.schema import (FormI9, PresentedDoc, Severity, Task, Verdict,
                                 Violation, ViolationType)
from habeas_forge.score import SCORERS, bootstrap_ci, summarize
from habeas_forge.verify import _SEV, TYPE_CFR, verify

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
        habeasation_category=g(r"Habeasation category: (\S+)"),
        documents=docs,
        reverified=g(r"Reverified: (\w+)") == "True",
        work_auth_expiration=None if work_auth == "n/a" else work_auth,
        name_section1=m1.group(1), name_section2=m2.group(1),
        dob_section1=m1.group(2), dob_section2=m2.group(2),
        remote_examination=remote is not None,
        everify_enrolled=remote is not None and remote.group(1) == "True",
        remote_copies_retained=remote.group(2) == "True" if remote else True,
    )


def prompt_text_to_oracle(task: Task) -> Verdict:
    # The image placeholder only contributes its length to the last line.
    return verify(parse_prompt(_user_content(task, "")))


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
    "always_pass": {"label": "Always PASS", "needs": "nothing"},
    "always_flag": {"label": "Always FLAG, no violations", "needs": "nothing"},
    "flag_every_type": {"label": "Flag every type", "needs": "the taxonomy"},
    "train_template_lookup": {"label": "Train-template lookup (unseen → FLAG)",
                              "needs": "train split; no rules, no model"},
    "prompt_text_to_oracle": {"label": "Prompt text → regex → `verify()`",
                              "needs": "the user turn; no training data, no image"},
    "oracle": {"label": "Oracle (ceiling)", "needs": "ground truth"},
}


def make_arms(train: list[Task]) -> dict[str, Arm]:
    lookup = build_lookup(train)
    every = _verdict_of_types(list(ViolationType))
    return {
        "always_pass": lambda t: _PASS,
        "always_flag": lambda t: _FLAG_EMPTY,
        "flag_every_type": lambda t: every,
        "train_template_lookup":
            lambda t: lookup.get(structural_signature(t.form), _FLAG_EMPTY),
        "prompt_text_to_oracle": prompt_text_to_oracle,
        "oracle": lambda t: t.expected,
    }


_METRICS = ("severity_weighted_recall", "verdict_accuracy", "false_positives_per_task",
            "citation_exact_match", "parse_rate")


def _round(summary: dict) -> dict:
    return {k: (round(v, 6) if isinstance(v, float) else v) for k, v in summary.items()}


def evaluate_arm(arm: Arm, tasks: list[Task], templates: list[str] | None = None,
                 B: int = 2000, seed: int = 0) -> dict:
    """Score one arm under both scorers; with `templates`, add 95% bootstrap
    intervals on the strict scorer resampling tasks and resampling templates."""
    preds = [arm(t) for t in tasks]
    out: dict = {}
    per_scorer = {}
    for name, fn in SCORERS.items():
        per_scorer[name] = [fn(t.expected, p) for t, p in zip(tasks, preds)]
        s = summarize(per_scorer[name], scorer=name)
        out[name] = _round({k: s[k] for k in ("scorer",) + _METRICS})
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


def compute(tasks_path: str, train_path: str, val_path: str | None,
            B: int = 2000, seed: int = 0) -> dict:
    tasks, train = _load(tasks_path), _load(train_path)
    arms = make_arms(train)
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
    out["provenance"] = {
        "git": _git(),
        "python": platform.python_version(),
        "packages": {p: metadata.version(p) for p in ("pydantic", "pillow", "numpy", "click")},
    }
    return out


COMPARED_KEYS = ("inputs", "bootstrap", "arms", "scorer_probe", "val_arms")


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
        lo, hi = a["ci95_strict"]["by_template"]["severity_weighted_recall"]
        lines.append(
            f"| {info['label']} | {info['needs']} | {s['severity_weighted_recall']:.3f} | "
            f"[{lo:.3f}, {hi:.3f}] | {s['verdict_accuracy']:.3f} | "
            f"{s['false_positives_per_task']:.2f} |")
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
    if check:
        with open(check) as f:
            committed = json.load(f)
        bad = [k for k in COMPARED_KEYS if committed.get(k) != result.get(k)]
        if bad:
            for k in bad:
                click.echo(f"MISMATCH [{k}]\n  committed: "
                           f"{json.dumps(committed.get(k), sort_keys=True)[:2000]}\n  measured:  "
                           f"{json.dumps(result.get(k), sort_keys=True)[:2000]}", err=True)
            raise SystemExit(f"{check}: regenerated floors differ from the committed artifact")
        click.echo(f"ok: {check} matches on {', '.join(COMPARED_KEYS)}")
    if out:
        os.makedirs(os.path.dirname(out) or ".", exist_ok=True)
        with open(out, "w") as f:
            json.dump(result, f, indent=2, sort_keys=True)
            f.write("\n")
        click.echo(f"wrote {out}")


@cli.command()
@click.option("--results", default="../results/floors-golden-seed777.json")
def table(results: str) -> None:
    with open(results) as f:
        click.echo(render_table(json.load(f)))


if __name__ == "__main__":
    cli()
