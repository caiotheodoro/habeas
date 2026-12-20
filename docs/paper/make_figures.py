"""Figures for docs/paper/paper.md, drawn only from the study artifacts.

    uv run --no-project --with matplotlib==3.10.8 python docs/paper/make_figures.py

matplotlib is not a project dependency; the command above supplies it. Every
plotted value is read from results/i9-image-2r-study.json, results/i9-image-2r-breakdown.json or
results/i9-image-3-study.json. Nothing is typed in.
"""
from __future__ import annotations

import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.colors  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / "docs" / "paper" / "figures"
R = json.loads((ROOT / "results" / "i9-image-2r-study.json").read_text())
NAMES = {"smolvlm500m": "SmolVLM-500M", "smolvlm2_2b": "SmolVLM2-2.2B", "qwen25vl7b": "Qwen2.5-VL-7B",
         "qwen3vl8b": "Qwen3-VL-8B", "internvl35_8b": "InternVL3.5-8B"}
TESTS = {"RA": "Template OCR − derived audit", "RB": "PASS on every page − derived audit",
         "RC": "Task page − wrong page (filled boxes)", "RE": "Template OCR − derived audit, EMPTY sentence",
         "RF": "EMPTY sentence − frozen question (derived audit)"}
BLUE, ORANGE, INK, MUTED, GRID = "#257de0", "#f47230", "#191919", "#666666", "#e3e3e3"

plt.rcParams.update({
    "font.family": "DejaVu Sans", "font.size": 8.5, "axes.edgecolor": MUTED, "axes.linewidth": 0.6,
    "axes.labelcolor": INK, "xtick.color": MUTED, "ytick.color": INK, "xtick.labelsize": 8, "ytick.labelsize": 8.5,
    "axes.spines.top": False, "axes.spines.right": False, "axes.spines.left": False,
    "svg.hashsalt": "habeas", "svg.fonttype": "none", "figure.dpi": 200, "savefig.bbox": "tight",
})


def save(fig: plt.Figure, name: str) -> None:
    fig.savefig(OUT / f"{name}.svg", metadata={"Date": None})
    fig.savefig(OUT / f"{name}.png", dpi=200, metadata={"Software": None})
    plt.close(fig)


def fig_scores() -> None:
    """Three aligned panels: filled boxes, empty boxes, derived audit; frozen question to EMPTY sentence."""
    a = R["arms"]
    arms = list(NAMES)
    rows = ["Template OCR + rules", *[NAMES[x] for x in arms]]
    y = list(range(len(rows)))[::-1]
    fig, axes = plt.subplots(1, 3, figsize=(7.4, 2.9), sharey=True, gridspec_kw={"wspace": 0.12})
    panels = [("field_match_filled", "Filled boxes matched", False), ("field_match_empty", "Empty boxes matched", False),
              ("exact_instance_multiset", "Audit exact, derived by the rules", True)]
    for ax, (key, title, is_audit) in zip(axes, panels, strict=True):
        ax.set_title(title, fontsize=8.8, color=INK, loc="left", pad=6)
        ax.set_xlim(-0.03, 1.03)
        ax.set_xticks([0, 0.25, 0.5, 0.75, 1.0], ["0", ".25", ".5", ".75", "1"])
        ax.grid(axis="x", color=GRID, linewidth=0.6)
        ax.set_axisbelow(True)
        ax.tick_params(length=0)
        for yy in y:
            ax.axhline(yy, color=GRID, linewidth=0.5, zorder=0)
        o = a["ocr_template"][key]["value"]
        ax.plot([o], [y[0]], marker="D", ms=5.5, color=INK, linestyle="none", zorder=3)
        if is_audit:
            p = a["pass_always"][key]["value"]
            ax.axvline(p, color=MUTED, linewidth=0.9, linestyle=(0, (3, 2)), zorder=1)
            ax.text(p + 0.015, y[0] + 0.42, "PASS on every page", fontsize=7.2, color=MUTED, va="center")
        for yy, arm in zip(y[1:], arms, strict=True):
            f, e = a[f"{arm}:fields"][key], a[f"{arm}:fields_abstain"][key]
            ax.plot([f["value"], e["value"]], [yy + 0.14, yy - 0.14], color="#b9b9b9", linewidth=1.2, zorder=2,
                    solid_capstyle="round")
            for v, c, dy in ((f, BLUE, 0.14), (e, ORANGE, -0.14)):
                if is_audit:
                    lo, hi = v["exact_binomial_ci95"]
                    ax.plot([lo, hi], [yy + dy, yy + dy], color=c, linewidth=0.9, zorder=3, alpha=0.9)
                ax.plot([v["value"]], [yy + dy], marker="o", ms=6, color=c, markeredgecolor="white", markeredgewidth=1.0,
                        linestyle="none", zorder=4)
    axes[0].set_yticks(y, rows)
    axes[0].set_ylim(-0.6, len(rows) - 0.35)
    n = a["ocr_template"]["n_tasks"]
    handles = [Line2D([], [], marker="o", color=BLUE, linestyle="none", ms=6, label="Frozen question"),
               Line2D([], [], marker="o", color=ORANGE, linestyle="none", ms=6, label='With "If the field is empty, answer EMPTY"'),
               Line2D([], [], marker="D", color=INK, linestyle="none", ms=5, label="Template OCR")]
    fig.legend(handles=handles, loc="lower center", ncol=3, frameon=False, fontsize=8, bbox_to_anchor=(0.5, -0.09),
               handletextpad=0.3, columnspacing=1.6)
    fig.text(0.5, -0.13, f"Share of boxes or pages, n = {n} synthetic pages (seed 4409). Bars on the audit panel: 95% exact binomial intervals.",
             ha="center", fontsize=7.3, color=MUTED)
    save(fig, "fig2-fields-vs-audit")


def fig_forest() -> None:
    """The 25 registered tests: paired difference and bootstrap interval; hollow marker = prediction missed."""
    h = R["hypotheses"]
    fam = [n for n in R["protocol"]["holm_family"] if h[n]["observed"] is not None]
    tests = list(dict.fromkeys(n.split(":")[0] for n in fam))
    fig, ax = plt.subplots(figsize=(6.6, 6.8))
    yy, ticks, labels = 0.0, [], []
    for t in tests:
        n_pages = R["protocol"]["control_n"] if t == "RC" else R["protocol"]["n"]
        ax.text(-0.36, yy - 0.55, f"{TESTS[t]} · n = {n_pages}", fontsize=8.6, color=INK, fontweight="bold", va="center", ha="left",
                transform=ax.get_yaxis_transform(), bbox={"facecolor": "white", "edgecolor": "none", "pad": 0.6}, zorder=5)
        yy -= 1.9
        for n in [x for x in fam if x.startswith(t + ":")]:
            v, o = h[n], h[n]["observed"]
            lo, hi = o["ci95"]
            ax.plot([lo, hi], [yy, yy], color=BLUE, linewidth=1.3, solid_capstyle="round", zorder=2)
            ax.plot([o["diff"]], [yy], marker="o", ms=5.8, linestyle="none", zorder=3, color=BLUE,
                    markerfacecolor=BLUE if v["supported"] else "white", markeredgecolor=BLUE, markeredgewidth=1.3)
            ticks.append(yy)
            labels.append(NAMES[n.split(":")[1]])
            yy -= 1.0
        yy -= 0.4
    ax.axvline(0, color=INK, linewidth=0.8, zorder=1)
    ax.set_yticks(ticks, labels)
    ax.set_ylim(yy + 0.6, 0.2)
    ax.set_xlim(-0.3, 1.05)
    ax.grid(axis="x", color=GRID, linewidth=0.6)
    ax.set_axisbelow(True)
    ax.tick_params(length=0)
    ax.set_xlabel("Paired difference (left − right), 95% page bootstrap interval", fontsize=8.2)
    handles = [Line2D([], [], marker="o", color=BLUE, linestyle="none", ms=6, label="Prediction (difference > 0) met"),
               Line2D([], [], marker="o", color=BLUE, markerfacecolor="white", markeredgewidth=1.3, linestyle="none", ms=6,
                      label="Prediction missed")]
    fig.legend(handles=handles, loc="lower center", ncol=2, frameon=False, fontsize=8, bbox_to_anchor=(0.5, -0.03))
    save(fig, "fig3-registered-tests")


def fig_breakdown() -> None:
    """Post-hoc: (a) audit exact when parts of the reading are replaced by the truth; (b) where empty boxes get content."""
    d = json.loads((ROOT / "results" / "i9-image-2r-breakdown.json").read_text())["readers"]
    arms = [x for x in NAMES if x in d]
    labels = {"work_until": "Authorized to work until", "s1_signed": "Employee signature date",
              "a_title": "List A title", "a_exp": "List A expiration", "b_title": "List B title",
              "b_exp": "List B expiration", "c_title": "List C title", "c_exp": "List C expiration",
              "additional": "Additional information", "rev_title": "Reverification title"}
    aqua = "#00b894"
    short = {"smolvlm500m": "SmolVLM\n500M", "smolvlm2_2b": "SmolVLM2\n2.2B", "qwen25vl7b": "Qwen2.5\nVL-7B",
             "qwen3vl8b": "Qwen3\nVL-8B", "internvl35_8b": "InternVL\n3.5-8B"}
    fig, (ax, hx) = plt.subplots(1, 2, figsize=(8.0, 3.4), gridspec_kw={"wspace": 0.6, "width_ratios": [0.9, 1.1]})
    y = list(range(len(arms)))[::-1]
    series = [("as_recorded", "As recorded", BLUE, "o", True),
              ("present_values_corrected", "Present values corrected", aqua, "s", True),
              ("absent_values_corrected", "Absent values corrected", ORANGE, "D", True)]
    for yy, arm in zip(y, arms, strict=True):
        r = d[arm]["tolerant"]["frozen_question"]
        n = r["n_pages"]
        vals = [r["audit_exact_pages"][k] / n for k, *_ in series]
        ax.plot([min(vals), max(vals)], [yy, yy], color="#b9b9b9", linewidth=1.2, zorder=2)
        for (_k, _l, c, m, filled), v, dy in zip(series, vals, (0.16, 0.0, -0.16), strict=True):
            ax.plot([v], [yy + dy], marker=m, ms=5.8, linestyle="none", zorder=4, color=c,
                    markerfacecolor=c if filled else "white", markeredgecolor="white" if filled else c,
                    markeredgewidth=1.0 if filled else 1.3)
    ax.set_yticks(y, [NAMES[x] for x in arms])
    ax.set_ylim(-0.6, len(arms) - 0.4)
    ax.set_xlim(-0.03, 1.03)
    ax.set_xticks([0, 0.25, 0.5, 0.75, 1.0], ["0", ".25", ".5", ".75", "1"])
    ax.grid(axis="x", color=GRID, linewidth=0.6)
    ax.set_axisbelow(True)
    ax.tick_params(length=0)
    ax.set_title("(a) Audit exact, frozen question, tolerant reading", fontsize=8.8, color=INK, loc="left", pad=6)
    ax.set_xlabel("Share of pages", fontsize=8)
    handles = [Line2D([], [], marker=m, color=c, markerfacecolor=c if f else "white", markeredgecolor=c,
                      linestyle="none", ms=5.8, label=lab) for _k, lab, c, m, f in series]
    ax.legend(handles=handles, loc="upper center", bbox_to_anchor=(0.3, -0.2), ncol=1, frameon=False, fontsize=7.6,
              handletextpad=0.2, columnspacing=1.0)
    keys = [k for k in labels if any(k in d[x]["tolerant"]["frozen_question"]["empty_box_by_field"] for x in arms)]
    grid = [[d[x]["tolerant"]["frozen_question"]["empty_box_by_field"][k]["answered_with_content"]
             / d[x]["tolerant"]["frozen_question"]["empty_box_by_field"][k]["empty"] for x in arms] for k in keys]
    cmap = matplotlib.colors.LinearSegmentedColormap.from_list("seq", ["#f3f8fe", "#84b9f3", "#257de0", "#0e3d7e"])
    hx.imshow(grid, cmap=cmap, vmin=0, vmax=1, aspect="auto")
    for i, row in enumerate(grid):
        for j, v in enumerate(row):
            hx.text(j, i, f"{v:.2f}".lstrip("0") if v < 1 else "1", ha="center", va="center", fontsize=7,
                    color="white" if v > 0.55 else INK)
    hx.set_xticks(range(len(arms)), [short[x] for x in arms], fontsize=7, color=INK)
    hx.set_yticks(range(len(keys)), [labels[k] for k in keys], fontsize=7.8)
    hx.set_xticks([x - 0.5 for x in range(1, len(arms))], minor=True)
    hx.set_yticks([x - 0.5 for x in range(1, len(keys))], minor=True)
    hx.grid(which="minor", color="white", linewidth=2)
    hx.tick_params(which="both", length=0)
    for sp in hx.spines.values():
        sp.set_visible(False)
    hx.set_title("(b) Empty boxes given a value, tolerant reading", fontsize=8.8, color=INK, loc="left", pad=6)
    save(fig, "fig4-where-audit-errors-come-from")


def fig_study3() -> None:
    """Second study: audit exact per reader on three page sets, without and with the sentence (tolerant reading)."""
    path = ROOT / "results" / "i9-image-3-study.json"
    if not path.exists():
        return
    d = json.loads(path.read_text())
    names = {"qwen25vl7b": "Qwen2.5-VL-7B", "qwen3vl8b": "Qwen3-VL-8B", "internvl35_8b": "InternVL3.5-8B",
             "qwen3vl32b": "Qwen3-VL-32B"}
    arms = [a for a in names if a in d["readers"]]
    rows = ["Template reader, own layout", "Template reader, other layout", *[names[a] for a in arms]]
    y = {r: i for i, r in enumerate(rows[::-1])}
    own = {"A": "ocr_templateA_on_A", "B": "ocr_templateB_on_B", "BS": "ocr_templateB_on_BS"}
    titles = {"A": "Layout A", "B": "Layout B", "BS": "Layout B, scan-like"}
    floor = d["floors"]["pass_always"]["audit_exact"]["value"]
    fig, axes = plt.subplots(1, 3, figsize=(8.2, 2.9), sharey=True, gridspec_kw={"wspace": 0.08})
    for ax, ps in zip(axes, ("A", "B", "BS"), strict=True):
        ax.axvline(floor, color=MUTED, linewidth=0.9, linestyle=(0, (3, 2)), zorder=1)
        if own[ps] in d["ocr"]:
            ax.plot([d["ocr"][own[ps]]["audit_exact"]["value"]], [y[rows[0]]], marker="D", ms=6, color=ORANGE,
                    markeredgecolor="white", linestyle="none", zorder=4)
        if ps == "B" and "ocr_templateA_on_B" in d["ocr"]:
            ax.plot([d["ocr"]["ocr_templateA_on_B"]["audit_exact"]["value"]], [y[rows[1]]], marker="D", ms=6,
                    color=ORANGE, markeredgecolor="white", linestyle="none", zorder=4)
        for arm in arms:
            cells = d["readers"][arm]
            if f"{ps}.w0.plain" not in cells:
                continue
            a0 = cells[f"{ps}.w0.plain"]["tolerant"]["audit_exact"]["value"]
            a1 = cells[f"{ps}.w0.empty"]["tolerant"]["audit_exact"]["value"]
            yy = y[names[arm]]
            ax.plot([a0, a1], [yy, yy], color="#b9b9b9", linewidth=1.3, zorder=2)
            ax.plot([a0], [yy], marker="o", ms=6, color=BLUE, markerfacecolor="white", markeredgewidth=1.3,
                    linestyle="none", zorder=3)
            ax.plot([a1], [yy], marker="o", ms=6.4, color=BLUE, markeredgecolor="white", linestyle="none", zorder=4)
        ax.set_title(titles[ps], fontsize=8.8, color=INK, loc="left", pad=6)
        ax.set_xlim(-0.04, 1.04)
        ax.set_xticks([0, 0.25, 0.5, 0.75, 1.0], ["0", ".25", ".5", ".75", "1"])
        ax.set_ylim(-0.6, len(rows) - 0.4)
        ax.grid(axis="x", color=GRID, linewidth=0.6)
        ax.set_axisbelow(True)
        ax.tick_params(length=0)
    axes[0].set_yticks(list(y.values()), list(y.keys()))
    axes[1].set_xlabel("Audit exact, share of pages", fontsize=8)
    handles = [Line2D([], [], marker="o", color=BLUE, markerfacecolor="white", markeredgewidth=1.3, linestyle="none",
                      ms=6, label="Reader, without the sentence"),
               Line2D([], [], marker="o", color=BLUE, linestyle="none", ms=6, label="Reader, with the sentence"),
               Line2D([], [], marker="D", color=ORANGE, linestyle="none", ms=6, label="Template reader"),
               Line2D([], [], color=MUTED, linewidth=0.9, linestyle=(0, (3, 2)), label="PASS on every page")]
    fig.legend(handles=handles, loc="lower center", ncol=4, frameon=False, fontsize=7.8, bbox_to_anchor=(0.5, -0.14),
               handletextpad=0.3, columnspacing=1.4)
    save(fig, "fig5-second-study")


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    fig_scores()
    fig_forest()
    fig_breakdown()
    fig_study3()
    print("wrote", ", ".join(sorted(p.name for p in OUT.iterdir())))
