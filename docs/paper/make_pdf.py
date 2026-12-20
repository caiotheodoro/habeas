"""Build docs/paper/paper.pdf from paper.md.

    uv run --no-project --with pypandoc-binary==1.15 python docs/paper/make_pdf.py

pandoc (bundled by pypandoc-binary) writes LaTeX; tectonic compiles it. Neither is a
project dependency. SVG figures are swapped for their PNG twins. The PDF is a build
product and is not committed.
"""
from __future__ import annotations

import re
import subprocess
import sys
from pathlib import Path

import pypandoc

HERE = Path(__file__).resolve().parent
HEADER = r"""
\usepackage{booktabs,longtable,array}
\usepackage[margin=0.9in]{geometry}
\usepackage{microtype}
\usepackage{graphicx}
\usepackage{newunicodechar}
\newunicodechar{≤}{\ensuremath{\leq}}
\newunicodechar{−}{\ensuremath{-}}
\graphicspath{{../}}
\AtBeginEnvironment{longtable}{\scriptsize\setlength{\tabcolsep}{3pt}\raggedright}
\setlength{\emergencystretch}{3em}
"""


def main() -> int:
    text = (HERE / "paper.md").read_text()
    text = re.sub(r"<!-- gen:[a-z0-9]+:(begin|end) -->\n", "", text)
    text = re.sub(r"\(figures/([a-z0-9-]+)\.svg\)", r"(figures/\1.png)", text)
    title, body = text.split("\n", 1)
    meta = f"---\ntitle: \"{title.lstrip('# ').strip()}\"\nauthor: Caio Theodoro\ndate: 2026-12-19\n---\n"
    (HERE / "build").mkdir(exist_ok=True)
    (HERE / "build" / "header.tex").write_text(HEADER)
    tex = HERE / "build" / "paper.tex"
    pypandoc.convert_text(meta + body, "latex", format="markdown-implicit_figures", outputfile=str(tex), extra_args=[
        "--standalone", "--columns=72", "-V", "documentclass=article", "-V", "fontsize=10pt", "-V", "colorlinks=true",
        "--include-in-header", str(HERE / "build" / "header.tex"), "--resource-path", str(HERE)])
    r = subprocess.run(["tectonic", "--keep-logs", "-o", str(HERE / "build"), str(tex)], cwd=HERE, check=False)
    if r.returncode == 0:
        print(HERE / "build" / "paper.pdf")
    return r.returncode


if __name__ == "__main__":
    sys.exit(main())
