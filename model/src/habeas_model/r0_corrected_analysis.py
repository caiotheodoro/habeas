"""Round-13 additive corrected-scorer analysis of randomized-domain R0.

The committed domain study is a legacy artifact: it replays the pre-round-13
oracle and coarse `(type,severity)` scorers byte-for-byte. This module never
edits that artifact. It replays the same deterministic arm predictions on the
same committed-distribution tasks and changes only the scorer to the
cause-aware instance multiset, isolating the duplicate-instance effect.
"""

from __future__ import annotations

import json
import time
from collections import Counter
from pathlib import Path

import click

from habeas_forge import second_checker
from habeas_forge.contamination import structural_signature
from habeas_forge.schema import Verdict, ViolationType
from habeas_forge.score import (bootstrap_ci, exact_binomial_ci, oracle_cause, score_predictions,
                                score_type_severity_coarse, summarize)
from habeas_forge.verify import DOC_LIST, verify_legacy_missing_expiration, verify_pre_round82

from . import leakage, page_ocr
from .baselines import _file_info, _load, make_arms, prompt_text_to_oracle
from .domain_study import LITERAL_RULES, literal_heuristic

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / "results" / "r0-instance-corrected-analysis.json"
RECALL = "severity_weighted_recall"


def _prop(k: int, n: int) -> dict:
    return {"value": round(k / n, 6) if n else None, "k": k, "n": n,
            "exact_binomial_ci95": exact_binomial_ci(k, n) if n else None}


def _summary(rows) -> dict:
    s = summarize(rows, scorer="strict")
    exact = sum(r["exact_instance_multiset"] for r in rows)
    return {
        "strict_instance_multiset": {k: round(v, 6) if isinstance(v, float) else v
                                     for k, v in s.items() if k != "scorer"},
        "exact_instance_multiset": _prop(int(exact), len(rows)),
        "bootstrap_ci95_by_template_task_rows": bootstrap_ci(rows, B=500, seed=0),
    }


def _score_arm(arm, tasks) -> dict:
    preds = [arm(t) for t in tasks]
    rows = [score_predictions(t.expected, p) for t, p in zip(tasks, preds)]
    legacy_rows = [score_type_severity_coarse(t.expected, p) for t, p in zip(tasks, preds)]
    legacy = summarize(legacy_rows, scorer="strict")
    out = _summary(rows)
    out["legacy_type_severity_coarse_recall"] = round(legacy[RECALL], 6)
    out["corrected_minus_legacy_recall"] = round(
        out["strict_instance_multiset"][RECALL] - legacy[RECALL], 6)
    return out


def _tree_arm(model: leakage.TokenTree):
    from .baselines import _verdict_of_types
    return lambda t: _verdict_of_types(model.predict_types(leakage.prompt_text(t)))


def compute(data_dir: str | None = None, results_dir: str | None = None) -> dict:
    started = time.process_time()
    data = Path(data_dir) if data_dir else ROOT / "forge" / "data"
    results = Path(results_dir) if results_dir else ROOT / "results"
    r_eval = _load(str(data / "r0-seed2777.jsonl"))
    r_train = _load(str(data / "r-train.jsonl"))
    fixed_train = _load(str(data / "train.jsonl"))

    audit_files = {
        "golden.jsonl": _load(str(data / "golden.jsonl")),
        "train.jsonl": fixed_train,
        "val.jsonl": _load(str(data / "val.jsonl")),
        "r0-seed2777.jsonl": r_eval,
        "r-train.jsonl": r_train,
        "r-val.jsonl": _load(str(data / "r-val.jsonl")),
    }
    duplicate_audit = {}
    for name, tasks in audit_files.items():
        affected = extra = 0
        for t in tasks:
            counts = Counter((v.type.value, v.severity.value) for v in t.expected.violations)
            hit = {n for n in counts.values() if n > 1}
            affected += bool(hit)
            extra += sum(n - 1 for n in hit)
        duplicate_audit[name] = {"n_tasks": len(tasks),
                                 "tasks_with_duplicate_type_severity_instances": affected,
                                 "hidden_duplicate_instances": extra}

    duplicate_tasks = []
    for t in r_eval:
        counts = Counter((v.type.value, v.severity.value) for v in t.expected.violations)
        dup = {k: n for k, n in counts.items() if n > 1}
        if dup:
            duplicate_tasks.append({"task_id": t.task_id,
                                    "duplicates": {f"{k[0]}/{k[1]}": n for k, n in sorted(dup.items())}})

    corrected_label_changes = 0
    valid_ab_missing = 0
    for t in r_eval:
        corrected = verify_pre_round82(t.form)
        key = lambda verdict: sorted((v.type.value, v.severity.value, oracle_cause(v))
                                     for v in verdict.violations)
        if (corrected.verdict, key(corrected)) != (t.expected.verdict, key(t.expected)):
            corrected_label_changes += 1
        if any(d.list_type in ("A", "B") and DOC_LIST.get(d.doc_type) == d.list_type
               and not d.expiration for d in t.form.documents):
            valid_ab_missing += 1

    r_texts = [leakage.prompt_text(t) for t in r_train]
    fixed_texts = [leakage.prompt_text(t) for t in fixed_train]
    tree_r = leakage.TokenTree().fit(r_texts, leakage.label_matrix(r_train))
    tree_fixed = leakage.TokenTree().fit(fixed_texts, leakage.label_matrix(fixed_train))
    arms0 = make_arms(r_train)
    text_arms = {
        "flag_every_type": arms0["flag_every_type"],
        "literal_heuristic": literal_heuristic,
        "token_tree_randomized_train": _tree_arm(tree_r),
        "token_tree_fixed_train": _tree_arm(tree_fixed),
        "prompt_text_to_oracle_legacy_oracle":
            lambda t: prompt_text_to_oracle(t, verify_legacy_missing_expiration),
    }
    text = {name: _score_arm(arm, r_eval) for name, arm in text_arms.items()}

    record_path = results / "ocr-rapidocr-r0-400.jsonl"
    image = None
    if record_path.exists():
        subset = r_eval[:400]
        record = page_ocr.load_record(str(record_path))
        lines = {t.task_id: page_ocr.lines_of(record[t.task_id]) for t in subset}
        image = {
            "n_tasks": len(subset),
            "ocr_parse_verify_legacy_oracle": _score_arm(
                lambda t: page_ocr.page_to_oracle(lines[t.task_id], verify_legacy_missing_expiration),
                subset),
            "flag_every_type": _score_arm(arms0["flag_every_type"], subset),
        }

    checker = second_checker.differential(
        [t.form.model_dump(mode="json") for t in r_eval],
        verify_fn=verify_legacy_missing_expiration,
        check_rows_fn=second_checker.check_rows_legacy_missing_expiration)

    obj = {
        "study": "R0-INSTANCE-CORRECTED-R13",
        "status": "post hoc additive corrected-scorer analysis; raw randomized-domain data and committed domain study unchanged",
        "statistical_unit": "task",
        "scoring": {
            "corrected": "cause-aware violation-instance multiset; exactness requires the exposed cause",
            "legacy": "pre-round-13 type/severity-set scorer shown only as a named comparison",
        },
        "oracle": "committed legacy missing-expiration oracle, retained to isolate scorer effects; not a validated legal rule",
        "inputs": {
            "r0": _file_info(str(data / "r0-seed2777.jsonl"), r_eval),
            "r_train": _file_info(str(data / "r-train.jsonl"), r_train),
            "fixed_train": _file_info(str(data / "train.jsonl"), fixed_train),
        },
        "duplicate_instance_audit_non_i9_files": duplicate_audit,
        "legacy_coarse_scoring_exposure": {
            "n_tasks": len(r_eval),
            "n_tasks_with_duplicate_type_severity_instances": len(duplicate_tasks),
            "tasks": duplicate_tasks,
        },
        "second_checker_instance_multiplicity": checker,
        "missing_expiration_context": {
            "n_tasks_with_valid_list_ab_document_missing_expiration": valid_ab_missing,
            "n_tasks_whose_label_would_change_under_corrected_oracle": corrected_label_changes,
            "note": "the arm replay above intentionally keeps the legacy oracle so the table isolates scorer semantics",
        },
        "text_channel_R0": text,
        "image_only_R0_first400": image,
        "cpu_seconds": round(time.process_time() - started, 3),
        "external_validation": "none: synthetic tasks only; no practitioner/legal labels",
    }
    return json.loads(json.dumps(obj))


def render_tables(obj=None) -> str:
    obj = obj or json.loads(OUT.read_text())
    exp = obj["legacy_coarse_scoring_exposure"]
    miss = obj["missing_expiration_context"]
    lines = [
        "Round-13 additive R0 corrected-scorer analysis (`results/r0-instance-corrected-analysis.json`). "
        "Rows replay the same no-model/text-channel arms and the committed OCR record with the legacy oracle unchanged, "
        "changing only the scorer to the cause-aware instance multiset. Legacy coarse recall is shown only as a named comparison. "
        "Exact instance-multiset intervals are Clopper-Pearson independent-trial intervals; tasks can cluster.",
        "",
        "| Measure | Count |",
        "|---|---:|",
        f"| R0 tasks with duplicate `(type,severity)` oracle instances | {exp['n_tasks_with_duplicate_type_severity_instances']} of {exp['n_tasks']} |",
        f"| Fixed-domain golden/train/val tasks with duplicate instances | {sum(obj['duplicate_instance_audit_non_i9_files'][k]['tasks_with_duplicate_type_severity_instances'] for k in ('golden.jsonl','train.jsonl','val.jsonl'))} |",
        f"| Randomized train/val tasks with duplicate instances | {obj['duplicate_instance_audit_non_i9_files']['r-train.jsonl']['tasks_with_duplicate_type_severity_instances']} / {obj['duplicate_instance_audit_non_i9_files']['r-val.jsonl']['tasks_with_duplicate_type_severity_instances']} |",
        f"| R0 forms where second checker disagrees on instance/cause multiset | {obj['second_checker_instance_multiplicity']['n_forms_disagreeing']} of {exp['n_tasks']} |",
        f"| R0 tasks with valid List A/B document missing expiration (context) | {miss['n_tasks_with_valid_list_ab_document_missing_expiration']} of {exp['n_tasks']} |",
        f"| R0 labels that would change under the corrected oracle (context) | {miss['n_tasks_whose_label_would_change_under_corrected_oracle']} of {exp['n_tasks']} |",
        "",
        "| Arm / R0 replay | Legacy coarse recall | Corrected instance recall | Δ corrected−legacy | Exact instance multiset |",
        "|---|---:|---:|---:|---:|",
    ]
    labels = {
        "flag_every_type": "Flag every type",
        "literal_heuristic": "Literal heuristic",
        "token_tree_randomized_train": "Token tree, randomized train",
        "token_tree_fixed_train": "Token tree, fixed train",
        "prompt_text_to_oracle_legacy_oracle": "Prompt text → regex → legacy oracle",
    }
    for name, label in labels.items():
        x = obj["text_channel_R0"][name]
        e = x["exact_instance_multiset"]
        lines.append(f"| {label} | {x['legacy_type_severity_coarse_recall']:.3f} | "
                     f"{x['strict_instance_multiset']['severity_weighted_recall']:.3f} | "
                     f"{x['corrected_minus_legacy_recall']:+.3f} | {e['value']:.3f} "
                     f"[{e['exact_binomial_ci95'][0]:.3f}, {e['exact_binomial_ci95'][1]:.3f}] |")
    im = obj.get("image_only_R0_first400")
    if im:
        x = im["ocr_parse_verify_legacy_oracle"]
        e = x["exact_instance_multiset"]
        lines.append(f"| OCR → parser → legacy oracle, first {im['n_tasks']} | "
                     f"{x['legacy_type_severity_coarse_recall']:.3f} | "
                     f"{x['strict_instance_multiset']['severity_weighted_recall']:.3f} | "
                     f"{x['corrected_minus_legacy_recall']:+.3f} | {e['value']:.3f} "
                     f"[{e['exact_binomial_ci95'][0]:.3f}, {e['exact_binomial_ci95'][1]:.3f}] |")
    return "\n".join(lines)


@click.command()
@click.option("--data", "data_dir", default=None)
@click.option("--results", "results_dir", default=None)
@click.option("--out", "out_path", default=None, type=click.Path(path_type=Path))
@click.option("--check", "check_path", default=None, type=click.Path(path_type=Path))
def cli(data_dir, results_dir, out_path, check_path):
    obj = compute(data_dir, results_dir)
    if check_path:
        committed = json.loads(check_path.read_text())
        a = {k: v for k, v in obj.items() if k != "cpu_seconds"}
        b = {k: v for k, v in committed.items() if k != "cpu_seconds"}
        if a != b:
            bad = [k for k in a if a.get(k) != b.get(k)]
            raise SystemExit(f"{check_path}: corrected R0 analysis differs on {bad}")
        click.echo(f"ok: {check_path} matches the corrected R0 replay")
    if out_path or not check_path:
        path = out_path or OUT
        path.write_text(json.dumps(obj, indent=2, sort_keys=True) + "\n")
        click.echo(f"wrote {path}")


if __name__ == "__main__":
    cli()
