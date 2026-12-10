"""F-KV 2.0 registered constants and predictions.

Written before the F-KV 2.0 test records exist: docs/DECISIONS.md,
2026-12-10, "F-KV 2.0 — protocol and predictions, written before the run".
The intended freeze proof is the pushed fkv2-protocol tag; before that proof
exists this module is a prefreeze draft, however complete. After that freeze,
changing a value here is a protocol change and needs its own dated entry.
"""

from .funsd_protocol import VLM_MODEL, VLM_ORDER_SEED, VLM_REVISION, WRONG_IMAGE_SEED  # noqa: F401

DONUT_MODEL = "naver-clova-ix/donut-base-finetuned-docvqa"
DONUT_REVISION = "b19d2e332684b0e2d35d9144ce34047767335cf8"
LAYOUTLM_MODEL = "HYPJUDY/layoutlmv3-base-finetuned-funsd"
LAYOUTLM_REVISION = "50d41c6a1ac760da43c41d056dc5875e5b646987"
# The fine-tune publishes no preprocessor_config.json. This base revision is
# the pinned source of the deterministic image preprocessor only; tokenizer and
# weights remain the fine-tune revision above.
LAYOUTLM_IMAGE_PROCESSOR_MODEL = "microsoft/layoutlmv3-base"
LAYOUTLM_IMAGE_PROCESSOR_REVISION = "cfbbbff0762e6aab37086fdd4739ad14fe7d5db4"
# HYPJUDY's config exposes only LABEL_0..LABEL_6. The FUNSD ClassLabel order
# those numeric ids denote is fixed here before the pilot, in the order used by
# the public FUNSD dataset features.
LAYOUTLM_DATASET_LABELS = ("O", "B-HEADER", "I-HEADER", "B-QUESTION", "I-QUESTION", "B-ANSWER", "I-ANSWER")

MAX_NEW_TOKENS = 24
N_FORMS_ALL = 50
FRESH_FROM = 20
N_CONTROL_FORMS = 8
PILOT_ORDER_SEED = 20261205
BOOTSTRAP = {"B": 2000, "seed": 0, "unit": "form"}
SIGN_FLIP_DRAWS = 10000
SIGN_FLIP_SEED = 0

FILES = {
    "smolvlm500m": "funsd-kv2/smolvlm500m-test-all.jsonl",
    "donut_docvqa": "funsd-kv2/donut-docvqa-test.jsonl",
    "donut_docvqa_wrong_image": "funsd-kv2/donut-docvqa-test-wrong-image.jsonl",
    "donut_docvqa_blank_image": "funsd-kv2/donut-docvqa-test-blank-image.jsonl",
    "layoutlmv3_funsd_rule": "funsd-kv2/layoutlmv3-funsd-test.jsonl",
}

PREDICTIONS = (
    ("H1", "SmolVLM minus OCR rule, fresh forms, paired by form", "> 0, lower bound > 0, p < 0.05"),
    ("H2", "SmolVLM minus train prior, all answered items", "> 0 after Holm"),
    ("H3", "Donut-DocVQA minus OCR rule", "!= 0 after Holm"),
    ("H4", "LayoutLMv3-FUNSD + rule minus OCR rule", "> 0 after Holm"),
    ("H5", "SmolVLM minus Donut-DocVQA", "!= 0 after Holm"),
    ("C1", "each image model shown another form's page, ANLS", "<= 0.15"),
    ("C2", "each image model shown a blank page, ANLS", "<= 0.10"),
    ("C3", "every registered record holds every registered row", "yes"),
)


def _get(d, *path):
    for k in path:
        if d is None or k not in d:
            return None
        d = d[k]
    return d


def _one_sided(row: dict | None, positive: bool) -> bool | None:
    if row is None:
        return None
    ci = row.get("ci95_by_form")
    p = row.get("holm_p")
    diff = row.get("difference")
    if ci is None or p is None or diff is None:
        return None
    side = diff > 0 and ci[0] > 0 if positive else diff != 0 and (ci[0] > 0 or ci[1] < 0)
    return bool(p < 0.05 and side)


def evaluate_predictions(r: dict) -> list[dict]:
    """Read the registered verdicts off a computed F-KV 2.0 study object."""
    h1 = r.get("h1")
    secondary = r.get("secondary") or {}
    controls = r.get("controls") or {}
    records = r.get("records") or {}

    def control_anls(model: str, condition: str):
        return _get(controls, model, condition, "answered", "anls")

    wrong = [control_anls(m, "wrong_image") for m in ("smolvlm500m", "donut_docvqa")]
    blank = [control_anls(m, "blank_image") for m in ("smolvlm500m", "donut_docvqa")]
    observed = {
        "H1": (h1, lambda x: None if x is None else (
            x.get("difference", 0) > 0 and x.get("ci95_by_form") is not None
            and x["ci95_by_form"][0] > 0 and x.get("sign_flip_p", 1) < 0.05)),
        "H2": (secondary.get("H2"), lambda x: _one_sided(x, positive=True)),
        "H3": (secondary.get("H3"), lambda x: _one_sided(x, positive=False)),
        "H4": (secondary.get("H4"), lambda x: _one_sided(x, positive=True)),
        "H5": (secondary.get("H5"), lambda x: _one_sided(x, positive=False)),
        "C1": (wrong if all(x is not None for x in wrong) else None,
               lambda x: None if x is None else all(0 <= v <= 0.15 for v in x)),
        "C2": (blank if all(x is not None for x in blank) else None,
               lambda x: None if x is None else all(0 <= v <= 0.10 for v in x)),
        "C3": (records, lambda x: None if not x else all(
            _get(v, "complete") is True for v in x.values())),
    }
    out = []
    for n, what, predicted in PREDICTIONS:
        value, test = observed[n]
        met = test(value)
        out.append({"n": n, "what": what, "predicted": predicted, "observed": value,
                    "verdict": "not evaluated" if met is None else ("met" if met else "missed")})
    return out
