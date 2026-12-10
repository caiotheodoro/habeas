"""Tests for the deterministic practitioner-review instrument."""
from __future__ import annotations

import csv
import hashlib
import io
import json
from collections import Counter
from pathlib import Path

import pytest
from click.testing import CliRunner
from habeas_forge.score import exact_binomial_ci
from habeas_forge.second_checker import check_rows
from habeas_forge.verify import verify

from habeas_model.oracle_review import (
    DRAFT_REVIEW_SEED,
    LINKAGE_HEADER,
    METADATA_HEADER,
    SHEET_HEADER,
    TYPE_NAMES,
    boundary_forms,
    cli,
    score_sheet,
    select_sample,
    validate_sheet,
    write_sample,
)
from habeas_model.oracle_review_score import cohens_kappa


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


@pytest.fixture(scope="session")
def packet(tmp_path_factory):
    root = tmp_path_factory.mktemp("oracle-review-packet")
    out = root / "packet"
    metadata = write_sample(out)
    return {"root": out, "metadata": metadata,
            "linkage": out / "internal" / "oracle-linkage.csv",
            "blank": out / "reviewer" / "review-sheet.blank.csv"}


def _linkage_rows(path: Path) -> list[dict[str, str]]:
    return list(csv.DictReader(path.open()))


def _perfect_sheet_bytes(linkage: Path) -> bytes:
    buf = io.StringIO(newline="")
    writer = csv.DictWriter(buf, fieldnames=SHEET_HEADER, lineterminator="\n")
    writer.writeheader()
    for source in _linkage_rows(linkage):
        row = {key: "" for key in SHEET_HEADER}
        row["review_id"] = source["review_id"]
        row["minutes"] = "1.5"
        positive = 0
        for t in TYPE_NAMES:
            count = int(source[f"{t}_oracle_count"])
            row[f"{t}_count"] = str(count)
            row[f"{t}_class"] = "technical" if count else ""
            positive += count
        row["verdict"] = "FLAG" if positive else "PASS"
        writer.writerow(row)
    return buf.getvalue().encode()


def _write_case(packet, sheet_data: bytes, tmp_path: Path, name: str = "case",
                metadata_changes: dict[str, str] | None = None):
    sheet = tmp_path / f"{name}.csv"
    sheet.write_bytes(sheet_data)
    values = {"reviewer_index": "1", "qualification_category": "attorney",
              "relationship_to_owner_category": "independent",
              "blank_sheet_sha256": packet["metadata"]["blank_sheet_sha256"],
              "returned_sheet_sha256": _sha(sheet_data)}
    values.update(metadata_changes or {})
    buf = io.StringIO(newline="")
    writer = csv.DictWriter(buf, fieldnames=METADATA_HEADER, lineterminator="\n")
    writer.writeheader()
    writer.writerow(values)
    metadata = tmp_path / f"{name}.metadata.csv"
    metadata.write_text(buf.getvalue())
    return sheet, metadata


def _perfect_case(packet, tmp_path: Path, name: str = "perfect"):
    return _write_case(packet, _perfect_sheet_bytes(packet["linkage"]), tmp_path, name)


def test_boundary_forms_cover_required_families_and_checker_rows_agree():
    forms = boundary_forms()
    assert len(forms) == 10
    labels = {key: verify(form) for key, form in forms}
    assert labels["timeliness-at-business-deadline"].verdict == "PASS"
    assert {v.type.value for v in labels["timeliness-after-business-deadline"].violations} == {"TIMELINESS"}
    assert {v.type.value for v in labels["document-expiry-day-before-section2"].violations} == {"DOC_EXPIRED"}
    assert labels["document-expiry-on-section2"].verdict == "PASS"
    assert labels["document-expiry-day-after-section2"].verdict == "PASS"
    assert labels["work-authorization-expiry-at-audit"].verdict == "PASS"
    assert {v.type.value for v in labels["work-authorization-expiry-before-audit-valid-remote"].violations} == {"REVERIFICATION"}
    missing_types = {v.type.value for v in labels["missing-expiration-remote-no-enrollment"].violations}
    assert missing_types == {"FIELD_INCOMPLETE", "REMOTE_EXAM_INVALID"}
    under_types = {v.type.value for v in labels["undercombination-remote-neither-old-edition"].violations}
    assert {"COMBINATION_INVALID", "REMOTE_EXAM_INVALID", "EDITION_WRONG"} <= under_types
    over_types = {v.type.value for v in labels["overcombination-miscolumned-remote-no-copies-category-suffix"].violations}
    assert {"COMBINATION_INVALID", "DOC_INVALID", "REMOTE_EXAM_INVALID", "CATEGORY_MISMATCH", "DATA_INCONSISTENT"} <= over_types
    for _, form in forms:
        oracle = Counter((v.type.value, v.severity.value, v.cause) for v in verify(form).violations)
        assert check_rows(form.model_dump(mode="json")) == oracle


def test_select_sample_outer_loop_and_unresolved_literal_quota():
    selected, metadata = select_sample()
    assert len(selected) == 110
    assert metadata["seed"] == DRAFT_REVIEW_SEED
    assert metadata["type_quota"] == 8
    assert metadata["pass_quota"] == 20
    assert metadata["boundary_quota"] == 10
    assert metadata["literal_packet_rows"] == 110
    assert "UNRESOLVED" in metadata["final_n"]
    assert len(metadata["pass_task_ids"]) == 20
    assert len(metadata["boundary_task_ids"]) == 10
    assert all(len(ids) == 8 for ids in metadata["selected_task_ids_by_type"].values())


def test_write_sample_artifacts_are_deterministic_and_reviewer_sheet_is_blind(packet):
    root = packet["root"]
    rows = _linkage_rows(packet["linkage"])
    assert len(rows) == 110
    assert len({row["review_id"] for row in rows}) == 110
    assert sum(row["source"] == "boundary" for row in rows) == 10
    blank_text = packet["blank"].read_text()
    assert blank_text.splitlines()[0] == ",".join(SHEET_HEADER)
    assert str(DRAFT_REVIEW_SEED) not in blank_text
    assert "task_id" not in blank_text and "oracle" not in blank_text.lower()
    assert "i9-" not in blank_text and "boundary-" not in blank_text
    manifest = list(csv.DictReader((root / "reviewer" / "page-manifest.csv").open()))
    assert len(manifest) == 110
    for row in manifest:
        data = (root / "reviewer" / row["page_file"]).read_bytes()
        assert hashlib.sha256(data).hexdigest() == row["page_sha256"]
    linkage_text = packet["linkage"].read_text()
    assert linkage_text.splitlines()[0] == ",".join(LINKAGE_HEADER)
    metadata = json.loads((root / "internal" / "sampling-metadata.json").read_text())
    assert metadata["blinding"].startswith("presentation-blinded honor system")
    assert metadata["generation_render"] is False


def test_validate_sheet_accepts_perfect_sheet_and_score_is_perfect(packet, tmp_path):
    sheet, metadata = _perfect_case(packet, tmp_path)
    parsed = validate_sheet(sheet, metadata, packet["linkage"])
    assert len(parsed) == 110
    score = score_sheet(sheet, metadata, packet["linkage"])
    assert score["n_forms"] == 110
    assert score["exact_type_set_agreement"]["value"] == 1.0
    assert score["form_count_vector_agreement"]["value"] == 1.0
    assert score["oracle_positive_cell_count_agreement"]["value"] == 1.0
    assert score["cohens_kappa_form_type_cells"] == 1.0
    assert score["cohens_kappa_form_cluster_bootstrap_95"] == [1.0, 1.0]
    assert score["reviewer_minutes"] == {"total": 165.0, "mean": 1.5, "n_reported": 110}
    assert score["all_pass_floor_exact_type_set"]["k"] == sum(
        row["oracle_verdict"] == "PASS" for row in _linkage_rows(packet["linkage"]))
    assert not any(any(v for k, v in type_counts.items() if k.endswith("positive") or k.endswith("mismatch"))
                   for type_counts in score["per_type_disagreements"].values())


def test_all_pass_floor_is_reviewer_pass_share_not_oracle_pass_share(packet, tmp_path):
    buf = io.StringIO(newline="")
    writer = csv.DictWriter(buf, fieldnames=SHEET_HEADER, lineterminator="\n")
    writer.writeheader()
    for source in _linkage_rows(packet["linkage"]):
        row = {key: "" for key in SHEET_HEADER}
        row["review_id"] = source["review_id"]
        row["verdict"] = "PASS"
        row["minutes"] = "1"
        for t in TYPE_NAMES:
            row[f"{t}_count"] = "0"
        writer.writerow(row)
    sheet, metadata = _write_case(packet, buf.getvalue().encode(), tmp_path, "all-pass")
    score = score_sheet(sheet, metadata, packet["linkage"])
    oracle_passes = sum(row["oracle_verdict"] == "PASS" for row in _linkage_rows(packet["linkage"]))
    assert score["exact_type_set_agreement"]["k"] == oracle_passes
    assert score["exact_type_set_agreement"]["value"] < 1.0
    assert score["all_pass_floor_exact_type_set"]["k"] == 110
    assert score["all_pass_floor_exact_type_set"]["value"] == 1.0


def test_score_optional_second_reviewer_kappa(packet, tmp_path):
    first, first_meta = _perfect_case(packet, tmp_path, "first")
    second, second_meta = _write_case(packet, _perfect_sheet_bytes(packet["linkage"]), tmp_path, "second",
                                      {"reviewer_index": "2"})
    score = score_sheet(first, first_meta, packet["linkage"], second, second_meta)
    assert score["second_reviewer_cohens_kappa_form_type_cells"] == 1.0


def _mutated_csv_rows(data: bytes):
    rows = list(csv.reader(io.StringIO(data.decode(), newline="")))
    return rows[0], rows[1:]


def _write_rows(header, rows) -> bytes:
    buf = io.StringIO(newline="")
    writer = csv.writer(buf, lineterminator="\n")
    writer.writerow(header)
    writer.writerows(rows)
    return buf.getvalue().encode()


def test_validate_sheet_rejects_blank_unknown_duplicate_missing_bad_and_extra(packet, tmp_path):
    perfect = _perfect_sheet_bytes(packet["linkage"])
    blank_sheet, blank_meta = _write_case(packet, packet["blank"].read_bytes(), tmp_path, "blank")
    with pytest.raises(ValueError, match="blank sheet"):
        validate_sheet(blank_sheet, blank_meta, packet["linkage"])

    header, rows = _mutated_csv_rows(perfect)
    cases = {}
    unknown = [row[:] for row in rows]
    unknown[0][0] = "R9999"
    cases["unknown review_id"] = (unknown, "unknown")
    duplicate = [row[:] for row in rows]
    duplicate[1][0] = duplicate[0][0]
    cases["duplicate"] = (duplicate, "duplicate")
    missing = rows[1:]
    cases["missing"] = (missing, "missing")
    bad_verdict = [row[:] for row in rows]
    bad_verdict[0][1] = "MAYBE"
    cases["bad verdict"] = (bad_verdict, "PASS or FLAG")
    bad_class = [row[:] for row in rows]
    for row in bad_class:
        if row[1] == "FLAG":
            for count_index in range(3, len(header), 2):
                if int(row[count_index]):
                    row[count_index + 1] = "severe"
                    break
            break
    cases["bad class"] = (bad_class, "technical, substantive, or uncertain")
    for name, (case_rows, message) in cases.items():
        data = _write_rows(header, case_rows)
        sheet, metadata = _write_case(packet, data, tmp_path, name.replace(" ", "-"))
        with pytest.raises(ValueError, match=message):
            validate_sheet(sheet, metadata, packet["linkage"])

    extra_header = list(header) + ["notes"]
    extra_rows = [row + ["free text"] for row in rows]
    data = _write_rows(extra_header, extra_rows)
    sheet, metadata = _write_case(packet, data, tmp_path, "extra")
    with pytest.raises(ValueError, match="header must be exactly"):
        validate_sheet(sheet, metadata, packet["linkage"])


def test_validate_sheet_rejects_pass_count_inconsistency_email_and_bad_metadata(packet, tmp_path):
    perfect = _perfect_sheet_bytes(packet["linkage"])
    header, rows = _mutated_csv_rows(perfect)
    pass_index = next(i for i, row in enumerate(rows) if row[1] == "PASS")
    rows[pass_index][3] = "1"
    rows[pass_index][4] = "technical"
    data = _write_rows(header, rows)
    sheet, metadata = _write_case(packet, data, tmp_path, "pass-count")
    with pytest.raises(ValueError, match="nonzero counts on PASS"):
        validate_sheet(sheet, metadata, packet["linkage"])

    emailed = perfect.replace(b",1.5,", b",reviewer@example.test,", 1)
    sheet, metadata = _write_case(packet, emailed, tmp_path, "email")
    with pytest.raises(ValueError, match="email-shaped"):
        validate_sheet(sheet, metadata, packet["linkage"])

    sheet, metadata = _write_case(packet, perfect, tmp_path, "badqual",
                                  {"qualification_category": "my cousin"})
    with pytest.raises(ValueError, match="uncontrolled qualification"):
        validate_sheet(sheet, metadata, packet["linkage"])
    sheet, metadata = _write_case(packet, perfect, tmp_path, "badhash",
                                  {"returned_sheet_sha256": "0" * 64})
    with pytest.raises(ValueError, match="returned-sheet byte hash"):
        validate_sheet(sheet, metadata, packet["linkage"])


def test_cli_validate_sheet_and_score(packet, tmp_path):
    sheet, metadata = _perfect_case(packet, tmp_path, "cli")
    runner = CliRunner()
    valid = runner.invoke(cli, ["validate-sheet", "--sheet", str(sheet), "--metadata", str(metadata),
                                "--linkage", str(packet["linkage"])])
    assert valid.exit_code == 0, valid.output
    assert json.loads(valid.output)["rows"] == 110
    scored = runner.invoke(cli, ["score", "--sheet", str(sheet), "--metadata", str(metadata),
                                 "--linkage", str(packet["linkage"])])
    assert scored.exit_code == 0, scored.output
    assert json.loads(scored.output)["exact_type_set_agreement"]["value"] == 1.0


def test_statistical_primitives_exact_values():
    assert exact_binomial_ci(5, 10) == [0.187086, 0.812914]
    paired = [([1, 0, 1], [1, 0, 0]), ([0, 0, 1], [0, 0, 1])]
    assert round(cohens_kappa(paired), 6) == 0.666667
