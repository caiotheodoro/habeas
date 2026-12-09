"""Head-to-head benchmark eval: provider adapter -> forge oracle scoring.

Per CONTRACTS.md §6: same system prompt for every model, non-thinking verdict
output, frontier scored with identical inputs + scoring code, unparseable =
miss, concurrent eval with JSONL checkpointing (resumable).

`Provider` is the minimal adapter surface a caller wires in (local vLLM/MLX,
or a frontier API client) — this module owns prompting, parsing, concurrency,
checkpointing, and scoring; it never calls a specific vendor SDK directly.
"""

from __future__ import annotations

import json
import os
from concurrent.futures import ThreadPoolExecutor, as_completed

from habeas_forge.schema import Task, Verdict
from habeas_forge.score import score_contract, score_predictions, summarize

from .dataset_builder import Provider, _user_content, build_record
from .schema import (SYSTEM_PROMPT, empty_output_diagnostics, to_forge_verdict,
                     to_forge_verdict_with_diagnostics)

# Back-compat alias: to_forge_verdict moved to habeas_model.schema (shared
# by dataset_builder's teacher-trace filtering too) so both modules use one
# raw-text -> Verdict converter instead of duplicating the parse logic.
_to_forge_verdict = to_forge_verdict


_HYGIENE_KEYS = ("coerced_verdict", "dropped_violations", "duplicate_violations",
                 "malformed_violations", "malformed_output")
_FAIL_CLOSED_KEYS = ("coerced_verdict", "dropped_violations", "malformed_violations",
                     "malformed_output")


def _predict_one(task: Task, provider: Provider) -> tuple[Verdict | None, dict[str, int | str]]:
    """Render, prompt and parse one task.

    A render failure is an explicit evaluation failure, not a text-only task:
    the provider is never called with an empty image stand-in. The task scores
    as unparsed and the checkpoint carries the exception class and message.

    A provider exception (API outage, rate limiter raising, local server
    crash) is likewise a per-task diagnostic row, never an escaping
    exception: before 2026-12-08 one raising provider call propagated out of
    `run_eval` through `fut.result()` and every other task's completed work
    in the run was lost with it. The task scores as unparsed and the
    checkpoint carries the exception class and message.
    """
    try:
        img = build_record(task)["image_b64"]
    except Exception as exc:
        return None, {**empty_output_diagnostics(), "render_failed": 1,
                      "render_error_type": type(exc).__name__,
                      "render_error": str(exc)[:300],
                      "provider_failed": 0, "provider_error_type": "",
                      "provider_error": ""}
    user = _user_content(task, img)
    try:
        raw = provider.complete(SYSTEM_PROMPT, user, img)
    except Exception as exc:
        return None, {**empty_output_diagnostics(), "render_failed": 0,
                      "render_error_type": "", "render_error": "",
                      "provider_failed": 1,
                      "provider_error_type": type(exc).__name__,
                      "provider_error": str(exc)[:300]}
    parsed, diag = to_forge_verdict_with_diagnostics(raw)
    return parsed, {**diag, "render_failed": 0,
                    "render_error_type": "", "render_error": "",
                    "provider_failed": 0, "provider_error_type": "",
                    "provider_error": ""}


def _load_tasks(path: str) -> list[Task]:
    out = []
    with open(path) as f:
        for line in f:
            if line.strip():
                out.append(Task.model_validate_json(line))
    return out


def _load_checkpoint(out_path: str) -> dict[str, dict]:
    done: dict[str, dict] = {}
    if not os.path.exists(out_path):
        return done
    with open(out_path) as f:
        for line in f:
            if line.strip():
                rec = json.loads(line)
                done[rec["task_id"]] = rec
    return done


def run_eval(tasks_path: str, provider: Provider, out_path: str,
            max_workers: int = 8) -> dict:
    """Concurrent eval with JSONL checkpointing (resumable): re-running with
    the same out_path skips already-scored task_ids.

    The returned summary keeps the strict-scorer metrics at top level (every
    number published before 2026-12-01 is one of those) and adds:
    `scorer` = "strict", `contract` = the same predictions under
    `score_contract`, and `output_hygiene` = output-contract failure and
    duplicate-row diagnostics. Malformed output is scored as unparsed; no
    surviving fragment receives partial credit.
    """
    tasks = _load_tasks(tasks_path)
    done = _load_checkpoint(out_path)
    pending = [t for t in tasks if t.task_id not in done]

    os.makedirs(os.path.dirname(out_path) or ".", exist_ok=True)
    with open(out_path, "a") as f:
        with ThreadPoolExecutor(max_workers=max_workers) as ex:
            futures = {ex.submit(_predict_one, t, provider): t for t in pending}
            for fut in as_completed(futures):
                t = futures[fut]
                try:
                    predicted, diag = fut.result()
                except Exception as exc:
                    # `_predict_one` already converts render and provider
                    # failures into diagnostic rows; this guard is for any
                    # residual harness defect, so one bad task still cannot
                    # escape the loop and discard every completed row.
                    predicted, diag = None, {
                        **empty_output_diagnostics(), "render_failed": 0,
                        "render_error_type": "", "render_error": "",
                        "provider_failed": 0, "provider_error_type": "",
                        "provider_error": "",
                        "harness_failed": 1,
                        "harness_error_type": type(exc).__name__,
                        "harness_error": str(exc)[:300]}
                rec = {
                    "task_id": t.task_id,
                    "predicted": predicted.model_dump(mode="json") if predicted else None,
                    "diagnostics": diag,
                }
                f.write(json.dumps(rec, separators=(",", ":")) + "\n")
                f.flush()
                done[t.task_id] = rec

    strict, contract = [], []
    hygiene = {k: 0 for k in _HYGIENE_KEYS}
    render_failures = provider_failures = harness_failures = 0
    tasks_fail_closed = n_without_diagnostics = 0
    for t in tasks:
        rec = done[t.task_id]
        diag = rec.get("diagnostics")
        stored = Verdict.model_validate(rec["predicted"]) if rec["predicted"] else None
        stale_diag = diag is None or any(k not in diag for k in
                                         ("malformed_violations", "malformed_output"))
        if stale_diag:  # checkpoint written before the round-82 diagnostics existed
            # A pre-diagnostics or partial-diagnostics checkpoint cannot prove
            # that the stored object was not produced by the old repair/drop
            # converter. Fail closed rather than letting a stale cache bypass
            # the strict contract.
            n_without_diagnostics += 1
            tasks_fail_closed += 1
            predicted = None
        else:
            fail_closed = any(diag.get(k, 0) for k in _FAIL_CLOSED_KEYS)
            tasks_fail_closed += 1 if fail_closed else 0
            predicted = None if fail_closed else stored
        strict.append(score_predictions(t.expected, predicted))
        contract.append(score_contract(t.expected, predicted))
        if diag is None:
            continue
        render_failures += int(diag.get("render_failed", 0))
        provider_failures += int(diag.get("provider_failed", 0))
        harness_failures += int(diag.get("harness_failed", 0))
        for k in _HYGIENE_KEYS:
            hygiene[k] += int(diag.get(k, 0))
    summary = summarize(strict, scorer="strict")
    if summary:
        summary["contract"] = summarize(contract, scorer="contract")
        summary["output_hygiene"] = {
            **hygiene, "render_failures": render_failures,
            "provider_failures": provider_failures,
            "harness_failures": harness_failures,
            "tasks_fail_closed": tasks_fail_closed,
            "tasks_without_diagnostics": n_without_diagnostics}
    return summary
