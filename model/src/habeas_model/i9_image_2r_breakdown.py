"""Post-hoc breakdown of the I9-IMG 2R field route. Exploratory; not registered.

Written after the registered study was computed and read (docs/DECISIONS.md,
2026-12-19). It asks where each reader's audit errors come from, by replaying
the admitted records with parts of the reading replaced by the truth:

- empty text boxes answered as empty,
- the four marks answered correctly,
- both,
- filled text boxes answered correctly.

It also counts, per field, how often an empty box was answered with content,
what that content was, and whether a wrong audit missed violations, raised
violations the page does not have, or both. It calls no model and tests nothing.

    python -m habeas_model.i9_image_2r_breakdown --results results --out results/i9-image-2r-breakdown.json
"""
from __future__ import annotations

import json
import os
from collections import Counter
from collections.abc import Mapping
from typing import Any

import click
from habeas_forge import i9_layout as L
from habeas_forge.schema import Task
from habeas_forge.score import score_predictions
from habeas_forge.verify import verify

from . import i9_protocol_2r as R
from .i9_common import load_tasks
from .i9_image_2_paths import paths_v2
from .i9_image_2r import _alnum, _completions, lenient_completion
from .i9_image_3 import page_row, summary
from .i9_read import MARK_KEYS, TEXT_KEYS, predict, vlm_fields
from .i9_tolerant import tolerant_fields
from .i9img2_custody import seed_file_ancestry_errors
from .i9img2_records import load_jsonl_strict

ARTIFACT = "results/i9-image-2r-breakdown.json"
REPLAYS = ("as_recorded", "empty_boxes_corrected", "marks_corrected", "empty_boxes_and_marks_corrected",
           "filled_boxes_corrected", "absent_values_corrected", "present_values_corrected")
OUTCOMES = ("exact", "raised_only", "missed_only", "raised_and_missed", "page_did_not_assemble")
CONTENT = ("copies_another_value_on_the_page", "says_empty_in_words", "other_text")


def _exact(task: Task, fields: Mapping[str, str]) -> bool:
    return bool(score_predictions(task.expected, predict(dict(fields), verify))["exact_instance_multiset"])


def _outcome(task: Task, fields: Mapping[str, str]) -> str:
    pred = predict(dict(fields), verify)
    if pred is None:
        return "page_did_not_assemble"
    gold = Counter(v.type.value for v in task.expected.violations)
    got = Counter(v.type.value for v in pred.violations)
    missed, raised = bool(gold - got), bool(got - gold)
    if _exact(task, fields):
        return "exact"
    if raised and missed:
        return "raised_and_missed"
    return "missed_only" if missed else "raised_only"


def breakdown(tasks: list[Task], completions: Mapping[str, Mapping[str, str]], reading: str) -> dict[str, Any]:
    """`reading` is `strict` (the registered reader) or `tolerant` (i9_tolerant.py, post-hoc here)."""
    rows = []
    unmarked: Counter[str] = Counter()
    unmarked_said: Counter[str] = Counter()
    replay: Counter[str] = Counter()
    outcome: Counter[str] = Counter()
    content: Counter[str] = Counter()
    answered: Counter[str] = Counter()
    empties: Counter[str] = Counter()
    for task in tasks:
        truth = L.fields(task.form)
        comp = completions[task.task_id]
        f = (vlm_fields(dict(comp), strict_evidence=True) if reading == "strict"
             else tolerant_fields(dict(comp), L.FIELD_KEYS))
        rows.append(page_row(task, f))
        for k in MARK_KEYS:
            if truth[k] in ("", "none"):
                unmarked[k] += 1
                unmarked_said[k] += f[k] not in ("", "none")
        empty = [k for k in TEXT_KEYS if not truth[k]]
        fix_e = {k: "" for k in empty}
        fix_m = {k: truth[k] for k in MARK_KEYS}
        replay["as_recorded"] += _exact(task, f)
        replay["empty_boxes_corrected"] += _exact(task, {**f, **fix_e})
        replay["marks_corrected"] += _exact(task, {**f, **fix_m})
        replay["empty_boxes_and_marks_corrected"] += _exact(task, {**f, **fix_e, **fix_m})
        replay["filled_boxes_corrected"] += _exact(task, {**f, **{k: truth[k] for k in TEXT_KEYS if truth[k]}})
        absent = [k for k in L.FIELD_KEYS if truth[k] in ("", "none")]
        replay["absent_values_corrected"] += _exact(task, {**f, **{k: truth[k] for k in absent}})
        replay["present_values_corrected"] += _exact(
            task, {**f, **{k: truth[k] for k in L.FIELD_KEYS if k not in absent}})
        outcome[_outcome(task, f)] += 1
        on_page = {_alnum(v) for v in truth.values() if v}
        for k in empty:
            empties[k] += 1
            if not f[k]:
                continue
            answered[k] += 1
            if lenient_completion(k, comp[k]) == "":
                content["says_empty_in_words"] += 1
            elif _alnum(f[k]) in on_page:
                content["copies_another_value_on_the_page"] += 1
            else:
                content["other_text"] += 1
    return {"n_pages": len(tasks), "scores": summary(rows),
            "unmarked_marks": {k: {"unmarked": unmarked[k], "answered_as_marked": unmarked_said[k]}
                               for k in MARK_KEYS if unmarked[k]},
            "audit_exact_pages": {k: replay[k] for k in REPLAYS},
            "page_outcome": {k: outcome[k] for k in OUTCOMES},
            "empty_box_answers_with_content": {k: content[k] for k in CONTENT},
            "empty_box_by_field": {k: {"empty": empties[k], "answered_with_content": answered[k]}
                                   for k in TEXT_KEYS if empties[k]}}


def compute(results_dir: str) -> dict[str, Any]:
    errors = seed_file_ancestry_errors(results_dir)
    if errors:
        raise ValueError("seed-4409 freeze/custody proof fails: " + "; ".join(errors))
    tasks = load_tasks(paths_v2(results_dir)["tasks"])[:R.READER_N]
    readers: dict[str, Any] = {}
    for arm in R.READER_ARMS:
        paths = R.reader_paths(arm, results_dir)
        if not all(os.path.exists(paths[c]) for c in ("image", R.ABSTAIN_CONDITION)):
            continue
        plain = _completions(load_jsonl_strict(paths["image"]))
        said = _completions(load_jsonl_strict(paths[R.ABSTAIN_CONDITION]))
        merged = {t.task_id: {**plain[t.task_id], **said[t.task_id]} for t in tasks}
        readers[arm] = {reading: {"frozen_question": breakdown(tasks, plain, reading),
                                  "empty_sentence": breakdown(tasks, merged, reading)}
                        for reading in ("strict", "tolerant")}
    return {"study": "I9-IMG 2R field-route breakdown",
            "status": "exploratory; written after the registered results were read; no hypothesis is tested",
            "method": {"absent_values": "empty text boxes and mark questions whose true answer is that no box is "
                                        "marked; present values are every other box and mark",
                       "replays": "the admitted answers with the named part replaced by the truth, then verify()",
                       "copies_another_value_on_the_page": "the answer equals, ignoring case and punctuation, "
                                                           "the true value of some other box on the same page",
                       "says_empty_in_words": "the registered lenient reading maps the answer to empty; "
                                              "the frozen reader does not",
                       "tolerant": "i9_tolerant.py rewrites answers that only say the box is empty, and yes/no "
                                   "given inside a sentence, before the registered reader; written after the "
                                   "results were read and registered only for I9-IMG 3",
                       "unmarked_marks": "mark questions whose true answer is no box marked, and how many the "
                                         "reader answered as marked",
                       "page_outcome": "violation types compared as multisets; raised = a type the page does not have"},
            "readers": readers}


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
