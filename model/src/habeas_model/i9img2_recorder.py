"""I9-IMG 2 recording bridge: job-bundle export and raw-capture admission.

`export` writes a label-free bundle (page PNGs, page hashes, questions, model
pins) for `cloud/i9img2_infer.py`. `admit` turns the raw capture that runner
returns into the registered row files, binding every row to the manifest page
hash, the registered prompt, the pinned model revision, the raw capture bytes
and the git custody state. Neither command loads a model.

For the test seed the bundle is built only from the committed seed-4409 task
file and pages manifest, after `measurement_custody_errors` is empty. A
development seed (3101-3103) builds a rehearsal bundle outside `results/`.
"""
from __future__ import annotations

import hashlib
import json
import os
from collections.abc import Mapping, Sequence
from typing import Any

import click
from habeas_forge import i9_layout as L
from habeas_forge.schema import Task, task_dump_legacy_json

from . import i9_protocol as P1
from . import i9_protocol_2 as P2
from . import i9_protocol_2r as R
from .i9_common import load_tasks, render, sha256_file, wrong_page_perm
from .i9_image_2_paths import paths_v2
from .i9img2_custody import _git_runner, _runner_text, measurement_custody_errors
from .i9img2_records import (
    DONUT_ROW_SCHEMA,
    RECORDING_CONTRACT,
    VLM_ROW_SCHEMA,
    blank_input_sha256,
    donut_prompt_sha256,
    sha256_text,
    vlm_prompt_sha256,
)
from .schema import SYSTEM_PROMPT

RECORDED_BY = "habeas_model.i9img2_recorder"
RECORDER_VERSION = "1"
JOB_SCHEMA = "habeas.i9img2-job/v1"
RAW_SCHEMA = "habeas.i9img2-raw-capture/v1"


def canonical_sha256(obj: Any) -> str:
    return sha256_text(json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False))


def build_job(tasks: Sequence[Task], page_hashes: Mapping[str, str]) -> dict[str, Any]:
    """The label-free bundle description. Holds no form field and no verdict."""
    n = len(tasks)
    return {"schema": JOB_SCHEMA, "page_size": list(L.PAGE), "field_keys": list(L.FIELD_KEYS),
            "questions": dict(P2.QUESTIONS), "questions_abstain": R.abstain_questions(),
            "abstain_keys": R.abstain_keys(), "blank_input_sha256": blank_input_sha256(),
            "pages": [{"task_id": t.task_id, "sha256": page_hashes[t.task_id]} for t in tasks],
            "wrong_page": wrong_page_perm(n, P2.WRONG_PAGE_SEED),
            "audit": {"system": SYSTEM_PROMPT, "prompt": P2.AUDIT_PROMPT,
                      "max_new_tokens": R.AUDIT_MAX_NEW_TOKENS},
            "readers": R.reader_pins()}


def custody_digest(results_dir: str) -> str:
    """Digest of the git custody facts a registered record is admitted under."""
    p = paths_v2(results_dir)
    _c, head = _runner_text(_git_runner, ["rev-parse", "HEAD"])
    _c, tag_object = _runner_text(_git_runner, ["rev-parse", f"refs/tags/{P2.FREEZE_TAG}"])
    _c, tag_commit = _runner_text(_git_runner, ["rev-parse", f"{P2.FREEZE_TAG}^{{commit}}"])
    return canonical_sha256({"freeze_tag": P2.FREEZE_TAG, "tag_object": tag_object,
                             "tag_commit": tag_commit, "admitted_at_commit": head,
                             "tasks_sha256": sha256_file(p["tasks"]),
                             "pages_manifest_sha256": sha256_file(p["pages"])})


def load_raw(path: str, arm: str, condition: str) -> dict[tuple[str, str], dict[str, Any]]:
    out: dict[tuple[str, str], dict[str, Any]] = {}
    with open(path, encoding="utf-8") as f:
        for line_no, line in enumerate(f, 1):
            row = json.loads(line)
            if row.get("schema") != RAW_SCHEMA or row.get("arm") != arm or row.get("condition") != condition:
                raise ValueError(f"{path}:{line_no}: not a raw capture row for {arm}/{condition}")
            key = (str(row["task_id"]), str(row["field"]))
            if key in out:
                raise ValueError(f"{path}:{line_no}: duplicate raw capture cell {key}")
            out[key] = row
    return out


def require_raw_meta(meta: Mapping[str, Any], arm: str, job_sha256: str) -> None:
    pin = R.reader_pins()[arm]
    if meta.get("arm") != arm or meta.get("model") != pin["model"] or meta.get("revision") != pin["revision"]:
        raise ValueError(f"{arm}: raw meta model or revision is not the registered pin")
    if meta.get("loaded_commit") not in (None, pin["revision"]):
        raise ValueError(f"{arm}: loaded commit is not the registered revision")
    if meta.get("job_sha256") != job_sha256:
        raise ValueError(f"{arm}: raw capture was not recorded from this job bundle")
    if meta.get("decoding") != {"do_sample": False, "num_beams": 1}:
        raise ValueError(f"{arm}: decoding is not the registered greedy decoding")


def reader_rows(raw: Mapping[tuple[str, str], Mapping[str, Any]], tasks: Sequence[Task],
                page_hashes: Mapping[str, str], arm: str, condition: str, n_pages: int,
                bundle_sha256: str, custody_sha256: str, packages: Mapping[str, str],
                kind: str = "reader") -> list[dict[str, Any]]:
    """Registered-order rows for one reader arm and condition. A missing raw
    cell is a refusal; nothing is filled in."""
    pin = R.reader_pins()[arm]
    donut = pin["kind"] == "donut"
    perm = wrong_page_perm(len(tasks), P2.WRONG_PAGE_SEED)
    abstain = condition == R.ABSTAIN_CONDITION
    keys = R.abstain_keys() if abstain else list(L.FIELD_KEYS)
    if condition == "blank":
        grid = [("blank", k, blank_input_sha256()) for k in keys]
    else:
        grid = []
        for i, t in enumerate(tasks[:n_pages]):
            shown = tasks[perm[i]].task_id if condition == "wrong_page" else t.task_id
            grid += [(t.task_id, k, page_hashes[shown]) for k in keys]
    rows = []
    for pos, (task_id, field, shown_sha) in enumerate(grid):
        cell = raw.get((task_id, field))
        if cell is None:
            raise ValueError(f"{arm} {condition}: raw capture lacks {task_id}/{field}")
        if cell["shown_sha256"] != shown_sha:
            raise ValueError(f"{arm} {condition}: {task_id}/{field} was recorded from another input")
        completion = cell["completion"]
        if not isinstance(completion, str):
            raise ValueError(f"{arm} {condition}: {task_id}/{field} completion is not a string")
        provenance: dict[str, Any] = {
            "recorded_by": RECORDED_BY, "recording_contract": RECORDING_CONTRACT,
            "evidence_role": "model_inference", "model": pin["model"], "revision": pin["revision"],
            "prompt_sha256": donut_prompt_sha256(field) if donut else
            R.abstain_prompt_sha256(field) if abstain else vlm_prompt_sha256(field)}
        row: dict[str, Any] = {"index": pos, "task_id": task_id, "field": field,
                               "page_sha256": shown_sha, "input_sha256": shown_sha,
                               "completion": completion, "prompt_tokens": int(cell["prompt_tokens"]),
                               "completion_tokens": int(cell["completion_tokens"])}
        if donut:
            row |= {"schema": DONUT_ROW_SCHEMA, "condition": condition}
        else:
            empty = completion == "" and row["completion_tokens"] == 0
            provenance |= {"recorder_version": RECORDER_VERSION,
                           "capture_event": "empty_capture" if empty else "completed",
                           "measurement_bundle_sha256": bundle_sha256, "custody_sha256": custody_sha256,
                           "package_versions": dict(packages)}
            if kind == "p2_vlm":
                row["schema"] = VLM_ROW_SCHEMA
            else:
                row |= {"schema": R.READER_ROW_SCHEMA, "condition": condition}
        row["provenance"] = provenance
        rows.append(row)
    return rows


def write_rows(path: str, rows: Sequence[Mapping[str, Any]]) -> None:
    with open(path, "x", encoding="utf-8") as f:
        for row in rows:
            f.write(json.dumps(row, sort_keys=True, ensure_ascii=False) + "\n")


def ocr_capture(tasks: Sequence[Task], pngs: Mapping[str, bytes], page_hashes: Mapping[str, str],
                custody_sha256: str) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Run the registered OCR engine on every page; rows and meta in the
    I9-IMG 2 v2 shapes. Needs the `ocr` extra."""
    import io
    import platform
    import time
    from importlib import metadata

    import numpy as np
    import rapidocr_onnxruntime
    from PIL import Image
    from rapidocr_onnxruntime import RapidOCR

    from .i9_read import MARK_BOXES, ink, template_boxes
    from .i9img2_records import OCR_META_SCHEMA, OCR_ROW_SCHEMA

    model_dir = os.path.join(os.path.dirname(rapidocr_onnxruntime.__file__), "models")
    models = {name: sha256_file(os.path.join(model_dir, name))
              for name in sorted(os.listdir(model_dir)) if name.endswith(".onnx")}
    packages = {k: metadata.version(k) for k in
                ("rapidocr-onnxruntime", "onnxruntime", "opencv-python", "numpy", "pillow")}
    grid = canonical_sha256({t.task_id: page_hashes[t.task_id] for t in tasks})
    engine_config = "RapidOCR() defaults"
    bundle = canonical_sha256({"engine": P1.OCR_ENGINE, "engine_config": engine_config,
                               "packages": packages, "models": models, "page_hashes_sha256": grid})
    boxes = template_boxes()
    engine = RapidOCR()
    rows: list[dict[str, Any]] = []
    for i, t in enumerate(tasks):
        img = Image.open(io.BytesIO(pngs[t.task_id])).convert("RGB")
        w0, c0 = time.perf_counter(), time.process_time()
        result, _ = engine(np.array(img))
        lines = [{"x0": round(min(q[0] for q in box)), "y0": round(min(q[1] for q in box)),
                  "x1": round(max(q[0] for q in box)), "y1": round(max(q[1] for q in box)),
                  "text": text, "conf": round(float(conf), 4)} for box, text, conf in result or []]
        marks = {b: ink(img, boxes[b]) for b in MARK_BOXES}
        sha = page_hashes[t.task_id]
        rows.append({"schema": OCR_ROW_SCHEMA, "index": i, "task_id": t.task_id, "page_sha256": sha,
                     "input_sha256": sha, "lines": sorted(lines, key=lambda r: (r["y0"], r["x0"])),
                     "ink": marks, "wall_s": round(time.perf_counter() - w0, 3),
                     "cpu_s": round(time.process_time() - c0, 3),
                     "capture_event": "completed" if lines or any(marks.values()) else "empty_capture",
                     "provenance": {"recorded_by": RECORDED_BY, "recorder_version": RECORDER_VERSION,
                                    "recording_contract": RECORDING_CONTRACT,
                                    "evidence_role": "machine_capture", "engine": P1.OCR_ENGINE,
                                    "measurement_bundle_sha256": bundle, "custody_sha256": custody_sha256}})
    meta = {"schema": OCR_META_SCHEMA, "engine": P1.OCR_ENGINE, "engine_config": engine_config,
            "packages": packages, "models": models, "rows": len(rows), "registered_rows": len(tasks),
            "recorded_by": RECORDED_BY, "recorder_version": RECORDER_VERSION,
            "evidence_role": "machine_capture", "measurement_bundle_sha256": bundle,
            "custody_sha256": custody_sha256, "page_hashes_sha256": grid,
            "platform": platform.platform(), "gpu": "none", "external_cost_usd": 0,
            "cpu_s_sum": sum(float(r["cpu_s"]) for r in rows),
            "wall_s_sum": sum(float(r["wall_s"]) for r in rows)}
    return rows, meta


@click.group()
def cli() -> None:
    """Export a label-free job bundle; admit the raw capture it returns."""


@cli.command("ocr-record")
@click.option("--results", "results_dir", default="../results")
def ocr_record(results_dir: str) -> None:
    """Record the template-OCR arm on the committed seed pages. Runs once."""
    try:
        errors = measurement_custody_errors(results_dir)
        if errors:
            raise ValueError("ocr-record refuses measurement custody: " + "; ".join(errors))
        p = paths_v2(results_dir)
        tasks = load_tasks(p["tasks"])
        with open(p["pages"], encoding="utf-8") as f:
            hashes = json.load(f)["pages"]
        pngs = {t.task_id: render(t) for t in tasks}
        if any(hashlib.sha256(png).hexdigest() != hashes[t] for t, png in pngs.items()):
            raise ValueError("pages do not re-render to the manifest")
        rows, meta = ocr_capture(tasks, pngs, hashes, custody_digest(results_dir))
        write_rows(p["ocr"], rows)
        with open(p["ocr"] + ".meta.json", "x", encoding="utf-8") as f:
            json.dump(meta, f, indent=2, sort_keys=True)
            f.write("\n")
    except (OSError, ValueError) as exc:
        raise click.ClickException(str(exc)) from exc
    click.echo(f"recorded {len(rows)} OCR rows -> {p['ocr']}")


@cli.command()
@click.option("--out", "out_dir", required=True, type=click.Path(file_okay=False))
@click.option("--dev-seed", type=int, default=None, help="Rehearsal bundle from a development seed.")
@click.option("--dev-n", type=int, default=12)
@click.option("--results", "results_dir", default="../results")
def export(out_dir: str, dev_seed: int | None, dev_n: int, results_dir: str) -> None:
    """Write job.json and pages/ for the inference runner."""
    if dev_seed is not None:
        if dev_seed not in P1.DEV_SEEDS:
            raise click.ClickException("a rehearsal bundle may use only a registered development seed")
        from habeas_forge.cli import make_tasks
        tasks = make_tasks(dev_seed, dev_n, False, P2.DOMAIN, verify_fn=None)
        pngs = {t.task_id: render(t) for t in tasks}
    else:
        errors = measurement_custody_errors(results_dir)
        if errors:
            raise click.ClickException("export refuses measurement custody: " + "; ".join(errors))
        p = paths_v2(results_dir)
        tasks = load_tasks(p["tasks"])
        with open(p["pages"], encoding="utf-8") as f:
            manifest = json.load(f)
        pngs = {t.task_id: render(t) for t in tasks}
        bad = [t for t, png in pngs.items() if hashlib.sha256(png).hexdigest() != manifest["pages"][t]]
        if bad or len(tasks) != P2.TEST_N:
            raise click.ClickException(f"{len(bad)} pages do not re-render to the manifest")
    hashes = {t: hashlib.sha256(png).hexdigest() for t, png in pngs.items()}
    os.makedirs(os.path.join(out_dir, "pages"))
    for task_id, png in pngs.items():
        with open(os.path.join(out_dir, "pages", task_id + ".png"), "xb") as f:
            f.write(png)
    with open(os.path.join(out_dir, "job.json"), "x", encoding="utf-8") as f:
        json.dump(build_job(tasks, hashes), f, indent=2, sort_keys=True)
        f.write("\n")
    if dev_seed is not None:
        with open(os.path.join(out_dir, "tasks.dev.jsonl"), "x", encoding="utf-8") as f:
            for t in tasks:
                f.write(task_dump_legacy_json(t) + "\n")
    click.echo(f"wrote {len(tasks)} pages and job.json to {out_dir}")


@cli.command()
@click.option("--job", "job_path", required=True, type=click.Path(exists=True, dir_okay=False))
@click.option("--raw", "raw_dir", required=True, type=click.Path(exists=True, file_okay=False))
@click.option("--arm", required=True)
@click.option("--results", "results_dir", default="../results")
def admit(job_path: str, raw_dir: str, arm: str, results_dir: str) -> None:
    """Admit one arm's raw capture as registered rows. Refuses on any gap."""
    try:
        errors = measurement_custody_errors(results_dir)
        if errors:
            raise ValueError("admission refuses measurement custody: " + "; ".join(errors))
        p = paths_v2(results_dir)
        tasks = load_tasks(p["tasks"])
        with open(p["pages"], encoding="utf-8") as f:
            hashes = json.load(f)["pages"]
        with open(job_path, encoding="utf-8") as f:
            job = json.load(f)
        if job != build_job(tasks, hashes):
            raise ValueError("job bundle is not the bundle the committed seed files generate")
        with open(os.path.join(raw_dir, f"{arm}.meta.json"), encoding="utf-8") as f:
            meta = json.load(f)
        require_raw_meta(meta, arm, sha256_file(job_path))
        custody = custody_digest(results_dir)
        written = []
        plan = R.record_plan(arm, results_dir)
        for step in plan:
            condition = step["condition"]
            raw_path = os.path.join(raw_dir, f"{arm}.{condition}.raw.jsonl")
            if step["kind"] == "audit":
                rows = R.audit_rows(load_raw(raw_path, arm, condition), tasks, hashes, arm,
                                    sha256_file(raw_path), custody, RECORDED_BY)
            else:
                rows = reader_rows(load_raw(raw_path, arm, condition), tasks, hashes, arm, condition,
                                   step["n"], sha256_file(raw_path), custody, meta["packages"],
                                   step["kind"])
            write_rows(step["path"], rows)
            written.append((step["path"], len(rows)))
        meta_out = R.arm_meta_path(arm, results_dir)
        with open(meta_out, "x", encoding="utf-8") as f:
            json.dump({"schema": R.READER_META_SCHEMA, "arm": arm, "raw_meta": meta,
                       "custody_sha256": custody, "recorded_by": RECORDED_BY,
                       "recorder_version": RECORDER_VERSION,
                       "raw_capture_sha256": {s["condition"]: sha256_file(
                           os.path.join(raw_dir, f"{arm}.{s['condition']}.raw.jsonl")) for s in plan},
                       "records": {os.path.basename(o): n for o, n in written}},
                      f, indent=2, sort_keys=True)
            f.write("\n")
    except (OSError, ValueError, KeyError) as exc:
        raise click.ClickException(str(exc)) from exc
    for out, n in written:
        click.echo(f"admitted {n} rows -> {out}")


if __name__ == "__main__":
    cli()
