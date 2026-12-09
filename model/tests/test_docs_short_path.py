"""Tests for the short agent/reviewer path and generated decisions index."""

import os
import re
import subprocess
import sys
from pathlib import Path

from habeas_model import decisions_index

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
