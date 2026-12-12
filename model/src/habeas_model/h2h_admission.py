"""Fail-closed admission validation for the planned head-to-head.

The validators bind schemas, governed pins, scorer/oracle/completion evidence,
and derived canonical data. They do not execute or prove external inference.
"""
from __future__ import annotations

import hashlib
from collections.abc import Mapping
from typing import Any

from .head_to_head import (
    FLOOR_ARMS,
    GOVERNED_METRIC,
    GOVERNED_SCORER,
    GOVERNED_SCORER_SHA256,
    GOVERNED_SCORER_VERSION,
    H2H_CORRECTNESS_KEYS,
    H2H_INPUT_SCHEMA,
    H2H_PIN_KEYS,
    H2H_PROVENANCE_KEYS,
    H2H_RECORD_KEYS,
    H2H_RECORD_SCHEMA,
    PROVIDER_KINDS,
    _entry_date,
    _sha,
    canonical_json_sha256,
)

EMPTY_COMPLETION_SHA256 = "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"



def h2h_record_errors(record: Mapping[str, Any], *, dataset: str, item_ids: list[str],
                      input_hashes: Mapping[str, str], system_prompt: str | None = None,
                      image_input: bool = False, provider_kind: str | None = None,
                      oracle_label_hashes: Mapping[str, str] | None = None) -> list[str]:
    """Strict admission errors for one recorded arm. Missing evidence is a
    failure of admission, never a zero outcome."""
    errors: list[str] = []
    if not isinstance(record, Mapping):
        return ["record is not an object"]
    if set(record) != H2H_RECORD_KEYS:
        errors.append("record keys differ from the exact schema")
    if record.get("schema") != H2H_RECORD_SCHEMA:
        errors.append("record schema is wrong")
    if record.get("dataset") != dataset:
        errors.append("record dataset does not match the table grid")
    if not record.get("arm") or not isinstance(record.get("arm"), str):
        errors.append("record arm is empty")
    for key in ("model", "revision"):
        if not isinstance(record.get(key), str) or not record[key]:
            errors.append(f"record {key} is empty")
    if not isinstance(record.get("system_prompt"), str) or not record["system_prompt"]:
        errors.append("record system_prompt is empty")
    elif system_prompt is not None and record["system_prompt"] != system_prompt:
        errors.append("record system_prompt differs from the registered table prompt")
    if not _sha(record.get("prompt_sha256")):
        errors.append("record prompt_sha256 is absent or malformed")
    ih, correct = record.get("input_hashes"), record.get("correct")
    evidence = record.get("correctness_evidence")
    if not isinstance(ih, Mapping) or not isinstance(correct, Mapping) or not isinstance(evidence, Mapping):
        errors.append("record input_hashes/correct/correctness_evidence are not mappings")
    else:
        want = set(item_ids)
        if set(ih) != want:
            errors.append("input-hash grid is incomplete or has extra rows")
        elif list(ih) != item_ids:
            errors.append("input-hash grid is reordered")
        for label, mapping in (("correctness", correct), ("correctness evidence", evidence)):
            if set(mapping) != want:
                errors.append(f"{label} grid is incomplete or has extra rows")
            elif list(mapping) != item_ids:
                errors.append(f"{label} grid is reordered")
        for item in item_ids:
            if item in ih and ih[item] != input_hashes[item]:
                errors.append(f"input hash mismatch for {item}")
            if item in correct and not isinstance(correct[item], bool):
                errors.append(f"correctness for {item} is not boolean")
            if item in evidence:
                ev = evidence[item]
                if not isinstance(ev, Mapping):
                    errors.append(f"correctness evidence for {item} is not an object")
                    continue
                if set(ev) != H2H_CORRECTNESS_KEYS:
                    errors.append(f"correctness evidence for {item} keys differ from the exact schema")
                for key in ("raw_completion_sha256", "oracle_label_sha256", "scorer_sha256",
                            "measurement_bundle_sha256"):
                    if not _sha(ev.get(key)):
                        errors.append(f"correctness evidence {key} for {item} is absent or malformed")
                if oracle_label_hashes is not None and item in oracle_label_hashes:
                    if ev.get("oracle_label_sha256") != oracle_label_hashes[item]:
                        errors.append(f"oracle-label digest mismatch for {item}")
                if ev.get("scorer") != GOVERNED_SCORER:
                    errors.append(f"correctness evidence scorer for {item} is not the governed scorer")
                if ev.get("scorer_version") != GOVERNED_SCORER_VERSION:
                    errors.append(f"correctness evidence scorer version for {item} is not governed")
                if ev.get("scorer_sha256") != GOVERNED_SCORER_SHA256:
                    errors.append(f"correctness evidence scorer hash for {item} is not governed")
                if ev.get("metric") != GOVERNED_METRIC:
                    errors.append(f"correctness evidence metric for {item} is not governed exactness")
                if ev.get("capture_event") not in ("completed", "empty_capture"):
                    errors.append(f"correctness evidence capture for {item} is not completed captured output")
                elif ev.get("capture_event") == "empty_capture":
                    if correct.get(item) is True:
                        errors.append(f"empty capture for {item} cannot be scored correct")
                    if ev.get("raw_completion_sha256") != EMPTY_COMPLETION_SHA256:
                        errors.append(f"empty capture for {item} does not bind empty raw-completion bytes")
    provenance = record.get("provenance")
    if not isinstance(provenance, Mapping):
        errors.append("record provenance is not an object")
    else:
        if set(provenance) != H2H_PROVENANCE_KEYS:
            errors.append("provenance keys differ from the exact schema")
        if provenance.get("evidence_role") != "model_inference":
            errors.append("record provenance is not real model-inference evidence")
        for key in ("measurement_bundle_sha256", "custody_sha256"):
            if not _sha(provenance.get(key)):
                errors.append(f"provenance {key} is absent or malformed")
        try:
            _entry_date(str(provenance.get("entry_date")))
        except ValueError as exc:
            errors.append(str(exc))
        kind = provenance.get("provider_kind")
        if provider_kind is None:
            errors.append("governed provider kind is absent; provider class cannot be admitted")
        elif kind != provider_kind:
            errors.append("record provider kind does not match the governed pin")
        if kind not in PROVIDER_KINDS:
            errors.append("provider kind is outside the closed governed vocabulary")
        elif "frontier" in str(record.get("arm", "")).lower() and kind != "frontier_api":
            errors.append("frontier-named arm cannot be admitted under a non-frontier provider kind")
        elif kind == "frontier_api":
            from .api_provider import authorization_errors
            trigger = provenance.get("frontier_trigger")
            errors.extend(authorization_errors(trigger, image_input=image_input))
        elif provenance.get("frontier_trigger") is not None:
            errors.append("non-frontier record cannot carry frontier trigger evidence")
        if isinstance(evidence, Mapping):
            for item in item_ids:
                ev = evidence.get(item)
                if isinstance(ev, Mapping) and _sha(ev.get("measurement_bundle_sha256")):
                    if ev.get("measurement_bundle_sha256") != provenance.get("measurement_bundle_sha256"):
                        errors.append(f"correctness measurement bundle for {item} does not match provenance")
    return errors


def require_h2h_record(record: Mapping[str, Any], *, dataset: str, item_ids: list[str],
                       input_hashes: Mapping[str, str], system_prompt: str | None = None,
                       image_input: bool = False, provider_kind: str | None = None,
                       oracle_label_hashes: Mapping[str, str] | None = None) -> None:
    errors = h2h_record_errors(record, dataset=dataset, item_ids=item_ids,
                               input_hashes=input_hashes, system_prompt=system_prompt,
                               image_input=image_input, provider_kind=provider_kind,
                               oracle_label_hashes=oracle_label_hashes)
    if errors:
        raise ValueError("; ".join(errors))


def _validate_floor_shape(dataset: str, items: list[str], floors: Mapping[str, Any]) -> None:
    if not isinstance(floors, Mapping) or set(floors) != set(FLOOR_ARMS):
        raise ValueError(f"{dataset}: derived floor correctness does not exactly cover the registered trivial floors")
    for floor, bits in floors.items():
        if not isinstance(bits, Mapping) or set(bits) != set(items):
            raise ValueError(f"{dataset}: derived floor {floor} grid is incomplete or has extra rows")
        if list(bits) != items:
            raise ValueError(f"{dataset}: derived floor {floor} grid is reordered")
        if any(not isinstance(bits[i], bool) for i in items):
            raise ValueError(f"{dataset}: derived floor {floor} correctness is not boolean")


def _validate_h2h_input(obj: Mapping[str, Any], *,
                        derived_data: Mapping[str, Mapping[str, Any]] | None = None) -> dict[str, Any]:
    """Validate an offline input bundle against governed pins and derived data.

    ``derived_data`` is not caller-supplied floor evidence in production use:
    the CLI computes it from canonical task JSONL before calling this function.
    The test seam exists so pure arithmetic tests can use synthetic governed
    digests without network, models, or measurement.
    """
    if not isinstance(obj, Mapping) or obj.get("schema") != H2H_INPUT_SCHEMA:
        raise ValueError("head-to-head input schema is wrong")
    if set(obj) != {"schema", "entry_date", "datasets", "arms", "registered", "registered_sha256", "records"}:
        raise ValueError("head-to-head input keys differ from the exact schema")
    _entry_date(obj["entry_date"])
    datasets, records = obj["datasets"], obj["records"]
    arms = obj["arms"]
    if not isinstance(datasets, Mapping) or not datasets:
        raise ValueError("input has no datasets")
    if not isinstance(arms, list) or not arms or len(set(arms)) != len(arms):
        raise ValueError("declared arms are empty or duplicated")
    if not isinstance(records, Mapping):
        raise ValueError("input records are not a mapping")
    registered = obj["registered"]
    if not isinstance(registered, Mapping) or set(registered) != set(arms):
        raise ValueError("registered model pins do not exactly cover the declared arms")
    pin_digest = canonical_json_sha256(registered)
    if not _sha(obj.get("registered_sha256")) or obj["registered_sha256"] != pin_digest:
        raise ValueError("registered pin artifact digest is absent or does not match canonical pin bytes")
    # Governance is module-controlled, never caller-controlled. Tests may patch
    # the governed constant; passing a digest alongside input cannot admit it.
    from . import head_to_head as h2h
    allowed = h2h.GOVERNED_H2H_PIN_SHA256S
    if pin_digest not in allowed:
        raise ValueError("registered pin artifact digest is not governed; input self-certification is inadmissible")
    if derived_data is None:
        raise ValueError("canonical derived input/floor/oracle data is absent")
    for arm, pin in registered.items():
        if not isinstance(pin, Mapping) or set(pin) != H2H_PIN_KEYS:
            raise ValueError(f"{arm}: registered pin keys differ from the exact schema")
        for key in ("model", "revision"):
            if not isinstance(pin[key], str) or not pin[key]:
                raise ValueError(f"{arm}: registered {key} is empty")
        for key in ("prompt_sha256", "system_prompt_sha256"):
            if not _sha(pin[key]):
                raise ValueError(f"{arm}: registered {key} is malformed")
        if pin["provider_kind"] not in PROVIDER_KINDS:
            raise ValueError(f"{arm}: registered provider kind is outside the closed vocabulary")
    extra_records = set(records) - set(arms)
    if extra_records:
        raise ValueError("records exist for undeclared arms: " + ", ".join(sorted(extra_records)))
    derived_specs: dict[str, dict[str, Any]] = {}
    for dataset, spec in datasets.items():
        if not isinstance(spec, Mapping) or set(spec) != {"items", "input_hashes", "system_prompt", "channel", "input_format"}:
            raise ValueError(f"{dataset}: dataset keys differ from the exact schema")
        if spec.get("input_format") != "habeas-task-jsonl/v1":
            raise ValueError(f"{dataset}: canonical input format is not governed task JSONL")
        items, hashes = spec["items"], spec["input_hashes"]
        if not isinstance(items, list) or not items or len(set(items)) != len(items):
            raise ValueError(f"{dataset}: item grid is empty or duplicated")
        if not isinstance(hashes, Mapping) or set(hashes) != set(items):
            raise ValueError(f"{dataset}: canonical input hashes do not exactly cover the grid")
        if list(hashes) != items:
            raise ValueError(f"{dataset}: canonical input hashes are reordered")
        if any(not _sha(hashes[i]) for i in items):
            raise ValueError(f"{dataset}: canonical input hash is malformed")
        derived = derived_data.get(dataset)
        if not isinstance(derived, Mapping):
            raise ValueError(f"{dataset}: canonical derived data is absent")
        for key in ("input_hashes", "floor_correct", "oracle_label_hashes", "tasks_sha256"):
            if key not in derived:
                raise ValueError(f"{dataset}: derived {key} is absent")
        if dict(derived["input_hashes"]) != dict(hashes):
            raise ValueError(f"{dataset}: input hashes do not match deterministic canonical derivation")
        if not _sha(derived["tasks_sha256"]):
            raise ValueError(f"{dataset}: canonical input data digest is absent or malformed")
        _validate_floor_shape(dataset, items, derived["floor_correct"])
        oracle_hashes = derived["oracle_label_hashes"]
        if not isinstance(oracle_hashes, Mapping) or set(oracle_hashes) != set(items) or list(oracle_hashes) != items:
            raise ValueError(f"{dataset}: derived oracle-label hashes are incomplete or reordered")
        if any(not _sha(oracle_hashes[i]) for i in items):
            raise ValueError(f"{dataset}: derived oracle-label hash is malformed")
        if not isinstance(spec["system_prompt"], str) or not spec["system_prompt"]:
            raise ValueError(f"{dataset}: system prompt is empty")
        if spec["channel"] not in ("text", "image"):
            raise ValueError(f"{dataset}: channel outside text/image")
        derived_specs[dataset] = dict(derived)
    for arm in arms:
        pin = registered[arm]
        for dataset, spec in datasets.items():
            if pin["system_prompt_sha256"] != hashlib.sha256(spec["system_prompt"].encode()).hexdigest():
                raise ValueError(f"{arm}: governed system-prompt pin does not match {dataset}")
        arm_records = records.get(arm, {})
        if arm_records is None:
            continue
        if not isinstance(arm_records, Mapping):
            raise ValueError(f"{arm}: records are not a mapping")
        for dataset, record in arm_records.items():
            if dataset not in datasets:
                raise ValueError(f"{arm}: record names undeclared dataset {dataset}")
            spec = datasets[dataset]
            for key in ("model", "revision", "prompt_sha256"):
                if record.get(key) != pin[key]:
                    raise ValueError(f"{arm}: record {key} does not exactly match the registered pin")
            require_h2h_record(record, dataset=dataset, item_ids=spec["items"],
                               input_hashes=spec["input_hashes"], system_prompt=spec["system_prompt"],
                               image_input=spec["channel"] == "image",
                               provider_kind=pin["provider_kind"],
                               oracle_label_hashes=derived_specs[dataset]["oracle_label_hashes"])
    valid = dict(obj)
    valid["datasets"] = {
        dataset: dict(spec, floor_correct=derived_specs[dataset]["floor_correct"],
                        canonical_tasks_sha256=derived_specs[dataset]["tasks_sha256"])
        for dataset, spec in datasets.items()
    }
    return valid

