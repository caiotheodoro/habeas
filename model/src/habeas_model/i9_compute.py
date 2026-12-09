"""Registered replay computation for I9-IMG."""
from __future__ import annotations

import json
import os

from habeas_forge import i9_layout as L
from habeas_forge.schema import SEVERITY_WEIGHTS, Verdict, task_dump_legacy
from habeas_forge.score import score_contract_type_coarse, score_type_severity_coarse
from habeas_forge.verify import verify_legacy_missing_expiration

from . import i9_protocol as P
from .i9_common import _git, load_jsonl, load_tasks, paths, sha256_file, tag_of, wrong_page_perm
from .i9_read import ocr_fields, predict, template_boxes, vlm_fields
from .i9_score import arm_summary, by_class, by_field, contrast, task_row


def compute(results_dir: str, seed: int, n: int, vlm_n: int,
            B: int = P.BOOTSTRAP_B, bseed: int = P.BOOTSTRAP_SEED) -> dict:
    from habeas_forge.cli import make_tasks
    from habeas_forge.generate import INJECTION_LEGACY_WITH_REPLACEMENT

    legacy_verify = verify_legacy_missing_expiration
    legacy_score = score_type_severity_coarse
    legacy_contract = score_contract_type_coarse
    p = paths(results_dir, tag_of(seed, n))
    tasks = load_tasks(p["tasks"])
    regenerated = make_tasks(seed, n, False, P.DOMAIN, verify_fn=legacy_verify,
                             injection_mode=INJECTION_LEGACY_WITH_REPLACEMENT)
    if [task_dump_legacy(t) for t in tasks] != [task_dump_legacy(t) for t in regenerated]:
        raise SystemExit(f"{p['tasks']} is not what seed {seed} generates")
    with open(p["pages"]) as manifest_file:
        manifest = json.load(manifest_file)
    boxes = template_boxes()

    truth_rows = []
    for t in tasks:
        f = L.fields(t.form)
        truth_rows.append(task_row(t, f, predict(f, legacy_verify), strict_scorer=legacy_score, contract_scorer=legacy_contract))
    pass_rows = [task_row(t, None, Verdict(verdict="PASS", violations=[]), strict_scorer=legacy_score, contract_scorer=legacy_contract) for t in tasks]

    ocr = {r["task_id"]: r for r in load_jsonl(p["ocr"])}
    for t in tasks:
        if t.task_id not in ocr:
            raise SystemExit(f"{p['ocr']} has no row for {t.task_id}")
        if ocr[t.task_id]["page_sha256"] != manifest["pages"][t.task_id]:
            raise SystemExit(f"OCR row for {t.task_id} was read from another page")
    ocr_rows = []
    for t in tasks:
        f = ocr_fields(ocr[t.task_id], boxes, strict_evidence=False)
        ocr_rows.append(task_row(t, f, predict(f, legacy_verify), strict_scorer=legacy_score, contract_scorer=legacy_contract))

    sub = tasks[:vlm_n]
    comp: dict[str, dict[str, str]] = {}
    for r in load_jsonl(p["vlm"]):
        if r["page_sha256"] != manifest["pages"][r["task_id"]]:
            raise SystemExit(f"model row for {r['task_id']} was read from another page")
        comp.setdefault(r["task_id"], {})[r["field"]] = r["completion"]
    for t in sub:
        if set(comp.get(t.task_id, {})) != set(L.FIELD_KEYS):
            raise SystemExit(f"{p['vlm']} is incomplete for {t.task_id}")
    blank = {r["field"]: r["completion"] for r in load_jsonl(p["blank"])}
    if set(blank) != set(L.FIELD_KEYS):
        raise SystemExit(f"{p['blank']} is incomplete")
    perm = wrong_page_perm(vlm_n, P.WRONG_PAGE_SEED)
    read = {t.task_id: vlm_fields(comp[t.task_id], strict_evidence=False) for t in sub}
    vlm_rows, wrong_rows, blank_rows = [], [], []
    blank_f = vlm_fields(blank, strict_evidence=False)
    for i, t in enumerate(sub):
        f = read[t.task_id]
        vlm_rows.append(task_row(t, f, predict(f, legacy_verify), strict_scorer=legacy_score, contract_scorer=legacy_contract))
        w = read[sub[perm[i]].task_id]
        wrong_rows.append(task_row(t, w, predict(w, legacy_verify), strict_scorer=legacy_score, contract_scorer=legacy_contract))
        blank_rows.append(task_row(t, blank_f, predict(blank_f, legacy_verify), strict_scorer=legacy_score, contract_scorer=legacy_contract))

    arms_rows = {"truth_fields": truth_rows, "pass_always": pass_rows,
                 "ocr_template": ocr_rows, "ocr_template_vlm_pages": ocr_rows[:vlm_n],
                 "pass_always_vlm_pages": pass_rows[:vlm_n],
                 "vlm": vlm_rows, "vlm_wrong_page": wrong_rows, "vlm_blank_page": blank_rows}
    r = {
        "study": "I9-IMG",
        "protocol": {
            "entry": "docs/DECISIONS.md, 2026-12-04", "seed": seed, "n": n, "domain": P.DOMAIN,
            "vlm_n": vlm_n, "is_test_seed": seed == P.TEST_SEED,
            "model": P.VLM_MODEL, "revision": P.VLM_REVISION,
            "max_new_tokens": P.VLM_MAX_NEW_TOKENS, "questions": P.QUESTIONS,
            "wrong_page_seed": P.WRONG_PAGE_SEED, "wrong_page_perm": perm,
            "ocr_engine": P.OCR_ENGINE, "label_band": P.LABEL_BAND, "mark_pad": P.MARK_PAD,
            "mark_dark": P.MARK_DARK, "mark_threshold": P.MARK_THRESHOLD,
            "bootstrap": {"B": B, "seed": bseed, "unit": "task"},
            "sign_flip_draws": P.SIGN_FLIP_DRAWS, "primary": P.PRIMARY,
            "scorer": "strict (habeas_forge.score.score_predictions); contract beside it",
        },
        "data": {
            "tasks_sha256": sha256_file(p["tasks"]),
            "n_tasks": len(tasks),
            "n_flag": sum(t.expected.verdict == "FLAG" for t in tasks),
            "n_flag_vlm_pages": sum(t.expected.verdict == "FLAG" for t in sub),
            "n_violations": sum(len(t.expected.violations) for t in tasks),
            "edition_2025_before_2025": sum(
                t.form.edition == "2025-01-20"
                and min(t.form.hire_date, t.form.section2_date) < "2025-01-20" for t in tasks),
            "severity_weight_total": sum(SEVERITY_WEIGHTS[v.severity] for t in tasks
                                         for v in t.expected.violations),
            "pages_manifest_sha256": sha256_file(p["pages"]),
            "page_size": list(L.PAGE),
        },
        "arms": {k: arm_summary(v, B, bseed) for k, v in arms_rows.items()},
        "contrasts": {
            "vlm_minus_wrong_page": contrast(vlm_rows, wrong_rows, B, bseed),
            "vlm_minus_blank_page": contrast(vlm_rows, blank_rows, B, bseed),
            "vlm_minus_pass_always": contrast(vlm_rows, pass_rows[:vlm_n], B, bseed),
            "ocr_minus_vlm": contrast(ocr_rows[:vlm_n], vlm_rows, B, bseed),
        },
        "by_class": {"ocr_template": by_class(tasks, ocr_rows), "vlm": by_class(sub, vlm_rows),
                     "vlm_wrong_page": by_class(sub, wrong_rows)},
        "by_field": {"ocr_template": by_field(ocr_rows), "vlm": by_field(vlm_rows),
                     "vlm_wrong_page": by_field(wrong_rows),
                     "vlm_blank_page": by_field(blank_rows)},
        "records": {k: {"file": os.path.relpath(p[k], results_dir),
                        "sha256": sha256_file(p[k])} for k in ("ocr", "vlm", "blank")},
        "git": _git(),
    }
    r["predictions"] = {k: {**P.PREDICTIONS[k], **v}
                        for k, v in P.evaluate_predictions(r).items()} \
        if seed == P.TEST_SEED else "dev seed: the registered predictions are not evaluated"
    r["tasks"] = {name: [{k: row[k] for k in ("task_id", "exact_set", "caught", "total", "fp",
                                              "parsed", "m_all", "expected", "predicted")}
                         for row in rows]
                  for name, rows in arms_rows.items()
                  if name in ("ocr_template", "vlm", "vlm_wrong_page", "vlm_blank_page")}
    return r
