"""I9-IMG: the frozen protocol for the I-9-layout image study.

docs/DECISIONS.md, 2026-12-04, is the entry that registers this file. It was
committed and pushed before seed 1009 was generated; after that commit the
constants and predictions below are not edited. A change is a new dated
entry, and every number it touches is post hoc.

Nothing here was chosen on a seed-1009 page. What was seen before the freeze
is listed in the entry: dev seeds 3101 (six pages through the model, sixty
through the OCR engine), 3102 (the check-box threshold) and 3103.
"""

from __future__ import annotations

from habeas_forge.i9_layout import LABELS

TEST_SEED = 1009          # docs/DECISIONS.md, 2026-12-01, Decision 4
TEST_N = 120              # tasks generated from the test seed, once
DOMAIN = "v2"             # generate.repair_v2 over the randomised domain
DEV_SEEDS = (3101, 3102, 3103)

# --- the model arm -----------------------------------------------------------
VLM_MODEL = "HuggingFaceTB/SmolVLM-500M-Instruct"
VLM_REVISION = "753c1752602b5e739af7a7fa6947a635051897a3"
VLM_MAX_NEW_TOKENS = 24
VLM_N = 40                # the first 40 tasks in generation order
# F-KV's prompt, unchanged, for every labelled box.
FIELD_PROMPT = ('What is written in the field labelled "{label}" on this form? '
                "Answer with the field's value only.")
MARK_PROMPTS = {
    "category": ('Under "check one of the following boxes", which numbered box is '
                 "marked with an X? Answer with the number only."),
    "alt_procedure": ('Is the box next to "Check here if you used an alternative '
                      'procedure" marked with an X? Answer yes or no.'),
    "everify": ('On the line "Employer enrolled in E-Verify", which box is marked '
                "with an X? Answer Yes, No or neither."),
    "copies": ('On the line "Copies of examined documents retained", which box is '
               "marked with an X? Answer Yes, No or neither."),
}
QUESTIONS = {**{k: FIELD_PROMPT.format(label=v) for k, v in LABELS.items()}, **MARK_PROMPTS}

# --- controls ----------------------------------------------------------------
# Wrong page: task i is answered from the page of task perm[i], a seeded
# derangement of the VLM_N tasks. Blank page: a white page of the same size.
# The questions do not depend on the task, so neither control needs a model
# call beyond the 24 blank-page questions.
WRONG_PAGE_SEED = 20261204

# --- the OCR comparator ------------------------------------------------------
OCR_ENGINE = "rapidocr-onnxruntime"
LABEL_BAND = 26           # px under a box's top edge that hold its label
MARK_PAD = 10             # px around a check box counted with it
MARK_DARK = 128           # a pixel darker than this (0-255 grey) is ink
MARK_THRESHOLD = 260      # ink pixels at or above this: the box is marked

# --- statistics --------------------------------------------------------------
BOOTSTRAP_B = 2000
BOOTSTRAP_SEED = 0
SIGN_FLIP_DRAWS = 10000
ALPHA = 0.05

PRIMARY = "exact_set"     # predicted (type, severity) set == the oracle's

PREDICTIONS = {
    "P1": {"claim": "The model reads filled boxes off the page it is shown: on boxes "
                    "whose truth is not empty, field match with the task's page minus "
                    "field match with another task's page is at least +0.30 and the "
                    "95% interval's lower bound is above 0.",
           "refuted_if": "difference < 0.30 or lower bound <= 0"},
    "P2": {"claim": "The model does not report an empty box as empty: field match on "
                    "boxes whose truth is empty is at most 0.40.",
           "refuted_if": "field match on empty boxes > 0.40"},
    "P3": {"claim": "The model does not read check boxes: match on the four mark "
                    "fields with the task's page minus match with another task's page "
                    "has a 95% interval that includes 0.",
           "refuted_if": "the interval excludes 0"},
    "P4": {"claim": "Model-read pages do not reach the oracle's verdict: the model "
                    "arm's exact-set rate is at most 0.25.",
           "refuted_if": "exact-set rate > 0.25"},
    "P5": {"claim": "The page itself is readable: the OCR template reader's exact-set "
                    "rate on all 120 pages is at least 0.85.",
           "refuted_if": "exact-set rate < 0.85"},
    "P6": {"claim": "On the same 40 pages the OCR template reader's exact-set rate "
                    "exceeds the model arm's by at least 0.50 and the 95% interval's "
                    "lower bound is above 0.",
           "refuted_if": "difference < 0.50 or lower bound <= 0"},
}


def evaluate_predictions(r: dict) -> dict:
    """`r` is the study dict. Returns {id: {"held": bool, "observed": ...}}."""
    c, a = r["contrasts"], r["arms"]
    p1 = c["vlm_minus_wrong_page"]["field_match_filled"]
    p3 = c["vlm_minus_wrong_page"]["field_match_marks"]
    p6 = c["ocr_minus_vlm"]["exact_set"]
    empty = a["vlm"]["field_match_empty"]["value"]
    vlm = a["vlm"]["exact_set"]["value"]
    ocr = a["ocr_template"]["exact_set"]["value"]
    return {
        "P1": {"held": p1["diff"] >= 0.30 and p1["ci95"][0] > 0, "observed": p1},
        "P2": {"held": empty <= 0.40, "observed": empty},
        "P3": {"held": p3["ci95"][0] <= 0 <= p3["ci95"][1], "observed": p3},
        "P4": {"held": vlm <= 0.25, "observed": vlm},
        "P5": {"held": ocr >= 0.85, "observed": ocr},
        "P6": {"held": p6["diff"] >= 0.50 and p6["ci95"][0] > 0, "observed": p6},
    }
