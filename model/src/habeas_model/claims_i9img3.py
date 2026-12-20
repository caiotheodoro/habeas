"""Claims rows for I9-IMG 3. Every figure is read from the study artifact; with
no artifact the single row says not run and carries no value."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

I9IMG3_STUDY = "results/i9-image-3-study.json"
NAMES = {"qwen25vl7b": "Qwen2.5-VL-7B", "qwen3vl8b": "Qwen3-VL-8B", "internvl35_8b": "InternVL3.5-8B",
         "qwen3vl32b": "Qwen3-VL-32B"}
Row = tuple[str, str, str, str]


def _k(d: dict[str, Any], arm: str, cell: str) -> str:
    s = d["readers"][arm][cell]["tolerant"]
    return f"{s['audit_exact']['k']} of {s['n_pages']}"


def i9img3_rows(root: Path) -> list[Row]:
    path = root / I9IMG3_STUDY
    if not path.exists():
        return [("I9-IMG 3 on fresh seed 5521: second layout, scan-like pages, wordings, a 32B reader",
                 "**not run** — protocol registered 2026-12-19; no study artifact", "`docs/I9IMG3.md`",
                 "registered protocol; no outcome")]
    d = json.loads(path.read_text())
    arms = [a for a in NAMES if a in d["readers"]]
    names = ", ".join(NAMES[a] for a in arms)
    o, n = d["ocr"], d["protocol"]["n"]
    fam = [t for t in d["hypotheses"].values() if t.get("status") != "not run"]
    small = [a for a in arms if "BS.w0.empty" in d["readers"][a]]
    return [
        (f"I9-IMG 3 on fresh seed 5521, second layout: {names} (in that order), tolerant reading",
         "audit exact without the sentence " + ", ".join(_k(d, a, "B.w0.plain") for a in arms)
         + "; with it " + ", ".join(_k(d, a, "B.w0.empty") for a in arms)
         + f"; PASS on every page {d['floors']['pass_always']['audit_exact']['k']} of {n}",
         f"`{I9IMG3_STUDY}`",
         f"{sum(bool(t['met']) for t in fam)} of {len(fam)} registered family predictions met; the predictions were "
         "written after every seed-4409 result had been read; both layouts come from one generator and one author; "
         "the strict reading is in the artifact beside the tolerant one"),
        ("I9-IMG 3: the template reader on and off its layout, and on scan-like pages",
         f"template A on layout B {o['ocr_templateA_on_B']['audit_exact']['k']} of {n}; template B on layout B "
         f"{o['ocr_templateB_on_B']['audit_exact']['k']} of {n}; template B on scan-like pages "
         f"{o['ocr_templateB_on_BS']['audit_exact']['k']} of {n}; readers with the sentence on scan-like pages "
         + ", ".join(_k(d, a, "BS.w0.empty") for a in small),
         f"`{I9IMG3_STUDY}`",
         "scan-like pages are rendered pages with rotation, blur, noise and compression; no paper was scanned and "
         "no real form was read"),
    ]
