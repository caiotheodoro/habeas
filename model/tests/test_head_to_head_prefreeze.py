"""Prefreeze admission tests for the planned head-to-head machinery."""

from __future__ import annotations

import hashlib
import json

import pytest
from click.testing import CliRunner

from habeas_model.api_provider import OpenAICompatibleProvider
from habeas_model.head_to_head import (
    H2H_INPUT_SCHEMA,
    build_h2h_artifact,
    h2h_record_errors,
    run,
    validate_h2h_input,
)


def sha(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def prov(kind="local", trigger=None, role="model_inference"):
    return {"recorded_by": "fixture-recorder", "evidence_role": role,
            "measurement_bundle_sha256": sha("bundle"), "custody_sha256": sha("custody"),
            "entry_date": "2026-12-12", "provider_kind": kind, "frontier_trigger": trigger}


def record(arm="base", correct=None, prompt="system", hashes=None, provenance=None):
    correct = {"i1": True, "i2": False} if correct is None else correct
    hashes = {"i1": sha("input:i1"), "i2": sha("input:i2")} if hashes is None else hashes
    return {"schema": "habeas.h2h-arm-record/v1", "arm": arm, "dataset": "golden",
            "model": "fixture-model", "revision": "fixture-revision",
            "system_prompt": prompt, "prompt_sha256": sha("prompt"),
            "input_hashes": hashes, "correct": correct,
            "provenance": provenance or prov()}


def input_obj(records=None):
    return {"schema": H2H_INPUT_SCHEMA, "entry_date": "2026-12-12",
            "datasets": {"golden": {"items": ["i1", "i2"],
                                    "input_hashes": {"i1": sha("input:i1"), "i2": sha("input:i2")},
                                    "system_prompt": "system", "channel": "text",
                                    "floor_correct": {name: {"i1": False, "i2": False}
                                                       for name in ("pass_always", "flag_every_type", "prompt_text_to_oracle")}}},
            "arms": ["base", "sft", "frontier"],
            "registered": {arm: {"model": "fixture-model", "revision": "fixture-revision",
                                  "prompt_sha256": sha("prompt")}
                            for arm in ("base", "sft", "frontier")},
            "records": {"base": {"golden": record("base")}, **(records or {})}}


def authorization():
    doc = [{"url": "https://example.invalid/doc", "accessed": "2026-12-12"}]
    return {"schema": "habeas.frontier-api-authorization/v1",
            "owner_approval": "owner decision record fixture",
            "budget": "budget approval fixture", "credential_custody": "credential custody fixture",
            "price_pages": list(doc), "image_input_docs": list(doc)}


def test_valid_input_builds_explicit_rows_and_floors_beside_every_table():
    sft = record("sft", correct={"i1": True, "i2": True})
    obj = input_obj({"sft": {"golden": sft}})
    artifact = build_h2h_artifact(obj)
    assert artifact["arms"]["frontier"]["status"] == "not run"
    assert not any(k in artifact["arms"]["frontier"] for k in ("rate", "exact", "difference"))
    table = artifact["tables"]["golden"]
    assert table["floors_reported_beside_table"] == ["pass_always", "flag_every_type", "prompt_text_to_oracle"]
    assert table["floor_rows"]["pass_always"]["n"] == 2
    assert table["floor_rows"]["flag_every_type"]["clopper_pearson_ci95"][1] > 0
    assert table["comparisons"][0]["status"] == "not run"
    measured = [c for c in table["comparisons"] if c.get("status") == "measured"]
    assert len(measured) == 1 and measured[0]["paired"]["mcnemar_c"] == 1


def test_missing_incomplete_extra_and_reordered_grids_are_inadmissible():
    spec = input_obj()["datasets"]["golden"]
    base = record()
    missing = dict(base, correct={"i1": True})
    errors = h2h_record_errors(missing, dataset="golden", item_ids=spec["items"],
                               input_hashes=spec["input_hashes"], system_prompt="system")
    assert any("correctness grid" in e for e in errors)
    extra = dict(base, correct={**base["correct"], "extra": True})
    errors = h2h_record_errors(extra, dataset="golden", item_ids=spec["items"],
                               input_hashes=spec["input_hashes"], system_prompt="system")
    assert any("extra rows" in e for e in errors)
    bad_hash = dict(base, input_hashes={**base["input_hashes"], "i1": sha("wrong")})
    errors = h2h_record_errors(bad_hash, dataset="golden", item_ids=spec["items"],
                               input_hashes=spec["input_hashes"], system_prompt="system")
    assert any("input hash mismatch" in e for e in errors)
    reordered = dict(base, correct={"i2": base["correct"]["i2"], "i1": base["correct"]["i1"]})
    errors = h2h_record_errors(reordered, dataset="golden", item_ids=spec["items"],
                               input_hashes=spec["input_hashes"], system_prompt="system")
    assert any("reordered" in e for e in errors)


def test_model_prompt_input_provenance_and_schema_are_strict():
    spec = input_obj()["datasets"]["golden"]
    for mutate, needle in (
            (lambda r: r.update(system_prompt="other"), "system_prompt differs"),
            (lambda r: r.update(prompt_sha256="x"), "prompt_sha256"),
            (lambda r: r.update(revision=""), "revision"),
            (lambda r: r.update(schema="other"), "schema"),
            (lambda r: r.update(unknown=True), "keys differ")):
        row = record()
        mutate(row)
        errors = h2h_record_errors(row, dataset="golden", item_ids=spec["items"],
                                   input_hashes=spec["input_hashes"], system_prompt="system")
        assert any(needle in e for e in errors), (needle, errors)
    fixture = record(provenance=prov(role="fixture"))
    errors = h2h_record_errors(fixture, dataset="golden", item_ids=spec["items"],
                               input_hashes=spec["input_hashes"], system_prompt="system")
    assert any("not real model-inference" in e for e in errors)


def test_frontier_rows_require_real_trigger_evidence_and_never_default_to_zero():
    spec = input_obj()["datasets"]["golden"]
    frontier = record("frontier", provenance=prov("frontier_api", None))
    errors = h2h_record_errors(frontier, dataset="golden", item_ids=spec["items"],
                               input_hashes=spec["input_hashes"], system_prompt="system")
    assert any("authorization evidence is absent" in e for e in errors)
    frontier = record("frontier", provenance=prov("frontier_api", authorization()))
    assert h2h_record_errors(frontier, dataset="golden", item_ids=spec["items"],
                             input_hashes=spec["input_hashes"], system_prompt="system") == []
    obj = input_obj()
    artifact = build_h2h_artifact(obj)
    assert artifact["arms"]["frontier"]["status"] == "not run"


def test_undeclared_records_and_dataset_mismatch_fail_closed():
    obj = input_obj()
    obj["records"]["undeclared"] = {"golden": record("undeclared")}
    with pytest.raises(ValueError, match="undeclared arms"):
        validate_h2h_input(obj)
    obj = input_obj({"sft": {"unknown": record("sft")}})
    with pytest.raises(ValueError, match="undeclared dataset"):
        validate_h2h_input(obj)


def test_api_provider_is_interface_only_and_never_executes():
    with pytest.raises(RuntimeError, match="authorization evidence is absent"):
        OpenAICompatibleProvider(model="fixture-frontier")
    provider = OpenAICompatibleProvider(model="fixture-frontier", authorization=authorization())
    with pytest.raises(RuntimeError, match="no network client|no network"):
        provider.generate("prompt")
    bad_endpoint = dict(authorization())
    with pytest.raises(RuntimeError, match="endpoint"):
        OpenAICompatibleProvider(model="fixture-frontier", authorization=bad_endpoint,
                                 endpoint="http://insecure.invalid")


def test_registered_model_revision_and_prompt_pins_are_exact():
    obj = input_obj({"sft": {"golden": record("sft", correct={"i1": True, "i2": True})}})
    validate_h2h_input(obj)
    for key, value in (("model", "substituted"), ("revision", "other"), ("prompt_sha256", sha("other"))):
        bad_obj = input_obj({"sft": {"golden": record("sft", correct={"i1": True, "i2": True})}})
        bad_obj["records"]["sft"]["golden"][key] = value
        with pytest.raises(ValueError, match="registered pin"):
            validate_h2h_input(bad_obj)
    missing_pin = input_obj()
    del missing_pin["registered"]["frontier"]
    with pytest.raises(ValueError, match="registered model pins"):
        validate_h2h_input(missing_pin)


def test_cli_absent_artifact_or_input_fails_closed_without_fabrication(tmp_path):
    missing_check = tmp_path / "head-to-head.json"
    result = CliRunner().invoke(run, ["--input", str(tmp_path / "input.json"), "--check", str(missing_check)])
    assert result.exit_code != 0
    assert "NOT_RUN" in result.output and "no outcome is fabricated" in result.output
    assert not missing_check.exists()

    input_path = tmp_path / "input.json"
    input_path.write_text(json.dumps(input_obj()))
    check = tmp_path / "artifact.json"
    result = CliRunner().invoke(run, ["--input", str(input_path), "--out", str(check)])
    assert result.exit_code == 0, result.output
    assert check.exists()
    result = CliRunner().invoke(run, ["--input", str(input_path), "--check", str(check)])
    assert result.exit_code == 0, result.output
