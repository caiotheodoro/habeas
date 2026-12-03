"""Registered constants and predictions for the F-KV study (see funsd_kv).

Written before the FUNSD test split was read by anything in this module's
study: docs/DECISIONS.md, 2026-12-03, "Real scanned forms — protocol and
predictions, written before the run". Changing a value here after that
commit is a protocol change and needs its own dated entry.
"""

VLM_MODEL = "HuggingFaceTB/SmolVLM-500M-Instruct"
VLM_REVISION = "753c1752602b5e739af7a7fa6947a635051897a3"
VLM_ORDER_SEED = 20261203
WRONG_IMAGE_SEED = 20261204
VLM_N_FORMS = 20           # image condition: every answered item of the first 20 forms
VLM_N_CONTROL_FORMS = 8    # wrong-image and blank-image: the first 8 of the same order

OCR_PRED_FILE = "funsd-kv-ocr-layout-test.jsonl"
OCR_GOLDBOX_FILE = "funsd-kv-ocr-goldbox-test.jsonl"
VLM_FILES = {
    "image": "funsd-kv-smolvlm500m-test.jsonl",
    "wrong_image": "funsd-kv-smolvlm500m-test-wrong-image.jsonl",
    "blank_image": "funsd-kv-smolvlm500m-test-blank-image.jsonl",
}

# (number, what, how it is read off the study). A prediction whose arm was not
# recorded is "not evaluated", never met.
PREDICTIONS = (
    (1, "train-prior text-only floor, ANLS on every answered test item", "<= 0.15"),
    (2, "OCR + layout rule, ANLS on every answered test item", "in [0.50, 0.72]"),
    (3, "OCR read at the gold answer box (diagnostic), ANLS", "in [0.65, 0.85]"),
    (4, "OCR + layout rule minus train prior, paired by form", "95% interval above 0"),
    (5, "OCR + layout rule, false-fill rate on unlinked labels", "in [0.40, 0.75]"),
    (6, "SmolVLM-500M, image condition, ANLS on its registered items", "in [0.60, 0.92]"),
    (7, "SmolVLM-500M minus train prior, same items, paired by form", "95% interval above 0"),
    (8, "SmolVLM-500M minus OCR + layout rule, same items", "difference > 0"),
    (9, "SmolVLM-500M shown another form's page, ANLS", "<= 0.15"),
    (10, "SmolVLM-500M shown a blank page, ANLS", "<= 0.10"),
    (11, "SmolVLM-500M image minus each control, same items, paired by form",
     "both 95% intervals above 0"),
    (12, "all three SmolVLM-500M records hold every registered row", "yes"),
)


def _get(d, *path):
    for k in path:
        if d is None or k not in d:
            return None
        d = d[k]
    return d


def evaluate_predictions(r: dict) -> list[dict]:
    arms, vlm = r.get("arms") or {}, r.get("vlm") or {}
    img, wrong, blank = vlm.get("image"), vlm.get("wrong_image"), vlm.get("blank_image")

    def band(x, lo, hi):
        return None if x is None else lo <= x <= hi

    def above(ci):
        return None if ci is None else ci[0] > 0

    c_wrong = _get(wrong, "paired_anls_image_minus_control", "ci95_by_form")
    c_blank = _get(blank, "paired_anls_image_minus_control", "ci95_by_form")
    d_ocr = _get(img, "paired_anls_minus", "ocr_layout", "difference")
    observed = {
        1: (_get(arms, "train_prior_text_only", "answered", "anls"),
            lambda x: band(x, 0.0, 0.15)),
        2: (_get(arms, "ocr_layout", "answered", "anls"), lambda x: band(x, 0.50, 0.72)),
        3: (_get(arms, "ocr_gold_box", "answered", "anls"), lambda x: band(x, 0.65, 0.85)),
        4: (_get(r, "contrasts", "ocr_layout_minus_train_prior_text_only", "ci95_by_form"),
            above),
        5: (_get(arms, "ocr_layout", "unlinked", "false_fill_rate"),
            lambda x: band(x, 0.40, 0.75)),
        6: (_get(img, "answered", "anls"), lambda x: band(x, 0.60, 0.92)),
        7: (_get(img, "paired_anls_minus", "train_prior_text_only", "ci95_by_form"), above),
        8: (d_ocr, lambda x: None if x is None else x > 0),
        9: (_get(wrong, "answered", "anls"), lambda x: band(x, 0.0, 0.15)),
        10: (_get(blank, "answered", "anls"), lambda x: band(x, 0.0, 0.10)),
        11: ([c_wrong, c_blank] if c_wrong is not None and c_blank is not None else None,
             lambda x: None if x is None else (x[0][0] > 0 and x[1][0] > 0)),
        12: ([_get(v, "complete") for v in (img, wrong, blank)]
             if all(v is not None for v in (img, wrong, blank)) else None,
             lambda x: None if x is None else all(x)),
    }
    out = []
    for n, what, predicted in PREDICTIONS:
        value, test = observed[n]
        met = test(value)
        out.append({"n": n, "what": what, "predicted": predicted, "observed": value,
                    "verdict": "not evaluated" if met is None else ("met" if met else "missed")})
    return out
