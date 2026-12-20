"""Generated tables for docs/paper/paper.md.

Every number in the paper's marked blocks is written here from the study
artifacts; the prose around the blocks carries no result figure of its own.

    python -m habeas_model.paper --write | --check
"""
from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

import click

ROOT = Path(__file__).resolve().parents[3]
PAPER = "docs/paper/paper.md"
STUDY_R = "results/i9-image-2r-study.json"
STUDY_2 = "results/i9-image-2-study.json"
BREAKDOWN = "results/i9-image-2r-breakdown.json"
NAMES = {"smolvlm500m": "SmolVLM-500M", "smolvlm2_2b": "SmolVLM2-2.2B", "qwen25vl7b": "Qwen2.5-VL-7B",
         "qwen3vl8b": "Qwen3-VL-8B", "internvl35_8b": "InternVL3.5-8B"}
TESTS = {"RA": "template OCR − derived audit", "RB": "PASS on every page − derived audit",
         "RC": "task page − wrong page, filled boxes", "RE": "template OCR − derived audit with EMPTY sentence",
         "RF": "derived audit with EMPTY sentence − without"}


def _f(x: Any) -> str:
    return "n/a" if x is None else f"{x:.3f}"


def _ci(ci: Any) -> str:
    return "" if not ci else f" [{_f(ci[0])}, {_f(ci[1])}]"


def _exact(arm: dict[str, Any]) -> str:
    e = arm["exact_instance_multiset"]
    return f"{_f(e['value'])}{_ci(e['exact_binomial_ci95'])}"


def _p(x: Any) -> str:
    return "n/a" if x is None else ("< 0.0001" if x < 0.0001 else f"{x:.4f}")


def measured(r: dict[str, Any]) -> list[str]:
    return [a for a in NAMES if r["row_accounting"].get(a, {}).get("status") == "measured"]


def table_main(r: dict[str, Any]) -> str:
    a = r["arms"]
    n = a["ocr_template"]["n_tasks"]
    out = [f"Exact = the predicted violation multiset equals the oracle's, per page, n = {n}; "
           "brackets are 95% exact binomial intervals.", "",
           "| System | Filled boxes matched | Empty boxes matched | Marks matched | All 24 fields right "
           "| Derived audit exact | Derived audit exact, EMPTY sentence | Direct audit exact |",
           "|---|---|---|---|---|---|---|---|"]
    for key, name in (("pass_always", "PASS on every page (floor)"), ("flag_every_type", "Flag every type (floor)")):
        out.append(f"| {name} | – | – | – | – | {_exact(a[key])} | – | – |")
    o = a["ocr_template"]
    out.append(f"| Template OCR + rules | {_f(o['field_match_filled']['value'])} | "
               f"{_f(o['field_match_empty']['value'])} | {_f(o['field_match_marks']['value'])} | "
               f"{_f(r['page_link']['ocr_template']['all_fields_correct']['value'])} | {_exact(o)} | – | – |")
    for arm in measured(r):
        f, ab, d = a[f"{arm}:fields"], a[f"{arm}:fields_abstain"], a[f"{arm}:direct_audit"]
        out.append(f"| {NAMES[arm]} | {_f(f['field_match_filled']['value'])} | "
                   f"{_f(f['field_match_empty']['value'])} | {_f(f['field_match_marks']['value'])} | "
                   f"{_f(r['page_link'][arm]['all_fields_correct']['value'])} | {_exact(f)} | {_exact(ab)} | "
                   f"{_exact(d)} |")
    return "\n".join(out)


def table_abstain(r: dict[str, Any]) -> str:
    a = r["arms"]
    out = ["| Reader | Empty boxes matched: frozen prompt | with EMPTY sentence | Filled boxes matched: frozen prompt "
           "| with EMPTY sentence | All 24 right: frozen | with EMPTY sentence |", "|---|---|---|---|---|---|---|"]
    for arm in measured(r):
        f, ab = a[f"{arm}:fields"], a[f"{arm}:fields_abstain"]
        out.append(f"| {NAMES[arm]} | {_f(f['field_match_empty']['value'])} | {_f(ab['field_match_empty']['value'])} "
                   f"| {_f(f['field_match_filled']['value'])} | {_f(ab['field_match_filled']['value'])} | "
                   f"{_f(r['page_link'][arm]['all_fields_correct']['value'])} | "
                   f"{_f(r['page_link'][arm + ':abstain']['all_fields_correct']['value'])} |")
    return "\n".join(out)


def table_tests(r: dict[str, Any]) -> str:
    h = r["hypotheses"]
    n_all, n_ctl = r["protocol"]["n"], r["protocol"]["control_n"]
    out = ["| Test | Reader | Pages | Left | Right | Difference [95% bootstrap] | Holm p | Predicted > 0 |",
           "|---|---|---|---|---|---|---|---|"]
    met = total = 0
    for name in r["protocol"]["holm_family"]:
        test, arm = name.split(":")
        v = h[name]
        if v["observed"] is None:
            continue
        o = v["observed"]
        total += 1
        met += bool(v["supported"])
        floor = o["sign_flip_p"] <= 1.5 / 10001
        verdict = "met" if v["supported"] else ("missed, opposite sign" if o["diff"] < 0 and v["holm_p"] < 0.05
                                                else "missed")
        out.append(f"| {test}: {TESTS[test]} | {NAMES[arm]} | {n_ctl if test == 'RC' else n_all} | {_f(o['a'])} | "
                   f"{_f(o['b'])} | {o['diff']:+.3f}{_ci(o['ci95'])} | {'≤ ' if floor else ''}{_p(v['holm_p'])} | "
                   f"{verdict} |")
    t1, t2 = h["T1"], h["T2"]
    out += ["", "The test is a two-sided sign-flip test with 10,000 random draws, so no p-value can fall below "
            f"1/10001; after the Holm step over {total} tests the smallest reportable value is "
            f"{total / 10001:.4f}, printed as ≤.", "",
            f"{met} of {total} registered family predictions were met. "
            f"T1 (a reader matches at least 0.90 of filled boxes while template OCR beats its derived audit): "
            f"{'met' if t1['supported'] else 'missed'}"
            + (f" ({', '.join(NAMES[a] for a in t1['readers'])})" if t1["readers"] else "") + ". "
            f"T2 (no reader gets all 24 fields right on half the pages): {'met' if t2['supported'] else 'missed'}."]
    return "\n".join(out)


def table_link(r: dict[str, Any]) -> str:
    out = ["| Reader, prompt | Pages with all 24 right | Expected if field errors were independent "
           "| Audit exact on those pages | Audit exact on pages with a wrong field | Wrong fields per page |",
           "|---|---|---|---|---|---|"]

    def row(label: str, link: dict[str, Any]) -> str:
        a, w = link["audit_exact_given_all_fields_correct"], link["audit_exact_given_any_field_wrong"]
        return (f"| {label} | {link['all_fields_correct']['k']} of {link['all_fields_correct']['n']} | "
                f"{_f(link['independence_expectation_all_fields'])} | "
                f"{'n/a' if not a['n'] else str(a['k']) + ' of ' + str(a['n'])} | "
                f"{'n/a' if not w['n'] else str(w['k']) + ' of ' + str(w['n'])} | "
                f"{link['wrong_fields_per_page_mean']:.2f} |")
    out.append(row("Template OCR", r["page_link"]["ocr_template"]))
    for arm in measured(r):
        out.append(row(f"{NAMES[arm]}, frozen", r["page_link"][arm]))
        out.append(row(f"{NAMES[arm]}, EMPTY sentence", r["page_link"][arm + ":abstain"]))
    return "\n".join(out)


def table_other(r: dict[str, Any]) -> str:
    a, d, s = r["arms"], r["descriptive_contrasts"], r["lenient_sensitivity"]
    out = ["| Reader | Direct audit − PASS [95%] | Direct audit unparseable | Derived audit, registered sensitivity reading "
           "| same, EMPTY sentence | Template OCR − that [95%] |", "|---|---|---|---|---|---|"]
    for arm in measured(r):
        dp = d[arm]["direct_audit_minus_pass"]
        acc = r["row_accounting"][arm]["direct_audit"]
        so = s[arm]["ocr_minus_fields_abstain_lenient"]
        out.append(f"| {NAMES[arm]} | {dp['diff']:+.3f}{_ci(dp['ci95'])} | {acc['invalid_output']} of {acc['scored']} | "
                   f"{_exact(a[arm + ':fields_lenient'])} | {_exact(a[arm + ':fields_abstain_lenient'])} | "
                   f"{so['diff']:+.3f}{_ci(so['ci95'])} |")
    ra = r["rank_agreement"]
    out += ["", f"Across {len(ra['systems'])} systems, Kendall's tau-a between field match on all boxes and "
            f"derived-audit exact rate is {_f(ra['kendall_tau_a'])} (description only)."]
    return "\n".join(out)


def table_p2(p2: dict[str, Any]) -> str:
    a, h = p2["arms"], p2["hypotheses"]
    out = [f"I9-IMG 2 as registered, n = {p2['protocol']['n']} pages.", "",
           "| Arm | Derived audit exact | Filled boxes matched |", "|---|---|---|"]
    for key, name in (("pass_always", "PASS on every page"), ("flag_every_type", "Flag every type"),
                      ("ocr_template", "Template OCR + rules"), ("donut_docvqa", "Donut-DocVQA"),
                      ("donut_docvqa_wrong_page", "Donut-DocVQA, wrong page"),
                      ("donut_docvqa_blank", "Donut-DocVQA, blank page"),
                      ("smolvlm500m_first40", "SmolVLM-500M, first 40 pages")):
        if key in a:
            filled = "–" if key in ("pass_always", "flag_every_type") else _f(a[key]["field_match_filled"]["value"])
            out.append(f"| {name} | {_exact(a[key])} | {filled} |")
    out += ["", "| Hypothesis | Verdict |", "|---|---|"]
    for name, text in (("H1", "Donut beats PASS on every page"), ("H2", "template OCR beats Donut"),
                       ("H3", "Donut reads the task page better than a wrong page"),
                       ("H4", "base auditor beats PASS on every page")):
        v = h[name]
        verdict = "not evaluated (no pinned revision)" if v["supported"] is None else ("met" if v["supported"] else "missed")
        out.append(f"| {name}: {text} | {verdict} |")
    return "\n".join(out)


def summary(r: dict[str, Any], p2: dict[str, Any]) -> str:
    """The abstract's figures, as generated sentences."""
    a = r["arms"]
    big = [x for x in ("qwen25vl7b", "qwen3vl8b", "internvl35_8b") if x in measured(r)]
    n = a["ocr_template"]["n_tasks"]

    def k(arm: str) -> str:
        return str(a[arm]["exact_instance_multiset"]["k"])

    def span(key: str, suffix: str = ":fields") -> str:
        v = [a[x + suffix][key]["value"] for x in big]
        return f"{min(v):.3f} to {max(v):.3f}"
    names = ", ".join(NAMES[x] for x in big)
    from .paper_attribution import tally
    return "\n".join([
        f"First study, registered strict reader, {n} pages. Under the frozen question the three larger readers "
        f"({names}) matched {span('field_match_filled')} of filled boxes and {span('field_match_empty')} of empty "
        f"boxes, and the most pages on which any reader got all 24 fields right was "
        f"{max(r['page_link'][x]['all_fields_correct']['k'] for x in measured(r))}. "
        f"Their derived audits were exact on {', '.join(k(x + ':fields') for x in big)} pages; template OCR was "
        f"exact on {k('ocr_template')} and PASS on every page on {k('pass_always')}.",
        f"With one sentence allowing the answer EMPTY, the same three readers were exact on "
        f"{', '.join(k(x + ':fields_abstain') for x in big)} pages, with filled-box match at "
        f"{span('field_match_filled', ':fields_abstain')}.",
        tally(r["hypotheses"], _family(r), "first", "supported") + ".",
    ])


def _family(r: dict[str, Any]) -> list[str]:
    return [h for h in r["protocol"]["holm_family"] if r["hypotheses"][h]["observed"] is not None]


def abstract1(r: dict[str, Any]) -> str:
    """The abstract's first-study figures."""
    a = r["arms"]
    big = [x for x in ("qwen25vl7b", "qwen3vl8b", "internvl35_8b") if x in measured(r)]

    def k(arm: str) -> str:
        return str(a[arm]["exact_instance_multiset"]["k"])

    def span(key: str) -> str:
        v = [a[x + ":fields"][key]["value"] for x in big]
        return f"{min(v):.3f} to {max(v):.3f}"
    return (f"On {a['ocr_template']['n_tasks']} pages under a question silent on empty boxes, "
            f"three 7B to 8B readers matched {span('field_match_filled')} of filled boxes and "
            f"{span('field_match_empty')} of empty boxes, with derived audits exact on "
            f"{', '.join(k(x + ':fields') for x in big)} pages, against {k('pass_always')} for a floor that passes "
            f"every page. With one sentence allowing the answer EMPTY the audits were exact on "
            f"{', '.join(k(x + ':fields_abstain') for x in big)} pages.")


def _bd_rows(d: dict[str, Any]) -> list[tuple[str, str, str, dict[str, Any]]]:
    return [(arm, cond, reading, d["readers"][arm][reading][cond])
            for arm in NAMES if arm in d["readers"]
            for cond in ("frozen_question", "empty_sentence") for reading in ("strict", "tolerant")]


COND = {"frozen_question": "frozen", "empty_sentence": "EMPTY sentence"}


def table_breakdown(d: dict[str, Any]) -> str:
    """Post-hoc: both readings, with precision and recall, and the absent/present replays."""
    out = ["Seed 4409, post-hoc. Strict is the registered reader. Tolerant counts an answer that only says the box "
           "is empty as empty and reads a yes/no out of a sentence.", "",
           "| Reader, prompt | Reading | Audit exact | Empty boxes matched | Marks matched | Text precision "
           "| Text recall | Text F1 | Audit exact, absent values corrected | Audit exact, present values corrected |",
           "|---|---|---|---|---|---|---|---|---|---|"]
    for arm, cond, reading, r in _bd_rows(d):
        s, e = r["scores"], r["audit_exact_pages"]
        out.append(f"| {NAMES[arm]}, {COND[cond]} | {reading} | {s['audit_exact']['k']} | "
                   f"{_f(s['empty_boxes_matched'])} | {_f(s['marks_matched'])} | {_f(s['text_field_precision'])} | "
                   f"{_f(s['text_field_recall'])} | {_f(s['text_field_f1'])} | {e['absent_values_corrected']} | "
                   f"{e['present_values_corrected']} |")
    n = next(iter(d["readers"].values()))["strict"]["frozen_question"]["n_pages"]
    out += ["", f"Audit counts are pages out of {n}. Absent values are empty text boxes and mark questions where no "
            "box is marked; present values are everything else."]
    return "\n".join(out)


def table_empty_answers(d: dict[str, Any]) -> str:
    """What a reader wrote in boxes that were empty, and what it said where no box was marked."""
    out = ["What the three larger readers answered for empty text boxes under the frozen question (post-hoc).", "",
           "| Reader | Empty boxes | Read as empty, strict | Read as empty, tolerant | Rest: the answer is a value "
           "printed elsewhere on the page | Rest: other text |", "|---|---|---|---|---|---|"]
    big = [a for a in ("qwen25vl7b", "qwen3vl8b", "internvl35_8b") if a in d["readers"]]
    for arm in big:
        st, tol = (d["readers"][arm][x]["frozen_question"] for x in ("strict", "tolerant"))
        total = sum(v["empty"] for v in tol["empty_box_by_field"].values())
        c = tol["empty_box_answers_with_content"]
        out.append(f"| {NAMES[arm]} | {total} | {total - sum(st['empty_box_answers_with_content'].values())} | "
                   f"{total - sum(c.values())} | {c['copies_another_value_on_the_page']} | "
                   f"{c['other_text'] + c['says_empty_in_words']} |")
    out += ["", "Mark questions where no box is marked, and how many each reader answered as marked (tolerant "
            "reading, frozen question).", "",
            "| Reader | Citizenship category | E-Verify | Copies retained |", "|---|---|---|---|"]
    for arm in big:
        u = d["readers"][arm]["tolerant"]["frozen_question"]["unmarked_marks"]
        cells = [f"{u[k]['answered_as_marked']} of {u[k]['unmarked']}" for k in ("category", "everify", "copies")]
        out.append(f"| {NAMES[arm]} | " + " | ".join(cells) + " |")
    return "\n".join(out)


def base_rates(r: dict[str, Any], d: dict[str, Any]) -> str:
    one = next(iter(d["readers"].values()))["strict"]["frozen_question"]
    empty = sum(v["empty"] for v in one["empty_box_by_field"].values())
    n = one["n_pages"]
    text = len(one["empty_box_by_field"])
    clean = r["arms"]["pass_always"]["exact_instance_multiset"]["k"]
    return (f"Base rates on seed 4409: {n - clean} of {n} pages carry at least one violation, and {empty} of "
            f"{n * 20} text boxes are empty ({empty / (n * 20):.3f}); {text} of the 20 text fields are empty on at "
            "least one page.")


def blocks(root: Path = ROOT) -> dict[str, str]:
    r = json.loads((root / STUDY_R).read_text())
    p2 = json.loads((root / STUDY_2).read_text())
    bd = json.loads((root / BREAKDOWN).read_text())
    from .paper_attribution import blocks_attr
    from .paper_i9img3 import blocks3
    return {"summary": summary(r, p2), "abstract1": abstract1(r), "breakdown": table_breakdown(bd), "emptyanswers": table_empty_answers(bd),
            "baserates": base_rates(r, bd), "main": table_main(r), "abstain": table_abstain(r),
            "tests": table_tests(r), "link": table_link(r), "other": table_other(r), "p2": table_p2(p2),
            **blocks3(root), **blocks_attr(root)}


def render(text: str, gen: dict[str, str]) -> str:
    for name, body in gen.items():
        pat = re.compile(rf"(<!-- gen:{name}:begin -->\n)(?:.*?\n)?(<!-- gen:{name}:end -->)", re.DOTALL)
        if len(pat.findall(text)) != 1:
            raise ValueError(f"paper lacks exactly one gen:{name} block")
        m = pat.search(text)
        assert m is not None
        text = text[:m.start()] + m[1] + body + "\n" + m[2] + text[m.end():]
    return text


@click.command()
@click.option("--write", is_flag=True)
@click.option("--check", is_flag=True)
def cli(write: bool, check: bool) -> None:
    path = ROOT / PAPER
    want = render(path.read_text(), blocks())
    if write:
        path.write_text(want)
        click.echo(f"wrote generated blocks in {PAPER}")
    elif check:
        if path.read_text() != want:
            raise click.ClickException(f"{PAPER} generated blocks are stale")
        click.echo(f"ok: {PAPER} blocks match the study artifacts")
    else:
        click.echo(want)


if __name__ == "__main__":
    cli()
