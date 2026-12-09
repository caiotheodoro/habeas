"""Renderers for the domain/image study artifact."""
from __future__ import annotations

from typing import Any

RECALL = "severity_weighted_recall"

def _strip(x: Any) -> Any:
    if isinstance(x, dict):
        return {k: _strip(v) for k, v in x.items() if k != "effort_observed"}
    return x


def _f(x: float | None) -> str:
    return "—" if x is None else f"{x:.3f}"


def _ci(ci: list[float] | None) -> str:
    return "—" if ci is None else f"[{ci[0]:.3f}, {ci[1]:.3f}]"


def render_tables(r: dict) -> str:
    """The tables for docs/BENCHMARK.md section 1d, generated, never typed."""
    la = r["label_audit"]
    L = ["| File | Tasks | REVERIFICATION labels | On `authorized` | On any other category |",
         "|---|---|---|---|---|"]
    for name, f in la["reverification_by_file"].items():
        L.append(f"| `{name}` | {f['n_tasks']} | {f['reverification_labels']} | "
                 f"{f['by_category'].get('authorized', 0)} | {f['on_non_authorized']} |")
    sc = la["second_checker"]
    L += ["", "| Second checker against `verify()` | Forms | Labels raised | Forms disagreeing |",
          "|---|---|---|---|"]
    for k, label in (("generated", "every generated form above"),
                     ("fuzz", f"fuzz, seed {sc['fuzz']['seed']}")):
        L.append(f"| {label} | {sc[k]['n_forms']} | "
                 f"{sum(sc[k]['labels_by_class'].values())} | {sc[k]['n_forms_disagreeing']} |")

    tc = r["text_channel"]
    labels = {"always_flag": "Always FLAG, no violations",
              "flag_every_type": "Flag every type",
              "train_template_lookup": "Train-template lookup",
              "literal_heuristic": "Literal heuristic (fixed-domain substrings)",
              "token_tree_fixed_train": "Token tree, fitted on fixed-domain train",
              "token_tree_randomized_train": "Token tree, fitted on randomised train",
              "prompt_text_to_oracle": "Prompt text → regex → `verify()`"}
    sets = {"golden": "golden (fixed)", "R0": "R0 (randomised)"}
    L += ["", "| Arm, text channel — legacy coarse scorer/oracle | Set | Legacy coarse sev-weighted recall | 95% CI by template | "
              "Verdict accuracy (exact 95%) | FP / task |", "|---|---|---|---|---|---|"]
    for arm, label in labels.items():
        for s, sl in sets.items():
            x = tc["arms"][arm].get(s)
            if x is None:
                continue
            va = x["exact"]["verdict_accuracy"]
            L.append(f"| {label} | {sl} | {_f(x['strict'][RECALL])} | "
                     f"{_ci(x['ci95_strict_by_template'][RECALL])} | "
                     f"{_f(va['value'])} {_ci(va['ci_exact'])} | "
                     f"{x['strict']['false_positives_per_task']:.2f} |")
    c = tc["control_shuffled_labels_R0"]
    L += ["", f"Shuffled-label control on R0 under the legacy coarse scorer, {len(c['seeds'])} seeds: mean "
              f"{_f(c['mean'])}, max {_f(c['max'])}."]
    pc = tc["arms"]["token_tree_randomized_train"]["R0"]["per_class"]
    L += ["", "| Class (tree fitted on randomised train, R0) | Expected | Recall | "
              "Exact interval, Bonferroni | Precision |", "|---|---|---|---|---|"]
    for t, x in pc.items():
        L.append(f"| {t} | {x['recall']['n']} | {_f(x['recall']['value'])} | "
                 f"{_ci(x['recall']['ci_exact'])} | {_f(x['precision'])} |")

    im = r["image_only"]
    if im:
        arm_labels = {"always_flag": "Always FLAG, no violations",
                      "flag_every_type": "Flag every type",
                      "ocr_parse_verify": "OCR → page parser → `verify()`",
                      "prompt_text_to_oracle_text_channel":
                          "(text channel, same tasks) regex → `verify()`"}
        L += ["", "| Arm, image only — legacy coarse scorer/oracle | Set (n / templates) | Legacy coarse sev-weighted recall | "
                  "95% CI by template | Verdict accuracy (exact 95%) | FP / task | "
                  "Parse (exact 95%) | Every type right |", "|---|---|---|---|---|---|---|---|"]
        for s, sl in sets.items():
            for arm, label in arm_labels.items():
                x = im[s]["arms"][arm]
                va, pr = x["exact"]["verdict_accuracy"], x["exact"]["parse_rate"]
                L.append(f"| {label} | {sl} ({im[s]['n_tasks']} / {im[s]['n_templates']}) | "
                         f"{_f(x['strict'][RECALL])} | "
                         f"{_ci(x['ci95_strict_by_template'][RECALL])} | "
                         f"{_f(va['value'])} {_ci(va['ci_exact'])} | "
                         f"{x['strict']['false_positives_per_task']:.2f} | "
                         f"{_f(pr['value'])} {_ci(pr['ci_exact'])} | "
                         f"{_f(x['exact']['tasks_all_types_right']['value'])} |")
        L += ["", "| OCR arm by render-noise tercile | Set | Noise | Tasks | Recall | "
                  "95% CI by template | Parse (exact 95%) | FP / task |",
              "|---|---|---|---|---|---|---|---|"]
        for s, sl in sets.items():
            for t, x in im[s]["ocr_by_noise_tercile"].items():
                L.append(f"| {t} | {sl} | {x['noise_range'][0]:.2f}–{x['noise_range'][1]:.2f} | "
                         f"{x['n_tasks']} | {_f(x[RECALL])} | {_ci(x['ci95_by_template'])} | "
                         f"{_f(x['parse_rate']['value'])} {_ci(x['parse_rate']['ci_exact'])} | "
                         f"{x['false_positives_per_task']:.2f} |")
        L += ["", "| OCR arm, pages | Set | Unparsed | Every field right | "
                  "Most often wrong (pages) |", "|---|---|---|---|---|"]
        for s, sl in sets.items():
            e = im[s]["ocr_field_errors"]
            top = ", ".join(f"{k} {v}" for k, v in list(e["pages_with_wrong_field"].items())[:4])
            L.append(f"| parsed against the rendered form | {sl} | {e['pages_unparsed']} | "
                     f"{e['pages_every_field_right']} | {top or '—'} |")
        L += ["", "| OCR engine word recall | Pages | Words | Found | Recall |",
              "|---|---|---|---|---|"]
        for s, sl in sets.items():
            w = im[s]["ocr_word_recall"]
            L.append(f"| habeas rendered pages, {sl} | {w['pages']} | {w['words']} | "
                     f"{w['words_found']} | {_f(w['word_recall'])} |")
        fu = r.get("funsd_calibration")
        if fu:
            L.append(f"| FUNSD test scans (real scanned forms; no I-9, no label) | "
                     f"{fu['pages']} | {fu['words']} | {fu['words_found']} | "
                     f"{_f(fu['word_recall'])} |")
    return "\n".join(L)


def render_predictions(r: dict) -> str:
    L = ["| # | Quantity | Predicted | Observed | Met |", "|---|---|---|---|---|"]
    for p in r["predictions"]:
        o = p["observed"]
        if isinstance(o, float):
            o = f"{o:.3f}"
        elif isinstance(o, dict):
            o = "; ".join(
                f"{k} " + ("/".join(f"{x:.3f}" for x in v.values()) if isinstance(v, dict)
                           else f"{v:.3f}") for k, v in o.items())
        L.append(f"| {p['n']} | {p['quantity']} | {p['predicted']} | {o} | "
                 f"{'yes' if p['met'] else '**no**'} |")
    return "\n".join(L)
