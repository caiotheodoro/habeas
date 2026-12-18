"""I9-IMG 2R: registered multi-reader addendum to I9-IMG 2.

I9-IMG 2 (`i9_protocol_2.py`) registers one document model (Donut), one
40-page SmolVLM slice and an unpinned base auditor. This addendum registers,
in the same freeze commit and before seed 4409 exists, five open
vision-language readers on the same 240 pages, each scored twice on the same
page: field reading, and the audit that `verify()` derives from those fields.
It changes no I9-IMG 2 constant, hypothesis or record path.

Frozen with the `i9img2-protocol` tag. The governing entry is
docs/DECISIONS.md, 2026-12-18, "I9-IMG 2R". After the tag, a change is a new
dated entry, never an edit.
"""
from __future__ import annotations

import os
from collections.abc import Mapping, Sequence
from typing import Any

from . import i9_protocol_2 as P2
from .i9_common import tag_of

PROTOCOL_STATUS = "registered"
REGISTRATION_ENTRY = "2026-12-18 — I9-IMG 2R — multi-reader addendum, registered before seed 4409"

READER_ROW_SCHEMA = "habeas.i9img2r-reader-row/v1"
READER_META_SCHEMA = "habeas.i9img2r-reader-meta/v1"

# Every reader answers the 24 frozen questions with greedy decoding and the
# I9-IMG token budget. Revisions are the Hugging Face commit of each
# repository's default branch on 2026-12-18, read from the Hub API.
MAX_NEW_TOKENS = 24
AUDIT_MAX_NEW_TOKENS = 768
SMOLVLM_ARM = "smolvlm500m"
DONUT_ARM = "donut_docvqa"
READERS: dict[str, dict[str, str]] = {
    SMOLVLM_ARM: {"model": P2.VLM_MODEL, "revision": P2.VLM_REVISION, "dtype": "float32"},
    "smolvlm2_2b": {"model": "HuggingFaceTB/SmolVLM2-2.2B-Instruct",
                    "revision": "be92141c8d0ceb98596a923c308ac2bbb4a7c466", "dtype": "bfloat16"},
    "qwen25vl7b": {"model": "Qwen/Qwen2.5-VL-7B-Instruct",
                   "revision": "cc594898137f460bfe9f0759e9844b3ce807cfb5", "dtype": "bfloat16"},
    "qwen3vl8b": {"model": "Qwen/Qwen3-VL-8B-Instruct",
                  "revision": "0c351dd01ed87e9c1b53cbc748cba10e6187ff3b", "dtype": "bfloat16"},
    "internvl35_8b": {"model": "OpenGVLab/InternVL3_5-8B-HF",
                      "revision": "741a7d03020411e666c6109218ab71e08151ef86", "dtype": "bfloat16"},
}
READER_ARMS = tuple(READERS)

# Every reader is shown the task page on all 240 pages and asked for a direct
# audit of all 240. The wrong-page control is recorded on the first 40 pages
# in generation order (the I9-IMG 2 VLM slice); the blank control is one
# white page.
READER_N = P2.TEST_N
CONTROL_N = P2.VLM_N
AUDIT_N = P2.TEST_N

# Abstention-aware prompt: the same frozen text-field questions with one added
# sentence. The four mark questions are not re-asked; the abstain route
# assembles these answers with the reader's task-page mark answers.
ABSTAIN_SUFFIX = ' If the field is empty, answer "EMPTY".'
ABSTAIN_CONDITION = "image_abstain"

FIELD_MATCH_BAR = 0.90   # "reads the filled boxes well" in prediction T1
HOLM_FAMILY = tuple([f"RA:{a}" for a in READERS] + [f"RB:{a}" for a in READERS]
                    + [f"RC:{a}" for a in READERS] + [f"RE:{a}" for a in READERS]
                    + [f"RF:{a}" for a in READERS])

# Written on 2026-12-18 after two rehearsals on development seed 3102 (4 pages
# per reader) and after the spent seed-1009 SmolVLM-500M result, all of which
# the author had seen. No seed-4409 byte existed. On the rehearsal pages, under
# the frozen prompt, every reader's derived audit was wrong on every page,
# mostly because an empty box was answered with a neighbouring box's value;
# with the abstain sentence the three 8B-class readers were exact on 2, 3 and
# 4 of 4 pages and the two small readers on none.
PREDICTIONS = (
    ("RA", "for each reader: template OCR minus the reader's field route, exact instance multiset, 240 pages",
     "> 0 after Holm, interval excluding 0"),
    ("RB", "for each reader: PASS-on-every-page minus the reader's field route, exact instance multiset, "
           "240 pages (the reader's derived audit is below the trivial floor)",
     "> 0 after Holm, interval excluding 0"),
    ("RC", "for each reader: task page minus wrong page, field match on filled boxes, first 40 pages",
     "> 0 after Holm, interval excluding 0"),
    ("RE", "for each reader: template OCR minus the reader's abstain-prompt field route, exact instance "
           "multiset, 240 pages (allowing the answer EMPTY does not fully close the gap)",
     "> 0 after Holm, interval excluding 0"),
    ("RF", "for each reader: abstain-prompt field route minus frozen-prompt field route, exact instance "
           "multiset, 240 pages (one added sentence raises the derived audit)",
     "> 0 after Holm, interval excluding 0"),
    ("T1", "at least one reader has field match on filled boxes >= 0.90 while RA holds for that reader",
     "conjunction of a point value and a registered contrast"),
    ("T2", "for every reader, pages with all 24 fields read correctly are fewer than half of the pages",
     "point values with exact binomial intervals"),
    ("RD", "for each reader: field route minus the same model's direct audit, and direct audit minus "
           "PASS-on-every-page, exact instance multiset, 240 pages",
     "no directional prediction; reported with intervals outside the Holm family"),
    ("S", "every field-route number is also reported under the lenient reading (`lenient_completion` and "
          "punctuation-insensitive match in `i9_image_2r.py`)",
     "sensitivity only; no verdict rides on it"),
)


def abstain_keys() -> list[str]:
    from habeas_forge import i9_layout as L
    return list(L.LABELS)


def abstain_questions() -> dict[str, str]:
    return {k: P2.QUESTIONS[k] + ABSTAIN_SUFFIX for k in abstain_keys()}


def abstain_prompt_sha256(field: str) -> str:
    from .i9img2_records import VLM_PROMPT_TEMPLATE, sha256_text
    return sha256_text(VLM_PROMPT_TEMPLATE.format(question=abstain_questions()[field]))


def reader_pins() -> dict[str, dict[str, Any]]:
    """Every pinned arm the job bundle carries, Donut included."""
    pins: dict[str, dict[str, Any]] = {
        DONUT_ARM: {"kind": "donut", "model": P2.DONUT_MODEL, "revision": P2.DONUT_REVISION,
                    "dtype": "float32", "max_new_tokens": MAX_NEW_TOKENS,
                    "task_prompt": P2.DONUT_TASK_PROMPT}}
    for arm, pin in READERS.items():
        pins[arm] = {"kind": "chat", **pin, "max_new_tokens": MAX_NEW_TOKENS}
    return pins


def reader_paths(arm: str, results_dir: str) -> dict[str, str]:
    d = os.path.join(results_dir, "i9-image")
    tag = tag_of(P2.TEST_SEED, P2.TEST_N)
    return {c: os.path.join(d, f"{tag}.reader-{arm}.{c}.jsonl")
            for c in ("image", ABSTAIN_CONDITION, "wrong_page", "blank", "audit")}


def arm_meta_path(arm: str, results_dir: str) -> str:
    return os.path.join(results_dir, "i9-image",
                        f"{tag_of(P2.TEST_SEED, P2.TEST_N)}.reader-{arm}.meta.json")


def record_plan(arm: str, results_dir: str) -> list[dict[str, Any]]:
    """(condition, pages, path, row kind) for one arm, in recording order."""
    from .i9_image_2_paths import paths_v2
    p = paths_v2(results_dir)
    if arm == DONUT_ARM:
        return [{"condition": "image", "n": P2.TEST_N, "path": p["donut"], "kind": "p2_donut"},
                {"condition": "wrong_page", "n": P2.TEST_N, "path": p["donut_wrong"], "kind": "p2_donut"},
                {"condition": "blank", "n": 0, "path": p["donut_blank"], "kind": "p2_donut"}]
    if arm not in READERS:
        raise ValueError(f"unregistered reader arm {arm!r}")
    r = reader_paths(arm, results_dir)
    plan = [{"condition": "image", "n": READER_N, "path": r["image"], "kind": "reader"},
            {"condition": ABSTAIN_CONDITION, "n": READER_N, "path": r[ABSTAIN_CONDITION], "kind": "reader"},
            {"condition": "wrong_page", "n": CONTROL_N, "path": r["wrong_page"], "kind": "reader"},
            {"condition": "blank", "n": 0, "path": r["blank"], "kind": "reader"},
            {"condition": "audit", "n": AUDIT_N, "path": r["audit"], "kind": "audit"}]
    if arm == SMOLVLM_ARM:
        # The I9-IMG 2 registered slice: the same captured cells, first 40 pages.
        plan.insert(0, {"condition": "image", "n": P2.VLM_N, "path": p["vlm"], "kind": "p2_vlm"})
    return plan


def audit_rows(raw: Mapping[tuple[str, str], Mapping[str, Any]], tasks: Sequence[Any],
               page_hashes: Mapping[str, str], arm: str, bundle_sha256: str, custody_sha256: str,
               recorded_by: str) -> list[dict[str, Any]]:
    """Direct-audit rows in the I9-IMG 2 audit row shape, one per page."""
    from .i9img2_records import AUDIT_ROW_SCHEMA, RECORDING_CONTRACT, sha256_text
    from .schema import SYSTEM_PROMPT
    pin = READERS[arm]
    rows = []
    for pos, task in enumerate(tasks[:AUDIT_N]):
        cell = raw.get((task.task_id, "audit"))
        if cell is None:
            raise ValueError(f"{arm} audit: raw capture lacks {task.task_id}")
        sha = page_hashes[task.task_id]
        if cell["shown_sha256"] != sha:
            raise ValueError(f"{arm} audit: {task.task_id} was recorded from another input")
        text = cell["completion"]
        rows.append({"schema": AUDIT_ROW_SCHEMA, "index": pos, "task_id": task.task_id, "arm": arm,
                     "page_sha256": sha, "input_sha256": sha,
                     "capture_event": "completed" if text.strip() else "empty_capture",
                     "raw_completion": text,
                     "provenance": {"recorded_by": recorded_by, "recording_contract": RECORDING_CONTRACT,
                                    "evidence_role": "model_inference", "model": pin["model"],
                                    "revision": pin["revision"],
                                    "system_prompt_sha256": sha256_text(SYSTEM_PROMPT),
                                    "prompt_sha256": sha256_text(P2.AUDIT_PROMPT),
                                    "measurement_bundle_sha256": bundle_sha256,
                                    "custody_sha256": custody_sha256}})
    return rows
