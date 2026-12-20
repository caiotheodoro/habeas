"""Post-hoc attribution and scorer-sensitivity analysis for both image studies. Not registered.

Written on 2026-12-20 after an independent review of the paper draft
(docs/DECISIONS.md). It answers three questions the registered studies leave
open, by arithmetic on the admitted records under the tolerant reading:

- Which absent values decide the audit? Each replay corrects one group of
  absent values (empty text boxes, marks with no box marked) and runs the rules.
- How much of "empty boxes matched" rests on two scorer conventions: a
  completion that repeats a printed label counts as an empty box, and "N/A" or
  another abstention on an empty expiration box counts as content?
- Do the second study's paired tests on binary outcomes change under an exact
  McNemar test?

It calls no model and tests nothing new.

    python -m habeas_model.i9_attribution --results results --out results/i9-attribution.json
"""
from __future__ import annotations

import json
import os
from collections.abc import Mapping, Sequence
from typing import Any

import click
from habeas_forge import i9_layout as L
from habeas_forge.i9_layout_b import draw_b
from habeas_forge.schema import Task
from habeas_forge.score import score_predictions
from habeas_forge.verify import verify

from . import i9_protocol_2r as R
from . import i9_protocol_3 as P
from .i9_common import load_tasks
from .i9_image_2_paths import paths_v2
from .i9_image_2r import _completions
from .i9_read import (
    EMPTY_WORDS,
    EXP_KEYS,
    MARK_KEYS,
    SQ_LABELS,
    TEXT_KEYS,
    _clean,
    ocr_fields,
    predict,
    squash,
    template_boxes,
)
from .i9_tolerant import tolerant_completion, tolerant_fields
from .i9img2_records import load_jsonl_strict
from .i9img2_stats import holm_adjust, mcnemar_from_paired
from .i9img3_recorder import d_results, ocr_name, tasks_path

ARTIFACT = "results/i9-attribution.json"
GROUPS: dict[str, tuple[str, ...]] = {
    "document_titles": ("a_title", "b_title", "c_title"),
    "expiration_dates": EXP_KEYS,
    "citizenship_category": ("category",),
    "employee_signature_date": ("s1_signed",),
    "reverification_title": ("rev_title",),
    "work_until": ("work_until",),
    "additional_information": ("additional",),
    "everify_and_copies": ("everify", "copies"),
}
DECIDING = ("document_titles", "citizenship_category", "employee_signature_date", "reverification_title")
SMALL3 = ("qwen25vl7b", "qwen3vl8b", "internvl35_8b")


def _exact(task: Task, fields: Mapping[str, str]) -> bool:
    return bool(score_predictions(task.expected, predict(dict(fields), verify))["exact_instance_multiset"])


def _is_label_echo(key: str, completion: str) -> bool:
    """The reader's answer is a printed label and the scorer read it as an empty box for that reason."""
    t = _clean(tolerant_completion(key, completion))
    return t.lower() not in EMPTY_WORDS and squash(t) in SQ_LABELS


def _is_exp_abstention(key: str, completion: str, value: str) -> bool:
    """On an expiration box: an answer scored as content that the rule for other text boxes reads as empty."""
    return bool(value) and tolerant_completion("additional", completion) == ""


def cell(tasks: Sequence[Task], completions: Mapping[str, Mapping[str, str]]) -> dict[str, Any]:
    n_empty = m_empty = echo = exp_abst = 0
    marks = {"decision_marks": [0, 0], "everify_and_copies": [0, 0]}
    replay = dict.fromkeys(["as_recorded", "all_absent_corrected", "deciding_groups_corrected",
                            "all_absent_except_deciding_groups_corrected", "label_echo_kept_as_content",
                            "expiration_abstentions_read_as_empty"], 0)
    only = dict.fromkeys(GROUPS, 0)
    only["every_other_field"] = 0
    grouped = {k for ks in GROUPS.values() for k in ks}
    deciding = {k for g in DECIDING for k in GROUPS[g]}
    for task in tasks:
        truth = L.fields(task.form)
        comp = completions[task.task_id]
        f = tolerant_fields(dict(comp), L.FIELD_KEYS)
        absent = [k for k in L.FIELD_KEYS if truth[k] in ("", "none")]
        echoed, abstained = {}, {}
        for k in TEXT_KEYS:
            if truth[k]:
                continue
            n_empty += 1
            m_empty += not f[k]
            if not f[k] and k not in EXP_KEYS and _is_label_echo(k, comp[k]):
                echo += 1
                echoed[k] = _clean(comp[k])
            if k in EXP_KEYS and _is_exp_abstention(k, comp[k], f[k]):
                exp_abst += 1
                abstained[k] = ""
        for k in MARK_KEYS:
            g = "everify_and_copies" if k in GROUPS["everify_and_copies"] else "decision_marks"
            marks[g][0] += f[k] == truth[k]
            marks[g][1] += 1
        replay["as_recorded"] += _exact(task, f)
        replay["all_absent_corrected"] += _exact(task, {**f, **{k: truth[k] for k in absent}})
        replay["deciding_groups_corrected"] += _exact(task, {**f, **{k: truth[k] for k in absent if k in deciding}})
        replay["all_absent_except_deciding_groups_corrected"] += _exact(
            task, {**f, **{k: truth[k] for k in absent if k not in deciding}})
        replay["label_echo_kept_as_content"] += _exact(task, {**f, **echoed})
        replay["expiration_abstentions_read_as_empty"] += _exact(task, {**f, **abstained})
        for g, keys in GROUPS.items():
            only[g] += _exact(task, {**f, **{k: truth[k] for k in absent if k in keys}})
        only["every_other_field"] += _exact(task, {**f, **{k: truth[k] for k in absent if k not in grouped}})
    return {"n_pages": len(tasks),
            "empty_boxes": {"n": n_empty, "matched_as_scored": m_empty, "of_which_label_echo": echo,
                            "matched_without_label_echo_rule": m_empty - echo,
                            "expiration_abstentions_scored_as_content": exp_abst,
                            "matched_with_expiration_abstentions_as_empty": m_empty + exp_abst},
            "marks_matched": {g: {"matched": m, "n": n} for g, (m, n) in marks.items()},
            "audit_exact_pages": replay,
            "audit_exact_pages_one_group_corrected": only}


def _cells_3(results_dir: str, tasks: Sequence[Task], arm: str, ps: str = "B") -> dict[str, dict[str, dict[str, str]]]:
    out = {}
    for cond in P.CONDITIONS:
        comp: dict[str, dict[str, str]] = {}
        path = os.path.join(d_results(results_dir), P.record_name(arm, ps, 0, cond))
        with open(path, encoding="utf-8") as fh:
            for line in fh:
                r = json.loads(line)
                comp.setdefault(r["task_id"], {})[r["field"]] = r["completion"]
        out[cond] = comp
    return out


def _mcnemar(results_dir: str, tasks: Sequence[Task]) -> dict[str, Any]:
    """Exact McNemar on the binary paired tests of I9-IMG 3 (G7 is a mean over wordings and is left out)."""
    bits: dict[tuple[str, str, str], list[bool]] = {}
    corrected: dict[tuple[str, str], list[bool]] = {}
    for arm in P.READERS:
        for ps in ("B", "BS") if arm in SMALL3 else ("B",):
            for cond, comp in _cells_3(results_dir, tasks, arm, ps).items():
                fs = [tolerant_fields(dict(comp[t.task_id]), L.FIELD_KEYS) for t in tasks]
                bits[arm, ps, cond] = [_exact(t, f) for t, f in zip(tasks, fs, strict=True)]
                if (ps, cond) == ("B", "plain"):
                    for part in ("absent", "present"):
                        rows = []
                        for t, f in zip(tasks, fs, strict=True):
                            truth = L.fields(t.form)
                            absent = [k for k in L.FIELD_KEYS if truth[k] in ("", "none")]
                            keys = absent if part == "absent" else [k for k in L.FIELD_KEYS if k not in absent]
                            rows.append(_exact(t, {**f, **{k: truth[k] for k in keys}}))
                        corrected[arm, part] = rows
    boxes = {"A": template_boxes(), "B": draw_b(tasks[0].form)[1]}
    ocr = {}
    for arm, _ps, template in P.OCR_ARMS:
        with open(os.path.join(d_results(results_dir), ocr_name(arm)), encoding="utf-8") as fh:
            raws = [json.loads(line) for line in fh]
        ocr[arm] = [_exact(t, ocr_fields(r, boxes[template], strict_evidence=True))
                    for t, r in zip(tasks, raws, strict=True)]
    tests: dict[str, dict[str, Any]] = {}
    for name in P.HOLM_FAMILY:
        g, who = name.split(":")
        if g == "G1":
            pair = bits[who, "B", "empty"], bits[who, "B", "plain"]
        elif g == "G3":
            pair = bits[who, "B", "empty"], bits[who, "BS", "empty"]
        elif g == "G4":
            pair = bits[who, "B", "empty"], ocr["ocr_templateA_on_B"]
        elif g == "G5":
            pair = ocr["ocr_templateB_on_B"], bits[who, "B", "empty"]
        elif g == "G6":
            pair = bits[P.LARGE, "B", who], bits["qwen3vl8b", "B", who]
        elif g == "G8":
            pair = corrected[who, "absent"], corrected[who, "present"]
        else:
            continue
        tests[name] = dict(mcnemar_from_paired(*pair))
    holm = holm_adjust({k: float(v["exact_p"]) for k, v in tests.items()}, list(tests))
    return {k: {**v, "holm_p": holm[k], "met": bool(v["b"] > v["c"] and holm[k] is not None and holm[k] < P.ALPHA)}
            for k, v in tests.items()}


def compute(results_dir: str) -> dict[str, Any]:
    t2 = load_tasks(paths_v2(results_dir)["tasks"])[:R.READER_N]
    first: dict[str, Any] = {}
    for arm in SMALL3:
        paths = R.reader_paths(arm, results_dir)
        plain = _completions(load_jsonl_strict(paths["image"]))
        said = _completions(load_jsonl_strict(paths[R.ABSTAIN_CONDITION]))
        merged = {t.task_id: {**plain[t.task_id], **said[t.task_id]} for t in t2}
        first[arm] = {"frozen_question": cell(t2, plain), "empty_sentence": cell(t2, merged)}
    t3 = load_tasks(tasks_path(results_dir))
    second = {arm: {cond: cell(t3, comp) for cond, comp in _cells_3(results_dir, t3, arm).items()}
              for arm in P.READERS}
    unmarked = {"seed_4409": [t2, 0, 0], "seed_5521": [t3, 0, 0]}
    for v in unmarked.values():
        for t in v[0]:
            truth = L.fields(t.form)
            if truth["everify"] == "":
                v[1] += 1
                v[2] += truth["alt_procedure"] == "no"
    return {"study": "I9-IMG 2R and I9-IMG 3 attribution and scorer sensitivity",
            "status": "post-hoc; written after both registered studies were read; no hypothesis is tested",
            "reading": "tolerant",
            "method": {
                "one_group_corrected": "the admitted answers with the absent values of one field group replaced "
                                       "by the truth, then verify(); absent values are empty text boxes and mark "
                                       "questions where no box is marked",
                "deciding_groups": list(DECIDING),
                "label_echo": "an empty box counted as matched only because the answer repeats a printed label "
                              "(i9_read.py); label_echo_kept_as_content replays the audit with that answer kept",
                "expiration_abstentions": "an empty expiration box scored as content where the answer (N/A, not "
                                          "applicable, a sentence saying nothing is there) would be read as "
                                          "empty on any other text box",
                "mcnemar": "exact two-sided McNemar on the binary paired tests of I9-IMG 3, Holm over those tests; "
                           "b = left exact and right not, c = the reverse"},
            "unmarked_everify_lines": {k: {"pages": v[1], "of_which_alternative_procedure_unchecked": v[2]}
                                       for k, v in unmarked.items()},
            "seed_4409": first, "seed_5521_layout_B": second,
            "seed_5521_mcnemar": _mcnemar(results_dir, t3)}


@click.command()
@click.option("--results", "results_dir", default="results")
@click.option("--out", default=None)
@click.option("--check", default=None)
def cli(results_dir: str, out: str | None, check: str | None) -> None:
    text = json.dumps(compute(results_dir), indent=1, sort_keys=True) + "\n"
    if check:
        with open(check, encoding="utf-8") as f:
            if f.read() != text:
                raise click.ClickException(f"{check} differs from the admitted records")
        click.echo(f"ok: {check} matches the admitted records")
    elif out:
        with open(out, "w", encoding="utf-8") as f:
            f.write(text)
        click.echo(f"wrote {out}")
    else:
        click.echo(text)


if __name__ == "__main__":
    cli()
