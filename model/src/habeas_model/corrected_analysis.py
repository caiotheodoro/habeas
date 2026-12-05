"""Round-13 additive corrected analysis of the committed I9-IMG artifacts.

This module never edits the raw seed-1009 task, OCR, or model-completion
records. It replays those records under the corrected oracle and the
cause-aware instance-multiset scorer, and writes one additive JSON artifact.
"""

from __future__ import annotations

import json
import random
import time

import click
from collections import Counter
from pathlib import Path

from habeas_forge import i9_layout as L
from habeas_forge.schema import Verdict, ViolationType
from habeas_forge.score import (bootstrap_ci, exact_binomial_ci, oracle_cause,
                                instance_multiset_exact, score_predictions,
                                score_type_severity_coarse, summarize)
from habeas_forge.verify import DOC_LIST, verify, verify_legacy_missing_expiration

from . import i9_image as I
from . import i9_protocol as P

ROOT = Path(__file__).resolve().parents[3]
RESULTS = ROOT / "results"
OUT = RESULTS / "i9-image-corrected-analysis.json"
RAW_STUDY = RESULTS / "i9-image-study.json"


def _load_tasks():
    return I.load_tasks(str(RESULTS / "i9-image" / f"{I.tag_of(P.TEST_SEED, P.TEST_N)}.tasks.jsonl"))


def _corrected_task(task):
    return task.model_copy(update={"expected": verify(task.form)})


def _predict_corrected(fields):
    """Corrected-reader oracle path: malformed optional dates are malformed
    evidence, not silent absence. Frozen artifacts keep the legacy assembler."""
    try:
        return verify(L.assemble(fields, strict_malformed=True))
    except ValueError:
        return None


def _predict_legacy_assembler(fields):
    try:
        return verify(L.assemble(fields, strict_malformed=False))
    except ValueError:
        return None


def _ratio_rows(rows, key):
    return sum(r[key] for r in rows) / len(rows) if rows else None



def _arm_summary(rows):
    scores = [r["strict"] for r in rows]
    s = summarize(scores, scorer="strict")
    exact = [r["exact_instance_multiset"] for r in rows]
    k = int(sum(exact))
    return {
        "n_tasks": len(rows),
        "exact_instance_multiset": {
            "value": round(_ratio_rows(rows, "exact_instance_multiset"), 4),
            "k": k,
            "exact_binomial_ci95": [round(x, 4) for x in exact_binomial_ci(k, len(rows))],
        },
        "strict": {k2: round(v, 4) for k2, v in s.items() if k2 != "scorer"},
        "bootstrap_ci95_task_unit": bootstrap_ci(scores, B=500, seed=0),
    }


def _row(corrected_task, f, pred):
    return I.task_row(corrected_task, f, pred)


def _readers(tasks):
    """Replay committed OCR/model records under the corrected oracle.

    Also scan the distinct committed reader field sets (120 OCR + 40 VLM + 1
    blank = 161) for observable strict/legacy assembler differences. This is
    evidence about the committed records, not a claim that malformed overflow
    cannot occur in other text.
    """
    tag = I.tag_of(P.TEST_SEED, P.TEST_N)
    base = RESULTS / "i9-image"
    ocr = {r["task_id"]: r for r in I.load_jsonl(str(base / f"{tag}.ocr-template.jsonl"))}
    boxes = I.template_boxes()
    comp = {}
    for r in I.load_jsonl(str(base / f"{tag}.smolvlm500m.jsonl")):
        comp.setdefault(r["task_id"], {})[r["field"]] = r["completion"]
    blank = {r["field"]: r["completion"] for r in I.load_jsonl(str(base / "blank.smolvlm500m.jsonl"))}
    ctasks = [_corrected_task(t) for t in tasks]
    scan_sets = []
    rows = {"truth_fields": [], "ocr_template": [], "pass_always": []}
    for t in ctasks:
        f_true = L.fields(t.form)
        rows["truth_fields"].append(_row(t, f_true, _predict_corrected(f_true)))
        f_ocr = I.ocr_fields(ocr[t.task_id], boxes)
        scan_sets.append(("ocr_template", t.task_id, f_ocr))
        rows["ocr_template"].append(_row(t, f_ocr, _predict_corrected(f_ocr)))
        rows["pass_always"].append(_row(t, None, Verdict(verdict="PASS", violations=[])))
    sub = ctasks[:P.VLM_N]
    read = {t.task_id: I.vlm_fields(comp[t.task_id]) for t in sub}
    perm = I.wrong_page_perm(P.VLM_N, P.WRONG_PAGE_SEED)
    blank_f = I.vlm_fields(blank)
    scan_sets.append(("vlm_blank_page", "blank", blank_f))
    rows.update({"vlm": [], "vlm_wrong_page": [], "vlm_blank_page": [],
                 "pass_always_vlm_pages": rows["pass_always"][:P.VLM_N],
                 "ocr_template_vlm_pages": rows["ocr_template"][:P.VLM_N]})
    for i, t in enumerate(sub):
        f = read[t.task_id]
        scan_sets.append(("vlm", t.task_id, f))
        rows["vlm"].append(_row(t, f, _predict_corrected(f)))
        w = read[sub[perm[i]].task_id]
        rows["vlm_wrong_page"].append(_row(t, w, _predict_corrected(w)))
        rows["vlm_blank_page"].append(_row(t, blank_f, _predict_corrected(blank_f)))

    diffs = []
    strict_unparsed_legacy_parsed = 0
    for reader, task_id, fields in scan_sets:
        strict = _predict_corrected(fields)
        legacy = _predict_legacy_assembler(fields)
        if strict != legacy:
            diffs.append({"reader": reader, "task_id": task_id,
                          "strict_parsed": strict is not None,
                          "legacy_parsed": legacy is not None})
            strict_unparsed_legacy_parsed += strict is None and legacy is not None
    scan = {
        "n_field_sets": len(scan_sets),
        "n_strict_legacy_differences": len(diffs),
        "n_strict_unparsed_legacy_parsed": strict_unparsed_legacy_parsed,
        "differences": diffs,
        "note": "distinct committed OCR/VLM/blank reader field sets; truth fields are generated input, not reader evidence",
    }
    return rows, scan


def _holm(rows):
    """Holm-adjust p-values, preserving the source/unit of each raw p."""
    order = sorted(range(len(rows)), key=lambda i: rows[i]["sign_flip_p"])
    m = len(rows)
    adj = [0.0] * m
    running = 0.0
    for rank, i in enumerate(order):
        running = max(running, min(1.0, (m - rank) * rows[i]["sign_flip_p"]))
        adj[i] = round(running, 4)
    for i, row in enumerate(rows):
        row["holm_p"] = adj[i]
    return rows


def compute() -> dict:
    started = time.process_time()
    tasks = _load_tasks()
    raw = json.loads(RAW_STUDY.read_text())

    # 1. Exact task-level exposure of the legacy type/severity-set collapse.
    duplicate_tasks = []
    for t in tasks:
        counts = Counter((v.type.value, v.severity.value) for v in t.expected.violations)
        dup = {k: n for k, n in counts.items() if n > 1}
        if not dup:
            continue
        pair = next(iter(dup))
        group = [v for v in t.expected.violations if (v.type.value, v.severity.value) == pair]
        one = Verdict(verdict=t.expected.verdict, violations=[group[0]])
        subset = Verdict(verdict=t.expected.verdict, violations=group)
        # Full-task effect: every oracle row is reported except the second and
        # later instances of the duplicated pair. This isolates the collapse in
        # the unit actually measured (the task), rather than in a toy subset.
        seen_pair = 0
        full_pred_rows = []
        for v in t.expected.violations:
            if (v.type.value, v.severity.value) == pair:
                seen_pair += 1
                if seen_pair > 1:
                    continue
            full_pred_rows.append(v)
        full_pred = Verdict(verdict=t.expected.verdict, violations=full_pred_rows)
        duplicate_tasks.append({
            "task_id": t.task_id,
            "duplicated_type_severity": {"type": pair[0], "severity": pair[1], "instances": dup[pair]},
            "causes": [v.observed for v in group],
            "single_cause_prediction_effect": {
                "legacy_exact_type_severity_coarse": score_type_severity_coarse(subset, one)["exact_type_severity_coarse"],
                "corrected_exact_instance_multiset": instance_multiset_exact(subset, one),
                "legacy_recall": score_type_severity_coarse(subset, one)["caught"] / score_type_severity_coarse(subset, one)["total"],
                "corrected_recall": score_predictions(subset, one)["caught"] / score_predictions(subset, one)["total"],
            },
            "full_task_single_cause_effect": {
                "legacy_exact_type_severity_coarse": score_type_severity_coarse(t.expected, full_pred)["exact_type_severity_coarse"],
                "corrected_exact_instance_multiset": instance_multiset_exact(t.expected, full_pred),
                "legacy_recall": score_type_severity_coarse(t.expected, full_pred)["caught"] / score_type_severity_coarse(t.expected, full_pred)["total"],
                "corrected_recall": score_predictions(t.expected, full_pred)["caught"] / score_predictions(t.expected, full_pred)["total"],
            },
        })

    # 1b. Deliberately underspecified remote-examination rows. A generic row
    # can still cover one instance in recall, but after the round-13 correction
    # it is not exact when the oracle exposes remote:enrollment/remote:copies.
    generic_surface = []
    for t in tasks:
        remote = [v for v in t.expected.violations if v.type == ViolationType.REMOTE_EXAM_INVALID]
        if not remote or len(remote) != len(t.expected.violations):
            continue
        generic_rows = [v.model_copy(update={
            "cause": "", "observed": "the alternative procedure was invalid",
            "expected": "", "correction": ""}) for v in remote]
        pred = Verdict(verdict=t.expected.verdict, violations=generic_rows)
        sc = score_predictions(t.expected, pred)
        if sc["caught"] == sc["total"] and sc["fp"] == 0.0:
            generic_surface.append({
                "task_id": t.task_id,
                "n_remote_instances": len(remote),
                "oracle_causes": sorted(v.cause or "" for v in remote),
                "generic_rows": len(generic_rows),
                "covered_weight": sc["caught"],
                "total_weight": sc["total"],
                "exact_instance_multiset": sc["exact_instance_multiset"],
            })

    # 2. Corrected missing-expiration oracle labels on the committed forms.
    missing = []
    label_changes = []
    verdict_changes = 0
    type_set_changes = 0
    for t in tasks:
        bad_docs = [d for d in t.form.documents
                    if d.list_type in ("A", "B") and DOC_LIST.get(d.doc_type) == d.list_type
                    and not d.expiration]
        corrected = verify(t.form)
        legacy = verify_legacy_missing_expiration(t.form)
        if bad_docs:
            missing.append({"task_id": t.task_id,
                            "documents": [{"doc_type": d.doc_type, "list_type": d.list_type}
                                          for d in bad_docs],
                            "legacy_verdict": legacy.verdict,
                            "corrected_verdict": corrected.verdict,
                            "legacy_types": sorted({v.type.value for v in legacy.violations}),
                            "corrected_types": sorted({v.type.value for v in corrected.violations})})
        key = lambda verdict: sorted((v.type.value, v.severity.value, oracle_cause(v))
                                     for v in verdict.violations)
        type_set = lambda verdict: sorted({v.type.value for v in verdict.violations})
        verdict_changed = corrected.verdict != t.expected.verdict
        types_changed = type_set(corrected) != type_set(t.expected)
        multiset_changed = key(corrected) != key(t.expected)
        verdict_changes += verdict_changed
        type_set_changes += types_changed
        if verdict_changed or multiset_changed:
            label_changes.append({"task_id": t.task_id,
                                  "committed_verdict": t.expected.verdict,
                                  "corrected_verdict": corrected.verdict,
                                  "verdict_changed": verdict_changed,
                                  "type_set_changed": types_changed,
                                  "instance_multiset_changed": multiset_changed,
                                  "committed_types": sorted(v.type.value for v in t.expected.violations),
                                  "corrected_types": sorted(v.type.value for v in corrected.violations)})

    # Dev seed 3101 informed the implementation and is explicitly not a
    # held-out result. Audit it for completeness rather than letting its
    # duplicate exposure be mistaken for a test-set claim.
    dev_path = RESULTS / "i9-image" / "v2-seed3101-n60.tasks.jsonl"
    dev_audit = {"scope": "dev rehearsal only; excluded from held-out result claims",
                 "present": dev_path.exists()}
    if dev_path.exists():
        dev_tasks = I.load_tasks(str(dev_path))
        dev_dup_ids = []
        dev_extra = 0
        for t in dev_tasks:
            counts = Counter((v.type.value, v.severity.value) for v in t.expected.violations)
            hit = {n for n in counts.values() if n > 1}
            if hit:
                dev_dup_ids.append(t.task_id)
                dev_extra += sum(n - 1 for n in hit)
        dev_audit.update({
            "path": str(dev_path.relative_to(RESULTS)),
            "sha256": I.sha256_file(str(dev_path)),
            "n_tasks": len(dev_tasks),
            "n_tasks_with_duplicate_type_severity_instances": len(dev_dup_ids),
            "hidden_duplicate_instances": dev_extra,
            "task_ids": dev_dup_ids,
        })

    rows, reader_scan = _readers(tasks)
    arms = {name: _arm_summary(rs) for name, rs in rows.items()}

    # 3. Multiplicity communication for the committed contrast family. The raw
    # sign-flip p-values and task unit are copied from the immutable study;
    # Holm adjustment is additive and post hoc.
    mult = []
    for cname, contrasts in raw["contrasts"].items():
        for metric, c in contrasts.items():
            if isinstance(c, dict) and "sign_flip_p" in c:
                mult.append({"contrast": cname, "metric": metric,
                             "sign_flip_p": c["sign_flip_p"],
                             "source": "results/i9-image-study.json",
                             "statistical_unit": "task"})
    mult = _holm(mult)

    return {
        "study": "I9-IMG-CORRECTED-R13",
        "status": "post hoc additive corrected analysis; committed raw tasks and records unchanged",
        "statistical_unit": "task",
        "scoring": {
            "primary": "cause-aware violation-instance multiset (score_predictions at round 13)",
            "legacy": "coarse type/severity-set exactness retained only as score_type_severity_coarse",
        },
        "oracle": {
            "corrected": "missing/N-A expiration on a valid List A/B document is FIELD_INCOMPLETE; a conservative synthetic-benchmark convention, not validated legal correctness",
            "legacy": "missing expiration passed silently; used only to replay committed artifacts",
            "reader_assembler": "corrected additive replay treats arbitrary non-date optional-date text as malformed/unparsed; frozen artifacts retain the legacy absent-date conflation",
        },
        "sources": {
            "tasks": I.sha256_file(str(RESULTS / "i9-image" / f"{I.tag_of(P.TEST_SEED, P.TEST_N)}.tasks.jsonl")),
            "study": I.sha256_file(str(RAW_STUDY)),
            "ocr": raw["records"]["ocr"]["sha256"],
            "vlm": raw["records"]["vlm"]["sha256"],
            "blank": raw["records"]["blank"]["sha256"],
        },
        "legacy_coarse_scoring_exposure": {
            "n_tasks": len(tasks),
            "n_tasks_with_duplicate_type_severity_instances": len(duplicate_tasks),
            "tasks": duplicate_tasks,
        },
        "underspecified_generic_row_surface": {
            "what": "tasks whose whole oracle is REMOTE_EXAM_INVALID and for which one generic no-cause row per instance covers every weighted instance; coverage is not exact cause-aware equality",
            "n_tasks": len(generic_surface),
            "tasks": generic_surface,
        },
        "missing_expiration_correction": {
            "n_tasks_with_valid_list_ab_document_missing_expiration": len(missing),
            # Backward-compatible key: this has always been the instance-
            # multiset/verdict label-change count, not a type-set count.
            "n_tasks_whose_oracle_label_changes": len(label_changes),
            "n_tasks_whose_verdict_changes": verdict_changes,
            "n_tasks_whose_type_set_changes": type_set_changes,
            "n_tasks_whose_instance_multiset_or_verdict_changes": len(label_changes),
            "label_change_count_meaning": "verdict changes, type-set changes, and instance-multiset/verdict changes are three distinct task counts",
            "affected_tasks": missing,
            "label_changes": label_changes,
        },
        "reader_strict_malformed_scan": reader_scan,
        "i9_dev_rehearsal_duplicate_audit": dev_audit,
        "corrected_arms": arms,
        "multiplicity": {
            "method": "Holm, post hoc, over every non-null contrast/metric sign-flip p in the committed study",
            "n_tests": len(mult),
            "tests": mult,
        },
        "cpu_seconds": round(time.process_time() - started, 3),
        "external_validation": "none: no practitioner/legal labels and no real Form I-9 artifacts are present",
    }


def write(path: Path = OUT) -> dict:
    obj = compute()
    path.write_text(json.dumps(obj, indent=2, sort_keys=True) + "\n")
    return obj


def _fmt_arm(a):
    e = a["exact_instance_multiset"]
    return (f"{e['value']:.3f} [{e['exact_binomial_ci95'][0]:.3f}, "
            f"{e['exact_binomial_ci95'][1]:.3f}]")


def render_tables(obj=None) -> str:
    obj = obj or json.loads(OUT.read_text())
    dup = obj["legacy_coarse_scoring_exposure"]
    miss = obj["missing_expiration_correction"]
    lines = [
        "Round-13 additive corrected analysis (`results/i9-image-corrected-analysis.json`). "
        "Rows use the corrected fail-closed oracle (a conservative synthetic-benchmark convention, not validated legal correctness) and cause-aware instance-multiset scorer; "
        "the unit is the task. Exact instance-multiset intervals are Clopper-Pearson boundary intervals "
        "(independent-trial intervals shown for boundary communication; tasks can cluster).", "",
        "| Measure | Corrected value |",
        "|---|---|",
        f"| Held-out tasks with duplicate `(type,severity)` oracle instances | {dup['n_tasks_with_duplicate_type_severity_instances']} of {dup['n_tasks']} |",
        f"| Held-out tasks coverable by generic no-cause remote rows, but not exact | {obj['underspecified_generic_row_surface']['n_tasks']} of {dup['n_tasks']} |",
        f"| Tasks with a valid List A/B document missing expiration | {miss['n_tasks_with_valid_list_ab_document_missing_expiration']} of {dup['n_tasks']} |",
        f"| Tasks whose verdict changes under fail-closed semantics | {miss['n_tasks_whose_verdict_changes']} of {dup['n_tasks']} |",
        f"| Tasks whose violation type set changes under fail-closed semantics | {miss['n_tasks_whose_type_set_changes']} of {dup['n_tasks']} |",
        f"| Tasks whose instance-multiset oracle label or verdict changes | {miss['n_tasks_whose_instance_multiset_or_verdict_changes']} of {dup['n_tasks']} |",
        f"| Committed reader field sets with strict/legacy assembler difference | {obj['reader_strict_malformed_scan']['n_strict_legacy_differences']} of {obj['reader_strict_malformed_scan']['n_field_sets']} |",
        f"| Dev-rehearsal tasks with duplicate instances (excluded from held-out claims) | {obj['i9_dev_rehearsal_duplicate_audit'].get('n_tasks_with_duplicate_type_severity_instances', 0)} of {obj['i9_dev_rehearsal_duplicate_audit'].get('n_tasks', 0)} |",
        f"| Holm-corrected contrast/metric tests (post hoc) | {obj['multiplicity']['n_tests']} |",
        "", "| Corrected reader arm | Pages | Exact instance multiset | Severity-weighted recall | FP/page |",
        "|---|---:|---:|---:|---:|"
    ]
    for name in ("truth_fields", "ocr_template", "pass_always", "ocr_template_vlm_pages",
                 "pass_always_vlm_pages", "vlm", "vlm_wrong_page", "vlm_blank_page"):
        a = obj["corrected_arms"][name]
        lines.append(f"| `{name}` | {a['n_tasks']} | {_fmt_arm(a)} | "
                     f"{a['strict']['severity_weighted_recall']:.3f} | "
                     f"{a['strict']['false_positives_per_task']:.2f} |")
    primary_mult = [x for x in obj["multiplicity"]["tests"] if x["metric"] == "exact_set"]
    lines += ["", "| Multiplicity-corrected frozen-primary contrast | Raw sign-flip p | Holm p | Source | Unit |",
              "|---|---:|---:|---|---|"]
    for x in sorted(primary_mult, key=lambda z: z["contrast"]):
        lines.append(f"| `{x['contrast']}` / legacy coarse exact set | {x['sign_flip_p']:.4f} | "
                     f"{x['holm_p']:.4f} | `{x['source']}` | {x['statistical_unit']} |")
    lines += ["", "| Duplicate-scoring task | Cause rows in oracle | Coarse exact if one cause reported | Instance exact if one cause reported |",
              "|---|---|---:|---:|"]
    for t in dup["tasks"]:
        eff = t["full_task_single_cause_effect"]
        lines.append(f"| `{t['task_id']}` | {'; '.join(t['causes'])} | "
                     f"{eff['legacy_exact_type_severity_coarse']:.3f} | "
                     f"{eff['corrected_exact_instance_multiset']:.3f} |")
    return "\n".join(lines)


@click.command()
@click.option("--out", "out_path", default=None, type=click.Path(path_type=Path))
@click.option("--check", "check_path", default=None, type=click.Path(path_type=Path))
def cli(out_path: Path | None, check_path: Path | None):
    obj = compute()
    if check_path:
        committed = json.loads(check_path.read_text())
        a = {k: v for k, v in obj.items() if k != "cpu_seconds"}
        b = {k: v for k, v in committed.items() if k != "cpu_seconds"}
        if a != b:
            bad = [k for k in a if a.get(k) != b.get(k)]
            raise SystemExit(f"{check_path}: corrected analysis differs on {bad}")
        click.echo(f"ok: {check_path} matches the corrected replay")
    if out_path or not check_path:
        path = out_path or OUT
        path.write_text(json.dumps(obj, indent=2, sort_keys=True) + "\n")
        click.echo(f"wrote {path}")


if __name__ == "__main__":
    cli()
