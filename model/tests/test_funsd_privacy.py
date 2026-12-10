"""FUNSD privacy-surface tests.

The contact-shaped fixture values are assembled at runtime from fragments so
this test file does not itself become another repository copy of a contact-
shaped string.
"""

import json
from pathlib import Path

import pytest

from habeas_model import funsd_privacy as FP

ROOT = Path(__file__).resolve().parents[2]
ARTIFACT = ROOT / "results" / "funsd-derived-privacy.json"


def _write_jsonl(path: Path, rows: list[dict]) -> None:
    path.write_text("".join(json.dumps(r, sort_keys=True) + "\n" for r in rows))


def _part(digits: list[int], a: int, b: int) -> str:
    return "".join(str(x) for x in digits[a:b])


def test_phone_shaped_detection_uses_runtime_built_fixtures():
    digits = [5, 5, 5, 0, 1, 3, 0, 1, 9, 9]
    phone = "(" + _part(digits, 0, 3) + ") " + _part(digits, 3, 6) + "-" + _part(digits, 6, 10)
    local = _part(digits, 3, 6) + " " + _part(digits, 6, 10)
    date = "-".join(["2023", "08", "01"])
    contiguous = "".join(str(i % 10) for i in range(10))

    assert FP.contact_classes(phone)["phone_or_fax_like"]
    assert FP.contact_classes(local)["phone_or_fax_like"]
    assert not FP.contact_classes(date)["phone_or_fax_like"]
    long_flags = FP.contact_classes(contiguous)
    assert long_flags["long_digit_sequence"] and not long_flags["phone_or_fax_like"]
    email = "nobody" + "@" + "example" + ".test"
    assert FP.contact_classes(email)["email_like"]


def test_surface_counts_classes_without_retaining_fixture_values(tmp_path):
    digits = [5, 5, 5, 0, 1, 3, 0, 1, 9, 9]
    phone = "(" + _part(digits, 0, 3) + ") " + _part(digits, 3, 6) + "-" + _part(digits, 6, 10)
    results = tmp_path / "results"
    results.mkdir()
    _write_jsonl(results / "funsd-kv-ocr-layout-test.jsonl", [
        {"item_id": "test/form/1", "prediction": phone},
        {"item_id": "test/form/2", "prediction": "ordinary text"},
    ])
    obj = FP.compute(results)
    row = obj["files"][0]["payload_scan"]
    assert row["string_values_scanned"] == 2
    assert row["matches"]["phone_or_fax_like"] == 1
    assert obj["summary"]["class_match_counts"]["phone_or_fax_like"] == 1
    assert phone not in FP.canonical_bytes(results).decode()


def test_surface_is_deterministic_and_added_derived_files_fail_check(tmp_path):
    results = tmp_path / "results"
    results.mkdir()
    _write_jsonl(results / "funsd-kv-ocr-layout-test.jsonl", [
        {"item_id": "test/form/1", "prediction": "alpha"},
    ])
    artifact = tmp_path / "surface.json"
    FP.write_artifact(artifact, results)
    first = artifact.read_bytes()
    assert first == FP.canonical_bytes(results)
    FP.check_artifact(artifact, results)

    _write_jsonl(results / "funsd-kv-smolvlm500m-test.jsonl", [
        {"item_id": "test/form/1", "completion": "beta"},
    ])
    with pytest.raises(SystemExit, match="differs"):
        FP.check_artifact(artifact, results)


def test_committed_surface_is_byte_identical_and_hashes_every_derived_file():
    assert ARTIFACT.exists()
    assert ARTIFACT.read_bytes() == FP.canonical_bytes(ROOT / "results")
    obj = json.loads(ARTIFACT.read_text())
    expected = sorted(p.name for p in (ROOT / "results").glob(FP.GLOB) if p.is_file())
    assert sorted(f["path"].removeprefix("results/") for f in obj["files"]) == expected
    for entry in obj["files"]:
        path = ROOT / entry["path"]
        assert entry["sha256"] == FP.sha256_file(path)
        assert entry["bytes"] == path.stat().st_size
    assert obj["scanner"]["regex_sha256"] == FP.REGEX_SHA256
    assert obj["provenance"]["upstream_sha256"]


def test_committed_surface_does_not_republish_row_payload_strings():
    artifact_text = ARTIFACT.read_text()
    payloads = []
    for path in sorted((ROOT / "results").glob("funsd-kv-*.jsonl")):
        field = "completion" if "smolvlm" in path.name else "prediction"
        for line in path.read_text().splitlines():
            value = json.loads(line).get(field, "")
            if len(value) >= 8:
                payloads.append(value)
            if len(payloads) >= 8:
                break
        if len(payloads) >= 8:
            break
    assert payloads
    assert all(value not in artifact_text for value in payloads)


def test_notice_and_documentation_are_linked_without_contact_examples():
    notice = (ROOT / "results" / "FUNSD-NOTICE.md").read_text()
    docs = (ROOT / "docs" / "FUNSD.md").read_text()
    assert "non-commercial" in notice and "contact-shaped" in notice
    assert "results/funsd-derived-privacy.json" in notice
    assert "results/FUNSD-NOTICE.md" in docs
    assert "contact-shaped" in docs
