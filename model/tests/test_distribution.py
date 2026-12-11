"""Local distribution-preparation provenance, refusal and privacy tests."""

from __future__ import annotations

import hashlib
import importlib.util
import json
import random
import re
import sys
from pathlib import Path

import pytest
from habeas_forge import generate

ROOT = Path(__file__).resolve().parents[2]
SCRIPT = ROOT / "scripts/export_hf_dataset.py"
spec = importlib.util.spec_from_file_location("export_hf_dataset", SCRIPT)
exporter = importlib.util.module_from_spec(spec)
assert spec.loader is not None
sys.modules[spec.name] = exporter
spec.loader.exec_module(exporter)


def _task(seed: int = 7):
    return generate.task(random.Random(seed), seed=seed, n_violations=1)


def test_export_row_carries_both_labels_and_no_funsd_or_layoutlm_fields():
    task = _task()
    row = exporter.row_for_task(task, "golden", "fixed", b"png")
    assert row["task_id"] == task.task_id
    assert json.loads(row["expected_legacy"])["verdict"] == task.expected.verdict
    assert json.loads(row["expected_corrected"])["verdict"]
    assert row["page_sha256"] == hashlib.sha256(b"png").hexdigest()
    assert "image_form_sha256" not in row
    assert not any("prediction" in key or "layoutlm" in key or "funsd" in key for key in row)
    assert set(exporter.FORBIDDEN_MARKERS) == {"funsd", "layoutlm"}


def test_jsonl_export_shards_are_deterministic(tmp_path):
    rows = [exporter.row_for_task(_task(i), "golden", "fixed", f"png-{i}".encode()) for i in range(3)]
    first = exporter.write_shards(rows, "golden", tmp_path / "one", "jsonl", rows_per_shard=2)
    second = exporter.write_shards(rows, "golden", tmp_path / "two", "jsonl", rows_per_shard=2)
    assert [x["sha256"] for x in first] == [x["sha256"] for x in second]
    assert len(first) == 2
    payload = (tmp_path / "one" / first[0]["file"]).read_text()
    assert "page_b64" in payload and "task_id" in payload


def test_export_is_deterministic(tmp_path):
    """Two exports of golden have equal shard sha256s when committed input data exist."""
    if not (ROOT / "forge/data/golden.jsonl").exists():
        pytest.skip("forge/data is absent on this fresh clone")
    one = exporter.build_export(ROOT, tmp_path / "one", fmt="jsonl", rows_per_shard=500, only_splits={"golden"})
    two = exporter.build_export(ROOT, tmp_path / "two", fmt="jsonl", rows_per_shard=500, only_splits={"golden"})
    digest_one = [s["sha256"] for s in one["splits"]["golden"]["shards"]]
    digest_two = [s["sha256"] for s in two["splits"]["golden"]["shards"]]
    assert digest_one == digest_two


def test_forbidden_marker_is_a_refusal_not_a_filter(tmp_path):
    with pytest.raises(exporter.ExportRefusal, match="forbidden funsd"):
        exporter.refuse_forbidden_text("derived from funsd", "test")
    with pytest.raises(exporter.ExportRefusal, match="forbidden layoutlm"):
        exporter.refuse_forbidden_text("LayoutLMv3 prediction", "test")
    row = exporter.row_for_task(_task(12), "golden", "fixed", b"png")
    with pytest.raises(exporter.ExportRefusal):
        exporter.write_shards([], "golden", tmp_path, "jsonl", 10)
    assert row["task_id"]


def test_data_manifest_mismatch_or_absence_refuses_export(tmp_path):
    root = tmp_path / "repo"
    data = root / "forge/data"
    data.mkdir(parents=True)
    (root / "results").mkdir()
    source = data / "golden.jsonl"
    source.write_text("{}\n")
    manifest = {"files": {"golden.jsonl": {"sha256": "0" * 64}}}
    (root / "results/data-manifest.json").write_text(json.dumps(manifest))
    with pytest.raises(exporter.ExportRefusal, match="differs"):
        exporter.validate_data_manifest(root, [source])
    source.unlink()
    with pytest.raises(exporter.ExportRefusal, match="absent"):
        exporter.validate_data_manifest(root, [source])


def test_i9_page_manifest_mismatch_refuses_export(tmp_path, monkeypatch):
    task = _task(19)
    monkeypatch.setattr(exporter, "render_i9_page", lambda t: b"page")
    pages = tmp_path / "pages.json"
    pages.write_text(json.dumps({"pages": {task.task_id: "0" * 64}}))
    with pytest.raises(exporter.ExportRefusal, match="does not re-render"):
        exporter.validate_i9_pages([task], pages)
    pages.write_text(json.dumps({"pages": {task.task_id: hashlib.sha256(b"page").hexdigest()}}))
    assert exporter.validate_i9_pages([task], pages) == {"task_pages_verified": 1}


def test_output_dir_refuses_unrelated_files_and_reuses_only_export_names(tmp_path):
    out = tmp_path / "out"
    out.mkdir()
    keep = out / "important.json"
    keep.write_text("{}")
    with pytest.raises(exporter.ExportRefusal, match="non-export"):
        exporter.prepare_output_dir(out)
    assert keep.exists()
    keep.unlink()
    (out / "golden-00000-of-00001.jsonl").write_text("old")
    (out / "export-manifest.json").write_text("old")
    exporter.prepare_output_dir(out)
    assert list(out.iterdir()) == []


def test_dataset_card_states_synthetic_verify_labels_and_not_legal_advice():
    text = (ROOT / "docs/hf/dataset-card.md").read_text()
    for required in (
        "synthetic, generated by this repository's code",
        "The labels are `verify()`'s reading",
        "not legal advice",
        "not for compliance decisions",
        "Seed 777 is a development set",
        "Seed 1009 is spent",
        "No FUNSD-derived row and no LayoutLMv3 prediction",
        "Apache-2.0",
        "not publication",
    ):
        assert required in text
    assert "hub revision" not in text.lower()
    assert not re.search(r"doi\s*[:=]\s*[\w./-]+", text, flags=re.IGNORECASE)
    assert "doi.org/" not in text.lower()


def test_writeup_is_evidence_only_and_makes_no_publication_claim():
    text = (ROOT / "docs/WRITEUP.md").read_text()
    for evidence in ("results/floors-golden-seed777.json", "results/funsd-kv-study.json",
                     "results/funsd-kv2-study.json", "results/i9-image-study.json",
                     "results/i9-image-corrected-analysis.json"):
        assert evidence in text
    assert "not published" in text
    assert re.search(r"No adapter, weights, model repository,\s+or upload is claimed", text)
    banned = ["Zenodo DOI:", "doi.org/", "huggingface.co/", "is live", "published on"]
    assert not any(x in text for x in banned)


def test_notice_lists_the_non_commercial_records():
    text = (ROOT / "NOTICE").read_text()
    assert "FUNSD" in text and "non-commercial research and educational use" in text
    assert "LayoutLMv3-FUNSD" in text and "CC BY-NC-SA 4.0" in text
    assert "Donut-DocVQA is MIT-licensed" in text
    assert "outside the Apache-2.0 grant" in text
    assert re.search(r"not legal\s+advice", text)


def test_parquet_dependency_is_locked_in_optional_export_extra():
    text = (ROOT / "forge/pyproject.toml").read_text()
    assert 'export = ["pyarrow==25.0.1"]' in text
    lock = (ROOT / "forge/uv.lock").read_text()
    assert 'name = "pyarrow"' in lock and 'version = "25.0.1"' in lock


def test_distribution_files_carry_no_key_shaped_privacy_strings():
    files = [SCRIPT, ROOT / "docs/hf/dataset-card.md", ROOT / "docs/WRITEUP.md", ROOT / "NOTICE"]
    pattern = re.compile(r"(hf_[A-Za-z0-9]{30,}|sk-[A-Za-z0-9]{20,}|AKIA[0-9A-Z]{16}|AIza[0-9A-Za-z_-]{35})")
    for path in files:
        assert not pattern.search(path.read_text()), path


def test_exporter_has_no_network_or_upload_surface():
    text = SCRIPT.read_text()
    assert "huggingface_hub" not in text
    assert "requests" not in text
    assert "upload" not in {x.lower() for x in re.findall(r"def (\w+)", text)}
    assert "--upload" not in text
    assert "not performed; owner action only" in text
