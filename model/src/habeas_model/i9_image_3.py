"""I9-IMG 3 study: offline replay of the admitted records (`i9_protocol_3.py`).

Calls no model. Every cell is scored under the tolerant reading (primary) and
the strict reading of I9-IMG 2. An arm with no record is `not run`.

    python -m habeas_model.i9_image_3 --results results --out results/i9-image-3-study.json
"""
from __future__ import annotations

import json
import os
import random
from collections.abc import Mapping, Sequence
from typing import Any

import click
from habeas_forge import i9_layout as L
from habeas_forge.i9_layout_b import draw_b
from habeas_forge.schema import Task
from habeas_forge.score import score_predictions
from habeas_forge.verify import verify

from . import i9_protocol_3 as P
from .i9_common import load_tasks
from .i9_read import MARK_KEYS, TEXT_KEYS, ocr_fields, predict, template_boxes, vlm_fields
from .i9_score import field_match
from .i9_tolerant import tolerant_fields
from .i9img2_stats import exact_rate_summary, holm_adjust, sign_flip_p
from .i9img3_recorder import d_results, ocr_name, seed_ancestry_errors, tasks_path

STUDY = "results/i9-image-3-study.json"
READINGS = ("tolerant", "strict")


def page_row(task: Task, fields: Mapping[str, str]) -> dict[str, Any]:
    """One page: audit exact, and field counts against what is on the page."""
    truth = L.fields(task.form)
    hit = {k: field_match(fields[k], truth[k]) for k in L.FIELD_KEYS}
    filled = [k for k in TEXT_KEYS if truth[k]]
    empty = [k for k in TEXT_KEYS if not truth[k]]
    said = [k for k in TEXT_KEYS if fields[k]]
    tp = sum(hit[k] for k in said if truth[k])
    absent = [k for k in L.FIELD_KEYS if truth[k] in ("", "none")]

    def exact(f: Mapping[str, str]) -> bool:
        return bool(score_predictions(task.expected, predict(dict(f), verify))["exact_instance_multiset"])
    return {"task_id": task.task_id, "exact": exact(fields),
            # Replays: the same answers with every absent value (empty text box, mark with no box marked)
            # replaced by the truth, or every present value replaced by the truth.
            "exact_absent_corrected": exact({**fields, **{k: truth[k] for k in absent}}),
            "exact_present_corrected": exact({**fields, **{k: truth[k] for k in L.FIELD_KEYS if k not in absent}}),
            "m_filled": sum(hit[k] for k in filled), "n_filled": len(filled),
            "m_empty": sum(hit[k] for k in empty), "n_empty": len(empty),
            "m_marks": sum(hit[k] for k in MARK_KEYS), "n_marks": len(MARK_KEYS),
            "all_right": all(hit.values()), "tp": tp, "fp": len(said) - tp, "fn": len(filled) - tp}


def _ratio(rows: Sequence[Mapping[str, Any]], num: str, den: str) -> float | None:
    d = sum(r[den] for r in rows)
    return round(sum(r[num] for r in rows) / d, 4) if d else None


def summary(rows: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    tp, fp, fn = (sum(r[k] for r in rows) for k in ("tp", "fp", "fn"))
    prec = tp / (tp + fp) if tp + fp else None
    rec = tp / (tp + fn) if tp + fn else None
    return {"n_pages": len(rows), "audit_exact": exact_rate_summary([r["exact"] for r in rows]),
            "audit_exact_absent_corrected": exact_rate_summary([r["exact_absent_corrected"] for r in rows]),
            "audit_exact_present_corrected": exact_rate_summary([r["exact_present_corrected"] for r in rows]),
            "all_fields_right": exact_rate_summary([r["all_right"] for r in rows]),
            "filled_boxes_matched": _ratio(rows, "m_filled", "n_filled"),
            "empty_boxes_matched": _ratio(rows, "m_empty", "n_empty"),
            "marks_matched": _ratio(rows, "m_marks", "n_marks"),
            "text_field_precision": None if prec is None else round(prec, 4),
            "text_field_recall": None if rec is None else round(rec, 4),
            "text_field_f1": None if not prec or not rec else round(2 * prec * rec / (prec + rec), 4)}


def paired(a: Sequence[float], b: Sequence[float]) -> dict[str, Any]:
    """a − b per page: mean difference, paired percentile bootstrap, two-sided sign-flip p."""
    d = [x - y for x, y in zip(a, b, strict=True)]
    n = len(d)
    rng = random.Random(P.BOOTSTRAP_SEED)
    boots = sorted(sum(d[rng.randrange(n)] for _ in range(n)) / n for _ in range(P.BOOTSTRAP_B))
    return {"n_pages": n, "a": round(sum(a) / n, 4), "b": round(sum(b) / n, 4), "diff": round(sum(d) / n, 4),
            "ci95": [round(boots[int(0.025 * P.BOOTSTRAP_B)], 4), round(boots[int(0.975 * P.BOOTSTRAP_B) - 1], 4)],
            "sign_flip_p": sign_flip_p(d, P.SIGN_FLIP_DRAWS, P.BOOTSTRAP_SEED)}


def _exact(rows: Sequence[Mapping[str, Any]], n: int | None = None) -> list[float]:
    return [float(r["exact"]) for r in (rows if n is None else rows[:n])]


def load_cell(results_dir: str, arm: str, ps: str, v: int, cond: str, tasks: Sequence[Task]) -> dict[str, list[dict[str, Any]]] | None:
    path = os.path.join(d_results(results_dir), P.record_name(arm, ps, v, cond))
    if not os.path.exists(path):
        return None
    comp: dict[str, dict[str, str]] = {}
    with open(path, encoding="utf-8") as f:
        for line in f:
            r = json.loads(line)
            comp.setdefault(r["task_id"], {})[r["field"]] = r["completion"]
    n = next(n for s, w, n in P.grid(arm) if (s, w) == (ps, v))
    if [t.task_id for t in tasks[:n]] != list(comp) or any(set(c) != set(L.FIELD_KEYS) for c in comp.values()):
        raise ValueError(f"{path}: not the registered grid")
    return {"tolerant": [page_row(t, tolerant_fields(comp[t.task_id], L.FIELD_KEYS)) for t in tasks[:n]],
            "strict": [page_row(t, vlm_fields(dict(comp[t.task_id]), strict_evidence=True)) for t in tasks[:n]]}


def compute(results_dir: str) -> dict[str, Any]:
    errors = seed_ancestry_errors(results_dir)
    if errors:
        raise ValueError("seed-5521 custody fails: " + "; ".join(errors))
    tasks = load_tasks(tasks_path(results_dir))
    if len(tasks) != P.TEST_N:
        raise ValueError("task file is not the registered grid")
    boxes = {"A": template_boxes(), "B": draw_b(tasks[0].form)[1]}
    ocr: dict[str, list[dict[str, Any]]] = {}
    for arm, _ps, template in P.OCR_ARMS:
        path = os.path.join(d_results(results_dir), ocr_name(arm))
        if os.path.exists(path):
            with open(path, encoding="utf-8") as f:
                raws = [json.loads(line) for line in f]
            if [r["task_id"] for r in raws] != [t.task_id for t in tasks]:
                raise ValueError(f"{path}: not the registered grid")
            ocr[arm] = [page_row(t, ocr_fields(r, boxes[template], strict_evidence=True))
                        for t, r in zip(tasks, raws, strict=True)]
    pass_exact = [float(not t.expected.violations) for t in tasks]
    cells: dict[str, dict[str, dict[str, list[dict[str, Any]]]]] = {}
    for arm in P.READERS:
        got = {f"{ps}.w{v}.{c}": load_cell(results_dir, arm, ps, v, c, tasks)
               for ps, v, _n in P.grid(arm) for c in P.CONDITIONS}
        if all(x is None for x in got.values()):
            continue
        if any(x is None for x in got.values()):
            raise ValueError(f"{arm}: partial record set; refusing a partial arm")
        cells[arm] = {k: v for k, v in got.items() if v is not None}

    def ex(arm: str, cell: str, n: int | None = None, reading: str = P.PRIMARY_READING) -> list[float]:
        return _exact(cells[arm][cell][reading], n)

    tests: dict[str, dict[str, Any] | None] = {h: None for h in P.HOLM_FAMILY}
    for name in P.HOLM_FAMILY:
        g, who = name.split(":")
        if g == "G6":
            if P.LARGE in cells and "qwen3vl8b" in cells:
                tests[name] = paired(ex(P.LARGE, f"B.w0.{who}"), ex("qwen3vl8b", f"B.w0.{who}"))
            continue
        if who not in cells:
            continue
        if g == "G1":
            tests[name] = paired(ex(who, "B.w0.empty"), ex(who, "B.w0.plain"))
        elif g == "G3":
            tests[name] = paired(ex(who, "B.w0.empty"), ex(who, "BS.w0.empty"))
        elif g == "G4" and "ocr_templateA_on_B" in ocr:
            tests[name] = paired(ex(who, "B.w0.empty"), _exact(ocr["ocr_templateA_on_B"]))
        elif g == "G5" and "ocr_templateB_on_B" in ocr:
            tests[name] = paired(_exact(ocr["ocr_templateB_on_B"]), ex(who, "B.w0.empty"))
        elif g == "G8":
            rows = cells[who]["B.w0.plain"][P.PRIMARY_READING]
            tests[name] = paired([float(r["exact_absent_corrected"]) for r in rows],
                                 [float(r["exact_present_corrected"]) for r in rows])
        elif g == "G7":
            n = P.PARAPHRASE_N
            mean = {c: [sum(x) / len(P.VARIANTS) for x in zip(*(ex(who, f"B.w{v}.{c}", n) for v in P.VARIANTS), strict=True)]
                    for c in P.CONDITIONS}
            tests[name] = paired(mean["empty"], mean["plain"])
    holm = holm_adjust({h: (None if t is None else t["sign_flip_p"]) for h, t in tests.items()}, P.HOLM_FAMILY)
    hyp = {h: ({"status": "not run"} if t is None else
               {**t, "holm_p": holm[h], "predicted": P.PREDICTIONS[h.split(":")[0]],
                "met": bool(t["diff"] > 0 and holm[h] is not None and holm[h] < P.ALPHA)})
           for h, t in tests.items()}
    descriptive: dict[str, Any] = {}
    for arm, cs in cells.items():
        d: dict[str, Any] = {}
        for cond in P.CONDITIONS:
            n = len(cs[f"B.w0.{cond}"]["tolerant"])
            d[f"pass_minus_reader_B_{cond}"] = paired(pass_exact[:n], ex(arm, f"B.w0.{cond}"))
            if f"A.w0.{cond}" in cs:
                m = len(cs[f"A.w0.{cond}"]["tolerant"])
                d[f"layoutA_minus_layoutB_{cond}"] = paired(ex(arm, f"A.w0.{cond}"), ex(arm, f"B.w0.{cond}", m))
            if f"BS.w0.{cond}" in cs:
                d[f"clean_minus_scan_{cond}"] = paired(ex(arm, f"B.w0.{cond}"), ex(arm, f"BS.w0.{cond}"))
            if f"B.w1.{cond}" in cs:
                rates = [round(sum(ex(arm, f"B.w{v}.{cond}", P.PARAPHRASE_N)) / P.PARAPHRASE_N, 4) for v in P.VARIANTS]
                d[f"wording_audit_exact_{cond}"] = {"n_pages": P.PARAPHRASE_N, "by_wording": rates,
                                                    "range": round(max(rates) - min(rates), 4)}
        descriptive[arm] = d
    return {"study": "I9-IMG 3", "status": "measured" if cells else "not run",
            "protocol": {"seed": P.TEST_SEED, "n": P.TEST_N, "freeze_tag": P.FREEZE_TAG,
                         "primary_reading": P.PRIMARY_READING, "holm_family": list(P.HOLM_FAMILY),
                         "p_value_floor": round(1 / (P.SIGN_FLIP_DRAWS + 1), 6), "alpha": P.ALPHA},
            "floors": {"pass_always": {"audit_exact": exact_rate_summary([bool(x) for x in pass_exact])}},
            "ocr": {arm: summary(rows) for arm, rows in ocr.items()},
            "readers": {arm: {cell: {r: summary(rows[r]) for r in READINGS} for cell, rows in cs.items()}
                        for arm, cs in cells.items()},
            "not_run": [a for a in P.READERS if a not in cells],
            "hypotheses": hyp, "descriptive": descriptive}


@click.command()
@click.option("--results", "results_dir", default="results")
@click.option("--out", default=None)
@click.option("--check", default=None)
def cli(results_dir: str, out: str | None, check: str | None) -> None:
    text = json.dumps(compute(results_dir), indent=1, sort_keys=True) + "\n"
    if check:
        with open(check, encoding="utf-8") as f:
            if f.read() != text:
                raise click.ClickException(f"{check} differs from the admitted records")
        click.echo(f"ok: {check} matches the admitted records")
    elif out:
        with open(out, "w", encoding="utf-8") as f:
            f.write(text)
        click.echo(f"wrote {out}")
    else:
        click.echo(text)


if __name__ == "__main__":
    cli()
