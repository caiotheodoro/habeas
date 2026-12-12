"""Regression gates for lock freshness and reproducibility caveats."""

import re
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def test_both_uv_locks_are_current_without_network():
    for project in ("forge", "model"):
        out = subprocess.run(
            ["uv", "lock", "--check", "--offline", "--quiet"],
            cwd=ROOT / project,
            text=True,
            capture_output=True,
            check=False,
        )
        assert out.returncode == 0, (project, out.stderr, out.stdout)


def test_lock_gate_is_part_of_validation_and_ci_cache_covers_both_locks():
    makefile = (ROOT / "Makefile").read_text()
    assert re.search(r"(?m)^lock-check:\n(?:\t.+\n)+", makefile)
    assert "cd forge && uv lock --check --offline --quiet" in makefile
    assert "cd model && uv lock --check --offline --quiet" in makefile
    validate = re.search(r"(?m)^validate:([^\n]+)$", makefile)
    assert validate and "lock-check" in validate.group(1)

    ci = (ROOT / ".github" / "workflows" / "ci.yml").read_text()
    lines = ci.splitlines()
    key = lines.index("          cache-dependency-glob: |")
    entries = []
    for line in lines[key + 1:]:
        if not line.startswith("            "):
            break
        entries.append(line.strip())
    assert entries == ["forge/uv.lock", "model/uv.lock"]
    assert "- run: make validate" in ci


def test_reproducibility_nonclaims_and_label_caveats_stay_prominent():
    readme = (ROOT / "README.md").read_text()
    assert "it is unscored and no model outcome exists" in readme
    assert "**not run** — no frontier or I-9-audit comparator row exists" in readme
    assert "**not reproducible** from this tree" in readme
    assert "not the corrected primary scorer" in readme
    assert "Benchmark leakage and export scope" in readme
    assert "must not describe these rows as fresh held-out" in readme
    assert "leakage-resistant evidence" in readme

    benchmark = (ROOT / "docs" / "BENCHMARK.md").read_text()
    assert "## 2. Model rows — historical, not reproducible, not comparable to §1" in benchmark
    assert "not comparators for these historical I-9 audit rows" in benchmark
    assert "No\nI9-IMG, large-model or frontier-model head-to-head audit outcome exists" in benchmark
    assert "legacy labels\nare retained only for frozen replay, corrected `verify()` labels" in benchmark
    assert "neither label family makes the exported rows fresh\nheld-out or leakage-resistant evidence" in benchmark


def test_related_work_distinguishes_executed_fkv_comparators_from_unrun_head_to_heads():
    related = (ROOT / "docs" / "RELATED-WORK.md").read_text()
    assert "## Comparator execution status" in related
    assert "bounded F-KV 2.0 same-item comparator rows" in related
    assert "registered H3 and H4 comparator hypotheses remain missed/not supported" in related
    assert "No I9-IMG comparator head-to-head outcome exists" in related
    assert "no large-model or frontier-model head-to-head has been executed" in related
    assert "No head-to-head outcome exists in this artifact" not in related
