"""Prefreeze admission tests for the planned head-to-head machinery.

All records are synthetic schema fixtures. They exercise admission arithmetic
only and are not model measurements.
"""

from __future__ import annotations

import hashlib
import json
import os
from unittest.mock import patch

import pytest
from click.testing import CliRunner
from habeas_forge.cli import make_tasks
from habeas_forge.schema import task_dump_legacy_json

from habeas_model.api_provider import OpenAICompatibleProvider
from habeas_model.head_to_head import (
    GOVERNED_METRIC,
    GOVERNED_SCORER,
    GOVERNED_SCORER_SHA256,
    GOVERNED_SCORER_VERSION,
    H2H_INPUT_SCHEMA,
    build_h2h_artifact,
    canonical_json_sha256,
    derive_h2h_data,
    h2h_record_errors,
    run,
    validate_h2h_input,
)


def sha(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def prov(kind="local_open", trigger=None, role="model_inference"):
    return {"recorded_by": "fixture-recorder", "evidence_role": role,
            "measurement_bundle_sha256": sha("bundle"), "custody_sha256": sha("custody"),
            "entry_date": "2026-12-12", "provider_kind": kind, "frontier_trigger": trigger}


def correctness_evidence(items=("i1", "i2"), oracle_hashes=None):
    oracle_hashes = oracle_hashes or {item: sha("oracle:" + item) for item in items}
    return {
        item: {"raw_completion_sha256": sha("raw:" + item),
               "oracle_label_sha256": oracle_hashes[item],
               "scorer": GOVERNED_SCORER, "scorer_version": GOVERNED_SCORER_VERSION,
               "scorer_sha256": GOVERNED_SCORER_SHA256, "metric": GOVERNED_METRIC,
               "capture_event": "completed", "measurement_bundle_sha256": sha("bundle")}
        for item in items
    }


def record(arm="base", correct=None, prompt="system", hashes=None, provenance=None,
           items=("i1", "i2"), oracle_hashes=None):
    correct = {"i1": True, "i2": False} if correct is None and items == ("i1", "i2") else (correct or {i: False for i in items})
    hashes = {"i1": sha("input:i1"), "i2": sha("input:i2")} if hashes is None and items == ("i1", "i2") else (hashes or {i: sha("input:" + i) for i in items})
    return {"schema": "habeas.h2h-arm-record/v2", "arm": arm, "dataset": "golden",
            "model": "fixture-model", "revision": "fixture-revision",
            "system_prompt": prompt, "prompt_sha256": sha("prompt"),
            "input_hashes": hashes, "correct": correct,
            "correctness_evidence": correctness_evidence(items, oracle_hashes),
            "provenance": provenance or prov()}


def pin(kind="local_open"):
    return {"model": "fixture-model", "revision": "fixture-revision",
            "prompt_sha256": sha("prompt"), "system_prompt_sha256": sha("system"),
            "provider_kind": kind}


def input_obj(records=None, provider_kinds=None):
    provider_kinds = provider_kinds or {}
    registered = {arm: pin(provider_kinds.get(arm, "local_open")) for arm in ("base", "sft", "frontier")}
    return {"schema": H2H_INPUT_SCHEMA, "entry_date": "2026-12-12",
            "datasets": {"golden": {"items": ["i1", "i2"],
                                    "input_hashes": {"i1": sha("input:i1"), "i2": sha("input:i2")},
                                    "system_prompt": "system", "channel": "text",
                                    "input_format": "habeas-task-jsonl/v1"}},
            "arms": ["base", "sft", "frontier"],
            "registered": registered,
            "registered_sha256": canonical_json_sha256(registered),
            "records": {"base": {"golden": record("base")}, **(records or {})}}


def derived_data(floors=False):
    bit = bool(floors)
    return {"golden": {
        "input_hashes": {"i1": sha("input:i1"), "i2": sha("input:i2")},
        "oracle_label_hashes": {"i1": sha("oracle:i1"), "i2": sha("oracle:i2")},
        "tasks_sha256": sha("synthetic-canonical-tasks"),
        "floor_correct": {name: {"i1": bit, "i2": bit}
                          for name in ("pass_always", "flag_every_type", "prompt_text_to_oracle")}}}


def governed(obj):
    return frozenset({obj["registered_sha256"]})


def governed_patch(obj):
    return patch("habeas_model.head_to_head.GOVERNED_H2H_PIN_SHA256S", governed(obj))


def derived_patch(obj):
    return patch("habeas_model.head_to_head.derive_h2h_datasets", return_value=obj)


def valid(obj, **kwargs):
    derived = kwargs.pop("derived", derived_data())
    with governed_patch(obj), derived_patch(derived):
        return validate_h2h_input(obj, data_dir="synthetic-canonical-data")


def record_errors(row, **kwargs):
    return h2h_record_errors(row, dataset="golden", item_ids=["i1", "i2"],
                             input_hashes={"i1": sha("input:i1"), "i2": sha("input:i2")},
                             system_prompt="system", provider_kind=kwargs.pop("provider_kind", "local_open"),
                             oracle_label_hashes=kwargs.pop("oracle_label_hashes", {"i1": sha("oracle:i1"), "i2": sha("oracle:i2")}),
                             **kwargs)


def authorization():
    doc = [{"url": "https://example.invalid/doc", "accessed": "2026-12-12"}]
    return {"schema": "habeas.frontier-api-authorization/v1",
            "owner_approval": "owner decision record fixture",
            "budget": "budget approval fixture", "credential_custody": "credential custody fixture",
            "price_pages": list(doc), "image_input_docs": list(doc)}


def test_valid_input_builds_explicit_rows_and_derived_floors_beside_every_table():
    sft = record("sft", correct={"i1": True, "i2": True})
    obj = input_obj({"sft": {"golden": sft}})
    with governed_patch(obj), derived_patch(derived_data(floors=False)):
        artifact = build_h2h_artifact(obj, data_dir="synthetic-canonical-data")
    assert artifact["arms"]["frontier"]["status"] == "not run"
    assert not any(k in artifact["arms"]["frontier"] for k in ("rate", "exact", "difference"))
    table = artifact["tables"]["golden"]
    assert table["floors_reported_beside_table"] == ["pass_always", "flag_every_type", "prompt_text_to_oracle"]
    assert table["floor_rows"]["pass_always"]["n"] == 2
    assert table["floor_rows"]["pass_always"]["exact_rate"] == 0.0
    assert table["canonical_tasks_sha256"] == sha("synthetic-canonical-tasks")
    assert table["floor_rows"]["flag_every_type"]["clopper_pearson_ci95"][1] > 0
    assert table["comparisons"][0]["status"] == "not run"
    measured = [c for c in table["comparisons"] if c.get("status") == "measured"]
    assert len(measured) == 1 and measured[0]["paired"]["mcnemar_c"] == 1


def test_missing_incomplete_extra_and_reordered_grids_are_inadmissible():
    base = record()
    missing = dict(base, correct={"i1": True})
    errors = record_errors(missing)
    assert any("correctness grid" in e for e in errors)
    extra = dict(base, correct={**base["correct"], "extra": True})
    errors = record_errors(extra)
    assert any("extra rows" in e for e in errors)
    bad_hash = dict(base, input_hashes={**base["input_hashes"], "i1": sha("wrong")})
    errors = record_errors(bad_hash)
    assert any("input hash mismatch" in e for e in errors)
    reordered = dict(base, correct={"i2": base["correct"]["i2"], "i1": base["correct"]["i1"]})
    errors = record_errors(reordered)
    assert any("reordered" in e for e in errors)


def test_model_prompt_input_provenance_and_schema_are_strict():
    for mutate, needle in (
            (lambda r: r.update(system_prompt="other"), "system_prompt differs"),
            (lambda r: r.update(prompt_sha256="x"), "prompt_sha256"),
            (lambda r: r.update(revision=""), "revision"),
            (lambda r: r.update(schema="other"), "schema"),
            (lambda r: r.update(unknown=True), "keys differ")):
        row = record()
        mutate(row)
        errors = record_errors(row)
        assert any(needle in e for e in errors), (needle, errors)
    fixture = record(provenance=prov(role="fixture"))
    errors = record_errors(fixture)
    assert any("not real model-inference" in e for e in errors)


def test_scorer_less_booleans_and_incomplete_correctness_evidence_fail_closed():
    row = record()
    del row["correctness_evidence"]
    assert any("correctness_evidence" in e for e in record_errors(row))
    row = record()
    row["correctness_evidence"]["i1"] = {"raw_completion_sha256": sha("raw:i1")}
    errors = record_errors(row)
    assert any("scorer" in e or "keys differ" in e for e in errors)
    row = record()
    row["correctness_evidence"]["i1"]["scorer_sha256"] = sha("other-scorer")
    assert any("scorer hash" in e for e in record_errors(row))
    row = record()
    row["correctness_evidence"]["i1"]["oracle_label_sha256"] = sha("wrong-oracle")
    assert any("oracle-label digest mismatch" in e for e in record_errors(row))
    row = record()
    row["correctness_evidence"]["i1"]["capture_event"] = "empty_capture"
    assert any("empty capture" in e for e in record_errors(row))


def test_frontier_rows_require_governed_kind_and_real_trigger_evidence():
    frontier = record("frontier", provenance=prov("frontier_api", None))
    errors = record_errors(frontier, provider_kind="frontier_api")
    assert any("authorization evidence is absent" in e for e in errors)
    frontier = record("frontier", provenance=prov("frontier_api", authorization()))
    assert record_errors(frontier, provider_kind="frontier_api") == []
    renamed = record("frontier", provenance=prov("local_open", None))
    errors = record_errors(renamed, provider_kind="frontier_api")
    assert any("provider kind does not match the governed pin" in e for e in errors)
    errors = record_errors(renamed, provider_kind="local_open")
    assert any("frontier-named arm cannot be admitted under a non-frontier provider kind" in e for e in errors)
    unknown = record("frontier", provenance=prov("local", None))
    errors = record_errors(unknown, provider_kind="local")
    assert any("outside the closed governed vocabulary" in e for e in errors)
    obj = input_obj()
    with governed_patch(obj), derived_patch(derived_data()):
        artifact = build_h2h_artifact(obj, data_dir="synthetic-canonical-data")
    assert artifact["arms"]["frontier"]["status"] == "not run"


def test_undeclared_records_dataset_mismatch_and_self_certified_pins_fail_closed():
    obj = input_obj()
    obj["records"]["undeclared"] = {"golden": record("undeclared")}
    with pytest.raises(ValueError, match="undeclared arms"):
        valid(obj)
    obj = input_obj({"sft": {"unknown": record("sft")}})
    with pytest.raises(ValueError, match="undeclared dataset"):
        valid(obj)
    obj = input_obj()
    with derived_patch(derived_data()), pytest.raises(ValueError, match="not governed|self-certification"):
        validate_h2h_input(obj, data_dir="synthetic-canonical-data")
    obj = input_obj()
    obj["registered_sha256"] = sha("self-certified")
    with pytest.raises(ValueError, match="digest"):
        valid(obj)


def test_registered_model_revision_prompt_system_and_provider_pins_are_exact():
    obj = input_obj({"sft": {"golden": record("sft", correct={"i1": True, "i2": True})}})
    valid(obj)
    for key, value in (("model", "substituted"), ("revision", "other"), ("prompt_sha256", sha("other"))):
        bad_obj = input_obj({"sft": {"golden": record("sft", correct={"i1": True, "i2": True})}})
        bad_obj["records"]["sft"]["golden"][key] = value
        with pytest.raises(ValueError, match="registered pin"):
            valid(bad_obj)
    missing_pin = input_obj()
    del missing_pin["registered"]["frontier"]
    missing_pin["registered_sha256"] = canonical_json_sha256(missing_pin["registered"])
    with pytest.raises(ValueError, match="registered model pins"):
        valid(missing_pin)


def test_floor_bits_are_not_input_and_derived_oracle_input_mismatch_fails_closed():
    obj = input_obj()
    spec = dict(obj["datasets"]["golden"])
    spec["floor_correct"] = {"pass_always": {"i1": True, "i2": True}}
    obj["datasets"]["golden"] = spec
    with pytest.raises(ValueError, match="dataset keys differ"):
        valid(obj)
    obj = input_obj()
    bad_derived = derived_data()
    bad_derived["golden"]["input_hashes"]["i1"] = sha("substituted-input")
    with pytest.raises(ValueError, match="deterministic canonical derivation"):
        valid(obj, derived=bad_derived)
    bad_derived = derived_data()
    bad_derived["golden"]["oracle_label_hashes"]["i1"] = sha("substituted-oracle")
    with pytest.raises(ValueError, match="oracle-label digest mismatch"):
        valid(obj, derived=bad_derived)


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


def write_canonical_data(tmp_path):
    ts = make_tasks(3102, 2, False, "v2", verify_fn=None)
    data = tmp_path / "data"
    data.mkdir()
    with open(data / "golden.jsonl", "w", encoding="utf-8") as f:
        for task in ts:
            f.write(task_dump_legacy_json(task) + "\n")
    return ts, data, derive_h2h_data(str(data), "golden")


def canonical_input_obj(ts, derived):
    items = [t.task_id for t in ts]
    oracle_hashes = derived["oracle_label_hashes"]
    registered = {arm: pin("local_open") for arm in ("base", "sft", "frontier")}
    base = record("base", items=items, hashes=derived["input_hashes"], oracle_hashes=oracle_hashes)
    return {"schema": H2H_INPUT_SCHEMA, "entry_date": "2026-12-12",
            "datasets": {"golden": {"items": items, "input_hashes": derived["input_hashes"],
                                    "system_prompt": "system", "channel": "text",
                                    "input_format": "habeas-task-jsonl/v1"}},
            "arms": ["base", "sft", "frontier"], "registered": registered,
            "registered_sha256": canonical_json_sha256(registered),
            "records": {"base": {"golden": base}}}


def test_cli_absent_artifact_or_input_fails_closed_without_fabrication(tmp_path):
    missing_check = tmp_path / "head-to-head.json"
    result = CliRunner().invoke(run, ["--data", str(tmp_path), "--input", str(tmp_path / "input.json"), "--check", str(missing_check)])
    assert result.exit_code != 0
    assert "NOT_RUN" in result.output and "no outcome is fabricated" in result.output
    assert not missing_check.exists()


def test_cli_data_is_required_and_functionally_derives_floors(tmp_path, monkeypatch):
    ts, data, derived = write_canonical_data(tmp_path)
    obj = canonical_input_obj(ts, derived)
    input_path = tmp_path / "input.json"
    input_path.write_text(json.dumps(obj))
    result = CliRunner().invoke(run, ["--input", str(input_path)])
    assert result.exit_code != 0  # click required-option failure; no silent discard

    monkeypatch.setattr("habeas_model.head_to_head.GOVERNED_H2H_PIN_SHA256S", frozenset({obj["registered_sha256"]}))
    check = tmp_path / "artifact.json"
    result = CliRunner().invoke(run, ["--data", str(data), "--input", str(input_path), "--out", str(check)])
    assert result.exit_code == 0, result.output
    artifact = json.loads(check.read_text())
    assert artifact["tables"]["golden"]["floor_rows"]["pass_always"]["n"] == 2
    assert artifact["tables"]["golden"]["canonical_tasks_sha256"] == derived["tasks_sha256"]
    result = CliRunner().invoke(run, ["--data", str(data), "--input", str(input_path), "--check", str(check)])
    assert result.exit_code == 0, result.output

    # Mutating canonical data changes derivation, so the old declared input is refused.
    with open(data / "golden.jsonl", "a", encoding="utf-8") as f:
        f.write(task_dump_legacy_json(ts[0]) + "\n")
    result = CliRunner().invoke(run, ["--data", str(data), "--input", str(input_path), "--out", str(tmp_path / "other.json")])
    assert result.exit_code != 0
    assert "duplicated" in result.output or "does not exactly match" in result.output

    link = tmp_path / "linked-data"
    link.symlink_to(data, target_is_directory=True)
    result = CliRunner().invoke(run, ["--data", str(link), "--input", str(input_path), "--out", str(check)])
    assert result.exit_code != 0 and "symlinked" in result.output
    hard = tmp_path / "hard-data"
    hard.mkdir()
    os.link(data / "golden.jsonl", hard / "golden.jsonl")
    result = CliRunner().invoke(run, ["--data", str(hard), "--input", str(input_path), "--out", str(check)])
    assert result.exit_code != 0 and ("hardlinked" in result.output or "symlinked" in result.output)
