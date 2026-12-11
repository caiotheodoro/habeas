"""Tests for the short agent/reviewer path and generated decisions index."""

import os
import re
import subprocess
import sys
from pathlib import Path

from habeas_model import claims, decisions_index

ROOT = Path(__file__).resolve().parents[2]


def test_agents_md_paths_exist():
    text = (ROOT / "AGENTS.md").read_text()
    paths = re.findall(r"`([^`]+)`", text)
    checked = 0
    for item in paths:
        # Ignore commands, globs and punctuation-bearing phrases that are not paths.
        candidate = item.split()[0]
        if "/" not in candidate or candidate.startswith("*"):
            continue
        candidate = candidate.rstrip(".,);")
        assert (ROOT / candidate).exists(), candidate
        checked += 1
    assert checked >= 8


def test_llms_txt_links_resolve():
    text = (ROOT / "llms.txt").read_text()
    links = re.findall(r"\[[^\]]+\]\(([^)]+)\)", text)
    assert len(links) >= 15
    for link in links:
        assert (ROOT / link).exists(), link


def test_decisions_index_is_current():
    path = ROOT / "docs" / "DECISIONS.md"
    text = path.read_text()
    assert decisions_index.replace_index(text) == text
    titles = re.findall(r"(?m)^## \d{4}-\d{2}-\d{2} — (.+)$", text)
    assert len(titles) >= 54
    assert all(t in decisions_index.DECIDED for t in titles)
    for title in decisions_index.SUPERSEDES.values():
        assert title in decisions_index.DECIDED


def test_decisions_index_cli_check_passes():
    out = subprocess.run(
        [sys.executable, "-m", "habeas_model.decisions_index", "--check"],
        cwd=ROOT,
        text=True,
        capture_output=True,
        check=False,
        env={**os.environ, "PYTHONPATH": str(ROOT / "model" / "src") + os.pathsep + str(ROOT / "forge" / "src")},
    )
    assert out.returncode == 0, out.stderr


def _table_rows(path: Path) -> list[list[str]]:
    rows = []
    for line in path.read_text().splitlines():
        if not line.startswith("| ") or line.startswith("| #") or line.startswith("|---"):
            continue
        rows.append([c.strip() for c in line.strip("|").split("|")])
    return rows


def test_red_team_has_one_ordered_row_per_claim_with_valid_status_and_evidence():
    rows = _table_rows(ROOT / "docs" / "RED-TEAM.md")
    final_rows = claims.rows()
    assert len(rows) == len(final_rows)
    for expected_number, row in enumerate(rows, 1):
        assert len(row) == 5, row
        assert row[0] == str(expected_number)
        assert row[3] in {"answered", "open", "conceded"}
        evidence = row[4].strip("`")
        assert (ROOT / evidence).exists(), evidence
        claim_evidence = final_rows[expected_number - 1][2].strip("`")
        if claim_evidence != "—":
            assert evidence == claim_evidence, (expected_number, evidence, claim_evidence)
    # Counts are omitted rather than transcribed: no unbound "N of M" claims.
    text = (ROOT / "docs" / "RED-TEAM.md").read_text()
    assert not re.search(r"\b\d+ of (?:its |the |all )?\d+\b", text)


def test_retractions_name_superseded_files_and_respect_the_withdrawn_phrase_gate():
    path = ROOT / "docs" / "RETRACTIONS.md"
    text = path.read_text()
    for artifact in sorted((ROOT / "results" / "superseded").iterdir()):
        assert artifact.name in text, artifact.name
    assert "zero-shot open-model row" in text
    assert "REVERIFICATION labels on citizens" in text
    assert "wrong oracle citation" in text
    # The same line-level rule as test_claims.withdrawn_phrases_in, kept local
    # so this document cannot be exempted by refactoring the general gate.
    withdrawn = ("beats frontier", "beat a frontier", "outperforms frontier",
                 "state-of-the-art", "state of the art", "sota", "zero contamination",
                 "vision-native", "p0 scaffold (current)", "current best artifact",
                 "research-verified", "audit-ready", "zero drift")
    kept = [line for line in text.lower().splitlines()
            if not any(k in line for k in ("not run", "withdrawn", "not established"))]
    flat = " ".join(" ".join(kept).split())
    assert not [p for p in withdrawn if p in flat]


def test_readme_links_red_team_and_retractions_next_to_claims_table():
    text = (ROOT / "README.md").read_text()
    before_claims = text.split("<!-- claims:begin -->", 1)[0]
    assert "`docs/RED-TEAM.md`" in before_claims
    assert "`docs/RETRACTIONS.md`" in before_claims
