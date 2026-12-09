"""Renderers for the robustness study artifact."""
from __future__ import annotations

from typing import Any

RECALL = "severity_weighted_recall"

def _ordered(pairs: dict) -> dict:
    """Seed pairs by pool seed, so a value list reads the same whether the
    dict came from `compute` or from the key-sorted JSON file."""
    return dict(sorted(pairs.items(), key=lambda kv: int(kv[0].split("/")[0])))


def _strip(x: Any) -> Any:
    """Drop observed-effort blocks before comparing."""
    if isinstance(x, dict):
        return {k: _strip(v) for k, v in x.items() if k != "effort_observed"}
    return x


def render_tables(r: dict) -> str:
    """The robustness tables for docs/BENCHMARK.md, generated — never typed."""
    def f(x: float | None) -> str:
        return "—" if x is None else f"{x:.3f}"
    L = ["| Pool / eval seed | Rendered | Lookup G0 | Tree G0 | Tree G-disjoint (n) | "
         "Tree G-M5 unseen | Tree G-M5 seen | Regex G0 / G-M5 | "
         "Control, max of 20: G0 / G-disjoint / G-M5 |",
         "|---|---|---|---|---|---|---|---|---|"]
    for name, p in _ordered(r["seed_pairs"]).items():
        a, o = p["arms"], p["control_shuffle_seeds_other_sets"]
        g = lambda arm, s, a=a: None if a[arm][s] is None else a[arm][s][RECALL]  # noqa: E731
        L.append(
            f"| {name} | {'yes' if p['rendered'] else 'no'} | "
            f"{f(g('train_template_lookup', 'G0'))} | {f(g('token_tree', 'G0'))} | "
            f"{f(g('token_tree', 'G_disjoint'))} ({p['n_disjoint']}) | "
            f"{f(g('token_tree', 'G_M5'))} | "
            f"{f(p['token_tree_seen_mutation']['G_M5'][RECALL])} | "
            f"{f(g('prompt_text_to_oracle', 'G0'))} / {f(g('prompt_text_to_oracle', 'G_M5'))} | "
            f"{f(p['control_shuffle_seeds_G0']['max'])} / "
            f"{f((o['G_disjoint'] or {}).get('max'))} / {f(o['G_M5']['max'])} |")
    L += ["", "| Mutation part (committed pair) | Forms changed | Tree, part alone | "
              "Tree, all but this part |", "|---|---|---|---|"]
    for part, x in r["seed_pairs"]["7/777"]["mutation_ablation_token_tree"].items():
        L.append(f"| {part} | {x['forms_changed_alone']} | {f(x['alone'][RECALL])} | "
                 f"{f(x['all_but'][RECALL])} |")
    L += ["", "| Class (tree, committed pair) | Expected G0 | Recall G0 | Precision G0 | "
              "Recall G-M5 | Bonferroni interval | Precision G-M5 |", "|---|---|---|---|---|---|---|"]
    pc = r["seed_pairs"]["7/777"]["per_class"]["token_tree"]
    for t in pc["G0"]:
        a, b = pc["G0"][t], pc["G_M5"][t]
        ci = b.get("recall_ci_bonferroni")
        L.append(f"| {t} | {a['n_expected']} | {f(a['recall'])} | {f(a['precision'])} | "
                 f"{f(b['recall'])} | "
                 f"{'—' if ci is None else f'[{ci[0]:.3f}, {ci[1]:.3f}]'} | "
                 f"{f(b['precision'])} |")
    fs = r["format_suite"]["arms"]
    L += ["", "| Prompt rewrite | Regex → `verify()` recall (parse) | Tolerant parser | "
              "Token tree recall (FP / task) |", "|---|---|---|---|"]
    for name in fs["prompt_text_to_oracle"]:
        x, y, z = (fs[a][name] for a in ("prompt_text_to_oracle", "tolerant_parser",
                                         "token_tree"))
        L.append(f"| {name} | {f(x[RECALL])} ({f(x['parse_rate'])}) | {f(y[RECALL])} | "
                 f"{f(z[RECALL])} ({z['false_positives_per_task']:.2f}) |")
    om = r.get("open_model")
    if om:
        L += ["", f"| Arm, first {om['tasks']['n']} golden tasks "
                  f"({om['tasks']['n_templates']} templates) | Sev-weighted recall | "
                  "95% CI by template | Verdict accuracy | FP / task | Parse |",
              "|---|---|---|---|---|---|"]
        labels = {"open_model": f"{om['model']['model_file']}, zero-shot",
                  "always_pass": "Always PASS", "flag_every_type": "Flag every type",
                  "train_template_lookup": "Train-template lookup",
                  "token_tree": "Token tree, trained",
                  "prompt_text_to_oracle": "Prompt text → regex → `verify()`"}
        for a, label in labels.items():
            s = om["arms"][a]["strict"]
            lo, hi = om["arms"][a]["ci95_strict"]["by_template"][RECALL]
            L.append(f"| {label} | {s[RECALL]:.3f} | [{lo:.3f}, {hi:.3f}] | "
                     f"{s['verdict_accuracy']:.3f} | {s['false_positives_per_task']:.2f} | "
                     f"{s['parse_rate']:.3f} |")
    return "\n".join(L)


def render_predictions(r: dict) -> str:
    L = ["| Quantity | Predicted | Met |", "|---|---|---|"]
    for p in r["predictions"]:
        L.append(f"| {p['quantity']} | {p['predicted']} | {'yes' if p['met'] else '**no**'} |")
    return "\n".join(L)
