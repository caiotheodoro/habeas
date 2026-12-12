"""I9-IMG 2 registration-draft constants and predictions.

This module is machinery for the future I9-IMG 2 registration. It is
unmistakably **not frozen** in this checkout: no owner-authorized signed or
annotated ``i9img2-protocol`` tag and push exist here, seed 4409 has not been
spent, and no measurement may use these values as freeze proof. The governing
draft entries are docs/DECISIONS.md, 2026-12-12, and
`docs/I9IMG2-PREFREEZE.md`. After a real freeze proof exists, changing a value
here is a protocol change requiring its own dated entry.
"""

from __future__ import annotations

from math import sqrt

from .funsd_protocol_2 import DONUT_MODEL, DONUT_REVISION  # noqa: F401
from .i9_protocol import DOMAIN, QUESTIONS, VLM_MODEL, VLM_REVISION, WRONG_PAGE_SEED  # noqa: F401

PROTOCOL_STATUS = "prefreeze_draft_not_registered"
FREEZE_TAG = "i9img2-protocol"
REGISTRATION_DRAFT_ENTRY = (
    "2026-12-12 — I9-IMG 2 registration-draft machinery — prefreeze boundary before implementation"
)
FREEZE_PROOF_REQUIRED = (
    "owner-authorized annotated or signed i9img2-protocol tag, pushed, with HEAD ancestry, "
    "clean custody, and no prior seed-4409 use"
)

TEST_SEED = 4409
TEST_N = 240
VLM_N = 40
USED_SEEDS = frozenset({0, 6, 7, 777, 1009, 2025, 2777, 3101, 3102, 3103,
                        20261203, 20261204, 20261205})
DEV_REHEARSAL_SEED = 3102

# H1 power input, copied as governed constants from
# results/i9-image-corrected-analysis.json rather than recomputed post hoc.
PASS_EXACT_K = 31
PASS_EXACT_N = 120
PASS_EXACT_POINT = 31 / 120
PASS_EXACT_UPPER95 = 0.3462
DELTA = 0.15
ALPHA = 0.05
POWER_TARGET = 0.80
Z_ALPHA_2 = 1.959964
Z_POWER = 0.841621
PLANNING_N_RAW = 230.19
PLANNING_N_MINIMUM = 231
PLANNING_POWER_AT_240 = 0.816

BOOTSTRAP_B = 2000
BOOTSTRAP_SEED = 0
SIGN_FLIP_DRAWS = 10000
SIGN_FLIP_SEED = 0
HOLM_FAMILY = ("H2", "H3", "H4")

AUDIT_PROMPT = ("The image is a Form I-9 page with the employer's file note. "
                "Audit it and emit only the JSON verdict.")
DONUT_TASK_PROMPT = "<s_docvqa><s_question>{question}</s_question><s_answer>"
BASE_MODEL = "Qwen/Qwen3.8-27B"
BASE_AUDIT_ARM = "base"
# No exact base revision is honestly registered in this checkout. None is a
# fail-closed pin, not a placeholder that measurement code may fill in.
BASE_REVISION = None

PREDICTIONS = (
    ("H1", "Donut-DocVQA minus PASS-on-every-page, exact instance multiset, paired by page",
     "McNemar exact two-sided p < 0.05 and page-bootstrap lower bound > 0"),
    ("H2", "OCR template reader minus Donut-DocVQA, exact instance multiset",
     "> 0 after Holm, with the interval excluding 0 on the predicted side"),
    ("H3", "Donut task page minus Donut wrong page, field match on filled boxes",
     "> 0 after Holm, with the interval excluding 0 on the predicted side"),
    ("H4", "base Qwen page-only auditor minus PASS-on-every-page, exact instance multiset",
     "> 0 after Holm, with the interval excluding 0 on the predicted side"),
)


def discordance_upper_bound(pass_rate: float = PASS_EXACT_POINT, delta: float = DELTA) -> float:
    """Worst-case McNemar discordant mass psi for the registered planning input."""
    return pass_rate + pass_rate + delta


def paired_proportion_n(pass_rate: float = PASS_EXACT_POINT, delta: float = DELTA) -> float:
    """Registered paired-proportion planning equation, before rounding."""
    psi = discordance_upper_bound(pass_rate, delta)
    return ((Z_ALPHA_2 * sqrt(psi) + Z_POWER * sqrt(psi - delta**2)) / delta) ** 2


def power_at_n(n: int, pass_rate: float = PASS_EXACT_POINT, delta: float = DELTA) -> float:
    """Normal approximation used by the issue text; exposed for arithmetic tests."""
    from statistics import NormalDist
    psi = discordance_upper_bound(pass_rate, delta)
    z = (delta * sqrt(n) - Z_ALPHA_2 * sqrt(psi)) / sqrt(psi - delta**2)
    return NormalDist().cdf(z)


def seed_is_fresh() -> bool:
    return TEST_SEED not in USED_SEEDS


def missing_freeze_proof_fields() -> list[str]:
    """Facts this module intentionally does not supply as local proof."""
    out = ["owner_authorized_tag", "pushed_tag", "head_ancestry", "clean_custody", "seed_not_spent"]
    if BASE_REVISION is None:
        out.append("base_revision")
    return out


def require_not_frozen() -> None:
    """Guard against accidental use of this draft as a frozen measurement protocol."""
    if PROTOCOL_STATUS != "registered":
        raise RuntimeError(
            "i9_protocol_2 is a prefreeze draft, not freeze proof: "
            + FREEZE_PROOF_REQUIRED
        )
