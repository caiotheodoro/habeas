"""I9-IMG 3 protocol: second layout, scan-like pages, prompt wording, model size.

Frozen at tag `i9img3-protocol`, before seed 5521 exists. After the tag this
file changes only through a new dated entry in docs/DECISIONS.md. The design
answers an independent review of the I9-IMG 2R write-up (docs/I9IMG3.md).
"""
from __future__ import annotations

from typing import Any

from habeas_forge import i9_layout as L

from . import i9_protocol_2 as P2
from . import i9_protocol_2r as R

PROTOCOL_STATUS = "registered"
FREEZE_TAG = "i9img3-protocol"
REGISTRATION_ENTRY = "2026-12-19 — I9-IMG 3 — second layout, scan-like pages, wording and size, registered before seed 5521"

TEST_SEED = 5521
TEST_N = 120
DEV_SEED = 3103           # rehearsal only
DOMAIN = P2.DOMAIN
SCAN_SEED = 20261219
PARAPHRASE_N = 60         # wording variants 1 and 2: the first 60 pages of layout B
LARGE_A_N = 60            # the larger reader on layout A: the first 60 pages

# Page sets drawn from the same 120 forms.
PAGESETS = ("A", "B", "BS")   # layout A clean, layout B clean, layout B scan-like

# --- readers -----------------------------------------------------------------
SMALL = ("qwen25vl7b", "qwen3vl8b", "internvl35_8b")
LARGE = "qwen3vl32b"
READERS: dict[str, dict[str, Any]] = {
    **{k: dict(R.READERS[k]) for k in SMALL},
    LARGE: {"model": "Qwen/Qwen3-VL-32B-Instruct", "revision": "0cfaf48183f594c314753d30a4c4974bc75f3ccb",
            "dtype": "bfloat16"},
}
MAX_NEW_TOKENS = R.MAX_NEW_TOKENS
BATCH = {**{k: 12 for k in SMALL}, LARGE: 6}
GPU = {**{k: "L40S" for k in SMALL}, LARGE: "A100-80GB"}

# --- questions ---------------------------------------------------------------
# Wording 0 is the I9-IMG question. Wordings 1 and 2 rephrase the text-field
# question only; the four mark questions are the same in every wording.
FIELD_PROMPTS = (
    'What is written in the field labelled "{label}" on this form? Answer with the field\'s value only.',
    'Read the form. What value is filled in for "{label}"? Reply with only that value.',
    'Transcribe the entry in the box labelled "{label}". Output the entry and nothing else.',
)
EMPTY_SUFFIXES = (
    ' If the field is empty, answer "EMPTY".',
    ' If nothing is filled in, reply "EMPTY".',
    ' If the box has no entry, output "EMPTY".',
)
CATEGORY_NONE_SUFFIX = ' If no box is marked, answer "none".'
VARIANTS = (0, 1, 2)
CONDITIONS = ("plain", "empty")   # without and with the EMPTY sentence


def questions(variant: int, condition: str) -> dict[str, str]:
    """The 24 questions of one wording and condition. In the `empty` condition
    every text-field question carries the wording's EMPTY sentence and the
    category question says what to answer when no box is marked; the other
    three mark questions already name their options and are asked unchanged."""
    out = {k: FIELD_PROMPTS[variant].format(label=v) for k, v in L.LABELS.items()}
    for k in L.MARKS:
        out[k] = P2.QUESTIONS[k]
    if condition == "empty":
        for k in L.LABELS:
            out[k] += EMPTY_SUFFIXES[variant]
        out["category"] += CATEGORY_NONE_SUFFIX
    elif condition != "plain":
        raise ValueError(condition)
    return out


def grid(arm: str) -> list[tuple[str, int, int]]:
    """(page set, wording, pages) cells an arm is recorded on; both conditions each."""
    if arm == LARGE:
        return [("B", 0, TEST_N), ("A", 0, LARGE_A_N)]
    return [("A", 0, TEST_N), ("B", 0, TEST_N), ("BS", 0, TEST_N), ("B", 1, PARAPHRASE_N), ("B", 2, PARAPHRASE_N)]


def record_name(arm: str, pageset: str, variant: int, condition: str) -> str:
    return f"v3-seed{TEST_SEED}-n{TEST_N}.{pageset}.w{variant}.{condition}.{arm}.jsonl"


# --- OCR arms ----------------------------------------------------------------
# (name, page set, whose box coordinates the template reader uses)
OCR_ARMS = (("ocr_templateA_on_A", "A", "A"), ("ocr_templateA_on_B", "B", "A"),
            ("ocr_templateB_on_B", "B", "B"), ("ocr_templateB_on_BS", "BS", "B"))

# --- analysis ----------------------------------------------------------------
# Primary reading: tolerant (i9_tolerant.py). The strict reading of I9-IMG 2 is
# reported beside it for every cell. Audit exact = exact violation multiset.
PRIMARY_READING = "tolerant"
BOOTSTRAP_B = 2000
BOOTSTRAP_SEED = 0
SIGN_FLIP_DRAWS = 10000
ALPHA = 0.05

# One Holm family. Each test is a paired difference in audit exact (tolerant
# reading) on the same pages, two-sided sign-flip p, with the predicted sign.
# "x:y" names: test, reader.
HOLM_FAMILY = (
    # G1 the EMPTY sentence raises the audit on a layout it was not chosen on.
    *[f"G1:{a}" for a in (*SMALL, LARGE)],
    # G3 scan-like degradation lowers the audit (empty condition, layout B).
    *[f"G3:{a}" for a in SMALL],
    # G4 off its own layout the template reader loses to the reader (empty condition, layout B).
    *[f"G4:{a}" for a in (*SMALL, LARGE)],
    # G5 on its own layout the template reader still leads (empty condition, layout B).
    *[f"G5:{a}" for a in (*SMALL, LARGE)],
    # G6 the larger model beats its 8B sibling, without and with the sentence (layout B).
    "G6:plain", "G6:empty",
    # G7 across three wordings, mean audit with the sentence beats mean audit without (first 60 pages, layout B).
    *[f"G7:{a}" for a in SMALL],
    # G8 replacing a reader's absent values (empty boxes, marks with no box marked) by the truth restores
    # more audits than replacing all of its present values (plain condition, layout B).
    *[f"G8:{a}" for a in (*SMALL, LARGE)],
)
PREDICTIONS = {
    "G1": "empty − plain > 0", "G3": "clean − scan-like > 0", "G4": "reader − template A on layout B > 0",
    "G5": "template B on layout B − reader > 0", "G6": "32B − 8B > 0", "G7": "mean(empty) − mean(plain) > 0",
    "G8": "absent corrected − present corrected > 0"}
# Outside the family, descriptive: field precision/recall/F1 over text boxes,
# filled/empty/mark match, the spread of audit exact across the three wordings,
# PASS-floor contrasts, layout A against layout B, and every cell under the
# strict reading.
