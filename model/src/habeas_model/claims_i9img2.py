"""Claims rows for I9-IMG 2 and its reader addendum I9-IMG 2R.

Every figure is read from the two study artifacts. With no artifact the rows
say not run and carry no value. The head-to-head row stays not run until a
recorded complete-grid artifact exists; this module has no outcome schema for it.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[3]

I9IMG2_STUDY = "results/i9-image-2-study.json"
I9IMG2R_STUDY = "results/i9-image-2r-study.json"
HEAD_TO_HEAD = "results/head-to-head.json"
LARGE = ("qwen25vl7b", "qwen3vl8b", "internvl35_8b")
Row = tuple[str, str, str, str]

HEAD_ROW: Row = ("The planned text/image head-to-head",
                 "**not run** — no admitted complete-grid recorded rows",
                 "`docs/I9IMG2-PREFREEZE.md`",
                 "missing arms are not zero; frontier rows require owner, budget, credential, price, "
                 "and input-modality evidence")


def _ex(arm: dict[str, Any]) -> str:
    e = arm["exact_instance_multiset"]
    return f"{e['k']} of {arm['n_tasks']}"


def _span(values: list[float]) -> str:
    return f"{min(values):.3f} to {max(values):.3f}"


def _verdict(v: dict[str, Any]) -> str:
    return "not evaluated" if v["supported"] is None else ("met" if v["supported"] else "missed")


def _p2_row(p2: dict[str, Any]) -> Row:
    a, h = p2["arms"], p2["hypotheses"]
    return ("I9-IMG 2 on fresh seed 4409: audit exact through the rules",
            f"template OCR {_ex(a['ocr_template'])}; Donut-DocVQA {_ex(a['donut_docvqa'])}; "
            f"PASS on every page {_ex(a['pass_always'])}",
            f"`{I9IMG2_STUDY}`",
            f"registered hypotheses: H1 {_verdict(h['H1'])}, H2 {_verdict(h['H2'])}, H3 {_verdict(h['H3'])}, "
            f"H4 {_verdict(h['H4'])} (no pinned auditor revision); synthetic pages from one generator; "
            "the oracle has no practitioner review")


def _reader_rows(r: dict[str, Any]) -> list[Row]:
    a, h = r["arms"], r["hypotheses"]
    fam = [h[n] for n in r["protocol"]["holm_family"] if h[n]["observed"] is not None]
    met = sum(bool(v["supported"]) for v in fam)
    big = [x for x in LARGE if r["row_accounting"].get(x, {}).get("status") == "measured"]
    plain = [a[f"{x}:fields"] for x in big]
    absn = [a[f"{x}:fields_abstain"] for x in big]
    direct = [a[f"{x}:direct_audit"] for x in big]
    pass_k = a["pass_always"]["exact_instance_multiset"]["k"]
    return [
        ("I9-IMG 2R: Qwen2.5-VL-7B, Qwen3-VL-8B and InternVL3.5-8B (in that order) on the same pages, frozen question",
         f"filled boxes matched {_span([p['field_match_filled']['value'] for p in plain])}; empty boxes matched "
         f"{_span([p['field_match_empty']['value'] for p in plain])}; audit exact "
         + ", ".join(_ex(p) for p in plain) + f" against template OCR {_ex(a['ocr_template'])}",
         f"`{I9IMG2R_STUDY}`",
         f"{met} of {len(fam)} registered family predictions met; the predictions were written after two "
         "four-page rehearsals on a development seed; five open models, none larger than 8B; the two "
         "small readers are in the artifact"),
        ("I9-IMG 2R: the same readers with one added sentence asking for EMPTY",
         "audit exact " + ", ".join(_ex(p) for p in absn) + f"; template OCR {_ex(a['ocr_template'])}",
         f"`{I9IMG2R_STUDY}`",
         "one registered wording, not a tuned prompt; template OCR stays ahead of each reader; checkbox "
         "answers are reused from the frozen question"),
        ("I9-IMG 2R: asking the same readers for the audit directly",
         "audit exact " + ", ".join(_ex(p) for p in direct) + f"; PASS on every page {pass_k} of "
         f"{a['pass_always']['n_tasks']}",
         f"`{I9IMG2R_STUDY}`",
         "descriptive, outside the tested family; one prompt; unparseable output counts as wrong"),
    ]


def i9img2_rows(root: Path = ROOT) -> list[Row]:
    if (root / HEAD_TO_HEAD).exists():
        raise RuntimeError("the head-to-head row has no outcome schema; add one before publishing that artifact")
    have2, have2r = (root / I9IMG2_STUDY).exists(), (root / I9IMG2R_STUDY).exists()
    if not have2 and not have2r:
        return [("I9-IMG 2 on fresh seed 4409",
                 "**not run** — protocol registered 2026-12-18; no study artifact",
                 "`docs/I9IMG2-PREFREEZE.md`",
                 "registered protocol and reader addendum (`docs/I9IMG2R.md`); no outcome"), HEAD_ROW]
    if not (have2 and have2r):
        raise RuntimeError("I9-IMG 2 and I9-IMG 2R study artifacts must be published together")
    from .claims_i9img3 import i9img3_rows
    return [_p2_row(json.loads((root / I9IMG2_STUDY).read_text())),
            *_reader_rows(json.loads((root / I9IMG2R_STUDY).read_text())), *i9img3_rows(root), HEAD_ROW]
