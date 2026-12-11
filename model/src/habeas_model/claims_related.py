"""Claims rows for prior-work positioning.  This module reads artifacts
itself and never imports claims, so claims.py can import it without a cycle."""
from __future__ import annotations

import json
from pathlib import Path

PRIOR_OVERLAP = "results/prior-benchmark-overlap.json"


def prior_overlap_rows(root: Path) -> list[tuple[str, str, str, str]]:
    r = json.loads((root / PRIOR_OVERLAP).read_text())
    f, pub = r["funsd"]["exact"], r["published"]
    lo, hi = f["exact_binomial_ci95"]
    return [(
        f"{f['k']} of {f['n']} FUNSD test forms repeat a train form's printed "
        f"label set ({f['value']:.3f} [{lo:.3f}, {hi:.3f}]); Laatiri et al. 2023 "
        f"report {pub['funsd_test']:.2f}",
        "measured",
        f"`{PRIOR_OVERLAP}`",
        "a replication of published work, not a new finding; " + r["agreement"]["funsd"],
    )]
