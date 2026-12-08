#!/usr/bin/env python3
"""Draw the README figure from results/floors-golden-seed777.json. Standard library only.

    python3 scripts/make_readme_figure.py           write both SVGs
    python3 scripts/make_readme_figure.py --check   exit 1 if the committed SVGs are stale

The figure is the leakage harness of that file: severity-weighted recall
(strict scorer) of three arms on golden, on its template-disjoint tasks and
on the mutated set. Every number drawn is formatted from a key of the result
file, at three decimals as habeas_model.claims prints it. Nothing is typed
by hand.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "results" / "floors-golden-seed777.json"
OUT = ROOT / "docs" / "assets"
RECALL = "severity_weighted_recall"
ARMS = [("prompt_text_to_oracle", "regex + verify()"),
        ("token_tree", "token tree"),
        ("train_template_lookup", "template lookup")]
SETS = [("G0", "golden"), ("G_disjoint", "disjoint"), ("G_M5", "mutated")]
THEMES = {
    "light": {"loud": "#111111", "muted": "#666660", "rule": "#d9d8cb"},
    "dark": {"loud": "#fffff5", "muted": "#9a9a90", "rule": "#2f3742"},
}
FONT = "-apple-system,BlinkMacSystemFont,'Segoe UI',Helvetica,Arial,sans-serif"
W, H = 880, 272
SIZE = 23                     # 10 px when the README shows the figure 390 px wide
LEFT = 8                      # left edge of the row labels and the note
COL_X = [215, 440, 665]       # left edge of each evaluation set's column
BAR_W, BAR_H = 124, 16        # track length (recall 1), bar height
NUM_X = BAR_W + 74            # right edge of a column's numbers, from its left edge
HEAD_Y = [28, 58]             # baselines: set name, task count
ROW_Y = [104, 152, 200]       # bar centre of each arm
NOTE_Y = 258


def render(data: dict, theme: str) -> str:
    c = THEMES[theme]
    harness = data["leakage_harness"]
    seed = data["inputs"]["eval"]["generator_seeds"][0]

    def recall(arm: str, s: str) -> float:
        return harness["arms"][arm][s]["strict"][RECALL]

    def text(px, py, s, fill, anchor="start"):
        return (f'<text x="{px}" y="{py}" fill="{fill}" font-size="{SIZE}" '
                f'text-anchor="{anchor}">{s}</text>')

    def bar(px, py, w, fill):
        return f'<path fill="{fill}" d="M{px} {py - BAR_H // 2}h{w:.1f}v{BAR_H}h-{w:.1f}z"/>'

    title = "Severity-weighted recall by arm and evaluation set"
    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" role="img" '
        f'font-family="{FONT}">',
        f"<title>{title}: " + "; ".join(
            f"{label} " + ", ".join(f"{name} {recall(arm, s):.3f}" for s, name in SETS)
            for arm, label in ARMS) + "</title>",
    ]
    for (s, name), x in zip(SETS, COL_X):
        out += [text(x, HEAD_Y[0], name, c["loud"]),
                text(x, HEAD_Y[1], f"{harness['sets'][s]['n_tasks']} tasks", c["muted"])]
    # The oracle's own arm is the loud row. Every bar sits on a track one recall long,
    # so a recall of zero is an empty track.
    for i, ((arm, label), y) in enumerate(zip(ARMS, ROW_Y)):
        tone = c["loud"] if i == 0 else c["muted"]
        out.append(text(LEFT, y + 8, label, tone))
        for (s, _), x in zip(SETS, COL_X):
            v = recall(arm, s)
            out.append(bar(x, y, BAR_W, c["rule"]))
            if v > 0:
                out.append(bar(x, y, v * BAR_W, tone))
            out.append(text(x + NUM_X, y + 8, f"{v:.3f}", tone, "end"))
    out.append(text(LEFT, NOTE_Y, f"severity-weighted recall, strict scorer, seed {seed}",
                    c["muted"]))
    out.append("</svg>")
    return "\n".join(out) + "\n"


def main() -> int:
    data = json.loads(SOURCE.read_text())
    stale = []
    for theme in THEMES:
        path = OUT / f"fig-floors-{theme}.svg"
        svg = render(data, theme)
        if "--check" in sys.argv[1:]:
            if not path.exists() or path.read_text() != svg:
                stale.append(path.name)
        else:
            OUT.mkdir(parents=True, exist_ok=True)
            path.write_text(svg)
            print(f"wrote {path.relative_to(ROOT)}")
    if stale:
        print("stale: " + ", ".join(stale) + "; run python3 scripts/make_readme_figure.py")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
