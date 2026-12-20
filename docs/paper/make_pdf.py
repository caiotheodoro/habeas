"""Build docs/paper/paper.pdf from paper.md.

    uv run --no-project --with pypandoc-binary==1.15 python docs/paper/make_pdf.py

pandoc (bundled by pypandoc-binary) writes LaTeX; tectonic compiles it. The page is laid out as a
preprint: abstract block, numbered sections, lettered appendices, figure floats. Neither is a
project dependency. SVG figures are swapped for their PNG twins. The PDF is a build
product and is not committed.
"""
from __future__ import annotations

import re
import shutil
import subprocess
import sys
import tarfile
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
\usepackage[font=small,labelfont=bf,skip=6pt]{caption}
\usepackage{float}
\floatplacement{figure}{H}
\usepackage{titlesec}
\titleformat{\section}{\large\bfseries}{\thesection}{0.8em}{}
\titleformat{\subsection}{\normalsize\bfseries}{\thesubsection}{0.8em}{}
\renewenvironment{abstract}{\begin{center}\bfseries\abstractname\end{center}\begin{quote}\small}{\end{quote}}
"""


AUTHOR = "Caio Theodoro"
AFFILIATION = "Avenza Labs"
SITE = "avenza.cloud"
# A tall figure is drawn smaller so it stays beside its text; a wide table gets a wider first column.
SIZE = {"figures/fig3-registered-tests": "{width=68%}"}
WIDE = re.compile(r"^\|---((?:\|---){7,}\|)$", re.MULTILINE)
FIGURE = re.compile(r"!\[[^\]]*\]\((figures/[a-z0-9-]+)\.(?:svg|png)\)\n\n\*Figure \d+\. (.*?)\*\n", re.DOTALL)


def preprint(text: str) -> str:
    """Markdown as kept in the repository -> markdown laid out as a preprint.

    The source numbers its own headings and writes captions as italic paragraphs so it reads on a
    code host. Here the abstract becomes metadata, headings are numbered by LaTeX (the numbers come
    out the same), appendices get letters, and figures become floats with captions.
    """
    text = re.sub(r"<!-- gen:[a-z0-9]+:(begin|end) -->\n", "", text)
    title, body = text.split("\n", 1)
    head, rest = body.split("## 1. ", 1)
    abstract = head.split("## Abstract", 1)[1].strip()
    rest = "## 1. " + rest
    rest = FIGURE.sub(lambda m: f"![{m[2]}]({m[1]}.png){SIZE.get(m[1], '')}\n", rest)
    rest = WIDE.sub(lambda m: "|------" + m[1], rest)
    if re.search(r"^\*Figure \d", rest, re.MULTILINE):
        raise ValueError("a figure caption was not converted")
    rest = rest.replace("## References", "# References {-}")
    rest = rest.replace("## Appendix A. ", "\\appendix\n\n## Appendix A. ")
    rest = re.sub(r"^### (?:\d+\.\d+|[A-H]\.\d+) ", "## ", rest, flags=re.MULTILINE)
    rest = re.sub(r"^## (?:\d+\. |Appendix [A-H]\. )", "# ", rest, flags=re.MULTILINE)
    if re.search(r"^#+ (\d+\.|Appendix )", rest, re.MULTILINE):
        raise ValueError("a heading was not converted")
    indented = "\n".join("  " + line for line in abstract.splitlines())
    by = f"`{AUTHOR}\\\\ {{\\normalsize {AFFILIATION}}}\\\\ {{\\normalsize\\texttt{{{SITE}}}}}`{{=latex}}"
    meta = (f"---\ntitle: '{title.lstrip('# ').strip()}'\nauthor:\n  - '{by}'\n"
            f"date: '20 December 2026'\nabstract: |\n{indented}\n---\n\n")
    return meta + rest


def main() -> int:
    text = preprint((HERE / "paper.md").read_text())
    (HERE / "build").mkdir(exist_ok=True)
    (HERE / "build" / "header.tex").write_text(HEADER)
    tex = HERE / "build" / "paper.tex"
    pypandoc.convert_text(text, "latex", format="markdown", outputfile=str(tex), extra_args=[
        "--standalone", "--columns=72", "--number-sections", "-V", "documentclass=article", "-V", "fontsize=10pt",
        "-V", "colorlinks=true", "-V", "linkcolor=black", "-V", "urlcolor=blue",
        "--include-in-header", str(HERE / "build" / "header.tex"), "--resource-path", str(HERE)])
    r = subprocess.run(["tectonic", "--keep-logs", "-o", str(HERE / "build"), str(tex)], cwd=HERE, check=False)
    if r.returncode == 0:
        print(HERE / "build" / "paper.pdf")
        print(source_pack(tex))
    return r.returncode


def source_pack(tex: Path) -> Path:
    """A self-contained LaTeX source folder and tarball: paper.tex with the figures it includes beside it."""
    out = HERE / "build" / "arxiv"
    if out.exists():
        shutil.rmtree(out)
    (out / "figures").mkdir(parents=True)
    src = tex.read_text().replace("\\graphicspath{{../}}\n", "")
    (out / "paper.tex").write_text(src)
    for name in sorted(set(re.findall(r"\{figures/([a-z0-9-]+\.png)\}", src))):
        shutil.copy(HERE / "figures" / name, out / "figures" / name)
    (out / "check").mkdir()
    r = subprocess.run(["tectonic", "-o", str(out / "check"), str(out / "paper.tex")], cwd=out, check=False,
                       capture_output=True)
    if r.returncode != 0:
        raise RuntimeError("the source pack does not compile by itself")
    shutil.rmtree(out / "check")
    pack = HERE / "build" / "arxiv-source.tar.gz"
    with tarfile.open(pack, "w:gz") as tar:
        for path in sorted(out.rglob("*")):
            if path.is_file():
                tar.add(path, arcname=str(path.relative_to(out)))
    return pack


if __name__ == "__main__":
    sys.exit(main())
