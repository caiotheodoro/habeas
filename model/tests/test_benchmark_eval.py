"""Tests for habeas_model.benchmark_eval."""

import json
import random

from habeas_forge import generate

from habeas_model.benchmark_eval import _to_forge_verdict, run_eval
from habeas_model.schema import SYSTEM_PROMPT, to_forge_verdict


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
    raw = '{"verdict":"FLAG","violations":[{"type":"REMOTE_EXAM_INVALID","severity":"HIGH","cause":"remote:enrollment"}]}'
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
