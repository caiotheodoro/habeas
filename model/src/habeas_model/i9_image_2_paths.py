"""Path layout for I9-IMG 2 records."""
from __future__ import annotations

import os

from . import i9_protocol_2 as P2
from .i9_common import paths, tag_of


def paths_v2(results_dir: str) -> dict[str, str]:
    """I9-IMG 2 paths; the blank control is seed-specific, unlike legacy I9-IMG."""
    base = paths(results_dir, tag_of(P2.TEST_SEED, P2.TEST_N))
    d = os.path.join(results_dir, "i9-image")
    tag = tag_of(P2.TEST_SEED, P2.TEST_N)
    return {**base,
            "donut": os.path.join(d, f"{tag}.donut-docvqa.jsonl"),
            "donut_wrong": os.path.join(d, f"{tag}.donut-docvqa-wrong-page.jsonl"),
            "donut_blank": os.path.join(d, f"{tag}.donut-docvqa-blank.jsonl")}


