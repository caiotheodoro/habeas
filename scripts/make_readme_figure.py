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
    "light": {"ink": "#111111", "muted": "#666660"},
    "dark": {"ink": "#fffff5", "muted": "#9a9a90"},
}
FONT = "-apple-system,BlinkMacSystemFont,'Segoe UI',Helvetica,Arial,sans-serif"
W, H = 880, 330
SIZE = 23                     # 10 px when the README shows the figure 390 px wide
COL_X = [215, 440, 665]       # left edge of each evaluation set's column
BAR_W, BAR_H = 130, 16        # bar length at recall 1, bar height
ROW_Y = [196, 250, 304]


def render(data: dict, theme: str) -> str:
    c = THEMES[theme]
    harness = data["leakage_harness"]
    seed = data["inputs"]["eval"]["generator_seeds"][0]

    def recall(arm: str, s: str) -> float:
        return harness["arms"][arm][s]["strict"][RECALL]

    def text(px, py, s, fill, anchor="start"):
        return (f'<text x="{px}" y="{py}" fill="{fill}" font-size="{SIZE}" '
                f'text-anchor="{anchor}">{s}</text>')

    title = "Severity-weighted recall by arm and evaluation set"
    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" role="img" '
        f'font-family="{FONT}">',
        f"<title>{title}: " + "; ".join(
            f"{label} " + ", ".join(f"{name} {recall(arm, s):.3f}" for s, name in SETS)
            for arm, label in ARMS) + "</title>",
        text(8, 34, title, c["ink"]),
        text(8, 66, f"Seed {seed}, strict scorer, no language or vision model in any row",
             c["muted"]),
    ]
    for (s, name), x in zip(SETS, COL_X):
        out += [text(x, 118, name, c["ink"]),
                text(x, 148, f"{harness['sets'][s]['n_tasks']} tasks", c["muted"])]
    for i, ((arm, label), y) in enumerate(zip(ARMS, ROW_Y)):
        out.append(text(8, y + 8, label, c["ink"]))
        fill = c["ink"] if i == 0 else c["muted"]
        for (s, _), x in zip(SETS, COL_X):
            v = recall(arm, s)
            w = max(3.0, v * BAR_W)   # a recall of zero keeps a 3-wide stub
            out += [
                f'<path fill="{fill}" d="M{x} {y - BAR_H // 2}h{w:.1f}v{BAR_H}h-{w:.1f}z"/>',
                text(x + BAR_W + 10, y + 8, f"{v:.3f}", c["ink"]),
            ]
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
