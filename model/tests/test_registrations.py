"""Governance gate: new inferential protocol registrations carry power arithmetic."""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SINCE = "2026-12-10"


def entries():
    text = (ROOT / "docs" / "DECISIONS.md").read_text()
    parts = re.split(r"(?m)^## (\d{4}-\d{2}-\d{2}) — ", text)[1:]
    return [(parts[i], parts[i + 1]) for i in range(0, len(parts), 2)]


def test_every_new_protocol_entry_has_a_sample_size_section():
    seen = 0
    for day, body in entries():
        title = body.splitlines()[0].lower()
        if day >= SINCE and "protocol" in title:
            seen += 1
            # Pure machinery registrations can explicitly disclaim any measurement
            # claim, but then they must also disclaim outcomes and multiplicity
            # registration. Inferential protocols still need power arithmetic.
            if "creates no measurement claim" in body:
                assert "no model outcome exists" in body, title
                assert "multiplicity non-registration" in body, title
                continue
            assert "**Sample size.**" in body, title
            assert re.search(r"results/[\w./-]+", body.split("**Sample size.**", 1)[1]), title
    assert seen, "the F-KV 2.0 protocol entry is missing or not dated"
