"""Renderers for the I9-IMG study artifact."""
from __future__ import annotations

ARM_NAMES = {
    "truth_fields": "`fields(form)` through `assemble` (no reader)",
    "ocr_template": "RapidOCR tokens + the page's box coordinates",
    "pass_always": "PASS on every page",
    "ocr_template_vlm_pages": "RapidOCR tokens + box coordinates, the model's pages",
    "pass_always_vlm_pages": "PASS on every page, the model's pages",
    "vlm": "SmolVLM-500M, the task's page",
    "vlm_wrong_page": "SmolVLM-500M, another task's page",
    "vlm_blank_page": "SmolVLM-500M, a white page",
}


def _f(x: float | None, nd: int = 3) -> str:
    return "n/a" if x is None else f"{x:.{nd}f}"


def _vc(m: dict, nd: int = 3) -> str:
    if m["value"] is None:
        return "n/a"
    # Exact violation-set cells are task-level Bernoulli proportions. At 0/n
    # or n/n the bootstrap displays a zero-width interval; print the exact
    # Clopper-Pearson boundary interval instead. Tasks remain the resampling
    # unit for every ratio that is not a boundary exact-set cell.
    ci = m.get("exact_binomial_ci95", m["ci95"])
    return f"{m['value']:.{nd}f} [{ci[0]:.{nd}f}, {ci[1]:.{nd}f}]"


def render_tables(r: dict) -> str:
    pr = r["protocol"]
    out = [f"Seed {pr['seed']}, {pr['n']} tasks, domain `{pr['domain']}`; "
           f"{r['data']['n_flag']} FLAG. Model pages: the first {pr['vlm_n']} "
           f"({r['data']['n_flag_vlm_pages']} FLAG). 95% percentile bootstrap intervals, "
           f"{pr['bootstrap']['B']} resamples of tasks, except exact-proportion cells displayed with exact Clopper-Pearson intervals. Frozen historical replay: legacy missing-expiration oracle and legacy coarse type/severity-set scorer (corrected primary results are reported separately in the round-13 additive analysis).", "",
           "| Reader | Pages | Legacy coarse exact type/severity set | Severity-weighted recall | "
           "False positives per page | Verdict accuracy | Pages parsed |",
           "|---|---|---|---|---|---|---|"]
    for k, name in ARM_NAMES.items():
        a = r["arms"][k]
        out.append(f"| {name} | {a['n_tasks']} | {_vc(a['exact_set'])} | "
                   f"{_vc(a['severity_weighted_recall'])} | "
                   f"{_vc(a['false_positives_per_task'], 2)} | {_vc(a['verdict_accuracy'])} | "
                   f"{_f(a['parse_rate']['value'])} |")
    out += ["", "| Reader | Pages | Field match, all 24 | Filled boxes | Empty boxes | "
            "Check-box fields |", "|---|---|---|---|---|---|"]
    for k in ("ocr_template", "ocr_template_vlm_pages", "vlm", "vlm_wrong_page",
              "vlm_blank_page"):
        a = r["arms"][k]
        out.append(f"| {ARM_NAMES[k]} | {a['n_tasks']} | {_vc(a['field_match_all'])} | "
                   f"{_vc(a['field_match_filled'])} | {_vc(a['field_match_empty'])} | "
                   f"{_vc(a['field_match_marks'])} |")
    out += ["", "| Contrast (same pages) | Measure | Difference | 95% interval | Sign-flip p |",
            "|---|---|---|---|---|"]
    for cname, label in (("vlm_minus_wrong_page", "model: task's page minus another's"),
                         ("vlm_minus_blank_page", "model: task's page minus white page"),
                         ("vlm_minus_pass_always", "model minus PASS on every page"),
                         ("ocr_minus_vlm", "OCR template minus model")):
        for m in ("exact_set", "severity_weighted_recall", "false_positives_per_task",
                  "field_match_filled", "field_match_marks"):
            c = r["contrasts"][cname][m]
            # PASS-on-every-page reads no field; a field contrast against it is the arm's own rate.
            if c is None or (cname == "vlm_minus_pass_always" and m.startswith("field_match")):
                continue
            metric_label = "legacy coarse exact type/severity set" if m == "exact_set" else m.replace("_", " ")
            interval = f"[{c['ci95'][0]:+.3f}, {c['ci95'][1]:+.3f}]"
            if c['ci95'][0] == c['ci95'][1]:
                interval = f"degenerate paired bootstrap {interval}"
            out.append(f"| {label} | {metric_label} | {c['diff']:+.3f} | "
                       f"{interval} | {c['sign_flip_p']:.4f} |")
    return "\n".join(out)


def render_predictions(r: dict) -> str:
    out = ["| | Registered before seed 1009 was generated | Observed | Held |", "|---|---|---|---|"]
    if not isinstance(r["predictions"], dict):
        return str(r["predictions"])
    for k, v in r["predictions"].items():
        o = v["observed"]
        obs = (f"{o['diff']:+.3f} [{o['ci95'][0]:+.3f}, {o['ci95'][1]:+.3f}]"
               if isinstance(o, dict) else f"{o:.3f}")
        out.append(f"| {k} | {v['claim']} | {obs} | {'yes' if v['held'] else '**no**'} |")
    return "\n".join(out)
