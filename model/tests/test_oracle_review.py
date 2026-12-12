"""Tests for the deterministic pre-practitioner oracle-review instrument."""
from __future__ import annotations

import csv
import hashlib
import io
import json
import os
import random
import shutil
import subprocess
from collections import Counter
from pathlib import Path

import pytest
from click.testing import CliRunner
from habeas_forge.generate import render_form
from habeas_forge.schema import Task
from habeas_forge.score import exact_binomial_ci
from habeas_forge.second_checker import check_rows
from habeas_forge.verify import verify

import habeas_model.oracle_review as oracle_review
import habeas_model.oracle_review_packet as oracle_review_packet
from habeas_model.i9_image import render as render_i9_page
from habeas_model.oracle_review import (
    LINKAGE_HEADER,
    METADATA_HEADER,
    REVIEW_SEED,
    SHEET_HEADER,
    TOTAL_N,
    TYPE_NAMES,
    boundary_forms,
    cli,
    score_sheet,
    select_sample,
    validate_sheet,
    verify_packet,
    write_sample,
)
from habeas_model.oracle_review_score import cohens_kappa

ROOT = Path(__file__).resolve().parents[2]


@pytest.fixture
def tmp_path(tmp_path_factory):
    """Use a canonical no-symlink temp root for custody-sensitive paths.

    macOS exposes pytest's temporary directories through symlinked system
    aliases such as ``/var``. The instrument intentionally rejects symlinked
    parent components, so tests that need valid inputs must pass the resolved
    path rather than weakening that production boundary.
    """
    return Path(os.path.realpath(tmp_path_factory.mktemp("oracle-case")))


def _sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


@pytest.fixture(scope="session")
def packet(tmp_path_factory):
    root = Path(os.path.realpath(tmp_path_factory.mktemp("oracle-review-packet")))
    out = root / "packet"
    metadata = write_sample(out)
    return {"root": out, "metadata": metadata,
            "linkage": out / "internal" / "oracle-linkage.csv",
            "blank": out / "reviewer" / "review-sheet.blank.csv"}


def _linkage_rows(path: Path) -> list[dict[str, str]]:
    return list(csv.DictReader(path.open()))


def _perfect_sheet_rows(linkage: Path) -> list[dict[str, str]]:
    rows = []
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
        rows.append(row)
    return rows


def _sheet_bytes(rows: list[dict[str, str]]) -> bytes:
    buf = io.StringIO(newline="")
    writer = csv.DictWriter(buf, fieldnames=SHEET_HEADER, lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return buf.getvalue().encode()


def _perfect_sheet_bytes(linkage: Path) -> bytes:
    return _sheet_bytes(_perfect_sheet_rows(linkage))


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


def _write_committed_case(packet, sheet_data: bytes, tmp_path: Path, name: str,
                          metadata_changes: dict[str, str] | None = None):
    """Write a schema fixture into a temporary local git HEAD for custody tests."""
    sheet, metadata = _write_case(packet, sheet_data, tmp_path, name, metadata_changes)
    repo = tmp_path / f"{name}-git"
    repo.mkdir()
    committed_sheet = repo / sheet.name
    committed_metadata = repo / metadata.name
    shutil.copyfile(sheet, committed_sheet)
    shutil.copyfile(metadata, committed_metadata)
    for command in (["git", "init", "-q"], ["git", "add", committed_sheet.name, committed_metadata.name],
                    ["git", "-c", "user.name=habeas-test", "-c", "user.email=habeas-test.invalid", "-c", "commit.gpgsign=false", "commit", "-qm", "fixture"]):
        subprocess.run(command, cwd=repo, check=True, capture_output=True)
    return committed_sheet, committed_metadata


def _perfect_committed_case(packet, tmp_path: Path, name: str = "perfect"):
    return _write_committed_case(packet, _perfect_sheet_bytes(packet["linkage"]), tmp_path, name)


def test_review_seed_is_derived_disjoint_and_unused_elsewhere():
    assert REVIEW_SEED == int(hashlib.sha256(b"habeas-oracle-review/seed/v2").hexdigest()[:8], 16)
    assert REVIEW_SEED not in {777, 1009, 3101, 3102, 3103, 4409, 751169001}
    proc = subprocess.run(["git", "grep", "-nw", str(REVIEW_SEED)], cwd=ROOT,
                          text=True, capture_output=True, check=False)
    paths = {line.split(":", 1)[0] for line in proc.stdout.splitlines()}
    assert paths == {"model/src/habeas_model/oracle_review_packet.py", "docs/DECISIONS.md"}
    assert proc.returncode in {0, 1}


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


def test_select_sample_exact_counts_exclusions_and_pool_order():
    selected, metadata = select_sample()
    assert len(selected) == TOTAL_N == 110
    assert metadata["seed"] == REVIEW_SEED
    assert metadata["counts"] == {"generated_type_rows": 80, "generated_pass_rows": 20,
                                  "boundary_rows": 10, "total_rows": 110}
    assert metadata["type_quota"] == 8
    assert metadata["pass_quota"] == 20
    assert metadata["boundary_quota"] == 10
    assert len(metadata["pass_task_ids"]) == 20
    assert len(metadata["boundary_task_ids"]) == 10
    assert all(len(ids) == 8 for ids in metadata["selected_task_ids_by_type"].values())
    generated = [t.task_id for t in selected[:100]]
    assert len(generated) == len(set(generated))
    assert not set(generated) & set(metadata["boundary_task_ids"])
    assert "already consumed" in metadata["exclusions"]["type_rows"]
    with pytest.raises(ValueError, match="non-governed samples"):
        select_sample(seed=REVIEW_SEED + 1)


def test_write_sample_artifacts_are_canonical_hash_bound_and_blank(packet):
    root = packet["root"]
    rows = _linkage_rows(packet["linkage"])
    assert len(rows) == TOTAL_N
    assert [row["review_id"] for row in rows] == [f"R{i:04d}" for i in range(1, TOTAL_N + 1)]
    assert len({row["review_id"] for row in rows}) == TOTAL_N
    assert sum(row["source"] == "boundary" for row in rows) == 10
    blank_rows = list(csv.DictReader(packet["blank"].open()))
    assert len(blank_rows) == TOTAL_N
    assert all(all(row[key] == "" for key in SHEET_HEADER if key != "review_id") for row in blank_rows)
    blank_text = packet["blank"].read_text()
    assert blank_text.splitlines()[0] == ",".join(SHEET_HEADER)
    assert str(REVIEW_SEED) not in blank_text
    assert "task_id" not in blank_text and "oracle" not in blank_text.lower()
    pages_doc = json.loads((root / "reviewer" / "pages.json").read_text())
    assert pages_doc["schema"] == "habeas.oracle-review-pages/v2"
    assert pages_doc["packet_family"] == "oracle_review_packet/v2"
    assert pages_doc["renderer"] == "habeas_model.i9_image.render(task)"
    assert len(pages_doc["rows"]) == TOTAL_N
    for row in pages_doc["rows"]:
        data = (root / "reviewer" / row["page_file"]).read_bytes()
        assert hashlib.sha256(data).hexdigest() == row["page_sha256"]
    linkage_text = packet["linkage"].read_text()
    assert linkage_text.splitlines()[0] == ",".join(LINKAGE_HEADER)
    internal = root / "internal"
    input_manifest = json.loads((internal / "input-manifest.json").read_text())
    assert input_manifest["schema"] == "habeas.oracle-review-input/v2"
    assert input_manifest["packet_family"] == "oracle_review_packet/v2"
    assert len(input_manifest["task_row_sha256"]) == TOTAL_N
    assert len({row["task_id"] for row in input_manifest["task_row_sha256"]}) == TOTAL_N
    packet_manifest = json.loads((internal / "packet-manifest.json").read_text())
    assert packet_manifest["schema"] == "habeas.oracle-review-packet-manifest/v2"
    assert packet_manifest["packet_family"] == "oracle_review_packet/v2"
    assert len(packet_manifest["files"]) == 117  # every file except the self-referential manifest
    assert _sha((internal / "packet-manifest.json").read_bytes()) == packet["metadata"]["packet_manifest_sha256"]


def test_pages_are_i9_layout_renderings_not_structured_field_dumps(packet):
    root = packet["root"]
    tasks = {task.task_id: task for task in
             (Task.model_validate_json(line) for line in (root / "internal" / "sample.tasks.jsonl").read_text().splitlines())}
    generated_row = next(row for row in _linkage_rows(packet["linkage"]) if row["source"] == "generated")
    task = tasks[generated_row["task_id"]]
    page = (root / "reviewer" / "pages" / f"{generated_row['review_id']}.png").read_bytes()
    assert page == render_i9_page(task)
    dump_rng = random.Random(int(task.signature[:16], 16))
    assert page != render_form(task.form, 0.0, dump_rng)
    assert int.from_bytes(page[16:20], "big") == 1275
    assert int.from_bytes(page[20:24], "big") == 1650


def test_reviewer_surface_has_no_oracle_answers_or_field_dump_terms(packet):
    root = packet["root"]
    reviewer_text = ""
    for rel in ("README.txt", "pages.json", "review-sheet.blank.csv"):
        reviewer_text += (root / "reviewer" / rel).read_text(errors="ignore")
    forbidden = ("task_id", "form_sha256", "oracle_verdict", "oracle_types", "Habeasation",
                 "Complete:", "Reverified:", str(REVIEW_SEED))
    for term in forbidden:
        assert term not in reviewer_text
    assert "honor-system" in (ROOT / "docs" / "ORACLE-REVIEW.md").read_text()


def test_v1_family_and_wrong_seed_are_not_valid_v2_inputs(packet, tmp_path):
    assert oracle_review_packet.PACKET_FAMILY == "oracle_review_packet/v2"
    assert oracle_review_packet.SEED_SELECTION_TEXT == "habeas-oracle-review/seed/v2"
    assert not hasattr(oracle_review_packet, "DRAFT_REVIEW_SEED")
    input_manifest = (packet["root"] / "internal" / "input-manifest.json").read_text()
    sampling = (packet["root"] / "internal" / "sampling-metadata.json").read_text()
    assert "habeas.oracle-review-input/v1" not in input_manifest
    assert "habeas-oracle-review/seed/v1" not in sampling
    with pytest.raises(ValueError, match="non-governed samples"):
        select_sample(seed=REVIEW_SEED + 1)

    copied = tmp_path / "wrong-version-packet"
    shutil.copytree(packet["root"], copied)
    manifest = copied / "internal" / "input-manifest.json"
    manifest.write_text(manifest.read_text().replace("oracle_review_packet/v2", "oracle_review_packet/v1", 1))
    sheet, metadata = _perfect_case(packet, tmp_path, "wrong-version")
    with pytest.raises(ValueError, match="byte mismatch|file-set mismatch"):
        validate_sheet(sheet, metadata, copied / "internal" / "oracle-linkage.csv")


def test_validate_sheet_rejects_noncanonical_quote_all_and_malformed_csv(packet, tmp_path):
    perfect = _perfect_sheet_bytes(packet["linkage"])
    header, rows = _mutated_csv_rows(perfect)
    buf = io.StringIO(newline="")
    writer = csv.writer(buf, lineterminator="\n", quoting=csv.QUOTE_ALL)
    writer.writerow(header)
    writer.writerows(rows)
    sheet, metadata = _write_case(packet, buf.getvalue().encode(), tmp_path, "quote-all")
    with pytest.raises(ValueError, match="noncanonical CSV bytes"):
        validate_sheet(sheet, metadata, packet["linkage"])

    malformed = perfect.replace(b"R0001,", b"\"R0001,", 1)
    sheet, metadata = _write_case(packet, malformed, tmp_path, "unterminated-quote")
    with pytest.raises(ValueError, match="malformed CSV|noncanonical CSV bytes|header must be exactly"):
        validate_sheet(sheet, metadata, packet["linkage"])


def test_verify_packet_exactly_regenerates_input_bytes(packet):
    result = verify_packet(packet["root"])
    assert result["rows"] == TOTAL_N
    assert result["files"] == 118
    assert result["packet_manifest_sha256"] == packet["metadata"]["packet_manifest_sha256"]
    assert "not reviewer evidence" in result["status"]


def test_validate_sheet_accepts_perfect_sheet_and_score_is_perfect(packet, tmp_path):
    sheet, metadata = _perfect_committed_case(packet, tmp_path)
    parsed = validate_sheet(sheet, metadata, packet["linkage"])
    assert len(parsed) == TOTAL_N
    score = score_sheet(sheet, metadata, packet["linkage"])
    assert score["schema"] == "habeas.oracle-review-score/v2"
    assert score["n_forms"] == TOTAL_N
    assert score["exact_type_set_agreement"]["value"] == 1.0
    assert score["form_count_vector_agreement"]["value"] == 1.0
    assert score["oracle_positive_cell_count_agreement"]["value"] == 1.0
    assert score["cohens_kappa_form_type_cells"] == 1.0
    assert score["cohens_kappa_form_cluster_bootstrap_95"] == [1.0, 1.0]
    assert score["reviewer_minutes"] == {"total": 165.0, "mean": 1.5, "median": 1.5, "q1": 1.5,
                                         "q3": 1.5, "iqr": 0.0, "n_reported": TOTAL_N}
    assert score["reviewer"] == {"reviewer_index": 1, "qualification_category": "attorney",
                                 "relationship_to_owner_category": "independent"}
    assert score["disagreements"] == []
    assert score["sheet_sha256"] == _sha(sheet.read_bytes())
    assert score["all_pass_floor_exact_type_set"]["k"] == sum(
        row["oracle_verdict"] == "PASS" for row in _linkage_rows(packet["linkage"]))
    assert not any(any(v for k, v in type_counts.items() if k.endswith("positive") or k.endswith("mismatch"))
                   for type_counts in score["per_type_disagreements"].values())


def test_validate_sheet_rejects_uncommitted_sheet_or_metadata(packet, tmp_path):
    sheet, metadata = _perfect_case(packet, tmp_path, "uncommitted")
    with pytest.raises(ValueError, match="not committed unchanged"):
        validate_sheet(sheet, metadata, packet["linkage"])


def test_returned_sheet_row_order_does_not_change_score(packet, tmp_path):
    rows = list(reversed(_perfect_sheet_rows(packet["linkage"])))
    sheet, metadata = _write_committed_case(packet, _sheet_bytes(rows), tmp_path, "reversed")
    score = score_sheet(sheet, metadata, packet["linkage"])
    assert score["exact_type_set_agreement"]["value"] == 1.0


def test_all_pass_floor_is_reviewer_pass_share_not_oracle_pass_share(packet, tmp_path):
    rows = []
    for source in _linkage_rows(packet["linkage"]):
        row = {key: "" for key in SHEET_HEADER}
        row["review_id"] = source["review_id"]
        row["verdict"] = "PASS"
        row["minutes"] = "1"
        for t in TYPE_NAMES:
            row[f"{t}_count"] = "0"
        rows.append(row)
    sheet, metadata = _write_committed_case(packet, _sheet_bytes(rows), tmp_path, "all-pass")
    score = score_sheet(sheet, metadata, packet["linkage"])
    oracle_passes = sum(row["oracle_verdict"] == "PASS" for row in _linkage_rows(packet["linkage"]))
    assert score["exact_type_set_agreement"]["k"] == oracle_passes
    assert score["exact_type_set_agreement"]["value"] < 1.0
    assert score["all_pass_floor_exact_type_set"]["k"] == TOTAL_N
    assert score["all_pass_floor_exact_type_set"]["value"] == 1.0
    assert score["disagreements"]


def test_score_optional_second_reviewer_kappa(packet, tmp_path):
    first, first_meta = _perfect_committed_case(packet, tmp_path, "first")
    second, second_meta = _write_committed_case(packet, _perfect_sheet_bytes(packet["linkage"]), tmp_path, "second",
                                                {"reviewer_index": "2"})
    score = score_sheet(first, first_meta, packet["linkage"], second, second_meta)
    assert score["second_reviewer_cohens_kappa_form_type_cells"] == 1.0
    assert score["second_reviewer"]["reviewer_index"] == 2
    assert score["second_sheet_sha256"] == _sha(second.read_bytes())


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
    cases["missing"] = (rows[1:], "missing")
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

    data = _write_rows(list(header) + ["notes"], [row + ["free text"] for row in rows])
    sheet, metadata = _write_case(packet, data, tmp_path, "extra")
    with pytest.raises(ValueError, match="header must be exactly"):
        validate_sheet(sheet, metadata, packet["linkage"])


def test_validate_sheet_rejects_absent_symlinked_noncanonical_and_control_fields(packet, tmp_path):
    perfect = _perfect_sheet_bytes(packet["linkage"])
    sheet, metadata = _perfect_case(packet, tmp_path, "control")
    missing = tmp_path / "does-not-exist.csv"
    with pytest.raises(ValueError, match="absent file"):
        validate_sheet(missing, metadata, packet["linkage"])
    link = tmp_path / "linked-sheet.csv"
    link.symlink_to(sheet)
    with pytest.raises(ValueError, match="symlinked"):
        validate_sheet(link, metadata, packet["linkage"])
    crlf = perfect.replace(b"\n", b"\r\n")
    sheet, bad_meta = _write_case(packet, crlf, tmp_path, "crlf")
    with pytest.raises(ValueError, match="carriage-return"):
        validate_sheet(sheet, bad_meta, packet["linkage"])
    no_lf = perfect[:-1]
    sheet, bad_meta = _write_case(packet, no_lf, tmp_path, "no-lf")
    with pytest.raises(ValueError, match="terminal LF"):
        validate_sheet(sheet, bad_meta, packet["linkage"])
    hidden = perfect.replace(b",1.5,", b",1\x1f.5,", 1)
    sheet, bad_meta = _write_case(packet, hidden, tmp_path, "control-char")
    with pytest.raises(ValueError, match="hidden control|nonnegative number"):
        validate_sheet(sheet, bad_meta, packet["linkage"])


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


def test_packet_custody_rejects_tampered_and_extra_inputs(packet, tmp_path):
    sheet, metadata = _perfect_case(packet, tmp_path, "custody")
    copied = tmp_path / "copied-packet"
    shutil.copytree(packet["root"], copied)
    linkage = copied / "internal" / "oracle-linkage.csv"
    linkage.write_bytes(linkage.read_bytes().replace(b"R0001", b"R9999", 1))
    with pytest.raises(ValueError, match="packet custody|byte mismatch"):
        validate_sheet(sheet, metadata, linkage)

    copied2 = tmp_path / "copied-packet-extra"
    shutil.copytree(packet["root"], copied2)
    (copied2 / "internal" / "hidden.json").write_text("{}\n")
    with pytest.raises(ValueError, match="file-set mismatch"):
        validate_sheet(sheet, metadata, copied2 / "internal" / "oracle-linkage.csv")

    copied3 = tmp_path / "copied-packet-hardlink"
    shutil.copytree(packet["root"], copied3)
    victim = copied3 / "internal" / "sample.tasks.jsonl"
    original = victim.read_bytes()
    victim.unlink()
    link_source = tmp_path / "hardlink-source"
    link_source.write_bytes(original)
    os.link(link_source, victim)
    with pytest.raises(ValueError, match="hardlinked input"):
        validate_sheet(sheet, metadata, copied3 / "internal" / "oracle-linkage.csv")

    copied4 = tmp_path / "copied-packet-wrong-seed"
    shutil.copytree(packet["root"], copied4)
    sampling = copied4 / "internal" / "sampling-metadata.json"
    sampling.write_text(sampling.read_text().replace(str(REVIEW_SEED), str(REVIEW_SEED + 1), 1))
    with pytest.raises(ValueError, match="byte mismatch|file-set mismatch"):
        validate_sheet(sheet, metadata, copied4 / "internal" / "oracle-linkage.csv")


def test_oracle_source_change_fails_closed(packet, tmp_path, monkeypatch):
    sheet, metadata = _perfect_committed_case(packet, tmp_path, "oracle-change")
    monkeypatch.setattr(oracle_review, "_current_verify_sha256", lambda: "0" * 64)
    with pytest.raises(ValueError, match="oracle source changed"):
        validate_sheet(sheet, metadata, packet["linkage"])


def test_reviewer_output_has_no_name_or_identity_field(packet, tmp_path):
    sheet, metadata = _perfect_committed_case(packet, tmp_path, "identity")
    score = score_sheet(sheet, metadata, packet["linkage"])
    assert set(score["reviewer"]) == {"reviewer_index", "qualification_category", "relationship_to_owner_category"}
    assert not any(key in {"name", "email", "employer", "signature"} for key in score)
    assert not any(key in {"name", "email", "employer", "signature"} for key in score["reviewer"])


def test_no_practitioner_outcome_or_agreement_claim_exists():
    assert not (ROOT / "results" / "oracle-review.json").exists()
    assert not (ROOT / "results" / "oracle-review").exists()
    readme = (ROOT / "README.md").read_text()
    assert "The oracle agrees with an employment lawyer, or with real Form I-9 packets" in readme
    assert "**not tested**" in readme
    docs = (ROOT / "docs" / "ORACLE-REVIEW.md").read_text()
    assert "no practitioner-review result exists" in docs
    assert "Issue #14 Part B\nremains open" in docs


def test_cli_sample_validate_verify_and_score(packet, tmp_path):
    sheet, metadata = _perfect_committed_case(packet, tmp_path, "cli")
    runner = CliRunner()
    valid = runner.invoke(cli, ["validate-sheet", "--sheet", str(sheet), "--metadata", str(metadata),
                                "--linkage", str(packet["linkage"])])
    assert valid.exit_code == 0, valid.output
    assert json.loads(valid.output)["rows"] == TOTAL_N
    verified = runner.invoke(cli, ["verify-packet", "--packet", str(packet["root"])])
    assert verified.exit_code == 0, verified.output
    assert json.loads(verified.output)["rows"] == TOTAL_N
    scored = runner.invoke(cli, ["score", "--sheet", str(sheet), "--metadata", str(metadata),
                                 "--linkage", str(packet["linkage"])])
    assert scored.exit_code == 0, scored.output
    assert json.loads(scored.output)["exact_type_set_agreement"]["value"] == 1.0


def test_statistical_primitives_exact_values():
    assert exact_binomial_ci(5, 10) == [0.187086, 0.812914]
    paired = [([1, 0, 1], [1, 0, 0]), ([0, 0, 1], [0, 0, 1])]
    assert round(cohens_kappa(paired), 6) == 0.666667
