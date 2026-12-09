"""Structural tests for docs/RELATED-WORK.md."""

import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DOC = ROOT / "docs" / "RELATED-WORK.md"


def test_every_arxiv_id_in_related_work_is_in_its_sources_table():
    text = DOC.read_text()
    sources = text.split("## Sources", 1)[1]
    ids = set(re.findall(r"arXiv:(\d{4}\.\d{4,5})", text))
    assert len(ids) >= 10
    for arxiv_id in ids:
        assert f"arxiv.org/abs/{arxiv_id}" in sources, arxiv_id


def test_unverified_leads_are_not_in_the_map():
    text = DOC.read_text()
    map_text = text.split("## Map", 1)[1].split("## Predates / adds", 1)[0]
    assert "unverified" not in map_text.lower()
    assert "8 CFR 280.53" not in map_text
