"""Docs may only state numbers that a committed results file contains.

- The floors table in docs/BENCHMARK.md must equal, byte for byte, what
  `baselines.render_table` produces from results/floors-golden-seed777.json.
- Every number in the README claims table must occur in results/*.json.
- Claims withdrawn on 2026-12-01 must not come back.
"""

import json
import re
from pathlib import Path

from habeas_model import baselines

ROOT = Path(__file__).resolve().parents[2]
RESULTS = ROOT / "results"


def _block(path: Path, name: str) -> str:
    text = path.read_text()
    m = re.search(rf"<!-- {name}:begin -->\n(.*?)\n<!-- {name}:end -->", text, re.DOTALL)
    assert m, f"{path.name} has no {name} block"
    return m.group(1)


def _numbers_in_results() -> set[str]:
    """Every number in results/*.json, as the strings a doc may print:
    integers as-is, floats at 2 and 3 decimals."""
    out: set[str] = set()

    def walk(x):
        if isinstance(x, bool):
            return
        if isinstance(x, int):
            out.add(str(x))
        elif isinstance(x, float):
            out.update({f"{x:.3f}", f"{x:.2f}"})
            if x == int(x):
                out.add(str(int(x)))
        elif isinstance(x, dict):
            for v in x.values():
                walk(v)
        elif isinstance(x, list):
            for v in x:
                walk(v)

    for path in sorted(RESULTS.glob("*.json")):
        walk(json.loads(path.read_text()))
    return out


def test_benchmark_floors_table_is_generated_from_the_results_file():
    result = json.loads((RESULTS / "floors-golden-seed777.json").read_text())
    assert _block(ROOT / "docs" / "BENCHMARK.md", "floors") == baselines.render_table(result)


def test_benchmark_harness_table_is_generated_from_the_results_file():
    result = json.loads((RESULTS / "floors-golden-seed777.json").read_text())
    assert _block(ROOT / "docs" / "BENCHMARK.md", "harness") == \
        baselines.render_harness_table(result)


def test_every_number_in_the_readme_claims_table_is_in_results():
    block = _block(ROOT / "README.md", "claims")
    prose = re.sub(r"`[^`]*`", "", block)          # drop file names and code
    numbers = re.findall(r"(?<![\w.])\d+(?:\.\d+)?(?![\w.]*\w)", prose)
    assert len(numbers) >= 12, numbers
    known = _numbers_in_results()
    missing = [n for n in numbers if n not in known]
    assert not missing, f"README claims table states numbers absent from results/: {missing}"


def test_every_claim_row_names_its_evidence_or_says_it_has_none():
    rows = [r for r in _block(ROOT / "README.md", "claims").splitlines()[2:]]
    assert len(rows) >= 8
    for row in rows:
        cells = [c.strip() for c in row.strip("|").split("|")]
        assert len(cells) == 3, row
        evidence = cells[2]
        if evidence == "—":
            assert "not tested" in cells[1], row
            continue
        path = ROOT / evidence.strip("`")
        assert path.exists(), f"claims table cites a missing file: {evidence}"


def test_benchmark_prose_numbers_about_floors_are_in_results():
    """The 'how to read it' and caveat paragraphs quote the floors file too."""
    text = (ROOT / "docs" / "BENCHMARK.md").read_text()
    known = _numbers_in_results()
    for quoted in ("0.828", "0.784", "0.295", "916", "273", "84",
                   "0.338", "0.88", "0.171", "0.028", "370", "237", "38", "1597"):
        assert quoted in text and quoted in known, quoted
    intervals = re.findall(r"\[(\d\.\d{3}), (\d\.\d{3})\]", text.split("<!-- floors:end -->")[1])
    assert intervals, "no interval quoted in prose"
    for lo, hi in intervals:
        assert lo in known and hi in known, (lo, hi)


def test_documented_sft_row_is_below_the_lookup_floor_as_the_doc_says():
    text = (ROOT / "docs" / "BENCHMARK.md").read_text()
    m = re.search(r"SFT-only[^|]*\*\* \| (\d\.\d+) \|", text)
    assert m, "SFT-only row not found"
    result = json.loads((RESULTS / "floors-golden-seed777.json").read_text())
    lookup = result["arms"]["train_template_lookup"]
    lower = lookup["ci95_strict"]["by_template"]["severity_weighted_recall"][0]
    assert float(m.group(1)) < lower < lookup["strict"]["severity_weighted_recall"]


def test_withdrawn_claims_stay_withdrawn():
    readme = (ROOT / "README.md").read_text().lower()
    for phrase in ("beats frontier", "zero contamination", "vision-native",
                   "p0 scaffold (current)"):
        assert phrase not in readme, phrase
    assert "not legal advice" in readme
    assert "1324b" in readme


def test_contract_taxonomy_table_lists_every_violation_type():
    from habeas_forge.schema import VIOLATION_WEIGHTS, ViolationType
    from habeas_forge.verify import _SEV
    contracts = (ROOT / "CONTRACTS.md").read_text()
    for t in ViolationType:
        row = re.search(rf"\| `{t.value}` \| (\w+) \| ([\d.]+) \|", contracts)
        assert row, f"CONTRACTS.md §2 has no row for {t.value}"
        assert row.group(1) == _SEV[t].value
        assert float(row.group(2)) == VIOLATION_WEIGHTS[t]
