"""Claims rows for reviewer-time and penalty-dollar stakes."""
from __future__ import annotations

import json
from pathlib import Path

STAKES = "results/stakes.json"


def stakes_rows(root: Path) -> list[tuple[str, str, str, str]]:
    r = json.loads((root / STAKES).read_text())
    def money(x):
        return f"-${abs(x):,.2f}" if x < 0 else f"${x:,.2f}"

    rows = []
    arms = r["i9_image_seed1009"]
    for arm in sorted(arms):
        d = arms[arm]["minus_always_flag_per_100"]["R2"]["15"]["0.5"]
        rows.append((
            f"On spent-seed I9-IMG, {arm} minus reading every form is "
            f"{money(d['low_usd'])} to {money(d['high_usd'])} per 100 forms under R2 at an assumed 15 minutes",
            "descriptive post hoc arithmetic, assumed inputs",
            f"`{STAKES}`", "not held out; inherited ordering limitation; reviewer minutes are not measured",
        ))
    h = r["hypotheses"]
    for key in ("S1", "S2", "S3"):
        rows.append((
            f"{key}: {h[key]['statement']}",
            f"{h[key]['decision']} — descriptive post hoc arithmetic, assumed inputs",
            f"`{STAKES}`", "inherited ordering limitation; not a strongest-ordering pre-registered measurement",
        ))
    return rows
