"""Structural test for the pre-outcome registration template."""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DOC = ROOT / "docs" / "REGISTRATION-TEMPLATE.md"

REQUIRED = [
    "Question",
    "Arms (every floor named)",
    "Data, split, seeds and freeze proof",
    "Unit",
    "Metric",
    "Interval",
    "Sample size",
    "Decision rule",
    "README sentence if negative",
    "Deviations",
]


def test_registration_template_headings_exist_in_order():
    text = DOC.read_text()
    found = re.findall(r"(?m)^## (.+)$", text)
    assert found == REQUIRED
