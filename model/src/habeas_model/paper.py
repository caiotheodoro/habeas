"""Generated tables for docs/paper/paper.md.

Every number in the paper's marked blocks is written here from the two study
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
    out = ["| Test | Reader | Left | Right | Difference [95% bootstrap] | Holm p | Predicted > 0 |",
           "|---|---|---|---|---|---|---|"]
    met = total = 0
    for name in r["protocol"]["holm_family"]:
        test, arm = name.split(":")
        v = h[name]
        if v["observed"] is None:
            continue
        o = v["observed"]
        total += 1
        met += bool(v["supported"])
        out.append(f"| {test}: {TESTS[test]} | {NAMES[arm]} | {_f(o['a'])} | {_f(o['b'])} | "
                   f"{o['diff']:+.3f}{_ci(o['ci95'])} | {_p(v['holm_p'])} | {'met' if v['supported'] else 'missed'} |")
    t1, t2 = h["T1"], h["T2"]
    out += ["", f"{met} of {total} registered family predictions were met. "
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
    out = ["| Reader | Direct audit − PASS [95%] | Direct audit unparseable | Derived audit, lenient reading "
           "| Derived audit, EMPTY sentence, lenient reading | Template OCR − that [95%] |", "|---|---|---|---|---|---|"]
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


def blocks(root: Path = ROOT) -> dict[str, str]:
    r = json.loads((root / STUDY_R).read_text())
    p2 = json.loads((root / STUDY_2).read_text())
    return {"main": table_main(r), "abstain": table_abstain(r), "tests": table_tests(r),
            "link": table_link(r), "other": table_other(r), "p2": table_p2(p2)}


def render(text: str, gen: dict[str, str]) -> str:
    for name, body in gen.items():
        pat = re.compile(rf"(<!-- gen:{name}:begin -->\n).*?(\n<!-- gen:{name}:end -->)", re.DOTALL)
        if len(pat.findall(text)) != 1:
            raise ValueError(f"paper lacks exactly one gen:{name} block")
        text = pat.sub(lambda m, b=body: m[1] + b + m[2], text)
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
