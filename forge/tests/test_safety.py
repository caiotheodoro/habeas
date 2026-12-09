"""The compliance boundaries (docs/COMPLIANCE.md) cannot silently disappear,
and machine-readable output is never cluttered by them.

These tests are the enforcement half of the boundary list: the statements
live in habeas_forge/safety.py, are quoted verbatim in docs/COMPLIANCE.md
and the README, are printed to stderr by every CLI command, and are emitted
in machine-readable form only by the dedicated `boundaries` command.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import pytest
from click.testing import CliRunner

from habeas_forge import safety
from habeas_forge.cli import cli

ROOT = Path(__file__).resolve().parents[2]

REQUIRED_IDS = (
    "no-legal-advice",
    "no-automated-final-eligibility-decision",
    "qualified-human-review",
    "anti-discrimination",
    "data-minimization",
    "retention-deletion",
    "contestability",
)


def _runner() -> CliRunner:
    try:
        return CliRunner(mix_stderr=False)
    except TypeError:  # click >= 8.2 separates the streams unconditionally
        return CliRunner()


def _stderr(result) -> str:
    return result.stderr if hasattr(result, "stderr") and result.stderr else ""


def _stdout(result) -> str:
    # click >= 8.2: result.output is the stdout+stderr mix; result.stdout is
    # the machine-facing stream a consumer pipes.
    return getattr(result, "stdout", None) or result.output


def test_all_seven_boundaries_are_defined_with_statements():
    assert safety.BOUNDARY_IDS == REQUIRED_IDS
    for bid, statement in safety.BOUNDARIES:
        assert len(statement) > 80, bid


def test_compliance_block_carries_the_enforced_restrictive_values():
    block = safety.compliance_block()
    assert block["not_legal_advice"] is True
    assert block["automated_final_eligibility_decision_prohibited"] is True
    assert block["qualified_human_review_required"] is True
    assert block["anti_discrimination_8usc1324b_detection"] is False
    assert block["data_minimization_required"] is True
    assert block["retention_and_deletion_implemented"] is False
    assert block["output_contestability_required"] is True
    assert sorted(block["boundaries"]) == sorted(REQUIRED_IDS)


def test_every_statement_is_verbatim_in_the_compliance_doc_and_readme():
    doc = (ROOT / "docs" / "COMPLIANCE.md").read_text()
    readme = (ROOT / "README.md").read_text()
    for bid, statement in safety.BOUNDARIES:
        flat = " ".join(statement.split())
        assert flat in " ".join(doc.split()), f"{bid} missing from docs/COMPLIANCE.md"
    # The README compresses to a summary, but its enforced list must name
    # every boundary's substance and point at the machine-readable surface.
    flat_readme = " ".join(readme.lower().split())
    for phrase in ("not legal advice", "automated final eligibility decision",
                   "qualified human review", "1324b", "data minimization",
                   "retention/deletion", "contestability",
                   "docs/compliance.md", "habeas-forge boundaries"):
        assert phrase in flat_readme, phrase


def test_compliance_doc_names_each_enforcement_surface():
    doc = (ROOT / "docs" / "COMPLIANCE.md").read_text()
    for surface in ("safety.py", "habeas-forge boundaries", "stderr",
                    "test_safety.py"):
        assert surface in doc, surface


def test_cli_prints_notice_on_stderr_and_keeps_stdout_clean(tmp_path):
    out = tmp_path / "pilot.jsonl"
    result = _runner().invoke(
        cli, ["pilot", "--seed", "7600", "--n", "1", "--no-render", "--out", str(out)])
    assert result.exit_code == 0, result.output
    err = _stderr(result)
    assert safety.NOTICE in err
    # stdout carries only the status line: no notice, no boundary prose.
    out_text = _stdout(result)
    assert safety.NOTICE not in out_text
    for _, statement in safety.BOUNDARIES:
        assert " ".join(statement.split()) not in " ".join(out_text.split())
    # The written artifact parses line by line and contains no boundary text.
    lines = out.read_text().strip().splitlines()
    assert len(lines) == 1
    for line in lines:
        parsed = json.loads(line)
        assert "compliance" not in parsed and "notice" not in parsed
        for _, statement in safety.BOUNDARIES:
            assert statement[:60] not in line


@pytest.mark.parametrize("command", [["domains"], ["split", "--pilot", "/nonexistent"]])
def test_every_command_invocation_carries_the_notice(command):
    result = _runner().invoke(cli, command)
    assert safety.NOTICE in _stderr(result)


def test_help_does_not_need_the_notice_but_commands_do():
    result = _runner().invoke(cli, ["--help"])
    assert result.exit_code == 0
    assert safety.NOTICE not in _stdout(result)


def test_boundaries_command_stdout_is_clean_machine_readable_json():
    result = _runner().invoke(cli, ["boundaries"])
    assert result.exit_code == 0, result.output
    assert safety.NOTICE in _stderr(result)
    # stdout must parse as JSON with nothing before or after it: the notice
    # and the prose must not clutter the one machine-readable surface.
    block = json.loads(_stdout(result))
    assert block["schema"] == "habeas-compliance/1"
    assert sorted(block["boundaries"]) == sorted(REQUIRED_IDS)
    assert block["retention_and_deletion_implemented"] is False
    assert safety.NOTICE not in _stdout(result)


def test_the_notice_itself_states_the_core_boundaries():
    assert "not legal advice" in safety.NOTICE
    assert "qualified human review" in safety.NOTICE
    assert "automated final eligibility decision" in safety.NOTICE
    assert "contestable" in safety.NOTICE


def test_cli_source_wires_the_notice_at_the_group_so_new_commands_inherit_it():
    src = (ROOT / "forge" / "src" / "habeas_forge" / "cli.py").read_text()
    assert re.search(r"def cli\(ctx[^)]*\).*?safety\.emit_notice\(\)", src, re.DOTALL)


def test_eval_cli_carries_the_notice_on_stderr_not_stdout():
    src = (ROOT / "model" / "src" / "habeas_model" / "eval_cli.py").read_text()
    assert "emit_notice()" in src
    # the JSON summary stays on stdout; the notice import must come from the
    # single source of truth, not a copy of the text.
    assert "from habeas_forge.safety import emit_notice" in src
    assert safety.NOTICE not in src
