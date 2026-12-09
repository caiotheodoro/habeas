"""CLI: pilot, split, leakprobe (same contract as sibling forge repos)."""

from __future__ import annotations

import hashlib
import json
import os
import platform
import random
from importlib import metadata

import click

from . import contamination, safety
from .domains import domain_names, domain_specs
from .generate import INJECTION_DISTINCT, INJECTION_LEGACY_WITH_REPLACEMENT, task
from .schema import Task, task_dump_legacy_json


def _dump(tasks: list[Task], path: str) -> None:
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f:
        for t in tasks:
            f.write(task_dump_legacy_json(t) + "\n")


def _load(path: str) -> list[Task]:
    out = []
    with open(path) as f:
        for line in f:
            if line.strip():
                out.append(Task.model_validate_json(line))
    return out


def sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _write_json(obj: dict, path: str) -> None:
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "w") as f:
        json.dump(obj, f, indent=2, sort_keys=True)
        f.write("\n")


def _check_json(obj: dict, path: str, keys: list[str]) -> None:
    """Fail unless the committed JSON at `path` agrees with `obj` on `keys`
    (the measured sections; environment/provenance blocks are not compared)."""
    with open(path) as f:
        committed = json.load(f)
    bad = [k for k in keys if committed.get(k) != obj.get(k)]
    if bad:
        for k in bad:
            click.echo(f"MISMATCH {path} [{k}]\n  committed: {json.dumps(committed.get(k), sort_keys=True)}"
                       f"\n  measured:  {json.dumps(obj.get(k), sort_keys=True)}", err=True)
        raise SystemExit(f"{path}: regenerated values differ from the committed artifact")
    click.echo(f"ok: {path} matches on {', '.join(keys)}")


def _environment() -> dict:
    return {"python": platform.python_version(),
            "platform": platform.platform(),
            "packages": {p: metadata.version(p)
                         for p in ("pydantic", "pillow", "numpy", "click")}}


def make_tasks(seed: int, n: int, render: bool = True, domain: str = "fixed",
               verify_fn=None, injection_mode: str = INJECTION_DISTINCT) -> list[Task]:
    """The task list `pilot` writes for a seed. `verify_fn` is explicit only
    when replaying a historical artifact; new tasks use the corrected oracle."""
    rng = random.Random(seed)
    return [task(rng, seed, n_violations=rng.choice([0, 1, 1, 2]),
                 difficulty=round(rng.random(), 2), render=render, domain=domain,
                 verify_fn=verify_fn, injection_mode=injection_mode) for _ in range(n)]


def split_tasks(tasks: list[Task]) -> tuple[list[Task], list[Task]]:
    """The 80/20 stratified train/val split `split` writes."""
    bins: dict[tuple, list[Task]] = {}
    for t in tasks:
        decile = min(9, len(t.expected.violations))
        cls = "PASS" if t.expected.verdict == "PASS" else \
            ",".join(sorted({v.type.value for v in t.expected.violations}))
        bins.setdefault((decile, cls), []).append(t)
    train, val = [], []
    rng = random.Random(7)
    for group in bins.values():
        group = sorted(group, key=lambda t: t.task_id)
        rng.shuffle(group)
        n_val = max(1, round(len(group) * 0.2))
        val.extend(group[:n_val])
        train.extend(group[n_val:])
    return sorted(train, key=lambda t: t.task_id), sorted(val, key=lambda t: t.task_id)


@click.group()
@click.pass_context
def cli(ctx: click.Context) -> None:
    # Domain-safety notice on every command (docs/COMPLIANCE.md). stderr
    # only: stdout and the written artifacts stay machine-parseable, and
    # forge/tests/test_safety.py holds that separation.
    if ctx.invoked_subcommand is not None:
        safety.emit_notice()


@cli.command()
def boundaries() -> None:
    """Print the machine-readable compliance block (docs/COMPLIANCE.md)
    as JSON on stdout. The domain-safety notice goes to stderr, so stdout
    parses clean."""
    click.echo(json.dumps(safety.compliance_block(), indent=2, sort_keys=True))


@cli.command()
def domains() -> None:
    """List the process-local document-domain registry."""
    for spec in domain_specs():
        suffix = f" — {spec.description}" if spec.description else ""
        click.echo(f"{spec.name}{suffix}")


@cli.command()
@click.option("--seed", default=7)
@click.option("--n", default=400)
@click.option("--out", default="data/pilot.jsonl")
@click.option("--render/--no-render", default=True,
              help="--no-render skips the page image (text-channel studies); "
                   "the task list differs from the rendered one for the same seed.")
@click.option("--domain", type=click.Choice(list(domain_names())), default="fixed",
              help="randomized draws dates, names, documents and categories "
                   "(docs/DECISIONS.md, 2026-12-03).")
@click.option("--oracle", type=click.Choice(["corrected", "legacy-missing-expiration"]),
              default="corrected", help="legacy is only for replaying artifacts committed "
              "before the round-82 contract correction.")
def pilot(seed: int, n: int, out: str, render: bool, domain: str, oracle: str) -> None:
    from .verify import verify_legacy_missing_expiration
    vf = verify_legacy_missing_expiration if oracle == "legacy-missing-expiration" else None
    injection_mode = (INJECTION_LEGACY_WITH_REPLACEMENT
                      if oracle == "legacy-missing-expiration" else INJECTION_DISTINCT)
    tasks = make_tasks(seed, n, render, domain, verify_fn=vf, injection_mode=injection_mode)
    _dump(tasks, out)
    n_flag = sum(1 for t in tasks if t.expected.verdict == "FLAG")
    click.echo(f"wrote {n} tasks to {out} ({n_flag} FLAG)")


@cli.command()
@click.option("--pilot", default="data/pilot.jsonl")
@click.option("--out-train", default="data/train.jsonl")
@click.option("--out-val", default="data/val.jsonl")
def split(pilot: str, out_train: str, out_val: str) -> None:
    train, val = split_tasks(_load(pilot))
    _dump(train, out_train)
    _dump(val, out_val)
    overlap = contamination.split_overlap(train, val)
    click.echo(f"train={len(train)} val={len(val)} overlap={overlap}")
    if overlap > 0:
        raise SystemExit("split overlap > 0")


@cli.command()
@click.option("--train", default="data/train.jsonl")
@click.option("--eval-file", default="data/val.jsonl")
@click.option("--structural", is_flag=True,
              help="Also report structural-template overlap (report-only; never fails the build).")
@click.option("--pool", default=None,
              help="With --structural: the unsplit pilot pool (train+val) to report against too.")
@click.option("--report", default=None, help="With --structural: write the report JSON here.")
@click.option("--check", default=None,
              help="With --structural: fail unless this committed report matches the measured one.")
def leakprobe(train: str, eval_file: str, structural: bool, pool: str | None,
              report: str | None, check: str | None) -> None:
    train_tasks = _load(train)
    eval_tasks = _load(eval_file)
    index = contamination.build_train_index(train_tasks)
    clean = contamination.probe(index, eval_tasks)
    leaked_index = dict(index)
    for i in range(min(10, len(eval_tasks))):
        leaked_index[eval_tasks[i].signature] = "LEAK"
    leaked = contamination.probe(leaked_index, eval_tasks)
    click.echo(f"clean: {clean['n_leaked']}/{clean['n_eval']}  leaked: {leaked['n_leaked']}/{leaked['n_eval']}")
    if clean["n_leaked"] != 0 or leaked["n_leaked"] < 10:
        raise SystemExit("contamination monitor failed the ROC check")
    if not structural:
        return
    vs_train = contamination.structural_probe(train_tasks, eval_tasks)
    out = {
        "what": "exact-signature and structural-template overlap between a "
                "training file and an evaluation file; structural overlap is "
                "report-only",
        "inputs": {"train": {"file": os.path.basename(train), "sha256": sha256_file(train)},
                   "eval": {"file": os.path.basename(eval_file), "sha256": sha256_file(eval_file)}},
        "exact_signature_overlap": clean["n_leaked"],
        "structural_vs_train": vs_train,
        "environment": _environment(),
    }
    if pool:
        out["inputs"]["pool"] = {"file": os.path.basename(pool), "sha256": sha256_file(pool)}
        out["structural_vs_pool"] = contamination.structural_probe(_load(pool), eval_tasks)
    click.echo(
        f"structural: {vs_train['eval_tasks_sharing_template_with_train']}/{vs_train['n_eval']} "
        f"eval tasks share a template with train; {vs_train['eval_distinct_templates']} distinct "
        f"eval templates; {vs_train['eval_template_disjoint_tasks']} template-disjoint tasks "
        f"({vs_train['eval_template_disjoint_pass']} PASS)")
    keys = ["inputs", "exact_signature_overlap", "structural_vs_train", "structural_vs_pool"]
    if check:
        _check_json(out, check, [k for k in keys if k in out])
    if report:
        _write_json(out, report)
        click.echo(f"wrote {report}")


@cli.command()
@click.argument("files", nargs=-1, required=True)
@click.option("--out", default=None, help="Write the manifest JSON here.")
@click.option("--check", default=None,
              help="Fail unless this committed manifest lists the same sha256 for every file.")
def manifest(files: tuple[str, ...], out: str | None, check: str | None) -> None:
    """sha256 + task counts of generated data files, with the environment
    that produced them. Data is gitignored; the manifest is what is committed."""
    entries = {}
    for path in files:
        tasks = _load(path)
        entries[os.path.basename(path)] = {
            "sha256": sha256_file(path),
            "n_tasks": len(tasks),
            "n_flag": sum(1 for t in tasks if t.expected.verdict == "FLAG"),
            "generator_seeds": sorted({t.seed for t in tasks}),
        }
    obj = {
        "what": "sha256 of the regenerated, gitignored data files. Regenerate "
                "with `make data`; compare with `make results-check`.",
        "files": entries,
        "environment": _environment(),
    }
    for name, e in entries.items():
        click.echo(f"{e['sha256']}  {name}  n={e['n_tasks']} flag={e['n_flag']}")
    if check:
        _check_json(obj, check, ["files"])
    if out:
        _write_json(obj, out)
        click.echo(f"wrote {out}")


if __name__ == "__main__":
    cli()
