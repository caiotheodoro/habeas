"""I9-IMG 3 custody, page generation, bundle export, OCR recording, admission.

Run every command from the repository root. The seed is spent once, from a
commit that descends from the pushed `i9img3-protocol` tag, with the frozen
files byte-identical to the tag.
"""
from __future__ import annotations

import hashlib
import io
import json
import os
import subprocess
from collections.abc import Sequence
from typing import Any

import click
from habeas_forge import i9_layout as L
from habeas_forge.i9_layout_b import draw_b, render_b, scan_like
from habeas_forge.schema import Task, task_dump_legacy_json

from . import i9_protocol_2 as P2
from . import i9_protocol_3 as P
from .i9_common import load_tasks, render, sha256_file, wrong_page_perm
from .i9img2_records import blank_input_sha256, sha256_text
from .schema import SYSTEM_PROMPT

FROZEN = ("model/src/habeas_model/i9_protocol_3.py", "model/src/habeas_model/i9_tolerant.py",
          "model/src/habeas_model/i9_image_3.py", "model/src/habeas_model/i9img3_recorder.py",
          "forge/src/habeas_forge/i9_layout_b.py", "cloud/i9img2_infer.py")
JOB_SCHEMA = "habeas.i9img2-job/v1"       # the runner's bundle format, unchanged
RAW_SCHEMA = "habeas.i9img2-raw-capture/v1"
ROW_SCHEMA = "habeas.i9img3-reader-row/v1"
RUNNER_CONDITION = {"plain": "image", "empty": "image_abstain"}


def _git(*args: str) -> tuple[int, str]:
    r = subprocess.run(["git", *args], capture_output=True, text=True, check=False)
    return r.returncode, r.stdout.strip()


def d_results(results_dir: str) -> str:
    return os.path.join(results_dir, "i9-image-3")


def tasks_path(results_dir: str) -> str:
    return os.path.join(d_results(results_dir), f"v3-seed{P.TEST_SEED}-n{P.TEST_N}.tasks.jsonl")


def manifest_path(results_dir: str) -> str:
    return os.path.join(d_results(results_dir), f"v3-seed{P.TEST_SEED}-n{P.TEST_N}.pages.json")


def freeze_errors(remote: bool = True) -> list[str]:
    """Tag, ancestry and frozen-byte facts. `remote` also asks origin for the tag."""
    errors = []
    if P.PROTOCOL_STATUS != "registered":
        errors.append("protocol is not registered")
    code, tag_commit = _git("rev-parse", f"{P.FREEZE_TAG}^{{commit}}")
    if code != 0:
        return [*errors, f"tag {P.FREEZE_TAG} does not exist"]
    if _git("cat-file", "-t", P.FREEZE_TAG)[1] != "tag":
        errors.append("freeze tag is not annotated")
    if _git("merge-base", "--is-ancestor", tag_commit, "HEAD")[0] != 0:
        errors.append("HEAD does not descend from the freeze tag")
    for path in FROZEN:
        if _git("diff", "--quiet", P.FREEZE_TAG, "HEAD", "--", path)[0] != 0:
            errors.append(f"{path} differs from the freeze tag")
        if _git("diff", "--quiet", "HEAD", "--", path)[0] != 0:
            errors.append(f"{path} has uncommitted changes")
    if remote:
        _c, tag_obj = _git("rev-parse", f"refs/tags/{P.FREEZE_TAG}")
        _c, listing = _git("ls-remote", "origin", f"refs/tags/{P.FREEZE_TAG}")
        if tag_obj not in listing.split():
            errors.append(f"{P.FREEZE_TAG} is not on origin with the local tag object")
    return errors


def seed_ancestry_errors(results_dir: str) -> list[str]:
    """The commit that added the task file descends from the freeze tag."""
    errors = freeze_errors(remote=False)
    _c, top = _git("rev-parse", "--show-toplevel")
    rel = os.path.relpath(os.path.abspath(tasks_path(results_dir)), top)
    _c, added = _git("-C", top, "log", "--diff-filter=A", "--format=%H", "--", rel)
    if not added:
        return [*errors, "no commit adds the seed task file"]
    _c, tag_commit = _git("rev-parse", f"{P.FREEZE_TAG}^{{commit}}")
    first = added.split()[-1]
    if first == tag_commit or _git("merge-base", "--is-ancestor", tag_commit, first)[0] != 0:
        errors.append("the seed task file was not added after the freeze tag")
    return errors


def page_bytes(task: Task, pageset: str) -> bytes:
    if pageset == "A":
        return render(task)
    clean = render_b(task.form)
    return clean if pageset == "B" else scan_like(clean, P.SCAN_SEED)


def make_pages(seed: int, n: int, page_dir: str) -> tuple[list[Task], dict[str, dict[str, str]]]:
    from habeas_forge.cli import make_tasks
    tasks = make_tasks(seed, n, False, P.DOMAIN, verify_fn=None)
    shas: dict[str, dict[str, str]] = {}
    for ps in P.PAGESETS:
        os.makedirs(os.path.join(page_dir, ps), exist_ok=True)
        shas[ps] = {}
        for t in tasks:
            png = page_bytes(t, ps)
            with open(os.path.join(page_dir, ps, f"{t.task_id}.png"), "wb") as f:
                f.write(png)
            shas[ps][t.task_id] = hashlib.sha256(png).hexdigest()
    return tasks, shas


def build_job(tasks: Sequence[Task], shas: dict[str, str], variant: int, n: int) -> dict[str, Any]:
    """One label-free bundle description in the runner's format: `image` asks
    the plain questions and `image_abstain` the empty-condition questions."""
    pins = {arm: {"kind": "chat", **pin, "max_new_tokens": P.MAX_NEW_TOKENS} for arm, pin in P.READERS.items()}
    return {"schema": JOB_SCHEMA, "page_size": list(L.PAGE), "field_keys": list(L.FIELD_KEYS),
            "questions": P.questions(variant, "plain"), "questions_abstain": P.questions(variant, "empty"),
            "abstain_keys": list(L.FIELD_KEYS), "blank_input_sha256": blank_input_sha256(),
            "pages": [{"task_id": t.task_id, "sha256": shas[t.task_id]} for t in tasks[:n]],
            "wrong_page": wrong_page_perm(n, P2.WRONG_PAGE_SEED),
            "audit": {"system": SYSTEM_PROMPT, "prompt": P2.AUDIT_PROMPT, "max_new_tokens": 768},
            "readers": pins}


def job_cells() -> list[tuple[str, int, int]]:
    """Distinct (page set, wording, pages) bundles over all arms."""
    seen: dict[tuple[str, int], int] = {}
    for arm in P.READERS:
        for ps, v, n in P.grid(arm):
            seen[(ps, v)] = max(seen.get((ps, v), 0), n)
    return [(ps, v, n) for (ps, v), n in sorted(seen.items())]


@click.group()
def cli() -> None:
    pass


@cli.command()
@click.option("--results", "results_dir", default="results")
@click.option("--pages", "page_dir", required=True)
@click.option("--spend-test-seed", is_flag=True)
def generate(results_dir: str, page_dir: str, spend_test_seed: bool) -> None:
    """Spend seed 5521 once."""
    errors = freeze_errors(remote=True)
    if not spend_test_seed:
        errors.append("--spend-test-seed is absent")
    if _git("status", "--porcelain")[1]:
        errors.append("working tree is not clean")
    for path in (tasks_path(results_dir), manifest_path(results_dir), page_dir):
        if os.path.lexists(path):
            errors.append(f"{path} already exists")
    if errors:
        raise click.ClickException("refusing to generate: " + "; ".join(errors))
    os.makedirs(d_results(results_dir), exist_ok=True)
    tasks, shas = make_pages(P.TEST_SEED, P.TEST_N, page_dir)
    with open(tasks_path(results_dir), "x", encoding="utf-8") as f:
        for t in tasks:
            f.write(task_dump_legacy_json(t) + "\n")
    manifest = {"seed": P.TEST_SEED, "n": P.TEST_N, "domain": P.DOMAIN, "scan_seed": P.SCAN_SEED,
                "freeze_tag": P.FREEZE_TAG, "generated_at_commit": _git("rev-parse", "HEAD")[1],
                "tasks_sha256": sha256_file(tasks_path(results_dir)), "pages": shas}
    with open(manifest_path(results_dir), "x", encoding="utf-8") as f:
        json.dump(manifest, f, indent=1, sort_keys=True)
        f.write("\n")
    click.echo(f"wrote {P.TEST_N} tasks and {len(P.PAGESETS)} page sets")


@cli.command()
@click.option("--out", "out_dir", required=True)
@click.option("--pages", "page_dir", default=None)
@click.option("--results", "results_dir", default="results")
@click.option("--dev-n", default=0, help="Rehearsal: generate this many development-seed pages instead.")
def export(out_dir: str, page_dir: str | None, results_dir: str, dev_n: int) -> None:
    """Write pages/<set>/ and jobs/<set>.w<k>.json. Label-free."""
    os.makedirs(os.path.join(out_dir, "jobs"), exist_ok=True)
    if dev_n:
        tasks, shas = make_pages(P.DEV_SEED, dev_n, os.path.join(out_dir, "pages"))
        cells = [(ps, v, min(n, dev_n)) for ps, v, n in job_cells()]
    else:
        tasks = load_tasks(tasks_path(results_dir))
        with open(manifest_path(results_dir), encoding="utf-8") as f:
            shas = json.load(f)["pages"]
        assert page_dir
        for ps in P.PAGESETS:
            os.makedirs(os.path.join(out_dir, "pages", ps), exist_ok=True)
            for t in tasks:
                src = os.path.join(page_dir, ps, f"{t.task_id}.png")
                if sha256_file(src) != shas[ps][t.task_id]:
                    raise click.ClickException(f"{src} is not the generated page")
                with open(src, "rb") as a, open(os.path.join(out_dir, "pages", ps, f"{t.task_id}.png"), "wb") as b:
                    b.write(a.read())
        cells = job_cells()
    index = {}
    for ps, v, n in cells:
        text = json.dumps(build_job(tasks, shas[ps], v, n), indent=1, sort_keys=True) + "\n"
        name = f"{ps}.w{v}"
        with open(os.path.join(out_dir, "jobs", f"{name}.json"), "w", encoding="utf-8") as f:
            f.write(text)
        index[name] = hashlib.sha256(text.encode()).hexdigest()
    with open(os.path.join(out_dir, "index.json"), "w", encoding="utf-8") as f:
        json.dump(index, f, indent=1, sort_keys=True)
    click.echo(f"exported {len(index)} jobs to {out_dir}")


def ocr_pages(tasks: Sequence[Task], page_dir: str, pageset: str, template: str) -> list[dict[str, Any]]:
    """RapidOCR lines and check-box ink for each page, read with one layout's boxes."""
    import numpy as np
    from PIL import Image
    from rapidocr_onnxruntime import RapidOCR

    from .i9_read import MARK_BOXES, ink, template_boxes
    boxes = template_boxes() if template == "A" else draw_b(tasks[0].form)[1]
    engine = RapidOCR()
    rows = []
    for t in tasks:
        path = os.path.join(page_dir, pageset, f"{t.task_id}.png")
        with open(path, "rb") as f:
            img = Image.open(io.BytesIO(f.read())).convert("RGB")
        result, _ = engine(np.array(img))
        lines = [{"x0": round(min(q[0] for q in b)), "y0": round(min(q[1] for q in b)),
                  "x1": round(max(q[0] for q in b)), "y1": round(max(q[1] for q in b)), "text": text,
                  "conf": round(float(conf), 4)} for b, text, conf in result or []]
        rows.append({"task_id": t.task_id, "page_sha256": sha256_file(path), "template": template,
                     "lines": sorted(lines, key=lambda r: (r["y0"], r["x0"])),
                     "ink": {b: ink(img, boxes[b]) for b in MARK_BOXES}})
    return rows


def ocr_name(arm: str) -> str:
    return f"v3-seed{P.TEST_SEED}-n{P.TEST_N}.{arm}.jsonl"


@cli.command("ocr-record")
@click.option("--results", "results_dir", default="results")
@click.option("--pages", "page_dir", required=True)
def ocr_record(results_dir: str, page_dir: str) -> None:
    errors = seed_ancestry_errors(results_dir)
    if errors:
        raise click.ClickException("; ".join(errors))
    tasks = load_tasks(tasks_path(results_dir))
    for arm, pageset, template in P.OCR_ARMS:
        rows = ocr_pages(tasks, page_dir, pageset, template)
        with open(os.path.join(d_results(results_dir), ocr_name(arm)), "x", encoding="utf-8") as f:
            for r in rows:
                f.write(json.dumps(r, sort_keys=True, ensure_ascii=False) + "\n")
        click.echo(f"{arm}: {len(rows)} pages")


@cli.command()
@click.option("--bundle", required=True)
@click.option("--raw", "raw_dir", required=True, help="Directory holding one sub-directory per job hash prefix.")
@click.option("--arm", required=True)
@click.option("--results", "results_dir", default="results")
def admit(bundle: str, raw_dir: str, arm: str, results_dir: str) -> None:
    """Admit one arm's raw capture into registered row files; refuses on any missing or foreign cell."""
    errors = seed_ancestry_errors(results_dir)
    if errors:
        raise click.ClickException("; ".join(errors))
    tasks = load_tasks(tasks_path(results_dir))
    with open(manifest_path(results_dir), encoding="utf-8") as f:
        shas = json.load(f)["pages"]
    with open(os.path.join(bundle, "index.json"), encoding="utf-8") as f:
        index = json.load(f)
    pin = P.READERS[arm]
    for ps, v, n in P.grid(arm):
        run_id = index[f"{ps}.w{v}"][:16]
        with open(os.path.join(raw_dir, run_id, f"{arm}.meta.json"), encoding="utf-8") as f:
            meta = json.load(f)
        if (meta["model"], meta["loaded_commit"], meta["job_sha256"]) != (pin["model"], pin["revision"], index[f"{ps}.w{v}"]):
            raise click.ClickException(f"{arm} {ps}.w{v}: metadata is not the pinned model on the exported job")
        if meta["runner_sha256"] != sha256_file("cloud/i9img2_infer.py"):
            raise click.ClickException(f"{arm} {ps}.w{v}: runner bytes differ from the frozen runner")
        for cond in P.CONDITIONS:
            qs = P.questions(v, cond)
            raw: dict[tuple[str, str], dict[str, Any]] = {}
            with open(os.path.join(raw_dir, run_id, f"{arm}.{RUNNER_CONDITION[cond]}.raw.jsonl"), encoding="utf-8") as f:
                for line in f:
                    r = json.loads(line)
                    raw[(r["task_id"], r["field"])] = r
            rows = []
            for t in tasks[:n]:
                for k in L.FIELD_KEYS:
                    r = raw.get((t.task_id, k))
                    if r is None or r["schema"] != RAW_SCHEMA or r["shown_sha256"] != shas[ps][t.task_id]:
                        raise click.ClickException(f"{arm} {ps}.w{v} {cond}: missing or foreign cell {t.task_id}/{k}")
                    rows.append({"schema": ROW_SCHEMA, "task_id": t.task_id, "field": k, "completion": r["completion"],
                                 "page_sha256": shas[ps][t.task_id], "prompt_sha256": sha256_text(qs[k]),
                                 "model": pin["model"], "revision": pin["revision"]})
            if len(raw) != len(rows):
                raise click.ClickException(f"{arm} {ps}.w{v} {cond}: raw capture holds cells outside the grid")
            out = os.path.join(d_results(results_dir), P.record_name(arm, ps, v, cond))
            with open(out, "x", encoding="utf-8") as f:
                for r in rows:
                    f.write(json.dumps(r, sort_keys=True, ensure_ascii=False) + "\n")
            click.echo(f"admitted {len(rows)} rows -> {out}")
        with open(os.path.join(d_results(results_dir), f"v3-seed{P.TEST_SEED}-n{P.TEST_N}.{ps}.w{v}.{arm}.meta.json"),
                  "x", encoding="utf-8") as f:
            json.dump(meta, f, indent=1, sort_keys=True)
            f.write("\n")


if __name__ == "__main__":
    cli()
