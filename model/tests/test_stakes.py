"""Tests for reviewer stakes arithmetic and its documentation binding."""

import json
import re
from pathlib import Path

import pytest

from habeas_model import stakes

ROOT = Path(__file__).resolve().parents[2]
ARTIFACT = ROOT / "results" / "stakes.json"


def test_every_amount_names_law_table_url_and_access_date():
    for key in ("paperwork", "documentary"):
        row = stakes.SOURCES[key]
        assert row["law"] and row["table"] == "28 CFR 85.5"
        assert row["url"].startswith("https://") and row["accessed"] == "2026-12-09"
        assert row["lo"] < row["hi"]


def test_outcomes_on_hand_built_rows():
    rows = [
        {"total": 1.0, "verdict_correct": 0.0, "caught": 0.0, "parsed": 1.0},
        {"total": 2.0, "verdict_correct": 1.0, "caught": 1.0, "parsed": 1.0},
        {"total": 0.0, "verdict_correct": 0.0, "caught": 0.0, "parsed": 1.0},
        {"total": 1.0, "verdict_correct": 0.0, "caught": 0.0, "parsed": 0.0},
    ]
    assert stakes.outcomes(rows) == {
        "missed_forms": 2,
        "partly_missed_forms": 1,
        "false_flag_forms": 1,
        "flagged_forms": 2,
        "unparsed_forms": 1,
    }


def test_cluster_bootstrap_denominator_is_resampled_form_count():
    correct_pass = {"total": 0.0, "verdict_correct": 1.0, "caught": 0.0, "parsed": 1.0}
    false_flag = {"total": 0.0, "verdict_correct": 0.0, "caught": 0.0, "parsed": 1.0}
    # random.Random(0) draws the singleton cluster twice for the first B=1
    # replicate. Its two false flags are therefore scaled by n=2, not by the
    # original four-row corpus. Every resampled form is flagged, so review cost
    # cancels the floor and only documentary exposure remains.
    got = stakes._bootstrap_deltas([[correct_pass] * 3, [false_flag]], B=1)
    assert got["R1"]["15"] == [2360.0, 2360.0]
    assert got["R2"]["15"] == [2360.0, 2360.0]


def test_review_every_form_floor_has_zero_exposure_and_full_review_cost():
    floor = stakes.floor_cost_per_100(100, 15)
    assert floor["penalty_usd"] == [0.0, 0.0]
    assert floor["documentary_usd"] == [0.0, 0.0]
    assert floor["review_usd"] == pytest.approx(912.75)
    assert floor["reviewer_hours"] == pytest.approx(25.0)


def test_break_even_is_penalty_over_review_cost_per_form():
    data = json.loads(ARTIFACT.read_text())
    assert data["break_even_unreviewed_forms_per_missed_form"]["15"] == \
        round(288 / (0.25 * 36.51), 2)


def test_stakes_provenance_is_portable_across_python_patch_releases():
    data = json.loads(ARTIFACT.read_text())
    assert data["provenance"]["python_requires"] == ">=3.11"
    assert "python" not in data["provenance"]


def test_assumed_inputs_are_marked_assumed():
    data = json.loads(ARTIFACT.read_text())
    assert data["assumed"]["minutes_per_reviewed_form"] == [5, 15, 30]
    assert data["assumed"]["p_act_on_false_flag"] == [0.1, 0.5, 1.0]
    text = (ROOT / "docs" / "STAKES.md").read_text()
    assert "Assumed:" in text and "not measured" in text


def test_a_changed_penalty_changes_the_readme_block():
    data = json.loads(ARTIFACT.read_text())
    before = stakes.stakes_summary(data)
    data["sources"]["paperwork"]["lo"] += 1
    changed = stakes.stakes_summary(data)
    assert changed != before and "$289" in changed


def _numbers(x):
    if isinstance(x, bool):
        return
    if isinstance(x, (int, float)):
        yield float(x)
    elif isinstance(x, dict):
        for v in x.values():
            yield from _numbers(v)
    elif isinstance(x, list):
        for v in x:
            yield from _numbers(v)


def test_every_dollar_figure_in_the_readme_is_in_stakes():
    data = json.loads(ARTIFACT.read_text())
    values = set(_numbers(data))
    text = (ROOT / "README.md").read_text()
    found = re.findall(r"(-?)\$([\d,]+(?:\.\d{2})?)", text)
    assert found
    for sign, raw in found:
        val = float(raw.replace(",", "")) * (-1 if sign else 1)
        assert val in values, (raw, val)


def test_negative_readme_sentence_rule_is_explicit():
    data = json.loads(ARTIFACT.read_text())
    block = {"minus_always_flag_per_100": {"R2": {"15": {"0.5": {"low_usd": 1.0}}}}}
    synthetic = {"golden": {"always_flag": {}, "oracle": {}, "x": block},
                 "i9_image_seed1009": {}}
    assert stakes.no_arm_beats_reviewing_every_form(synthetic)
    block["minus_always_flag_per_100"]["R2"]["15"]["0.5"]["low_usd"] = -0.01
    assert not stakes.no_arm_beats_reviewing_every_form(synthetic)
    assert isinstance(stakes.no_arm_beats_reviewing_every_form(data), bool)


def test_stakes_document_freezes_protocol_units_intervals_and_part_b_boundary():
    text = (ROOT / "docs" / "STAKES.md").read_text()
    for phrase in (
        "S1:", "S2:", "S3:", "Structural template", "task for I9-IMG",
        "B = 2000", "seed 0", "negative low-end point difference",
        "remains owner/human-blocked", "No practitioner agreement",
    ):
        assert phrase in text


def test_input_provenance_hash_binds_generated_and_committed_inputs():
    data = json.loads(ARTIFACT.read_text())
    files = data["provenance"]["input_files"]
    for key in ("golden_tasks", "train_tasks", "i9_tasks", "i9_ocr_template_records",
                "i9_vlm_records", "i9_corrected_arm_roster"):
        assert key in files
        assert len(files[key]["sha256"]) == 64
    assert files["golden_tasks"]["manifest_match"] is True
    assert files["train_tasks"]["manifest_match"] is True


def test_generated_stakes_context_binding_rejects_decision_and_dollar_mutations(tmp_path):
    """The generated-context check rejects true values moved into wrong contexts."""
    data = json.loads(ARTIFACT.read_text())
    (tmp_path / "docs").mkdir()
    for rel in ("README.md", "docs/STAKES.md"):
        (tmp_path / rel).write_text((ROOT / rel).read_text())
    stakes.write_docs(data, tmp_path)
    assert stakes.generated_stakes_block_errors(data, tmp_path) == []

    readme = tmp_path / "README.md"
    clean = readme.read_text()
    readme.write_text(clean.replace("paperwork exposure of $288", "paperwork exposure of $236", 1))
    assert any("README.md" in e for e in stakes.generated_stakes_block_errors(data, tmp_path))

    readme.write_text(clean.replace("S1: supported", "S1: not supported", 1))
    assert any("README.md" in e for e in stakes.generated_stakes_block_errors(data, tmp_path))

    readme.write_text(clean)
    stakes_doc = tmp_path / "docs" / "STAKES.md"
    stakes_doc.write_text(stakes_doc.read_text().replace("S2: supported", "S2: not supported", 1))
    assert any("docs/STAKES.md" in e for e in stakes.generated_stakes_block_errors(data, tmp_path))


def test_stakes_ordering_limitation_is_explicit_in_artifact_and_documentation():
    data = json.loads(ARTIFACT.read_text())
    limitation = data["scope"]["ordering_limitation"]
    assert "descriptive post hoc arithmetic" in limitation
    assert "not a strongest-ordering pre-registered measurement" in limitation
    assert "Issue #14 remains open: Part B practitioner review and legal validation are absent" in stakes.stakes_summary(data)
    text = (ROOT / "docs" / "STAKES.md").read_text()
    for phrase in (
        "not a verbatim issue quotation",
        "did not verbatim freeze every denominator or implementation-detail choice",
        "original implementation and outcome bytes arrived together",
        "cannot be represented as fully pre-outcome ordered",
        "does not imply fabrication",
        "lane-local regeneration order was correct",
        "descriptive post hoc arithmetic over existing committed artifacts",
        "Issue #14 remains open because that practitioner review and legal validation are absent",
    ):
        assert phrase in text
