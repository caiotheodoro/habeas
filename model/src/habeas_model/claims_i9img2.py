"""NOT_RUN claims rows for I9-IMG 2 prefreeze machinery.

These rows are intentionally constant while no freeze proof, seed-4409 spend,
recorded rows, or measurement artifact exists. They must never manufacture a
value. A future measurement lane replaces them through generated artifacts.
"""

from __future__ import annotations

from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]

I9IMG2_STUDY = "results/i9-image-2-study.json"
HEAD_TO_HEAD = "results/head-to-head.json"


def i9img2_rows(root: Path = ROOT) -> list[tuple[str, str, str, str]]:
    """Only open/not-run states are representable in the prefreeze tree."""
    if (root / I9IMG2_STUDY).exists() or (root / HEAD_TO_HEAD).exists():
        # This prefreeze lane has no outcome schema to publish. A future
        # measurement lane must replace this guard rather than piggyback on it.
        raise RuntimeError("I9-IMG 2 prefreeze claims cannot summarize outcome artifacts")
    return [
        ("I9-IMG 2 on fresh seed 4409",
         "**not run** — protocol registered 2026-12-18; the seed is not yet generated",
         "`docs/I9IMG2-PREFREEZE.md`",
         "registered protocol and reader addendum (`docs/I9IMG2R.md`); no generated pages, model/OCR rows, or outcome"),
        ("The planned text/image head-to-head",
         "**not run** — no admitted complete-grid recorded rows",
         "`docs/I9IMG2-PREFREEZE.md`",
         "missing arms are not zero; frontier rows require owner, budget, credential, price, and input-modality evidence"),
    ]
