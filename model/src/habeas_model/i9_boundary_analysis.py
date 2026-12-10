"""Round-85 additive boundary-degenerate interval analysis for I9-IMG.

This module replays committed reader records under the already committed
corrected analysis path. It never edits frozen study bytes and never converts
a weighted ratio into a Bernoulli proportion. Its exact intervals are limited
to explicitly named binary audit events with explicit trial units.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import click
from habeas_forge.boundary_stats import assess_bootstrap_interval, bernoulli_audit_bound, binary_proportion_bootstrap_record, ratio_bootstrap_record
from habeas_forge.score import bootstrap_ci

from . import corrected_analysis as C
from . import i9_image as I
from . import i9_protocol as P

ROOT = Path(__file__).resolve().parents[3]
RESULTS = ROOT / "results"
OUT = RESULTS / "i9-image-boundary-analysis.json"
RAW_STUDY = RESULTS / "i9-image-study.json"
CORRECTED = RESULTS / "i9-image-corrected-analysis.json"

CLUSTERING_CAVEAT = ("the exact calculation treats pages as independent Bernoulli trials; "
                     "if generation or reader behavior clusters outcomes, the exact interval "
                     "can be too narrow, and it is still not a bound on the weighted ratio")
POST_HOC_CAVEAT = ("the event is named for post hoc boundary auditing after frozen outcomes; "
                   "the exact arithmetic is not a pre-registered multiplicity-controlled decision rule")

CORRECTED_METRICS: dict[str, dict[str, str]] = {
    "severity_weighted_recall": {
        "estimand": "sum of caught severity weight / sum of expected severity weight across pages",
        "estimand_kind": "weighted_ratio",
    },
    "false_positives_per_task": {
        "estimand": "false-positive violation rows / pages",
        "estimand_kind": "count_rate",
    },
    "verdict_accuracy": {
        "estimand": "pages with correct PASS/FLAG verdict / pages",
        "estimand_kind": "binary_task_proportion",
    },
}

FROZEN_METRICS: dict[str, dict[str, str]] = {
    "exact_set": {
        "estimand": "legacy exact type/severity-set equality per page",
        "estimand_kind": "binary_task_proportion",
    },
    "severity_weighted_recall": CORRECTED_METRICS["severity_weighted_recall"],
    "false_positives_per_task": CORRECTED_METRICS["false_positives_per_task"],
    "verdict_accuracy": CORRECTED_METRICS["verdict_accuracy"],
    "parse_rate": {
        "estimand": "pages yielding a parseable prediction / pages",
        "estimand_kind": "binary_task_proportion",
    },
    "field_match_all": {
        "estimand": "matching field cells / all field cells aggregated over pages",
        "estimand_kind": "ratio_of_sums",
    },
    "field_match_filled": {
        "estimand": "matching filled field cells / filled field cells aggregated over pages",
        "estimand_kind": "ratio_of_sums",
    },
    "field_match_empty": {
        "estimand": "matching empty field cells / empty field cells aggregated over pages",
        "estimand_kind": "ratio_of_sums",
    },
    "field_match_marks": {
        "estimand": "matching checkbox/mark cells / checkbox/mark cells aggregated over pages",
        "estimand_kind": "ratio_of_sums",
    },
}


def canonical_text(obj: dict[str, Any]) -> str:
    """The artifact's deterministic byte representation."""
    return json.dumps(obj, indent=2, sort_keys=True) + "\n"


def _rel_source(path: Path) -> dict[str, str]:
    return {"path": str(path.relative_to(ROOT)), "sha256": I.sha256_file(str(path))}


def _sources(raw: dict[str, Any]) -> dict[str, Any]:
    tag = I.tag_of(P.TEST_SEED, P.TEST_N)
    out: dict[str, Any] = {
        "tasks": _rel_source(RESULTS / "i9-image" / f"{tag}.tasks.jsonl"),
        "frozen_study": _rel_source(RAW_STUDY),
        "corrected_analysis": _rel_source(CORRECTED),
    }
    for name in ("ocr", "vlm", "blank"):
        rec = raw["records"][name]
        path = RESULTS / rec["file"]
        out[name] = {"path": str(path.relative_to(ROOT)), "sha256": I.sha256_file(str(path)),
                     "sha256_in_frozen_study": rec["sha256"]}
    return out


def _ratio(num: float, den: float) -> float | None:
    return round(num / den, 6) if den else None


def _corrected_point(rows: list[dict[str, Any]], metric: str) -> float | None:
    scores = [r["strict"] for r in rows]
    if metric == "severity_weighted_recall":
        return _ratio(sum(s["caught"] for s in scores), sum(s["total"] for s in scores))
    if metric == "false_positives_per_task":
        return _ratio(sum(s["fp"] for s in scores), float(len(scores)))
    if metric == "verdict_accuracy":
        return _ratio(sum(s["verdict_correct"] for s in scores), float(len(scores)))
    raise KeyError(metric)


def _corrected_metric_record(metric: str, rows: list[dict[str, Any]], boot: dict[str, Any]) -> dict[str, Any]:
    meta = CORRECTED_METRICS[metric]
    unit = "task/page; the percentile bootstrap resamples whole tasks/pages"
    value = _corrected_point(rows, metric)
    ci95 = boot[metric]
    if meta["estimand_kind"] == "binary_task_proportion":
        return binary_proportion_bootstrap_record(estimand=meta["estimand"], unit=unit,
                                                  value=value, ci95=ci95,
                                                  level=boot["level"])
    upper_boundary = None if meta["estimand_kind"] == "count_rate" else 1.0
    return ratio_bootstrap_record(estimand=meta["estimand"], estimand_kind=meta["estimand_kind"],
                                  unit=unit, value=value, ci95=ci95,
                                  level=boot["level"], upper_boundary=upper_boundary)


def _miss_audit(rows: list[dict[str, Any]]) -> dict[str, Any]:
    violation_rows = [r for r in rows if r["strict"]["total"] > 0.0]
    k = sum(1 for r in violation_rows if r["strict"]["caught"] < r["strict"]["total"] - 1e-12)
    out = bernoulli_audit_bound(
        event="any_expected_severity_weight_missed",
        definition=("on a violation-bearing page, corrected strict caught severity weight is "
                    "below expected severity weight by any positive amount"),
        unit="violation-bearing task/page",
        k_events=k,
        n_trials=len(violation_rows),
        alpha=P.ALPHA,
        clustering_caveat=CLUSTERING_CAVEAT,
    )
    out["n_tasks_in_arm"] = len(rows)
    out["n_excluded_no_expected_severity_weight"] = len(rows) - len(violation_rows)
    out["reconstruction"] = "deterministic replay of strict.caught and strict.total in committed reader rows"
    out["post_hoc_caveat"] = POST_HOC_CAVEAT
    return out


def _existing_exact_instance_record(arm: dict[str, Any]) -> dict[str, Any]:
    exact = arm["exact_instance_multiset"]
    return {
        "estimand": "exact cause-aware violation-instance multiset equality per page",
        "estimand_kind": "binary_task_proportion",
        "unit": "task/page",
        "value": exact["value"],
        "k_successes": exact["k"],
        "n_trials": arm["n_tasks"],
        "exact_clopper_pearson_ci95": exact["exact_binomial_ci95"],
        "provenance": "copied programmatically from results/i9-image-corrected-analysis.json",
        "clustering_caveat": CLUSTERING_CAVEAT,
    }


def _corrected_arms(rows_by_arm: dict[str, list[dict[str, Any]]], corrected: dict[str, Any]) -> dict[str, Any]:
    arms: dict[str, Any] = {}
    for name in sorted(rows_by_arm):
        rows = rows_by_arm[name]
        scores = [r["strict"] for r in rows]
        boot = bootstrap_ci(scores, B=500, seed=0)
        committed_boot = corrected["corrected_arms"][name]["bootstrap_ci95_task_unit"]
        if boot != committed_boot:
            raise RuntimeError(f"{name}: replayed corrected bootstrap differs from committed corrected analysis")
        metrics = {metric: _corrected_metric_record(metric, rows, boot) for metric in sorted(CORRECTED_METRICS)}
        arms[name] = {
            "n_tasks": len(rows),
            "ratio_and_rate_metrics": {
                metric: metrics[metric] for metric in ("severity_weighted_recall", "false_positives_per_task")
            },
            "binary_task_proportion_metrics": {"verdict_accuracy": metrics["verdict_accuracy"]},
            "bernoulli_audit_events": {"any_expected_severity_weight_missed": _miss_audit(rows)},
            "existing_binary_exact_intervals": {
                "exact_instance_multiset": _existing_exact_instance_record(corrected["corrected_arms"][name])
            },
        }
    return arms


def _frozen_exact_context(metric: str, cell: dict[str, Any]) -> dict[str, Any]:
    kind = FROZEN_METRICS[metric]["estimand_kind"]
    if kind in {"weighted_ratio", "ratio_of_sums", "count_rate"}:
        return {
            "exact_interval_context": "no exact Bernoulli bound is defined for this ratio/rate estimand",
        }
    if "exact_binomial_ci95" in cell:
        return {
            "exact_interval_context": ("the frozen artifact already carries an exact-binomial interval "
                                       "for this binary per-page proportion; it is not a ratio bound"),
            "existing_exact_binomial_ci95": cell["exact_binomial_ci95"],
        }
    return {
        "exact_interval_context": ("binary per-page proportion; no new exact interval is computed in "
                                   "this post hoc boundary scan"),
    }


def _frozen_scan(raw: dict[str, Any]) -> dict[str, Any]:
    cells = []
    for arm_name in sorted(raw["arms"]):
        arm = raw["arms"][arm_name]
        for metric in sorted(FROZEN_METRICS):
            cell = arm.get(metric)
            if not isinstance(cell, dict) or "ci95" not in cell:
                continue
            upper_boundary = None if FROZEN_METRICS[metric]["estimand_kind"] == "count_rate" else 1.0
            assessment = assess_bootstrap_interval(cell["ci95"], upper_boundary=upper_boundary)
            if not assessment["degenerate_boundary"]:
                continue
            row = {
                "arm": arm_name,
                "metric": metric,
                "value": cell.get("value"),
                "bootstrap_ci95": cell["ci95"],
                "estimand": FROZEN_METRICS[metric]["estimand"],
                "estimand_kind": FROZEN_METRICS[metric]["estimand_kind"],
                "boundary": assessment["boundary"],
                "interpretation": assessment["interpretation"],
            }
            row.update(_frozen_exact_context(metric, cell))
            cells.append(row)
    by_kind: dict[str, int] = {}
    for cell in cells:
        by_kind[cell["estimand_kind"]] = by_kind.get(cell["estimand_kind"], 0) + 1
    return {
        "scope": "zero-width ci95 cells at probability boundaries in the frozen committed study arms",
        "bootstrap": raw["protocol"]["bootstrap"],
        "n_degenerate_boundary_cells": len(cells),
        "n_degenerate_boundary_cells_by_estimand_kind": dict(sorted(by_kind.items())),
        "degenerate_boundary_cells": cells,
    }


def _frozen_contrast_scan(raw: dict[str, Any]) -> dict[str, Any]:
    """Scan paired-contrast bootstrap cells without calling them Bernoulli.

    A difference of two proportions or ratios is itself neither a Bernoulli
    trial nor a probability. Bounded component proportions give the difference
    edges -1 and 1; count-rate differences have no finite configured edge.
    """
    cells = []
    for contrast_name in sorted(raw["contrasts"]):
        contrast = raw["contrasts"][contrast_name]
        for metric in sorted(FROZEN_METRICS):
            cell = contrast.get(metric)
            if not isinstance(cell, dict) or "ci95" not in cell:
                continue
            component_kind = FROZEN_METRICS[metric]["estimand_kind"]
            if component_kind == "count_rate":
                lower_boundary = upper_boundary = None
            else:
                lower_boundary, upper_boundary = -1.0, 1.0
            assessment = assess_bootstrap_interval(cell["ci95"], lower_boundary, upper_boundary)
            if not assessment["zero_width"]:
                continue
            cells.append({
                "contrast": contrast_name,
                "metric": metric,
                "a": cell.get("a"),
                "b": cell.get("b"),
                "diff": cell.get("diff"),
                "bootstrap_ci95": cell["ci95"],
                "component_estimand_kind": component_kind,
                "estimand_kind": f"paired_difference_of_{component_kind}",
                "boundary": assessment["boundary"],
                "degenerate_boundary": assessment["degenerate_boundary"],
                "interpretation": assessment["interpretation"],
                "exact_interval_context": "a paired difference is not a Bernoulli proportion; no exact Bernoulli bound is defined for it",
            })
    boundary_cells = [c for c in cells if c["degenerate_boundary"]]
    return {
        "scope": "zero-width ci95 cells in the frozen committed study paired contrasts; interior zero-width cells are shown without being called boundary-degenerate",
        "n_zero_width_cells": len(cells),
        "n_degenerate_boundary_cells": len(boundary_cells),
        "zero_width_cells": cells,
    }


def _corrected_scan(arms: dict[str, Any]) -> dict[str, Any]:
    cells = []
    groups = ("ratio_and_rate_metrics", "binary_task_proportion_metrics")
    for arm_name in sorted(arms):
        for group in groups:
            for metric, cell in sorted(arms[arm_name][group].items()):
                assessment = cell["bootstrap_assessment"]
                if assessment["degenerate_boundary"]:
                    cells.append({
                        "arm": arm_name,
                        "metric": metric,
                        "value": cell["value"],
                        "bootstrap_ci95": cell["bootstrap_ci95"],
                        "estimand_kind": cell["estimand_kind"],
                        "boundary": assessment["boundary"],
                        "exact_bound_status": cell["exact_bound_status"],
                    })
    by_kind: dict[str, int] = {}
    for cell in cells:
        by_kind[cell["estimand_kind"]] = by_kind.get(cell["estimand_kind"], 0) + 1
    return {
        "n_degenerate_boundary_cells": len(cells),
        "n_degenerate_boundary_cells_by_estimand_kind": dict(sorted(by_kind.items())),
        "degenerate_boundary_cells": cells,
    }


def compute() -> dict[str, Any]:
    """Compute the deterministic additive boundary-analysis object."""
    raw = json.loads(RAW_STUDY.read_text())
    corrected = json.loads(CORRECTED.read_text())
    tasks = C._load_tasks()
    rows_by_arm, _, _ = C._readers(tasks)
    arms = _corrected_arms(rows_by_arm, corrected)
    corrected_scan = _corrected_scan(arms)
    frozen_scan = _frozen_scan(raw)
    frozen_contrast_scan = _frozen_contrast_scan(raw)
    return {
        "artifact_schema": "i9-image-boundary-analysis-v1",
        "study": "I9-IMG-BOUNDARY-R85",
        "status": "post hoc additive boundary analysis; committed raw tasks, reader records, frozen study, and corrected analysis unchanged",
        "scope": {
            "corrected_replay": "boundary schema and Bernoulli audit events are computed on the corrected additive replay",
            "frozen_study_scan": "the immutable pre-correction study is scanned only to label existing degenerate displays",
            "external_validation": "none: no practitioner/legal labels and no real Form I-9 artifacts are present",
        },
        "statistical_policy": {
            "degenerate_boundary": "a zero-width percentile bootstrap interval at a configured estimand boundary is labelled as a resampling degeneracy, not a finite-sample confidence statement; probability-like ratios use edges 0 and 1, while count rates have only the lower edge 0",
            "ratio_estimands": "no exact Bernoulli upper or lower bound is reported for weighted-ratio, ratio-of-sums, or count-rate estimands",
            "bernoulli_audit_events": "exact Clopper-Pearson intervals are reported only for separately named binary events with explicit trial units",
            "paired_differences": "a paired difference of proportions or ratios is not itself a Bernoulli proportion; zero-width interior contrast intervals are labelled without calling them boundary-degenerate",
            "clustering": CLUSTERING_CAVEAT,
            "post_hoc_selection": POST_HOC_CAVEAT,
        },
        "byte_determinism": {
            "canonicalization": "json.dumps(obj, indent=2, sort_keys=True) plus one trailing newline",
            "runtime_metadata_fields": "none",
            "check_semantics": "--check compares committed bytes exactly with regeneration bytes",
        },
        "sources": _sources(raw),
        "frozen_study_degenerate_scan": frozen_scan,
        "frozen_study_contrast_zero_width_scan": frozen_contrast_scan,
        "corrected_replay": {
            "unit": "task/page",
            "bootstrap": {"method": "percentile bootstrap over whole tasks/pages", "B": 500, "seed": 0, "level": 0.95},
            "arms": arms,
            "degenerate_scan": corrected_scan,
        },
        "summary": {
            "n_corrected_degenerate_boundary_cells": corrected_scan["n_degenerate_boundary_cells"],
            "n_corrected_degenerate_boundary_cells_by_estimand_kind": corrected_scan["n_degenerate_boundary_cells_by_estimand_kind"],
            "n_frozen_degenerate_boundary_cells": frozen_scan["n_degenerate_boundary_cells"],
            "n_frozen_degenerate_boundary_cells_by_estimand_kind": frozen_scan["n_degenerate_boundary_cells_by_estimand_kind"],
            "n_frozen_contrast_zero_width_cells": frozen_contrast_scan["n_zero_width_cells"],
            "n_frozen_contrast_degenerate_boundary_cells": frozen_contrast_scan["n_degenerate_boundary_cells"],
            "exact_intervals_in_this_artifact": "only named binary Bernoulli audit events or copied existing binary-proportion Clopper-Pearson intervals",
        },
    }


def write(path: Path = OUT) -> dict[str, Any]:
    obj = compute()
    path.write_text(canonical_text(obj))
    return obj


@click.command()
@click.option("--out", "out_path", default=None, type=click.Path(path_type=Path))
@click.option("--check", "check_path", default=None, type=click.Path(path_type=Path))
def cli(out_path: Path | None, check_path: Path | None):
    payload = canonical_text(compute())
    if check_path:
        committed = check_path.read_text()
        if committed != payload:
            raise SystemExit(f"{check_path}: boundary analysis bytes differ from deterministic regeneration")
        click.echo(f"ok: {check_path} matches byte-deterministic boundary regeneration")
    if out_path or not check_path:
        path = out_path or OUT
        path.write_text(payload)
        click.echo(f"wrote {path}")


if __name__ == "__main__":
    cli()
