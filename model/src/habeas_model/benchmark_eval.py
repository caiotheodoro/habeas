"""Head-to-head benchmark eval: provider adapter -> forge oracle scoring.

Per CONTRACTS.md §6: same system prompt for every model, non-thinking verdict
output, frontier scored with identical inputs + scoring code, unparseable =
miss, concurrent eval with JSONL checkpointing (resumable).

`Provider` is the minimal adapter surface a caller wires in (local vLLM/MLX,
or a frontier API client) — this module owns prompting, parsing, concurrency,
checkpointing, and scoring; it never calls a specific vendor SDK directly.
"""

from __future__ import annotations

import hashlib
import json
import os
from concurrent.futures import ThreadPoolExecutor, as_completed

from habeas_forge.schema import Task, Verdict
from habeas_forge.score import score_contract, score_predictions, summarize

from .dataset_builder import Provider, _user_content, build_record
from .schema import SYSTEM_PROMPT, empty_output_diagnostics, output_contract_metadata, to_forge_verdict, to_forge_verdict_with_diagnostics

# Back-compat alias: to_forge_verdict moved to habeas_model.schema (shared
# by dataset_builder's teacher-trace filtering too) so both modules use one
# raw-text -> Verdict converter instead of duplicating the parse logic.
_to_forge_verdict = to_forge_verdict


_HYGIENE_KEYS = ("coerced_verdict", "dropped_violations", "duplicate_violations",
                 "malformed_violations", "malformed_output")
_FAIL_CLOSED_KEYS = ("coerced_verdict", "dropped_violations", "malformed_violations",
                     "malformed_output")


def _runtime_diagnostics(parse_diag: dict[str, int] | None = None, *,
                         render_failed: int = 0, render_error_type: str = "",
                         render_error: str = "", provider_failed: int = 0,
                         provider_error_type: str = "", provider_error: str = "") -> dict[str, int | str]:
    """Output-contract counters plus the operational failure fields written per row."""
    return {**(parse_diag or empty_output_diagnostics()),
            "render_failed": render_failed,
            "render_error_type": render_error_type,
            "render_error": render_error,
            "provider_failed": provider_failed,
            "provider_error_type": provider_error_type,
            "provider_error": provider_error}


def _predict_one(task: Task, provider: Provider,
                 system_prompt: str = SYSTEM_PROMPT) -> tuple[Verdict | None, dict[str, int | str], str | None]:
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
        return None, _runtime_diagnostics(
            render_failed=1, render_error_type=type(exc).__name__,
            render_error=str(exc)[:300]), None
    user = _user_content(task, img)
    try:
        raw = provider.complete(system_prompt, user, img)
    except Exception as exc:
        return None, _runtime_diagnostics(
            provider_failed=1, provider_error_type=type(exc).__name__,
            provider_error=str(exc)[:300]), None
    parsed, diag = to_forge_verdict_with_diagnostics(raw)
    return parsed, _runtime_diagnostics(diag), raw if isinstance(raw, str) else None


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


def _checkpoint_contract_status(rec: dict, current: dict[str, str]) -> str:
    """Classify one checkpoint row's output-contract identity.

    Only the exact current name, version, and behavioural digest are current.
    Missing, older, mismatched, and unknown identities are all untrusted; the
    caller may rescore exact raw bytes but may never reuse the stored prediction
    or diagnostics beside them.
    """
    meta = rec.get("output_contract")
    if not isinstance(meta, dict):
        return "missing"
    if (set(meta) == {"name", "version", "digest"}
            and meta.get("name") == current["name"]
            and meta.get("version") == current["version"]
            and meta.get("digest") == current["digest"]):
        return "current"
    return "mismatched"


def _rescore_raw_completion(raw: str) -> tuple[Verdict | None, dict[str, int | str]]:
    """Deterministically score exact stored completion bytes under this parser.

    The stored prediction and diagnostics are deliberately discarded. The raw
    completion is the only reused evidence, and it receives no credit unless the
    current strict envelope accepts it. Runtime failure counters are zero here:
    rescore proves that a completion string exists, but does not resurrect any
    untrusted historical render/provider diagnostic.
    """
    predicted, parse_diag = to_forge_verdict_with_diagnostics(raw)
    return predicted, _runtime_diagnostics(parse_diag)


def run_eval(tasks_path: str, provider: Provider, out_path: str,
            max_workers: int = 8, system_prompt: str = SYSTEM_PROMPT) -> dict:
    """Concurrent eval with JSONL checkpointing (resumable): re-running with
    the same out_path skips already-scored task_ids. `system_prompt` is the
    exact prompt text sent to every task; callers replaying historical prompts
    pass it explicitly instead of editing module state.

    The returned summary keeps the strict-scorer metrics at top level (every
    number published before 2026-12-01 is one of those) and adds:
    `scorer` = "strict", `contract` = the same predictions under
    `score_contract`, and `output_hygiene` = output-contract failure and
    duplicate-row diagnostics. Malformed output is scored as unparsed; no
    surviving fragment receives partial credit.

    Checkpoint rows carry `output_contract` (name, explicit version, and a
    behavioural strict-parser digest), the sha256 of the exact system prompt,
    plus the exact `raw_completion` when a completion exists. Resume trusts
    stored predictions/diagnostics only when all three contract fields match
    the current scorer and the prompt hash matches this run. Missing or mismatched
    rows are never reused as credit: exact raw bytes are deterministically
    rescored when present; otherwise the row is scored as an unparsed failure
    and reported in the checkpoint-contract counters instead of silently
    recomputed at unexpected provider cost.
    """
    tasks = _load_tasks(tasks_path)
    done = _load_checkpoint(out_path)
    current_contract = output_contract_metadata()
    system_prompt_sha256 = hashlib.sha256(system_prompt.encode()).hexdigest()
    pending = [t for t in tasks if t.task_id not in done]

    os.makedirs(os.path.dirname(out_path) or ".", exist_ok=True)
    with open(out_path, "a") as f:
        with ThreadPoolExecutor(max_workers=max_workers) as ex:
            futures = {ex.submit(_predict_one, t, provider, system_prompt): t for t in pending}
            for fut in as_completed(futures):
                t = futures[fut]
                try:
                    predicted, diag, raw_completion = fut.result()
                except Exception as exc:
                    # `_predict_one` already converts render and provider
                    # failures into diagnostic rows; this guard is for any
                    # residual harness defect, so one bad task still cannot
                    # escape the loop and discard every completed row.
                    predicted, diag, raw_completion = None, {
                        **_runtime_diagnostics(),
                        "harness_failed": 1,
                        "harness_error_type": type(exc).__name__,
                        "harness_error": str(exc)[:300]}, None
                rec = {
                    "task_id": t.task_id,
                    "output_contract": current_contract,
                    "system_prompt_sha256": system_prompt_sha256,
                    "raw_completion": raw_completion,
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
    checkpoint_missing_contract = checkpoint_mismatched_contract = 0
    checkpoint_rows_rescored = checkpoint_rows_incompatible_fail_closed = 0
    checkpoint_rows_prompt_unknown_or_mismatch = 0
    invalid_stored_predictions = 0
    for t in tasks:
        rec = done[t.task_id]
        diag = rec.get("diagnostics")
        diag_shape_stale = not isinstance(diag, dict) or any(
            k not in diag for k in ("malformed_violations", "malformed_output"))
        if diag_shape_stale:
            # This remains a fact about the stored row even when exact raw bytes
            # below can be rescored: pre-round-82 diagnostics are not evidence
            # under the current contract.
            n_without_diagnostics += 1

        status = _checkpoint_contract_status(rec, current_contract)
        if status == "missing":
            checkpoint_missing_contract += 1
        elif status == "mismatched":
            checkpoint_mismatched_contract += 1
        effective_diag: dict | None = None
        if rec.get("system_prompt_sha256") != system_prompt_sha256:
            # A raw completion is evidence only for the exact prompt that
            # elicited it. Because one JSONL checkpoint is resumable, prompt
            # identity must be part of resume trust; unknown or mismatched
            # prompt provenance fails closed and is never rescored into this
            # prompt's run.
            checkpoint_rows_prompt_unknown_or_mismatch += 1
            checkpoint_rows_incompatible_fail_closed += 1
            tasks_fail_closed += 1
            predicted = None
        elif status != "current":
            raw = rec.get("raw_completion")
            if isinstance(raw, str):
                # Exact completion bytes are reusable evidence; the stored
                # prediction and diagnostics next to them are not. Rescoring is
                # deterministic and uses only the current strict parser.
                predicted, effective_diag = _rescore_raw_completion(raw)
                checkpoint_rows_rescored += 1
                fail_closed = any(effective_diag.get(k, 0) for k in _FAIL_CLOSED_KEYS)
                tasks_fail_closed += 1 if fail_closed else 0
                if fail_closed:
                    predicted = None
            else:
                # No exact bytes means there is nothing the current scorer can
                # independently judge. Do not silently spend provider budget or
                # reuse the old credit: the row itself fails closed.
                predicted = None
                checkpoint_rows_incompatible_fail_closed += 1
                tasks_fail_closed += 1
        else:
            stored = None
            invalid_stored = False
            if rec.get("predicted"):
                try:
                    stored = Verdict.model_validate(rec["predicted"])
                except Exception:
                    invalid_stored = True
                    invalid_stored_predictions += 1
            if diag_shape_stale:  # current identity but impossible writer shape
                tasks_fail_closed += 1
                predicted = None
            else:
                fail_closed = invalid_stored or any(
                    diag.get(k, 0) for k in _FAIL_CLOSED_KEYS)
                tasks_fail_closed += 1 if fail_closed else 0
                predicted = None if fail_closed else stored
            effective_diag = diag if isinstance(diag, dict) else None

        strict.append(score_predictions(t.expected, predicted))
        contract.append(score_contract(t.expected, predicted))
        if effective_diag is None:
            continue
        render_failures += int(effective_diag.get("render_failed", 0))
        provider_failures += int(effective_diag.get("provider_failed", 0))
        harness_failures += int(effective_diag.get("harness_failed", 0))
        for k in _HYGIENE_KEYS:
            hygiene[k] += int(effective_diag.get(k, 0))
    summary = summarize(strict, scorer="strict")
    if summary:
        summary["contract"] = summarize(contract, scorer="contract")
        summary["checkpoint_contract"] = current_contract
        summary["output_hygiene"] = {
            **hygiene, "render_failures": render_failures,
            "provider_failures": provider_failures,
            "harness_failures": harness_failures,
            "tasks_fail_closed": tasks_fail_closed,
            "tasks_without_diagnostics": n_without_diagnostics,
            "checkpoint_rows_missing_contract": checkpoint_missing_contract,
            "checkpoint_rows_mismatched_contract": checkpoint_mismatched_contract,
            "checkpoint_rows_rescored": checkpoint_rows_rescored,
            "checkpoint_rows_incompatible_fail_closed": checkpoint_rows_incompatible_fail_closed,
            "checkpoint_rows_prompt_unknown_or_mismatch": checkpoint_rows_prompt_unknown_or_mismatch,
            "invalid_stored_predictions": invalid_stored_predictions}
    return summary
