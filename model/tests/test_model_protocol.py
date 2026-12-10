"""Prefreeze protocol scaffold tests."""

import hashlib
import json
import subprocess
from pathlib import Path

import pytest

from habeas_model import model_protocol
from habeas_model.schema import SYSTEM_PROMPT

ROOT = Path(__file__).resolve().parents[2]


def test_scaffold_is_explicitly_unregistered_and_fails_closed():
    assert model_protocol.PROTOCOL_STATUS == "prefreeze_scaffold_not_registered"
    missing = model_protocol.missing_registration_fields()
    assert "protocol_status" in missing
    assert "base_revision" in missing
    assert "adapters" in missing
    with pytest.raises(RuntimeError, match="prefreeze scaffold"):
        model_protocol.require_frozen_protocol()


def test_no_invented_base_revision_or_adapter_hashes():
    assert model_protocol.BASE_REVISION is None
    assert model_protocol.ADAPTERS == {}
    assert model_protocol.DECISION_ENTRY is None


def test_exported_prompt_manifest_hashes_match_exact_files():
    manifest_path = ROOT / "results" / "model" / "prompts" / "manifest.json"
    manifest = json.loads(manifest_path.read_text())
    assert manifest["status"].endswith("not a model outcome")
    rows = {row["name"]: row for row in manifest["prompts"]}
    assert set(rows) == {"train", "published"}
    for name in ("train", "published"):
        data = (ROOT / "results" / "model" / "prompts" / f"{name}.txt").read_bytes()
        assert rows[name]["sha256"] == hashlib.sha256(data).hexdigest()
        assert rows[name]["sha256"] == model_protocol.PROMPTS[name]
        assert len(rows[name]["source_commit"]) == 40


def test_exported_prompts_are_distinct_historical_texts():
    train = (ROOT / "results" / "model" / "prompts" / "train.txt").read_text()
    published = (ROOT / "results" / "model" / "prompts" / "published.txt").read_text()
    assert train != published
    assert "type must be exactly one of" not in train
    assert "type must be exactly one of" in published
    assert train != SYSTEM_PROMPT


def test_registered_constants_are_in_the_decision_entry():
    if model_protocol.DECISION_ENTRY is None:
        assert model_protocol.PROTOCOL_STATUS != "registered"
        return
    text = (ROOT / "docs" / "DECISIONS.md").read_text()
    for value in (model_protocol.BASE_MODEL, model_protocol.BASE_REVISION,
                  *model_protocol.PROMPTS.values(), *model_protocol.ADAPTERS.values()):
        if value is not None:
            assert str(value) in text


def test_records_postdate_the_protocol_tag():
    tags = subprocess.run(["git", "tag", "--list", model_protocol.FREEZE_TAG],
                          cwd=ROOT, capture_output=True, text=True).stdout.strip()
    if not tags:
        pytest.skip("model-eval-protocol tag does not exist in this prefreeze checkout")
    first = subprocess.run(
        ["git", "log", "--diff-filter=A", "--format=%H", "--", "results/model/sft-final"],
        cwd=ROOT, capture_output=True, text=True).stdout.splitlines()
    if not first:
        pytest.skip("no committed results/model prediction records exist")
    ordering = subprocess.run(["git", "merge-base", "--is-ancestor", model_protocol.FREEZE_TAG, first[-1]],
                              cwd=ROOT)
    assert ordering.returncode == 0
