"""Renderers for the FUNSD key-value study artifact."""
from __future__ import annotations


def _ci(ci: list[float]) -> str:
    return f"[{ci[0]:.3f}, {ci[1]:.3f}]"


def render_tables(r: dict) -> str:
    """The F-KV tables of docs/BENCHMARK.md, from the study artifact."""
    names = {"always_empty": "Always empty (no reader)",
             "train_prior_text_only": "Train prior, label text only (no image)",
             "ocr_layout": "RapidOCR + fixed layout rule (image only)",
             "ocr_gold_box": "RapidOCR at the gold answer box (diagnostic, not a reader)"}
    t = r["items"]["test"]
    L = ["| FUNSD test split | Count |", "|---|---|",
         f"| forms | {r['corpus']['forms']['test']} |",
         f"| `question` entities | {t['question_entities']} |"]
    L += [f"| {k.replace('_', ' ')} | {v} |" for k, v in t.items() if k.startswith("excluded")]
    L += [f"| answered items (scored) | {t['answered']} |",
          f"| unlinked labels (false-fill rate only) | {t['unlinked']} |", "",
          "| Arm, all answered test items | Items | Forms | ANLS | 95% CI by form | "
          "Exact match | 95% CI by form | False-fill on unlinked |",
          "|---|---|---|---|---|---|---|---|"]
    for arm, row in r["arms"].items():
        a, u = row["answered"], row.get("unlinked")
        L.append(f"| {names[arm]} | {a['n_items']} | {a['n_forms']} | {a['anls']:.3f} | "
                 f"{_ci(a['anls_ci95_by_form'])} | {a['exact']:.3f} | "
                 f"{_ci(a['exact_ci95_by_form'])} | "
                 + (f"{u['false_fill_rate']:.3f} {_ci(u['false_fill_ci95_by_form'])}"
                    if u else "—") + " |")
    img = r["vlm"].get("image")
    if img and img["answered"]:
        m = r["protocol"]["vlm"]["model"].split("/")[-1]
        state = "complete" if img["complete"] else "**incomplete**"
        L += ["", f"| Arm, the {img['answered']['n_items']} items of {img['scored_forms']} "
                  f"forms the model answered ({img['recorded_items']} of "
                  f"{img['registered_items']} registered rows recorded, {state}) | ANLS | "
                  "95% CI by form | Exact match | Model minus arm, ANLS | 95% CI by form |",
              "|---|---|---|---|---|---|"]
        a = img["answered"]
        L.append(f"| {m}, shown the page | {a['anls']:.3f} | {_ci(a['anls_ci95_by_form'])} | "
                 f"{a['exact']:.3f} | — | — |")
        for arm, x in img["same_items"].items():
            d = img["paired_anls_minus"][arm]
            L.append(f"| {names[arm]} | {x['anls']:.3f} | {_ci(x['anls_ci95_by_form'])} | "
                     f"{x['exact']:.3f} | {d['difference']:+.3f} | {_ci(d['ci95_by_form'])} |")
        ctl = [(c, r["vlm"].get(c)) for c in ("wrong_image", "blank_image")]
        if any(v and v["answered"] for _, v in ctl):
            L += ["", "| Control on the model | Items | Forms | ANLS | 95% CI by form | "
                      "Shown the page, same items | Page minus control | 95% CI by form |",
                  "|---|---|---|---|---|---|---|---|"]
            label = {"wrong_image": "another test form's page", "blank_image": "a blank page"}
            for c, v in ctl:
                if not (v and v["answered"]):
                    continue
                a, d = v["answered"], v["paired_anls_image_minus_control"]
                L.append(f"| {m}, shown {label[c]}"
                         + ("" if v["complete"] else " (**incomplete**)")
                         + f" | {a['n_items']} | {a['n_forms']} | {a['anls']:.3f} | "
                           f"{_ci(a['anls_ci95_by_form'])} | "
                           f"{v['image_arm_same_items']['anls']:.3f} | "
                           f"{d['difference']:+.3f} | {_ci(d['ci95_by_form'])} |")
    return "\n".join(L)


def render_predictions(r: dict) -> str:
    L = ["| # | Quantity | Predicted | Observed | Verdict |", "|---|---|---|---|---|"]
    for p in r["predictions"]:
        o = p["observed"]

        def fmt(x: object) -> str:
            if isinstance(x, bool) or x is None:
                return {True: "yes", False: "no", None: "—"}[x]
            if isinstance(x, float):
                return f"{x:.3f}"
            if isinstance(x, list):
                if x and all(isinstance(y, float) for y in x):
                    return _ci(x)
                return "; ".join(fmt(y) for y in x)
            return str(x)
        v = p["verdict"] if p["verdict"] == "met" else f"**{p['verdict']}**"
        L.append(f"| {p['n']} | {p['what']} | {p['predicted']} | {fmt(o)} | {v} |")
    return "\n".join(L)
