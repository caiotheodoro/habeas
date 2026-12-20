"""Generated blocks for the I9-IMG 3 part of docs/paper/paper.md, the prompt
appendix and the worked example. Numbers come from `results/i9-image-3-study.json`
and the committed records; nothing is typed by hand."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from habeas_forge import i9_layout as L
from habeas_forge.verify import verify

from . import i9_protocol_2 as P2
from . import i9_protocol_2r as R
from . import i9_protocol_3 as P
from .i9_common import load_tasks
from .i9_image_2_paths import paths_v2
from .i9_read import TEXT_KEYS, predict, vlm_fields
from .i9_score import field_match

STUDY_3 = "results/i9-image-3-study.json"
NAMES = {"qwen25vl7b": "Qwen2.5-VL-7B", "qwen3vl8b": "Qwen3-VL-8B", "internvl35_8b": "InternVL3.5-8B",
         "qwen3vl32b": "Qwen3-VL-32B"}
OCR = {"ocr_templateA_on_A": ("Template A reader", "A"), "ocr_templateA_on_B": ("Template A reader", "B"),
       "ocr_templateB_on_B": ("Template B reader", "B"), "ocr_templateB_on_BS": ("Template B reader", "B scan-like")}
SETS = {"A": "A", "B": "B", "BS": "B scan-like"}
TESTS = {"G1": "with sentence − without, layout B", "G3": "clean − scan-like, with sentence",
         "G4": "reader with sentence − template A reader, layout B",
         "G5": "template B reader − reader with sentence, layout B",
         "G6": "32B − 8B (Qwen3), layout B", "G7": "mean over three wordings, with sentence − without",
         "G8": "absent values corrected − present values corrected, no sentence"}


def _f(x: Any) -> str:
    return "n/a" if x is None else f"{x:.3f}"


def _kn(e: dict[str, Any]) -> str:
    lo, hi = e["clopper_pearson_ci95"]
    return f"{e['k']} of {e['n']} ({e['value']:.3f} [{lo:.3f}, {hi:.3f}])"


def _cell(d: dict[str, Any], arm: str, cell: str, reading: str = "tolerant") -> dict[str, Any] | None:
    return d["readers"].get(arm, {}).get(cell, {}).get(reading)


def table_audit(d: dict[str, Any]) -> str:
    out = ["Audit exact on seed 5521: pages where the violations derived from the reader's answers equal the "
           "oracle's. Tolerant reading unless marked strict; brackets are 95% exact binomial intervals.", "",
           "| System | Layout | Without the sentence | With the sentence | Strict, without | Strict, with |",
           "|---|---|---|---|---|---|",
           f"| PASS on every page (floor) | any | {_kn(d['floors']['pass_always']['audit_exact'])} | – | – | – |"]
    for arm, (name, where) in OCR.items():
        if arm in d["ocr"]:
            out.append(f"| {name} | {where} | {_kn(d['ocr'][arm]['audit_exact'])} | – | – | – |")
    for arm, name in NAMES.items():
        for ps in P.PAGESETS:
            t0, t1 = _cell(d, arm, f"{ps}.w0.plain"), _cell(d, arm, f"{ps}.w0.empty")
            s0, s1 = _cell(d, arm, f"{ps}.w0.plain", "strict"), _cell(d, arm, f"{ps}.w0.empty", "strict")
            if t0 and t1 and s0 and s1:
                out.append(f"| {name} | {SETS[ps]} | {_kn(t0['audit_exact'])} | {_kn(t1['audit_exact'])} | "
                           f"{s0['audit_exact']['k']} of {s0['n_pages']} | {s1['audit_exact']['k']} of "
                           f"{s1['n_pages']} |")
    return "\n".join(out)


def table_fields(d: dict[str, Any]) -> str:
    out = ["Field scores on layout B, wording 0, tolerant reading, n = "
           f"{d['protocol']['n']} pages. Precision, recall and F1 are over text boxes: a value given for an empty "
           "box is a false positive.", "",
           "| Reader | Question | Filled boxes matched | Empty boxes matched | Marks matched | Text precision "
           "| Text recall | Text F1 | All 24 right | Audit exact |", "|---|---|---|---|---|---|---|---|---|---|"]
    for arm, (name, _w) in OCR.items():
        if arm in d["ocr"] and arm.endswith("on_B"):
            s = d["ocr"][arm]
            out.append(f"| {name} | – | {_f(s['filled_boxes_matched'])} | {_f(s['empty_boxes_matched'])} | "
                       f"{_f(s['marks_matched'])} | {_f(s['text_field_precision'])} | {_f(s['text_field_recall'])} | "
                       f"{_f(s['text_field_f1'])} | {_f(s['all_fields_right']['value'])} | "
                       f"{_f(s['audit_exact']['value'])} |")
    for arm, name in NAMES.items():
        for cond, label in (("plain", "without sentence"), ("empty", "with sentence")):
            s = _cell(d, arm, f"B.w0.{cond}")
            if s:
                out.append(f"| {name} | {label} | {_f(s['filled_boxes_matched'])} | {_f(s['empty_boxes_matched'])} | "
                           f"{_f(s['marks_matched'])} | {_f(s['text_field_precision'])} | "
                           f"{_f(s['text_field_recall'])} | {_f(s['text_field_f1'])} | "
                           f"{_f(s['all_fields_right']['value'])} | {_f(s['audit_exact']['value'])} |")
    return "\n".join(out)


def table_wording(d: dict[str, Any]) -> str:
    out = [f"Audit exact under three wordings of the text-field question, first {P.PARAPHRASE_N} pages of layout B, "
           "tolerant reading.", "",
           "| Reader | Without the sentence: wording 0, 1, 2 | Range | With the sentence: wording 0, 1, 2 | Range |",
           "|---|---|---|---|---|"]
    for arm, name in NAMES.items():
        w = d["descriptive"].get(arm, {})
        if "wording_audit_exact_plain" in w:
            a, b = w["wording_audit_exact_plain"], w["wording_audit_exact_empty"]
            out.append(f"| {name} | {', '.join(_f(x) for x in a['by_wording'])} | {_f(a['range'])} | "
                       f"{', '.join(_f(x) for x in b['by_wording'])} | {_f(b['range'])} |")
    return "\n".join(out)


def table_tests(d: dict[str, Any]) -> str:
    floor = d["protocol"]["p_value_floor"]
    out = ["| Test | Reader | Pages | Left | Right | Difference [95% bootstrap] | Sign-flip p | Holm p | Predicted > 0 |",
           "|---|---|---|---|---|---|---|---|---|"]
    met = total = 0
    for name in d["protocol"]["holm_family"]:
        g, who = name.split(":")
        t = d["hypotheses"][name]
        label = NAMES.get(who, {"plain": "without sentence", "empty": "with sentence"}.get(who, who))
        if t.get("status") == "not run":
            out.append(f"| {g}: {TESTS[g]} | {label} | – | – | – | – | – | – | not run |")
            continue
        total += 1
        met += bool(t["met"])
        verdict = "met" if t["met"] else ("missed, opposite sign" if t["diff"] < 0 and t["holm_p"] < d["protocol"]["alpha"]
                                          else "missed")
        raw = f"≤ {floor:.4f}" if t["sign_flip_p"] <= floor * 1.5 else f"{t['sign_flip_p']:.4f}"
        out.append(f"| {g}: {TESTS[g]} | {label} | {t['n_pages']} | {_f(t['a'])} | {_f(t['b'])} | "
                   f"{t['diff']:+.3f} [{t['ci95'][0]:.3f}, {t['ci95'][1]:.3f}] | {raw} | {t['holm_p']:.4f} | {verdict} |")
    out += ["", f"{met} of {total} registered predictions were met. Two-sided sign-flip test, 10,000 draws; a "
            "prediction is met when the difference is above zero and the Holm-adjusted p is under 0.05."]
    return "\n".join(out)


def table_replay(d: dict[str, Any]) -> str:
    out = ["Registered replay on seed 5521, layout B, no sentence, tolerant reading: audit exact when a reader's "
           "absent values (empty boxes, marks with no box marked) or its present values are replaced by the truth.", "",
           "| Reader | As recorded | Absent values corrected | Present values corrected |", "|---|---|---|---|"]
    for arm, name in NAMES.items():
        s = _cell(d, arm, "B.w0.plain")
        if s:
            out.append(f"| {name} | {s['audit_exact']['k']} of {s['n_pages']} | "
                       f"{s['audit_exact_absent_corrected']['k']} of {s['n_pages']} | "
                       f"{s['audit_exact_present_corrected']['k']} of {s['n_pages']} |")
    return "\n".join(out)


def summary3(d: dict[str, Any]) -> str:
    arms = [a for a in NAMES if a in d["readers"]]
    n = d["protocol"]["n"]

    def ks(cell: str) -> str:
        return ", ".join(str(_cell(d, a, cell)["audit_exact"]["k"]) for a in arms if _cell(d, a, cell))  # type: ignore[index]
    lines = [f"On a fresh seed with a second layout ({n} pages; {', '.join(NAMES[a] for a in arms)}), audits "
             f"without the sentence were exact on {ks('B.w0.plain')} pages and with it on {ks('B.w0.empty')}; "
             f"PASS on every page is exact on {d['floors']['pass_always']['audit_exact']['k']}."]
    o = d["ocr"]
    if {"ocr_templateA_on_B", "ocr_templateB_on_B", "ocr_templateB_on_BS"} <= set(o):
        lines.append(f"The template reader built for the first layout was exact on "
                     f"{o['ocr_templateA_on_B']['audit_exact']['k']} of {n} pages of the second; a template built "
                     f"for the second was exact on {o['ocr_templateB_on_B']['audit_exact']['k']}, and on "
                     f"{o['ocr_templateB_on_BS']['audit_exact']['k']} once the pages were made scan-like.")
    small = [a for a in arms if _cell(d, a, "BS.w0.empty")]
    if small:
        lines.append("On scan-like pages with the sentence, the three smaller readers were exact on "
                     + ", ".join(str(_cell(d, a, "BS.w0.empty")["audit_exact"]["k"]) for a in small)  # type: ignore[index]
                     + " pages.")
    from .paper_attribution import tally
    lines.append("Second study: " + tally(d["hypotheses"], [h for h, t in d["hypotheses"].items()
                                                              if t.get("status") != "not run"], "second", "met") + ".")
    return "\n".join(lines)


def abstract3(d: dict[str, Any]) -> str:
    """The abstract's second-study figures."""
    arms = [a for a in NAMES if a in d["readers"]]

    def ks(cell: str) -> str:
        return ", ".join(str(_cell(d, a, cell)["audit_exact"]["k"]) for a in arms)  # type: ignore[index]
    return (f"On {d['protocol']['n']} fresh forms in a second layout, with a 32B reader added, audits were exact on "
            f"{ks('B.w0.plain')} pages without such a sentence and {ks('B.w0.empty')} with it (floor "
            f"{d['floors']['pass_always']['audit_exact']['k']}).")


def prompts() -> str:
    q = P.questions(0, "plain")
    out = ["Text-field question, three wordings (`{label}` is the printed label of the box):", ""]
    out += [f"{i}. `{p}`" for i, p in enumerate(P.FIELD_PROMPTS)]
    out += ["", "The sentence added in the with-sentence condition, one per wording:", ""]
    out += [f"{i}. `{s.strip()}`" for i, s in enumerate(P.EMPTY_SUFFIXES)]
    out += ["", "Mark questions, the same in every wording:", ""]
    out += [f"- {k}: `{q[k]}`" for k in L.MARKS]
    out += ["", f"In the with-sentence condition of the second study the category question also ends with "
            f"`{P.CATEGORY_NONE_SUFFIX.strip()}`. In the first study the added sentence was "
            f"`{R.ABSTAIN_SUFFIX.strip()}`, on text-field questions only.", "",
            f"Direct audit (first study only): `{P2.AUDIT_PROMPT}`, after the repository's auditor system prompt.",
            "", f"Decoding: greedy, {P.MAX_NEW_TOKENS} new tokens per question."]
    return "\n".join(out)


def example(root: Path) -> str:
    """The first seed-4409 page where Qwen3-VL-8B matched every filled box and mark and the audit is still wrong."""
    res = str(root / "results")
    tasks = load_tasks(paths_v2(res)["tasks"])
    comp: dict[str, dict[str, str]] = {}
    with open(R.reader_paths("qwen3vl8b", res)["image"], encoding="utf-8") as f:
        for line in f:
            r = json.loads(line)
            comp.setdefault(r["task_id"], {})[r["field"]] = r["completion"]
    for t in tasks:
        truth, raw = L.fields(t.form), comp[t.task_id]
        got = vlm_fields(dict(raw), strict_evidence=True)
        wrong = [k for k in L.FIELD_KEYS if not field_match(got[k], truth[k])]
        verdict = predict(dict(got), verify)
        if not wrong or any(truth[k] for k in wrong) or verdict is None:
            continue
        want = sorted(f"{v.type.value} ({v.field})" for v in t.expected.violations)
        have = sorted(f"{v.type.value} ({v.field})" for v in verdict.violations)
        if want == have or len(wrong) > 4 or not want:
            continue
        n_filled = sum(1 for k in TEXT_KEYS if truth[k])
        marks = {"category": "citizenship category boxes", "everify": "E-Verify line",
                 "copies": "copies-retained line", "alt_procedure": "alternative-procedure box"}
        out = [f"Page `{t.task_id}`, Qwen3-VL-8B, frozen question. All {n_filled} filled text boxes match and every "
               f"marked box is read correctly. {len(wrong)} absent values were answered with content:", ""]
        out += [(f"- {L.LABELS[k]}: the box is empty; the reader answered `{raw[k].strip()}`" if k in L.LABELS else
                 f"- {marks[k]}: no box is marked; the reader answered `{raw[k].strip()}`") for k in wrong]
        out += ["", "Violations the oracle finds on the page: " + (", ".join(want) or "none") + ".", "",
                "Violations derived from the reader's answers: " + (", ".join(have) or "none") + "."]
        return "\n".join(out)
    raise ValueError("no example page found")


def blocks3(root: Path) -> dict[str, str]:
    d = json.loads((root / STUDY_3).read_text())
    return {"s3summary": summary3(d), "abstract3": abstract3(d), "s3audit": table_audit(d), "s3fields": table_fields(d),
            "s3wording": table_wording(d), "s3tests": table_tests(d), "s3replay": table_replay(d),
            "prompts": prompts(), "example": example(root)}


def write_page_figure(root: Path) -> str:
    """One seed-5521 form drawn three ways, side by side, for the paper."""
    import io

    from PIL import Image

    from .i9img3_recorder import page_bytes, tasks_path
    task = load_tasks(tasks_path(str(root / "results")))[0]
    tiles = []
    for ps in P.PAGESETS:
        img = Image.open(io.BytesIO(page_bytes(task, ps))).convert("L")
        w = 520
        tiles.append(img.resize((w, round(img.height * w / img.width)), Image.Resampling.LANCZOS))
    gap = 16
    sheet = Image.new("L", (sum(t.width for t in tiles) + gap * (len(tiles) - 1), max(t.height for t in tiles)), 255)
    x = 0
    for t in tiles:
        sheet.paste(t, (x, 0))
        x += t.width + gap
    out = root / "docs/paper/figures/fig1-page-sets.png"
    sheet.save(out, format="PNG", optimize=True)
    return str(out)


if __name__ == "__main__":
    print(write_page_figure(Path(__file__).resolve().parents[3]))
