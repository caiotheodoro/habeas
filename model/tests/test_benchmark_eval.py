"""Tests for habeas_model.benchmark_eval."""

import hashlib
import json
import random
import re

import pytest
from habeas_forge import generate

import habeas_model.schema as model_schema
from habeas_model.benchmark_eval import _to_forge_verdict, run_eval
from habeas_model.schema import SYSTEM_PROMPT, output_contract_metadata, to_forge_verdict, to_forge_verdict_with_diagnostics


class _EchoOracleProvider:
    """Test double: returns the correct verdict verbatim (scoring sanity
    check), simulating a perfect model."""

    def __init__(self, tasks_by_content):
        self._by_content = tasks_by_content

    def complete(self, system: str, user: str, image_b64: str) -> str:
        return self._by_content[user]


class _UnparseableProvider:
    def complete(self, system: str, user: str, image_b64: str) -> str:
        return "not json at all"


class _NoCallProvider:
    """Counts calls; strict incompatible-checkpoint semantics must not spend them."""

    def __init__(self):
        self.calls = 0

    def complete(self, system: str, user: str, image_b64: str) -> str:
        self.calls += 1
        raise AssertionError("provider must not be called for a checkpointed row")


def test_to_forge_verdict_roundtrip():
    raw = json.dumps({
        "verdict": "FLAG",
        "violations": [{"type": "DOC_EXPIRED", "severity": "HIGH", "field": "x",
                        "observed": "o", "expected": "e", "cfr": "c",
                        "correction": "r"}],
    })
    v = _to_forge_verdict(raw)
    assert v is not None
    assert v.verdict == "FLAG"
    assert v.violations[0].type.value == "DOC_EXPIRED"


def test_to_forge_verdict_unparseable_returns_none():
    assert _to_forge_verdict("garbage") is None


def test_run_eval_perfect_provider_scores_1(tmp_path):
    rng = random.Random(4)
    tasks_path = tmp_path / "tasks.jsonl"
    tasks = [generate.task(rng, seed=4, n_violations=1) for _ in range(3)]
    with open(tasks_path, "w") as f:
        for t in tasks:
            f.write(t.model_dump_json() + "\n")

    from habeas_model.dataset_builder import _user_content, build_record
    by_content = {}
    for t in tasks:
        img = build_record(t)["image_b64"]
        raw = json.dumps({
            "verdict": t.expected.verdict,
            "violations": [
                {"type": v.type.value, "severity": v.severity.value, "field": v.field,
                 "observed": v.observed, "expected": v.expected, "cfr": v.cfr,
                 "correction": v.correction}
                for v in t.expected.violations
            ],
        })
        by_content[_user_content(t, img)] = raw

    out_path = tmp_path / "results.jsonl"
    summary = run_eval(str(tasks_path), _EchoOracleProvider(by_content), str(out_path))
    assert summary["parse_rate"] == 1.0
    assert summary["severity_weighted_recall"] == 1.0
    assert summary["n_tasks"] == 3.0

    # resumability: re-running with the same out_path is a no-op read, not a
    # re-score (checkpoint already has all task_ids)
    lines_before = out_path.read_text().count("\n")
    run_eval(str(tasks_path), _EchoOracleProvider(by_content), str(out_path))
    lines_after = out_path.read_text().count("\n")
    assert lines_before == lines_after


def test_run_eval_unparseable_provider_scores_0_recall(tmp_path):
    rng = random.Random(9)
    tasks_path = tmp_path / "tasks.jsonl"
    with open(tasks_path, "w") as f:
        t = generate.task(rng, seed=9, n_violations=1)
        f.write(t.model_dump_json() + "\n")
    out_path = tmp_path / "results.jsonl"
    summary = run_eval(str(tasks_path), _UnparseableProvider(), str(out_path))
    assert summary["parse_rate"] == 0.0
    # The task has one violation, so there is weight to miss (score.py,
    # 2026-12-02): an unparsed prediction is a miss, under both scorers.
    assert summary["n_violation_tasks"] == 1.0
    assert summary["severity_weighted_recall"] == 0.0
    assert summary["contract"]["severity_weighted_recall"] == 0.0
    assert summary["verdict_accuracy"] == 0.0


def test_render_failure_is_diagnostic_unparsed_and_never_calls_provider(tmp_path, monkeypatch):
    import habeas_model.benchmark_eval as be
    rng = random.Random(19)
    task = generate.task(rng, seed=19, n_violations=1)
    tasks_path = tmp_path / "tasks.jsonl"
    tasks_path.write_text(task.model_dump_json() + "\n")
    calls = []

    class Provider:
        def complete(self, system, user, image_b64):
            calls.append((user, image_b64))
            return '{"verdict":"PASS","violations":[]}'

    def broken(_task):
        raise RuntimeError("synthetic render explosion")

    monkeypatch.setattr(be, "build_record", broken)
    out = tmp_path / "pred.jsonl"
    summary = be.run_eval(str(tasks_path), Provider(), str(out))
    assert calls == []
    assert summary["parse_rate"] == 0.0
    assert summary["output_hygiene"]["render_failures"] == 1
    rec = json.loads(out.read_text().splitlines()[0])
    assert rec["predicted"] is None
    assert rec["diagnostics"]["render_failed"] == 1
    assert rec["diagnostics"]["render_error_type"] == "RuntimeError"
    assert "synthetic render explosion" in rec["diagnostics"]["render_error"]


def test_model_output_contract_carries_explicit_cause():
    raw = json.dumps({"verdict": "FLAG", "violations": [{
        "type": "REMOTE_EXAM_INVALID", "severity": "HIGH", "field": "SECTION2.REMOTE_EXAM",
        "observed": "remote examination used without E-Verify enrollment",
        "expected": "employer enrolled in E-Verify", "cfr": "8 CFR 274a.2(b)(1)(ix)",
        "correction": "enroll in E-Verify", "cause": "remote:enrollment"}]})
    got = to_forge_verdict(raw)
    assert got is not None and got.violations[0].cause == "remote:enrollment"
    assert "cause" in SYSTEM_PROMPT


def test_model_output_cause_vocabulary_is_closed_and_documented():
    from habeas_model.schema import VALID_CAUSES

    assert "remote:enrollment" in VALID_CAUSES
    assert "document:passport" in VALID_CAUSES
    assert "missing-expiration:passport" in VALID_CAUSES
    assert "document:<doc_type>" in SYSTEM_PROMPT
    bad = '{"verdict":"FLAG","violations":[{"type":"REMOTE_EXAM_INVALID","severity":"HIGH","cause":"totally-wrong-cause"}]}'
    assert to_forge_verdict(bad) is None


# ---- strict output contract fails closed (round 82) --------------------------

def _valid_output_row(**overrides):
    row = {"type": "DOC_EXPIRED", "severity": "HIGH", "field": "SECTION2.passport",
           "observed": "passport expired", "expected": "unexpired passport",
           "cfr": "8 CFR 274a.2(b)(1)(v)", "correction": "obtain an unexpired passport"}
    row.update(overrides)
    return row


def test_missing_required_output_field_fails_closed_with_diagnostic():
    row = _valid_output_row()
    del row["observed"]
    raw = json.dumps({"verdict": "FLAG", "violations": [row]})
    verdict, diag = to_forge_verdict_with_diagnostics(raw)
    assert verdict is None
    assert diag["malformed_violations"] == 1 and diag["dropped_violations"] == 0


def test_empty_required_output_field_is_missing_in_substance():
    raw = json.dumps({"verdict": "FLAG", "violations": [_valid_output_row(cfr="  ")]})
    verdict, diag = to_forge_verdict_with_diagnostics(raw)
    assert verdict is None and diag["malformed_violations"] == 1


def test_invented_type_with_valid_required_fields_fails_closed_with_diagnostic():
    raw = json.dumps({"verdict": "FLAG", "violations": [_valid_output_row(type="MADE_UP") ]})
    verdict, diag = to_forge_verdict_with_diagnostics(raw)
    assert verdict is None
    assert diag["dropped_violations"] == 1 and diag["malformed_violations"] == 0


def test_invalid_verdict_alone_fails_closed_even_with_a_correct_row():
    raw = json.dumps({"verdict": "banana", "violations": [_valid_output_row()]})
    verdict, diag = to_forge_verdict_with_diagnostics(raw)
    assert verdict is None
    assert diag["coerced_verdict"] == 1 and diag["malformed_output"] == 0


def test_missing_top_level_violations_field_fails_closed():
    verdict, diag = to_forge_verdict_with_diagnostics(
        '{"verdict":"PASS"}')
    assert verdict is None and diag["malformed_output"] == 1


def _valid_envelope_text() -> str:
    return json.dumps({"verdict": "FLAG", "violations": [_valid_output_row()]})


def test_bare_valid_object_is_accepted():
    verdict, diag = to_forge_verdict_with_diagnostics(_valid_envelope_text())
    assert verdict is not None
    assert diag["malformed_output"] == 0


def test_json_grammar_whitespace_around_the_one_object_is_accepted():
    verdict, diag = to_forge_verdict_with_diagnostics("  \n" + _valid_envelope_text() + "\n\t ")
    assert verdict is not None
    assert diag["malformed_output"] == 0


def test_top_level_array_is_rejected_even_when_it_contains_the_object():
    raw = "[" + _valid_envelope_text() + "]"
    verdict, diag = to_forge_verdict_with_diagnostics(raw)
    assert verdict is None and diag["malformed_output"] == 1


def test_markdown_fence_is_rejected_without_extraction():
    raw = "```json\n" + _valid_envelope_text() + "\n```"
    verdict, diag = to_forge_verdict_with_diagnostics(raw)
    assert verdict is None and diag["malformed_output"] == 1


def test_prose_prefix_is_rejected_without_extraction():
    raw = "Here is the audit result: " + _valid_envelope_text()
    verdict, diag = to_forge_verdict_with_diagnostics(raw)
    assert verdict is None and diag["malformed_output"] == 1


def test_prose_suffix_is_rejected_without_extraction():
    raw = _valid_envelope_text() + "\nEnd of report."
    verdict, diag = to_forge_verdict_with_diagnostics(raw)
    assert verdict is None and diag["malformed_output"] == 1


def test_trailing_second_json_value_is_rejected():
    raw = _valid_envelope_text() + " {}"
    verdict, diag = to_forge_verdict_with_diagnostics(raw)
    assert verdict is None and diag["malformed_output"] == 1


def test_malformed_truncated_output_is_rejected():
    raw = _valid_envelope_text()[:-8]
    verdict, diag = to_forge_verdict_with_diagnostics(raw)
    assert verdict is None and diag["malformed_output"] == 1


def test_extra_top_level_key_is_rejected_under_closed_shape():
    obj = json.loads(_valid_envelope_text())
    obj["confidence"] = 0.99
    verdict, diag = to_forge_verdict_with_diagnostics(json.dumps(obj))
    assert verdict is None and diag["malformed_output"] == 1


def test_extra_violation_row_key_is_rejected_under_closed_shape():
    obj = json.loads(_valid_envelope_text())
    obj["violations"][0]["extra_note"] = "unexpected field"
    verdict, diag = to_forge_verdict_with_diagnostics(json.dumps(obj))
    assert verdict is None and diag["malformed_violations"] == 1


def test_duplicate_object_key_is_rejected_instead_of_last_key_winning():
    valid_row = json.dumps(_valid_output_row())
    raw = '{"verdict":"PASS","verdict":"FLAG","violations":[' + valid_row + ']}'
    verdict, diag = to_forge_verdict_with_diagnostics(raw)
    assert verdict is None and diag["malformed_output"] == 1


def test_python_specific_json_constants_are_rejected_as_non_json():
    raw = '{"verdict":"FLAG","violations":' + json.dumps([_valid_output_row()])[:-1] + ', NaN]}'
    verdict, diag = to_forge_verdict_with_diagnostics(raw)
    assert verdict is None and diag["malformed_output"] == 1


def test_pre_diagnostics_checkpoint_cannot_bypass_fail_closed(tmp_path):
    tasks_path, tasks, _, _ = _write_tasks(tmp_path, seeds=(4,))
    task = tasks[0]
    stored = {"verdict": task.expected.verdict,
              "violations": [v.model_dump(mode="json") for v in task.expected.violations]}
    out = tmp_path / "stale.jsonl"
    out.write_text(json.dumps({"task_id": task.task_id, "predicted": stored}) + "\n")
    summary = run_eval(str(tasks_path), _UnparseableProvider(), str(out))
    assert summary["parse_rate"] == 0.0
    assert summary["severity_weighted_recall"] == 0.0
    assert summary["output_hygiene"]["tasks_without_diagnostics"] == 1
    assert summary["output_hygiene"]["tasks_fail_closed"] == 1


def test_partial_diagnostics_checkpoint_cannot_bypass_round82_required_fields(tmp_path):
    tasks_path, tasks, _, _ = _write_tasks(tmp_path, seeds=(4,))
    task = tasks[0]
    stored = {"verdict": task.expected.verdict,
              "violations": [v.model_dump(mode="json") for v in task.expected.violations]}
    # Pre-round-82 diagnostics proved only coercion/dropping/duplicates; they
    # could not prove that required evidence fields had been strictly validated.
    diag = {"coerced_verdict": 0, "dropped_violations": 0, "duplicate_violations": 0,
            "render_failed": 0, "provider_failed": 0}
    out = tmp_path / "partial-diagnostics.jsonl"
    out.write_text(json.dumps({"task_id": task.task_id, "predicted": stored,
                               "diagnostics": diag}) + "\n")
    summary = run_eval(str(tasks_path), _UnparseableProvider(), str(out))
    assert summary["parse_rate"] == 0.0
    assert summary["severity_weighted_recall"] == 0.0
    assert summary["output_hygiene"]["tasks_without_diagnostics"] == 1
    assert summary["output_hygiene"]["tasks_fail_closed"] == 1


def test_repaired_checkpoint_row_is_scored_as_failed_even_when_predicted_is_stored(tmp_path):
    tasks_path, tasks, _, _ = _write_tasks(tmp_path, seeds=(4,))
    task = tasks[0]
    stored = {"verdict": task.expected.verdict,
              "violations": [v.model_dump(mode="json") for v in task.expected.violations]}
    diag = {"coerced_verdict": 1, "dropped_violations": 1, "duplicate_violations": 0,
            "malformed_violations": 0, "malformed_output": 0,
            "render_failed": 0, "provider_failed": 0}
    out = tmp_path / "repaired.jsonl"
    out.write_text(json.dumps({"task_id": task.task_id, "predicted": stored,
                               "diagnostics": diag}) + "\n")
    summary = run_eval(str(tasks_path), _UnparseableProvider(), str(out))
    assert summary["parse_rate"] == 0.0
    assert summary["severity_weighted_recall"] == 0.0
    assert summary["output_hygiene"]["tasks_fail_closed"] == 1


# ---- checkpoint contract versioning and cross-version trust (round 82) -------


def _zero_round82_diagnostics() -> dict:
    return {"coerced_verdict": 0, "dropped_violations": 0,
            "duplicate_violations": 0, "malformed_violations": 0,
            "malformed_output": 0, "render_failed": 0,
            "render_error_type": "", "render_error": "",
            "provider_failed": 0, "provider_error_type": "",
            "provider_error": ""}


def _stored_expected(task) -> dict:
    return {"verdict": task.expected.verdict,
            "violations": [v.model_dump(mode="json") for v in task.expected.violations]}


def _write_checkpoint_row(path, task, stored, diag=None, contract=None, raw_completion=None,
                          system_prompt_sha256=None):
    rec = {"task_id": task.task_id, "predicted": stored, "diagnostics": diag}
    if contract is not None:
        rec["output_contract"] = contract
    if system_prompt_sha256 is not None:
        rec["system_prompt_sha256"] = system_prompt_sha256
    if raw_completion is not None:
        rec["raw_completion"] = raw_completion
    path.write_text(json.dumps(rec, separators=(",", ":")) + "\n")


def test_prior_head_brace_extraction_checkpoint_fixture_cannot_score_perfect(tmp_path):
    """The verifier's real cross-version failure, reduced to the exact row shape.

    The prior head extracted the brace span from this markdown-fenced completion,
    wrote the extracted object with zero malformed counters, and wrote no contract
    identity or raw completion. Trusting that row would score this task perfectly.
    """
    task = generate.task(random.Random(4), seed=4, n_violations=1)
    task.task_id = "i9-4-985646722"  # same task id as the verifier's reproduction
    tasks_path = tmp_path / "tasks.jsonl"
    tasks_path.write_text(task.model_dump_json() + "\n")

    stored = {"verdict": "FLAG", "violations": [{
        "type": "REVERIFICATION", "severity": "HIGH", "field": "SECTION3",
        "observed": "work authorization expired 2026-11-30 without reverification as of 2027-02-01",
        "expected": "Supplement B reverification recorded by the expiry date",
        "cfr": "8 CFR 274a.2(b)(1)(vii)",
        "correction": "record Supplement B reverification", "cause": ""}]}
    fenced = "```json\n" + json.dumps(stored, separators=(",", ":")) + "\n```"
    # Exact prior-head semantics: regex brace extraction accepted the fenced object.
    extracted = json.loads(re.search(r"\{.*\}", fenced, re.DOTALL).group(0))
    assert extracted == stored
    assert extracted == _stored_expected(task)

    out = tmp_path / "prior-head.jsonl"
    _write_checkpoint_row(out, task, extracted, diag=_zero_round82_diagnostics())
    provider = _NoCallProvider()
    summary = run_eval(str(tasks_path), provider, str(out))

    assert provider.calls == 0
    assert summary["parse_rate"] == 0.0
    assert summary["severity_weighted_recall"] == 0.0
    assert summary["verdict_accuracy"] == 0.0
    hygiene = summary["output_hygiene"]
    assert hygiene["checkpoint_rows_missing_contract"] == 1
    assert hygiene["checkpoint_rows_incompatible_fail_closed"] == 1
    assert hygiene["tasks_fail_closed"] == 1


@pytest.mark.parametrize("kind", ["missing", "older_version", "unknown_digest", "unknown_name",
                                  "extra_metadata_key"])
def test_noncurrent_checkpoint_contract_never_reuses_stored_credit(tmp_path, kind):
    tasks_path, tasks, _, _ = _write_tasks(tmp_path, seeds=(4,))
    task = tasks[0]
    contract = None
    if kind != "missing":
        contract = output_contract_metadata()
        if kind == "older_version":
            contract["version"] = "strict-envelope-v0-brace-extraction"
        elif kind == "unknown_digest":
            contract["digest"] = "0" * 64
        elif kind == "unknown_name":
            contract["name"] = "unknown.foreign-envelope"
        elif kind == "extra_metadata_key":
            contract["future_field"] = "not part of the closed checkpoint contract"
    out = tmp_path / f"{kind}.jsonl"
    _write_checkpoint_row(out, task, _stored_expected(task),
                          diag=_zero_round82_diagnostics(), contract=contract)
    provider = _NoCallProvider()
    summary = run_eval(str(tasks_path), provider, str(out))

    assert provider.calls == 0
    assert summary["parse_rate"] == 0.0
    assert summary["severity_weighted_recall"] == 0.0
    assert summary["verdict_accuracy"] == 0.0
    hygiene = summary["output_hygiene"]
    assert hygiene["checkpoint_rows_incompatible_fail_closed"] == 1
    assert hygiene["checkpoint_rows_missing_contract"] == (1 if kind == "missing" else 0)
    assert hygiene["checkpoint_rows_mismatched_contract"] == (0 if kind == "missing" else 1)


def test_mismatched_checkpoint_raw_completion_is_deterministically_rescored(tmp_path):
    tasks_path, tasks, by_content, by_id = _write_tasks(tmp_path, seeds=(4,))
    task = tasks[0]
    raw_valid = by_content[by_id[task.task_id]]
    stale_contract = {**output_contract_metadata(), "version": "strict-envelope-v0-brace-extraction"}
    prompt_hash = hashlib.sha256(SYSTEM_PROMPT.encode()).hexdigest()
    # A wrong stored PASS/empty prediction beside perfect raw bytes proves the
    # stored prediction is not being trusted: only the exact bytes are rescored.
    wrong_stored = {"verdict": "PASS", "violations": []}
    out = tmp_path / "rescored.jsonl"
    _write_checkpoint_row(out, task, wrong_stored, diag=_zero_round82_diagnostics(),
                          contract=stale_contract, raw_completion=raw_valid,
                          system_prompt_sha256=prompt_hash)
    provider = _NoCallProvider()
    summary = run_eval(str(tasks_path), provider, str(out))

    assert provider.calls == 0
    assert summary["parse_rate"] == 1.0
    assert summary["severity_weighted_recall"] == 1.0
    assert summary["verdict_accuracy"] == 1.0
    hygiene = summary["output_hygiene"]
    assert hygiene["checkpoint_rows_rescored"] == 1
    assert hygiene["checkpoint_rows_incompatible_fail_closed"] == 0
    assert hygiene["tasks_fail_closed"] == 0


@pytest.mark.parametrize("wrapper", ["markdown", "trailing", "array"])
def test_mismatched_checkpoint_raw_malformed_bytes_fail_closed_on_rescore(tmp_path, wrapper):
    tasks_path, tasks, by_content, by_id = _write_tasks(tmp_path, seeds=(4,))
    task = tasks[0]
    raw_valid = by_content[by_id[task.task_id]]
    if wrapper == "markdown":
        raw = "```json\n" + raw_valid + "\n```"
    elif wrapper == "trailing":
        raw = raw_valid + " {}"
    else:
        raw = "[" + raw_valid + "]"
    stale_contract = {**output_contract_metadata(), "digest": "0" * 64}
    prompt_hash = hashlib.sha256(SYSTEM_PROMPT.encode()).hexdigest()
    out = tmp_path / f"raw-{wrapper}.jsonl"
    _write_checkpoint_row(out, task, _stored_expected(task),
                          diag=_zero_round82_diagnostics(), contract=stale_contract,
                          raw_completion=raw, system_prompt_sha256=prompt_hash)
    summary = run_eval(str(tasks_path), _NoCallProvider(), str(out))

    assert summary["parse_rate"] == 0.0
    assert summary["severity_weighted_recall"] == 0.0
    assert summary["verdict_accuracy"] == 0.0
    hygiene = summary["output_hygiene"]
    assert hygiene["checkpoint_rows_rescored"] == 1
    assert hygiene["malformed_output"] == 1
    assert hygiene["tasks_fail_closed"] == 1


def test_legitimate_current_checkpoint_resume_is_trusted_without_provider_calls(tmp_path):
    tasks_path, tasks, by_content, _ = _write_tasks(tmp_path, seeds=(4,))
    out = tmp_path / "current.jsonl"
    first = run_eval(str(tasks_path), _EchoOracleProvider(by_content), str(out))
    assert first["parse_rate"] == 1.0
    rec = json.loads(out.read_text().splitlines()[0])
    assert rec["output_contract"] == output_contract_metadata()
    assert isinstance(rec["raw_completion"], str)
    assert json.loads(rec["raw_completion"])["verdict"] == rec["predicted"]["verdict"]

    provider = _NoCallProvider()
    resumed = run_eval(str(tasks_path), provider, str(out))
    assert provider.calls == 0
    assert resumed["parse_rate"] == 1.0
    assert resumed["severity_weighted_recall"] == 1.0
    assert resumed["verdict_accuracy"] == 1.0
    assert resumed["output_hygiene"]["checkpoint_rows_mismatched_contract"] == 0
    assert resumed["output_hygiene"]["checkpoint_rows_incompatible_fail_closed"] == 0


def test_output_contract_digest_is_explicit_stable_and_semantics_sensitive(monkeypatch):
    before = output_contract_metadata()
    assert before["name"] == "habeas.strict-output-envelope"
    assert before["version"] == "strict-envelope-v1"
    assert len(before["digest"]) == 64
    assert before == output_contract_metadata()

    original = model_schema.to_forge_verdict_with_diagnostics

    def permissive_fence(raw):
        if isinstance(raw, str) and raw.startswith("```json\n"):
            return original(raw[len("```json\n"):-len("\n```")])
        return original(raw)

    monkeypatch.setattr(model_schema, "to_forge_verdict_with_diagnostics", permissive_fence)
    assert model_schema.strict_output_contract_digest() != before["digest"]


# ---- provider exceptions are per-task diagnostic rows (2026-12-08) ----------
#
# Before the correction, one raising `provider.complete` propagated out of
# `run_eval` through `fut.result()` and every completed task's work in the
# run was lost with it. Every assertion below fails against that code.

class _FlakyProvider:
    """Raises on one specific user turn, answers the rest perfectly."""

    def __init__(self, by_content, poisoned_user):
        self._by_content = by_content
        self._poisoned = poisoned_user

    def complete(self, system: str, user: str, image_b64: str) -> str:
        if user == self._poisoned:
            raise ConnectionError("synthetic provider outage: 503 from gateway")
        return self._by_content[user]


class _AlwaysRaisesProvider:
    def complete(self, system: str, user: str, image_b64: str) -> str:
        raise TimeoutError("synthetic provider timeout " + "x" * 400)


def _write_tasks(tmp_path, seeds=(4, 5, 6)):
    import random as _random

    from habeas_model.dataset_builder import _user_content, build_record
    tasks = []
    for s in seeds:
        t = generate.task(_random.Random(s), seed=s, n_violations=1)
        tasks.append(t)
    tasks_path = tmp_path / "tasks.jsonl"
    with open(tasks_path, "w") as f:
        for t in tasks:
            f.write(t.model_dump_json() + "\n")
    by_content, by_id = {}, {}
    for t in tasks:
        img = build_record(t)["image_b64"]
        raw = json.dumps({
            "verdict": t.expected.verdict,
            "violations": [
                {"type": v.type.value, "severity": v.severity.value, "field": v.field,
                 "observed": v.observed, "expected": v.expected, "cfr": v.cfr,
                 "correction": v.correction}
                for v in t.expected.violations
            ],
        })
        user = _user_content(t, img)
        by_content[user] = raw
        by_id[t.task_id] = user
    return tasks_path, tasks, by_content, by_id


def test_provider_exception_is_a_diagnostic_row_and_completed_work_survives(tmp_path):
    tasks_path, tasks, by_content, by_id = _write_tasks(tmp_path)
    poisoned_id = tasks[1].task_id
    provider = _FlakyProvider(by_content, by_id[poisoned_id])
    out_path = tmp_path / "results.jsonl"
    # must not raise: the exception is captured per task
    summary = run_eval(str(tasks_path), provider, str(out_path))

    recs = {json.loads(line)["task_id"]: json.loads(line)
            for line in out_path.read_text().splitlines() if line.strip()}
    assert len(recs) == 3  # every task has a checkpoint row, none lost

    bad = recs[poisoned_id]
    assert bad["predicted"] is None
    assert bad["diagnostics"]["provider_failed"] == 1
    assert bad["diagnostics"]["provider_error_type"] == "ConnectionError"
    assert "503 from gateway" in bad["diagnostics"]["provider_error"]
    assert bad["diagnostics"]["render_failed"] == 0

    # the two healthy tasks kept their perfect answers: work was not lost
    good_ids = [t.task_id for t in tasks if t.task_id != poisoned_id]
    for gid in good_ids:
        assert recs[gid]["predicted"] is not None
        assert recs[gid]["diagnostics"]["provider_failed"] == 0

    assert summary["n_tasks"] == 3.0
    assert summary["parse_rate"] == 2 / 3
    assert summary["output_hygiene"]["provider_failures"] == 1
    assert summary["output_hygiene"]["render_failures"] == 0
    # recall is over all expected weight: caught 2 of 3 equal-weight tasks
    assert 0.6 < summary["severity_weighted_recall"] < 0.7


def test_provider_raising_on_every_task_still_returns_a_summary(tmp_path):
    tasks_path, tasks, _, _ = _write_tasks(tmp_path)
    out_path = tmp_path / "results.jsonl"
    summary = run_eval(str(tasks_path), _AlwaysRaisesProvider(), str(out_path))
    assert summary["parse_rate"] == 0.0
    assert summary["n_tasks"] == 3.0
    assert summary["output_hygiene"]["provider_failures"] == 3
    # long exception messages are truncated in the checkpoint, not dropped
    rec = json.loads(out_path.read_text().splitlines()[0])
    assert len(rec["diagnostics"]["provider_error"]) <= 300
    assert rec["diagnostics"]["provider_error_type"] == "TimeoutError"


def test_provider_failure_rows_are_scored_as_unparsed_misses_not_dropped(tmp_path):
    """The failure must cost the model: an exception row is an unparsed miss
    with its weight in the recall denominator, never silently excluded."""
    tasks_path, tasks, by_content, by_id = _write_tasks(tmp_path, seeds=(4,))
    provider = _FlakyProvider(by_content, by_id[tasks[0].task_id])
    out_path = tmp_path / "results.jsonl"
    summary = run_eval(str(tasks_path), provider, str(out_path))
    assert summary["severity_weighted_recall"] == 0.0
    assert summary["contract"]["severity_weighted_recall"] == 0.0
    assert summary["verdict_accuracy"] == 0.0


def test_checkpoint_rows_keep_the_raw_completion(tmp_path):
    tasks_path, tasks, by_content, by_id = _write_tasks(tmp_path, seeds=(4,))
    out = tmp_path / "raw.jsonl"
    run_eval(str(tasks_path), _EchoOracleProvider(by_content), str(out))
    rec = json.loads(out.read_text().splitlines()[0])
    assert rec["raw_completion"] == by_content[by_id[tasks[0].task_id]]
    parsed_raw = json.loads(rec["raw_completion"])
    assert parsed_raw["verdict"] == rec["predicted"]["verdict"]
    assert [v["type"] for v in parsed_raw["violations"]] == [v["type"] for v in rec["predicted"]["violations"]]


def test_old_checkpoints_without_raw_still_load(tmp_path):
    tasks_path, tasks, _, _ = _write_tasks(tmp_path, seeds=(4,))
    out = tmp_path / "old.jsonl"
    _write_checkpoint_row(out, tasks[0], _stored_expected(tasks[0]),
                          diag=_zero_round82_diagnostics())
    provider = _NoCallProvider()
    summary = run_eval(str(tasks_path), provider, str(out))
    assert provider.calls == 0
    assert summary["n_tasks"] == 1.0
    assert summary["output_hygiene"]["checkpoint_rows_incompatible_fail_closed"] == 1


def test_run_eval_passes_the_supplied_system_prompt(tmp_path):
    tasks_path, tasks, by_content, _ = _write_tasks(tmp_path, seeds=(4,))
    seen = []

    class PromptRecordingProvider:
        def complete(self, system: str, user: str, image_b64: str) -> str:
            seen.append(system)
            return by_content[user]

    custom = "synthetic historical prompt text"
    out = tmp_path / "prompt.jsonl"
    summary = run_eval(str(tasks_path), PromptRecordingProvider(), str(out),
                       system_prompt=custom)
    assert summary["n_tasks"] == 1.0
    assert seen == [custom]
    assert tasks[0].task_id in out.read_text()


def test_checkpoint_prompt_mismatch_never_reuses_raw_completion(tmp_path):
    tasks_path, tasks, by_content, _ = _write_tasks(tmp_path, seeds=(4,))
    out = tmp_path / "prompted.jsonl"
    first = run_eval(str(tasks_path), _EchoOracleProvider(by_content), str(out),
                     system_prompt="synthetic prompt A")
    assert first["parse_rate"] == 1.0
    provider = _NoCallProvider()
    mismatched = run_eval(str(tasks_path), provider, str(out),
                          system_prompt="synthetic prompt B")
    assert provider.calls == 0
    assert mismatched["parse_rate"] == 0.0
    assert mismatched["severity_weighted_recall"] == 0.0
    hygiene = mismatched["output_hygiene"]
    assert hygiene["checkpoint_rows_prompt_unknown_or_mismatch"] == 1
    assert hygiene["checkpoint_rows_rescored"] == 0
    assert hygiene["checkpoint_rows_incompatible_fail_closed"] == 1
    assert tasks[0].task_id in out.read_text()
