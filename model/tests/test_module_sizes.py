"""Module-size cap enforced after the byte-preserving split."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def test_no_source_module_over_600_lines():
    big = {str(p.relative_to(ROOT)): n for p in sorted(ROOT.glob("*/src/*/*.py"))
           if (n := len(p.read_text().splitlines())) > 600}
    assert not big, big
