"""I9-IMG 2 prefreeze machinery: registration guard, row replay and statistics.

This module calls no model, OCR engine, network, credential, or endpoint at
import or validation time. The inference command surfaces are intentionally
fail-closed scaffolding: they validate custody/schema machinery and refuse
execution while freeze proof, exact pins, owner authorization, budget/custody
evidence, or real recorded measurement bundles are absent. Seed 4409 is not
generated here.
"""

from __future__ import annotations

import hashlib
import json
import os
import platform
import time
from collections.abc import Mapping, Sequence
from importlib import metadata
from pathlib import Path
from typing import Any

import click
from habeas_forge import i9_layout as L
from habeas_forge.schema import Task, task_dump_legacy_json
from habeas_forge.score import score_contract, score_predictions
from habeas_forge.verify import verify

from . import i9_protocol_2 as P2
from .i9_common import load_jsonl, load_tasks, render, sha256_file, tag_of
from .i9_image_2_paths import paths_v2
from .i9_read import ocr_fields, predict, template_boxes, vlm_fields
from .i9_score import arm_summary, by_class, by_field, contrast, task_row
from .i9img2_custody import (  # noqa: F401
    FreezePreconditionError,
    GitRunner,
    _git_runner,
    _runner_text,
    generation_precondition_errors,
    measurement_custody_errors,
    require_generation_preconditions,
    seed_file_ancestry_errors,
    seed_use_filesystem_hits,
)
from .i9img2_records import (
    blank_input_sha256,
    completions_by_task,
    load_jsonl_strict,
    require_model_inference,
    sha256_text,
    validate_audit_rows,
    validate_donut_rows,
)
from .i9img2_stats import (
    holm_adjust,
    mcnemar_from_paired,
    paired_bootstrap_difference,
    sign_flip_p,
)
from .schema import SYSTEM_PROMPT, to_forge_verdict_with_diagnostics


def generate_pages_once(results_dir: str, page_dir: str, spend_test_seed: bool,
                        runner: GitRunner = _git_runner) -> dict[str, Any]:
    """The single future generation path. This lane never reaches it."""
    require_generation_preconditions(results_dir, page_dir, spend_test_seed, runner)
    from habeas_forge.cli import make_tasks

    p = paths_v2(results_dir)
    os.makedirs(os.path.dirname(p["tasks"]), exist_ok=True)
    os.makedirs(page_dir, exist_ok=True)
    # verify_fn=None is significant: make_tasks uses corrected verify(), never
    # the legacy missing-expiration oracle hard-wired into frozen I9-IMG.
    tasks = make_tasks(P2.TEST_SEED, P2.TEST_N, False, P2.DOMAIN, verify_fn=None)
    with open(p["tasks"], "x", encoding="utf-8") as f:
        for task in tasks:
            f.write(task_dump_legacy_json(task) + "\n")
    shas = {}
    for task in tasks:
        png = render(task)
        digest = hashlib.sha256(png).hexdigest()
        with open(os.path.join(page_dir, f"{task.task_id}.png"), "xb") as f:
            f.write(png)
        shas[task.task_id] = digest
    _code, head = _runner_text(runner, ["rev-parse", "HEAD"])
    manifest = {"seed": P2.TEST_SEED, "n": P2.TEST_N, "domain": P2.DOMAIN,
                "label_oracle": "corrected verify()", "protocol_status": P2.PROTOCOL_STATUS,
                "freeze_tag": P2.FREEZE_TAG, "page_size": list(L.PAGE),
                "tasks_sha256": sha256_file(p["tasks"]),
                "packages": {k: metadata.version(k) for k in ("pillow", "numpy")},
                "platform": platform.platform(), "generated_at_commit": head,
                "generated_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                "pages": shas}
    with open(p["pages"], "x", encoding="utf-8") as f:
        json.dump(manifest, f, indent=2, sort_keys=True)
        f.write("\n")
    return manifest


def _bits(rows: Sequence[Mapping[str, Any]]) -> list[bool]:
    return [bool(r["exact_instance_multiset"]) for r in rows]


def field_reader_rows(tasks: Sequence[Task], completions: Mapping[str, Mapping[str, str]]) -> list[dict[str, Any]]:
    """Assemble exact completion strings and score with corrected verify()."""
    rows = []
    for task in tasks:
        comp = completions.get(task.task_id)
        if comp is None or set(comp) != set(L.FIELD_KEYS):
            raise ValueError(f"completion grid is incomplete for {task.task_id}")
        fields = vlm_fields(dict(comp), strict_evidence=True)
        rows.append(task_row(task, fields, predict(fields, verify),
                             strict_scorer=score_predictions, contract_scorer=score_contract))
    return rows


def floor_rows(tasks: Sequence[Task]) -> dict[str, list[dict[str, Any]]]:
    from .baselines import make_arms
    floors = make_arms([])
    out = {}
    for name in ("always_pass", "flag_every_type"):
        out[name] = [task_row(t, None, floors[name](t),
                              strict_scorer=score_predictions, contract_scorer=score_contract)
                     for t in tasks]
    return out


def audit_rows_by_arm(rows: Sequence[Mapping[str, Any]], tasks: Sequence[Task], arms: Sequence[str]) -> dict[str, dict[str, Any]]:
    """Parse validated audit rows. Unavailable/abstention evidence is excluded,
    never scored as failure; empty captured output is an empty prediction."""
    task_by_id = {t.task_id: t for t in tasks}
    out: dict[str, dict[str, Any]] = {}
    for arm in arms:
        selected = [r for r in rows if r["arm"] == arm]
        scored_rows: list[dict[str, Any]] = []
        excluded = {"unavailable": 0, "explicit_abstention": 0}
        invalid = 0
        for row in selected:
            event = row["capture_event"]
            if event in excluded:
                excluded[event] += 1
                continue
            raw = row["raw_completion"]
            assert isinstance(raw, str)
            verdict, diagnostics = to_forge_verdict_with_diagnostics(raw)
            if verdict is None:
                invalid += 1
            scored_rows.append(task_row(task_by_id[row["task_id"]], None, verdict,
                                        strict_scorer=score_predictions, contract_scorer=score_contract))
            scored_rows[-1]["parser_diagnostics"] = diagnostics
        out[arm] = {"rows": scored_rows, "exact": _bits(scored_rows),
                    "accounting": {"required": len(selected), "scored": len(scored_rows),
                                   **excluded, "invalid_output": invalid},
                    "status": "measured" if len(scored_rows) == len(selected) else
                              "partial descriptive rows only; excluded evidence is not failure"}
    return out


def _exact_contrast(left: Sequence[bool], right: Sequence[bool]) -> dict[str, Any]:
    boot = paired_bootstrap_difference(left, right, P2.BOOTSTRAP_B, P2.BOOTSTRAP_SEED)
    return {**boot, **mcnemar_from_paired(left, right)}


def _positive_h2h4(row: Mapping[str, Any], holm_p: float | None) -> dict[str, Any]:
    ci = row.get("ci95")
    diff = row.get("diff")
    supported = (holm_p is not None and holm_p < P2.ALPHA and diff is not None and diff > 0
                 and ci is not None and ci[0] > 0)
    return {"supported": supported if holm_p is not None else None, "holm_p": holm_p,
            "observed": dict(row)}


def validate_vlm_rows(rows: Sequence[Mapping[str, Any]], tasks: Sequence[Task],
                      manifest: Mapping[str, Any], vlm_n: int = P2.VLM_N) -> dict[str, Any]:
    """Fail-closed validation of the reused SmolVLM record shape on the first pages."""
    sub = list(tasks[:vlm_n])
    want = [(task.task_id, field) for task in sub for field in L.FIELD_KEYS]
    if len(rows) != len(want):
        raise ValueError(f"smolvlm record incomplete: {len(rows)} rows for {len(want)} registered cells")
    pages = manifest.get("pages", {})
    for pos, (row, (task_id, field)) in enumerate(zip(rows, want, strict=True)):
        if not isinstance(row, Mapping):
            raise ValueError(f"smolvlm row {pos}: not an object")
        if row.get("index") != pos or row.get("task_id") != task_id or row.get("field") != field:
            raise ValueError(f"smolvlm row {pos}: missing, extra, reordered, duplicated, or unregistered")
        if row.get("page_sha256") != pages.get(task_id):
            raise ValueError(f"smolvlm row {pos}: wrong page hash")
        if not isinstance(row.get("completion"), str):
            raise ValueError(f"smolvlm row {pos}: completion is not exact string bytes")
    return {"required_rows": len(want), "rows": len(rows), "complete": True,
            "pages": len(sub), "missing": 0, "extra": 0}

def registered_audit_pins() -> dict[str, tuple[str, str]]:
    """Exact auditor model pins honestly known in this checkout.

    The base revision and adapter hashes are unresolved prefreeze, so the
    mapping is empty and measurement admission fails closed.
    """
    pins: dict[str, tuple[str, str]] = {}
    if P2.BASE_REVISION is not None:
        pins[P2.BASE_AUDIT_ARM] = (P2.BASE_MODEL, P2.BASE_REVISION)
    return pins


def require_audit_pin(arm: str, rows: Sequence[Mapping[str, Any]]) -> None:
    pins = registered_audit_pins()
    if arm not in pins:
        raise ValueError(f"audit {arm}: no exact registered model/revision or adapter pin exists")
    model, revision = pins[arm]
    bad = [r["provenance"] for r in rows
           if r["provenance"]["model"] != model or r["provenance"]["revision"] != revision]
    if bad:
        raise ValueError(f"audit {arm}: provenance model/revision does not match the registration")

def require_audit_prompt_binding(rows: Sequence[Mapping[str, Any]], arm: str) -> None:
    want_system = sha256_text(SYSTEM_PROMPT)
    want_prompt = sha256_text(P2.AUDIT_PROMPT)
    if any(r["provenance"]["system_prompt_sha256"] != want_system or
           r["provenance"]["prompt_sha256"] != want_prompt for r in rows):
        raise ValueError(f"audit {arm}: system or audit prompt hash does not match the registration")

def compute_study(results_dir: str) -> dict[str, Any]:
    """Replay complete recorded rows offline. Absence is explicit, never zero."""
    p = paths_v2(results_dir)
    for key in ("tasks", "pages", "ocr", "donut", "donut_wrong", "donut_blank"):
        if not os.path.exists(p[key]):
            raise FileNotFoundError(f"I9-IMG 2 is not measured: required record absent: {p[key]}")
    tasks = load_tasks(p["tasks"])
    if len(tasks) != P2.TEST_N:
        raise ValueError("task file does not hold the registered n=240 grid")
    with open(p["pages"], encoding="utf-8") as f:
        manifest = json.load(f)
    if manifest.get("seed") != P2.TEST_SEED or manifest.get("n") != P2.TEST_N:
        raise ValueError("pages manifest does not match the registered seed/n")
    if manifest.get("label_oracle") != "corrected verify()":
        raise ValueError("pages manifest does not bind corrected verify() labels")
    ancestry_errors = seed_file_ancestry_errors(results_dir)
    if ancestry_errors:
        raise ValueError("seed-4409 freeze/custody proof fails: " + "; ".join(ancestry_errors))
    from habeas_forge.cli import make_tasks
    regenerated = make_tasks(P2.TEST_SEED, P2.TEST_N, False, P2.DOMAIN, verify_fn=None)
    if [task_dump_legacy_json(t) for t in tasks] != [task_dump_legacy_json(t) for t in regenerated]:
        raise ValueError("task file is not what the registered seed and corrected oracle generate")

    # OCR rows are the existing recorder's token rows. They must be complete,
    # in generation order, and bound to the manifest page for the same task.
    ocr_raw = load_jsonl(p["ocr"])
    if len(ocr_raw) != len(tasks) or [r.get("task_id") for r in ocr_raw] != [t.task_id for t in tasks]:
        raise ValueError("OCR record is incomplete, reordered, duplicated, or has extra rows")
    boxes = template_boxes()
    ocr_rows = []
    for task, raw in zip(tasks, ocr_raw, strict=True):
        if raw.get("page_sha256") != manifest["pages"][task.task_id]:
            raise ValueError(f"OCR row for {task.task_id} is bound to the wrong page")
        fields = ocr_fields(raw, boxes, strict_evidence=True)
        ocr_rows.append(task_row(task, fields, predict(fields, verify),
                                 strict_scorer=score_predictions, contract_scorer=score_contract))

    donut_raw = {condition: load_jsonl_strict(p[key]) for condition, key in
                 (("image", "donut"), ("wrong_page", "donut_wrong"), ("blank", "donut_blank"))}
    donut_accounting = {}
    for condition, rows in donut_raw.items():
        donut_accounting[condition] = validate_donut_rows(rows, tasks, manifest, condition)
        require_model_inference(rows, f"donut {condition}")
    donut_comp = completions_by_task(donut_raw["image"], tasks, manifest, "image")
    wrong_comp = completions_by_task(donut_raw["wrong_page"], tasks, manifest, "wrong_page")
    blank_comp = completions_by_task(donut_raw["blank"], tasks, manifest, "blank")["blank"]
    donut_rows = field_reader_rows(tasks, donut_comp)
    wrong_rows = field_reader_rows(tasks, wrong_comp)
    blank_rows = field_reader_rows(tasks, {t.task_id: blank_comp for t in tasks})

    vlm_status: dict[str, Any] = {"status": "not run", "reason": "no recorded complete first-40 grid"}
    vlm_rows: list[dict[str, Any]] = []
    if os.path.exists(p["vlm"]):
        vlm_raw = load_jsonl_strict(p["vlm"])
        vlm_info = validate_vlm_rows(vlm_raw, tasks, manifest, P2.VLM_N)
        vlm_comp: dict[str, dict[str, str]] = {}
        for row in vlm_raw:
            vlm_comp.setdefault(str(row["task_id"]), {})[str(row["field"])] = str(row["completion"])
        vlm_rows = field_reader_rows(tasks[:P2.VLM_N], vlm_comp)
        vlm_status = vlm_info | {"status": "measured replay"}

    floors = floor_rows(tasks)
    arms_rows = {"pass_always": floors["always_pass"], "flag_every_type": floors["flag_every_type"],
                 "ocr_template": ocr_rows, "donut_docvqa": donut_rows,
                 "donut_docvqa_wrong_page": wrong_rows, "donut_docvqa_blank": blank_rows}
    arms = {name: arm_summary(rows, P2.BOOTSTRAP_B, P2.BOOTSTRAP_SEED)
            for name, rows in arms_rows.items()}
    if vlm_rows:
        arms["smolvlm500m_first40"] = arm_summary(vlm_rows, P2.BOOTSTRAP_B, P2.BOOTSTRAP_SEED)

    donut_bits, pass_bits = _bits(donut_rows), _bits(floors["always_pass"])
    h1 = _exact_contrast(donut_bits, pass_bits)
    exact_h2 = contrast(ocr_rows, donut_rows, P2.BOOTSTRAP_B, P2.BOOTSTRAP_SEED)["exact_instance_multiset"]
    h3row = contrast(donut_rows, wrong_rows, P2.BOOTSTRAP_B, P2.BOOTSTRAP_SEED)["field_match_filled"]

    audit_files = sorted(Path(results_dir, "i9-image").glob(f"{tag_of(P2.TEST_SEED, P2.TEST_N)}.audit-*.jsonl"))
    audit_status: dict[str, Any] = {}
    audit_vectors: dict[str, list[bool]] = {}
    for file in audit_files:
        arm = file.name.rsplit(".audit-", 1)[1].removesuffix(".jsonl")
        rows = load_jsonl_strict(file)
        validate_audit_rows(rows, tasks, manifest, [arm])
        require_model_inference(rows, f"audit {arm}")
        require_audit_pin(arm, rows)
        require_audit_prompt_binding(rows, arm)
        parsed = audit_rows_by_arm(rows, tasks, [arm])[arm]
        audit_status[arm] = parsed["accounting"] | {"status": parsed["status"]}
        if parsed["status"] == "measured":
            audit_vectors[arm] = parsed["exact"]
            arms[arm] = arm_summary(parsed["rows"], P2.BOOTSTRAP_B, P2.BOOTSTRAP_SEED)
    if P2.BASE_AUDIT_ARM not in audit_vectors:
        audit_status.setdefault(P2.BASE_AUDIT_ARM, {"status": "not run", "reason": "no exact pin plus real measurement bundle/custody evidence"})
    h4row = None
    if P2.BASE_AUDIT_ARM in audit_vectors:
        # The vector is enough for exact contrast, while the interval is page-bootstrapped.
        h4exact = _exact_contrast(audit_vectors[P2.BASE_AUDIT_ARM], pass_bits)
        h4row = {"diff": h4exact["difference"], "ci95": h4exact["ci95"],
                 "sign_flip_p": sign_flip_p([float(a) - float(b) for a, b in zip(audit_vectors[P2.BASE_AUDIT_ARM], pass_bits, strict=True)],
                                            P2.SIGN_FLIP_DRAWS, P2.SIGN_FLIP_SEED),
                 "n_tasks": h4exact["n"]}

    raw_sign = {"H2": exact_h2["sign_flip_p"], "H3": h3row["sign_flip_p"],
                "H4": None if h4row is None else h4row["sign_flip_p"]}
    holm = holm_adjust(raw_sign, P2.HOLM_FAMILY)
    hypotheses = {
        "H1": {"supported": h1["exact_p"] < P2.ALPHA and h1["ci95"][0] > 0,
               "observed": h1},
        "H2": _positive_h2h4(exact_h2, holm["H2"]),
        "H3": _positive_h2h4(h3row, holm["H3"]),
        "H4": {"supported": None, "reason": "not evaluated", "observed": None}
              if h4row is None else _positive_h2h4(h4row, holm["H4"]),
    }
    records = {k: {"file": os.path.relpath(p[k], results_dir), "sha256": sha256_file(p[k])}
               for k in ("ocr", "donut", "donut_wrong", "donut_blank")}
    if vlm_rows:
        records["vlm"] = {"file": os.path.relpath(p["vlm"], results_dir), "sha256": sha256_file(p["vlm"])}
    return {
        "study": "I9-IMG 2",
        "status": "measured replay of complete recorded rows" if audit_files else "reader-only partial replay; auditors not run",
        "protocol": {"status": P2.PROTOCOL_STATUS, "seed": P2.TEST_SEED, "n": P2.TEST_N,
                     "vlm_n": P2.VLM_N, "domain": P2.DOMAIN, "freeze_tag": P2.FREEZE_TAG,
                     "label_oracle": "corrected verify()", "questions": P2.QUESTIONS,
                     "donut_model": P2.DONUT_MODEL, "donut_revision": P2.DONUT_REVISION,
                     "bootstrap": {"B": P2.BOOTSTRAP_B, "seed": P2.BOOTSTRAP_SEED, "unit": "page"}},
        "data": {"tasks_sha256": sha256_file(p["tasks"]), "pages_manifest_sha256": sha256_file(p["pages"]),
                 "n_tasks": len(tasks), "blank_input_sha256": blank_input_sha256()},
        "arms": arms,
        "hypotheses": hypotheses,
        "contrasts": {"donut_minus_pass_exact": h1,
                      "ocr_minus_donut": contrast(ocr_rows, donut_rows, P2.BOOTSTRAP_B, P2.BOOTSTRAP_SEED),
                      "donut_minus_wrong_page": contrast(donut_rows, wrong_rows, P2.BOOTSTRAP_B, P2.BOOTSTRAP_SEED),
                      "donut_minus_blank": contrast(donut_rows, blank_rows, P2.BOOTSTRAP_B, P2.BOOTSTRAP_SEED)},
        "by_class": {"donut_docvqa": by_class(tasks, donut_rows), "ocr_template": by_class(tasks, ocr_rows)},
        "by_field": {"donut_docvqa": by_field(donut_rows), "wrong_page": by_field(wrong_rows),
                     "blank": by_field(blank_rows)},
        "records": records,
        "row_accounting": {"audit": audit_status, "smolvlm500m": vlm_status,
                           "donut": donut_accounting,
                           "ocr": {"required_rows": len(tasks), "rows": len(ocr_raw),
                                   "complete": True, "missing": 0, "extra": 0, "unavailable": 0},
                           "floors_reported_beside_every_table": ["pass_always", "flag_every_type"]},
    }


def _write_json(path: str, obj: Mapping[str, Any]) -> None:
    with open(path, "w", encoding="utf-8") as f:
        json.dump(obj, f, indent=2, sort_keys=True, allow_nan=False)
        f.write("\n")


@click.group()
def cli() -> None:
    """I9-IMG 2 prefreeze machinery. No command here calls a model."""


@cli.command()
@click.option("--results", "results_dir", default="../results")
@click.option("--dir", "page_dir", default=None)
@click.option("--spend-test-seed", is_flag=True)
def pages(results_dir: str, page_dir: str | None, spend_test_seed: bool) -> None:
    """Future one-time generation command; refuses unless freeze custody is exact."""
    page_dir = page_dir or f"../forge/data/i9-image/{tag_of(P2.TEST_SEED, P2.TEST_N)}"
    try:
        manifest = generate_pages_once(results_dir, page_dir, spend_test_seed)
    except FreezePreconditionError as exc:
        raise click.ClickException(str(exc)) from exc
    click.echo(f"wrote {manifest['n']} corrected-oracle tasks and pages; this message is unreachable prefreeze")


@cli.command("donut-record")
@click.option("--condition", type=click.Choice(["image", "wrong_page", "blank"]), required=True)
@click.option("--validate-only", type=click.Path(exists=True, dir_okay=False), default=None)
@click.option("--results", "results_dir", default="../results")
def donut_record(condition: str, validate_only: str | None, results_dir: str) -> None:
    """Validate Donut record schema offline; inference execution is not implemented here."""
    try:
        if validate_only:
            p = paths_v2(results_dir)
            rows = load_jsonl_strict(validate_only)
            tasks = load_tasks(p["tasks"])
            with open(p["pages"], encoding="utf-8") as f:
                manifest = json.load(f)
            info = validate_donut_rows(rows, tasks, manifest, condition)
            require_model_inference(rows, f"donut {condition}")
            click.echo(f"ok: complete schema-valid Donut {condition} record ({info['rows']} rows); no inference performed")
            return
        errors = measurement_custody_errors(results_dir)
        if errors:
            raise ValueError("donut-record custody refuses measurement: " + "; ".join(errors))
    except (OSError, ValueError, FreezePreconditionError) as exc:
        raise click.ClickException(str(exc)) from exc
    raise click.ClickException(
        "donut-record inference is outside this prefreeze machinery lane: owner-authorized freeze, "
        "exact runtime pins, and a real recording bundle are absent; no model was loaded or called")


@cli.command("audit-record")
@click.option("--validate-only", type=click.Path(exists=True, dir_okay=False), default=None)
@click.option("--arm", default=None)
@click.option("--results", "results_dir", default="../results")
def audit_record(validate_only: str | None, arm: str | None, results_dir: str) -> None:
    """Validate audit row schema/custody offline; no auditor inference occurs."""
    try:
        if validate_only and arm:
            p = paths_v2(results_dir)
            rows = load_jsonl_strict(validate_only)
            tasks = load_tasks(p["tasks"])
            with open(p["pages"], encoding="utf-8") as f:
                manifest = json.load(f)
            info = validate_audit_rows(rows, tasks, manifest, [arm])
            require_model_inference(rows, f"audit {arm}")
            require_audit_pin(arm, rows)
            require_audit_prompt_binding(rows, arm)
            click.echo(f"ok: complete schema-valid audit record for {arm} ({info['rows']} rows); no inference performed")
            return
        raise ValueError("audit-record requires --validate-only plus --arm in this prefreeze machinery lane")
    except (OSError, ValueError) as exc:
        raise click.ClickException(str(exc)) from exc


@cli.command()
@click.option("--results", "results_dir", default="../results")
@click.option("--out", default=None)
@click.option("--check", default=None)
@click.option("--verify-pages", is_flag=True)
def study(results_dir: str, out: str | None, check: str | None, verify_pages: bool) -> None:
    """Offline replay/check. Missing artifacts are a clean fail-closed refusal."""
    if check and not os.path.exists(check):
        raise click.ClickException(f"{check} is absent: I9-IMG 2 is NOT_RUN; no outcome is fabricated")
    try:
        result = compute_study(results_dir)
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        raise click.ClickException(f"I9-IMG 2 study refuses incomplete or absent evidence: {exc}") from exc
    if verify_pages:
        p = paths_v2(results_dir)
        with open(p["pages"], encoding="utf-8") as f:
            manifest = json.load(f)
        bad = [t.task_id for t in load_tasks(p["tasks"])
               if hashlib.sha256(render(t)).hexdigest() != manifest["pages"][t.task_id]]
        if bad:
            raise click.ClickException(f"{len(bad)} pages do not re-render to the manifest")
    if check:
        with open(check, encoding="utf-8") as f:
            want = json.load(f)
        hard = [key for key in sorted(set(want) | set(result)) if want.get(key) != result.get(key)]
        if hard:
            raise click.ClickException(f"{check} differs on: {', '.join(hard)}")
        click.echo(f"ok: {check} matches recorded rows on the complete deterministic artifact")
        return
    if out:
        _write_json(out, result)
        click.echo(f"wrote {out}")
    else:
        click.echo(json.dumps({"status": result["status"], "hypotheses": result["hypotheses"]}, indent=2, sort_keys=True))


if __name__ == "__main__":
    cli()
