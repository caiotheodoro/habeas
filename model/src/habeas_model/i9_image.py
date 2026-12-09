"""I9-IMG: readers of an I-9-layout page, scored through `verify()`.

Protocol: docs/DECISIONS.md, 2026-12-04, and `i9_protocol.py`. Reading guide:
docs/I9-IMAGE.md.

The page is `habeas_forge.i9_layout`: boxes, check boxes, three document
columns, no field dump. A reader turns the page into the 24 field values of
`i9_layout.FIELD_KEYS`; `i9_layout.assemble` turns those into a `FormI9`;
`verify()` turns that into a verdict; `habeas_forge.score` compares it with
the task's. A page whose required dates do not parse is an unparsed
prediction. Nothing is repaired.

Readers:

- ``vlm``: a vision-language model asked one question per field, the page as
  the only other input. ``vlm_wrong_page`` gives it another task's page;
  ``vlm_blank_page`` a white one.
- ``ocr_template``: an OCR engine's tokens placed by the page's own box
  coordinates, check boxes by ink count. It is told where every box is; the
  model is not. It is the comparator, not a model.
- ``truth_fields``: `fields(form)` handed to `assemble`. It measures what the
  page layout itself loses, which is nothing.
- ``pass_always``: the verdict PASS on every page.

The recorders (`pages`, `render-pages`, `ocr-record`, `vlm-record`) write files; `study`
replays it and calls no engine and no model.
"""

from __future__ import annotations

import hashlib
import io
import json
import os
import platform
import time
from importlib import metadata

import click
from habeas_forge import i9_layout as L
from habeas_forge.schema import task_dump_legacy_json
from habeas_forge.verify import verify_legacy_missing_expiration

from . import i9_protocol as P
from .sysutil import peak_rss_kb

# --- completions -> field values ----------------------------------------------



















# --- OCR tokens -> field values -----------------------------------------------











# --- field values -> verdict -> score ------------------------------------------







# (name, numerator, denominator)































# --- tables --------------------------------------------------------------------











# --- commands ------------------------------------------------------------------

@click.group()
def cli():
    """I9-IMG: I-9-layout page readers, scored through verify()."""


@cli.command()
@click.option("--seed", required=True, type=int)
@click.option("--n", required=True, type=int)
@click.option("--results", "results_dir", default="../results")
@click.option("--dir", "page_dir", default=None, help="Where the PNGs go (not committed).")
@click.option("--spend-test-seed", is_flag=True,
              help="Required for the test seed. It is generated once.")
def pages(seed: int, n: int, results_dir: str, page_dir: str | None, spend_test_seed: bool):
    """Generate the tasks, render their pages, write the manifest."""
    from habeas_forge.cli import make_tasks
    from habeas_forge.generate import INJECTION_LEGACY_WITH_REPLACEMENT

    tag = tag_of(seed, n)
    p = paths(results_dir, tag)
    page_dir = page_dir or f"../forge/data/i9-image/{tag}"
    git = _git()
    if seed == P.TEST_SEED:
        if not spend_test_seed:
            raise SystemExit(f"seed {seed} is the test seed; pass --spend-test-seed")
        if n != P.TEST_N:
            raise SystemExit(f"the test seed is generated with n={P.TEST_N}")
        if os.path.exists(p["tasks"]):
            raise SystemExit(f"{p['tasks']} exists: the test seed was already spent")
        if git["dirty"]:
            raise SystemExit("the tree is not clean: commit the protocol first")
    os.makedirs(os.path.dirname(p["tasks"]), exist_ok=True)
    os.makedirs(page_dir, exist_ok=True)
    tasks = make_tasks(seed, n, False, P.DOMAIN, verify_fn=verify_legacy_missing_expiration,
                       injection_mode=INJECTION_LEGACY_WITH_REPLACEMENT)
    with open(p["tasks"], "w") as f:
        for t in tasks:
            f.write(task_dump_legacy_json(t) + "\n")
    shas = {}
    for t in tasks:
        png = render(t)
        with open(os.path.join(page_dir, f"{t.task_id}.png"), "wb") as f:
            f.write(png)
        shas[t.task_id] = hashlib.sha256(png).hexdigest()
    manifest = {"seed": seed, "n": n, "domain": P.DOMAIN, "page_size": list(L.PAGE),
                "tasks_sha256": sha256_file(p["tasks"]),
                "packages": {k: metadata.version(k) for k in ("pillow", "numpy")},
                "platform": platform.platform(), "generated_at_commit": git["commit"],
                "generated_utc": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
                "pages": shas}
    with open(p["pages"], "w") as f:
        json.dump(manifest, f, indent=2, sort_keys=True)
        f.write("\n")
    click.echo(f"wrote {len(tasks)} tasks to {p['tasks']} and {len(shas)} pages to {page_dir}")


@cli.command("render-pages")
@click.option("--seed", required=True, type=int)
@click.option("--n", required=True, type=int)
@click.option("--results", "results_dir", default="../results")
@click.option("--dir", "page_dir", default=None)
def render_pages(seed: int, n: int, results_dir: str, page_dir: str | None):
    """Re-render the PNGs of a committed task file. Generates nothing: a page
    that does not hash to the manifest is an error."""
    tag = tag_of(seed, n)
    p = paths(results_dir, tag)
    page_dir = page_dir or f"../forge/data/i9-image/{tag}"
    os.makedirs(page_dir, exist_ok=True)
    with open(p["pages"]) as f:
        manifest = json.load(f)
    for t in load_tasks(p["tasks"]):
        png = render(t)
        if hashlib.sha256(png).hexdigest() != manifest["pages"][t.task_id]:
            raise SystemExit(f"{t.task_id} renders to different bytes here "
                             f"(manifest packages: {manifest['packages']})")
        with open(os.path.join(page_dir, f"{t.task_id}.png"), "wb") as f:
            f.write(png)
    click.echo(f"wrote {len(manifest['pages'])} pages to {page_dir}")


def _page_png(page_dir: str, task_id: str, want_sha: str) -> bytes:
    with open(os.path.join(page_dir, f"{task_id}.png"), "rb") as f:
        png = f.read()
    if hashlib.sha256(png).hexdigest() != want_sha:
        raise SystemExit(f"{task_id}.png is not the page in the manifest")
    return png


@cli.command("ocr-record")
@click.option("--seed", required=True, type=int)
@click.option("--n", required=True, type=int)
@click.option("--results", "results_dir", default="../results")
@click.option("--dir", "page_dir", default=None)
def ocr_record(seed: int, n: int, results_dir: str, page_dir: str | None):
    """Run the OCR engine on every page; keep its tokens and the ink count of
    each check box. Resumable by task id."""
    import numpy as np
    import rapidocr_onnxruntime  # the `ocr` extra
    from PIL import Image
    from rapidocr_onnxruntime import RapidOCR

    tag = tag_of(seed, n)
    p = paths(results_dir, tag)
    page_dir = page_dir or f"../forge/data/i9-image/{tag}"
    with open(p["pages"]) as f:
        manifest = json.load(f)
    tasks = load_tasks(p["tasks"])
    done = {r["task_id"] for r in load_jsonl(p["ocr"])} if os.path.exists(p["ocr"]) else set()
    boxes = template_boxes()
    engine = RapidOCR()
    with open(p["ocr"], "a") as f:
        for i, t in enumerate(tasks):
            if t.task_id in done:
                continue
            png = _page_png(page_dir, t.task_id, manifest["pages"][t.task_id])
            img = Image.open(io.BytesIO(png)).convert("RGB")
            w0, c0 = time.perf_counter(), time.process_time()
            result, _ = engine(np.array(img))
            lines = [{"x0": round(min(q[0] for q in box)), "y0": round(min(q[1] for q in box)),
                      "x1": round(max(q[0] for q in box)), "y1": round(max(q[1] for q in box)),
                      "text": text, "conf": round(float(conf), 4)}
                     for box, text, conf in result or []]
            f.write(json.dumps({"index": i, "task_id": t.task_id,
                                "page_sha256": manifest["pages"][t.task_id],
                                "lines": sorted(lines, key=lambda r: (r["y0"], r["x0"])),
                                "ink": {b: ink(img, boxes[b]) for b in MARK_BOXES},
                                "wall_s": round(time.perf_counter() - w0, 3),
                                "cpu_s": round(time.process_time() - c0, 3)},
                               sort_keys=True) + "\n")
            f.flush()
    rows = load_jsonl(p["ocr"])
    model_dir = os.path.join(os.path.dirname(rapidocr_onnxruntime.__file__), "models")
    meta = {"engine": P.OCR_ENGINE, "engine_config": "RapidOCR() defaults",
            "packages": {k: metadata.version(k) for k in
                         ("rapidocr-onnxruntime", "onnxruntime", "opencv-python", "numpy",
                          "pillow")},
            "models": {name: sha256_file(os.path.join(model_dir, name))
                       for name in sorted(os.listdir(model_dir)) if name.endswith(".onnx")},
            "rows": len(rows), "registered_rows": len(tasks),
            "cpu_s_sum": round(sum(r["cpu_s"] for r in rows), 1),
            "wall_s_sum": round(sum(r["wall_s"] for r in rows), 1),
            "gpu": "none", "external_cost_usd": 0, "cpu_count": os.cpu_count(),
            "platform": platform.platform(),
            "peak_rss_kb": peak_rss_kb()}
    with open(p["ocr"] + ".meta.json", "w") as f:
        json.dump(meta, f, indent=2, sort_keys=True)
        f.write("\n")
    click.echo(f"{len(rows)}/{len(tasks)} rows in {p['ocr']}")


@cli.command("vlm-record")
@click.option("--seed", type=int, default=None)
@click.option("--n", type=int, default=None)
@click.option("--vlm-n", type=int, default=None)
@click.option("--blank", is_flag=True, help="Record the white-page answers instead.")
@click.option("--results", "results_dir", default="../results")
@click.option("--dir", "page_dir", default=None)
@click.option("--threads", default=4)
def vlm_record(seed, n, vlm_n, blank, results_dir, page_dir, threads):
    """Ask the model the 24 questions about each page. Greedy. Resumable by
    (task id, field). The page precedes the question in the chat template, so
    it is encoded once and its key-value cache reused for every question."""
    import copy

    import torch
    import transformers
    from PIL import Image
    from transformers import AutoModelForVision2Seq, AutoProcessor

    from .funsd_kv import encode_page

    if blank:
        out = paths(results_dir, "x")["blank"]
        todo = [("blank", None)]
    else:
        tag = tag_of(seed, n)
        p = paths(results_dir, tag)
        out = p["vlm"]
        page_dir = page_dir or f"../forge/data/i9-image/{tag}"
        with open(p["pages"]) as f:
            manifest = json.load(f)
        ids_ = [json.loads(line)["task_id"] for line in open(p["tasks"]) if line.strip()]
        todo = [(t, manifest["pages"][t]) for t in ids_[:vlm_n]]
    done = {(r["task_id"], r["field"]) for r in load_jsonl(out)} if os.path.exists(out) else set()
    torch.set_num_threads(threads)
    proc = AutoProcessor.from_pretrained(P.VLM_MODEL, revision=P.VLM_REVISION)
    model = AutoModelForVision2Seq.from_pretrained(P.VLM_MODEL, revision=P.VLM_REVISION,
                                                   torch_dtype=torch.float32).eval()
    image_token = proc.tokenizer.convert_tokens_to_ids("<image>")

    def prompt_of(q: str) -> str:
        return proc.apply_chat_template(
            [{"role": "user", "content": [{"type": "image"}, {"type": "text", "text": q}]}],
            add_generation_prompt=True)

    with open(out, "a") as f:
        for i, (task_id, sha) in enumerate(todo):
            keys = [k for k in L.FIELD_KEYS if (task_id, k) not in done]
            if not keys:
                continue
            if blank:
                img, sha = Image.new("RGB", L.PAGE, "white"), "white"
            else:
                img = Image.open(io.BytesIO(_page_png(page_dir, task_id, sha))).convert("RGB")
            w0, c0 = time.perf_counter(), time.process_time()
            inp = proc(text=prompt_of(P.QUESTIONS[keys[0]]), images=[img], return_tensors="pt")
            with torch.no_grad():
                feats = encode_page(model, inp["pixel_values"], inp["pixel_attention_mask"])
                ids = inp["input_ids"]
                n_prefix = int((ids[0] == image_token).nonzero().max()) + 1
                prefix = ids[:, :n_prefix].clone()
                past = model(input_ids=prefix, image_hidden_states=feats,
                             use_cache=True).past_key_values
            for k in keys:
                tail = proc.tokenizer(prompt_of(P.QUESTIONS[k]).split("<image>", 1)[1],
                                      return_tensors="pt", add_special_tokens=False)["input_ids"]
                ids = torch.cat([prefix, tail], dim=1)
                with torch.no_grad():
                    gen = model.generate(input_ids=ids, attention_mask=torch.ones_like(ids),
                                         image_hidden_states=feats,
                                         max_new_tokens=P.VLM_MAX_NEW_TOKENS, do_sample=False,
                                         past_key_values=copy.deepcopy(past))
                n_in = ids.shape[1]
                text = proc.batch_decode(gen[:, n_in:], skip_special_tokens=True)[0]
                # the first row of a page carries the cost of encoding it
                f.write(json.dumps({"index": i, "task_id": task_id, "field": k,
                                    "page_sha256": sha, "completion": text,
                                    "prompt_tokens": n_in,
                                    "completion_tokens": int(gen.shape[1] - n_in),
                                    "wall_s": round(time.perf_counter() - w0, 3),
                                    "cpu_s": round(time.process_time() - c0, 3)},
                                   sort_keys=True) + "\n")
                f.flush()
                w0, c0 = time.perf_counter(), time.process_time()
            click.echo(f"{i + 1}/{len(todo)} {task_id}")
    rows = load_jsonl(out)
    meta = {"model": P.VLM_MODEL, "revision": P.VLM_REVISION, "dtype": "float32",
            "decoding": {"do_sample": False, "max_new_tokens": P.VLM_MAX_NEW_TOKENS},
            "questions": P.QUESTIONS, "threads": threads, "prefix_cache": True,
            "packages": {"torch": torch.__version__, "transformers": transformers.__version__,
                         "pillow": metadata.version("pillow")},
            "rows": len(rows), "registered_rows": len(todo) * len(L.FIELD_KEYS),
            "pages": len({r["task_id"] for r in rows}),
            "cpu_s_sum": round(sum(r["cpu_s"] for r in rows), 1),
            "wall_s_sum": round(sum(r["wall_s"] for r in rows), 1),
            "prompt_tokens_sum": sum(r["prompt_tokens"] for r in rows),
            "completion_tokens_sum": sum(r["completion_tokens"] for r in rows),
            "gpu": "none", "external_cost_usd": 0, "cpu_count": os.cpu_count(),
            "platform": platform.platform(),
            "peak_rss_kb": peak_rss_kb()}
    with open(out + ".meta.json", "w") as f:
        json.dump(meta, f, indent=2, sort_keys=True)
        f.write("\n")
    click.echo(f"{len(rows)}/{meta['registered_rows']} rows in {out}")


@cli.command()
@click.option("--seed", default=P.TEST_SEED)
@click.option("--n", default=P.TEST_N)
@click.option("--vlm-n", default=P.VLM_N)
@click.option("--results", "results_dir", default="../results")
@click.option("--out", default=None)
@click.option("--check", default=None)
@click.option("--verify-pages", is_flag=True,
              help="Also re-render every page and compare its sha256 with the manifest.")
def study(seed, n, vlm_n, results_dir, out, check, verify_pages):
    """Replay the recorded readers against the oracle. Calls no model."""
    r = compute(results_dir, seed, n, vlm_n)
    if verify_pages:
        p = paths(results_dir, tag_of(seed, n))
        with open(p["pages"]) as f:
            manifest = json.load(f)
        bad = [t.task_id for t in load_tasks(p["tasks"])
               if hashlib.sha256(render(t)).hexdigest() != manifest["pages"][t.task_id]]
        if bad:
            raise SystemExit(f"{len(bad)} pages render to different bytes here, first {bad[0]} "
                             f"(manifest packages: {manifest['packages']})")
        click.echo(f"ok: {len(manifest['pages'])} pages re-render to the manifest's sha256")
    if check:
        with open(check) as f:
            want = json.load(f)
        hard, legacy = frozen_divergence(r, want)
        if hard:
            raise SystemExit(f"{check} differs on: {', '.join(hard)}")
        click.echo(f"ok: {check} matches on {', '.join(COMPARED_KEYS)}")
        if legacy:
            click.echo(f"note: {len(legacy)} frozen cell(s) are the pre-2026-12-08 vacuous "
                       "perfect-1.0 encoding of zero-denominator ratios and recompute as "
                       f"null under the corrected scorer (frozen bytes unchanged): "
                       f"{', '.join(legacy)}")
        return
    if out:
        with open(out, "w") as f:
            json.dump(r, f, indent=2, sort_keys=True)
            f.write("\n")
        click.echo(f"wrote {out}")
    else:
        click.echo(render_tables(r))


# Explicit backwards-compatible re-exports after the I9-IMG split; private
# names are imported one by one because import * would skip them.
from .i9_common import COMPARED_KEYS, _git, frozen_divergence, load_jsonl, load_tasks, page_rng, paths, render, sha256_file, tag_of, wrong_page_perm  # noqa: F401
from .i9_compute import compute  # noqa: F401
from .i9_read import (  # noqa: F401
    DATE_KEYS,
    EMPTY_WORDS,
    EXP_KEYS,
    MARK_BOXES,
    MARK_KEYS,
    NO_DATE_WORDS,
    OPTIONAL_DATE_KEYS,
    SQ_LABELS,
    SQ_TITLES,
    TEXT_KEYS,
    _canon_overflow,
    _clean,
    _date_in,
    _full_date,
    _label_noise_only,
    _strict_date_evidence,
    _strip_printed_label,
    ink,
    ocr_fields,
    ocr_text_fields,
    optional_date_evidence_status,
    predict,
    read_completion,
    squash,
    template_boxes,
    title_key,
    vlm_fields,
)
from .i9_report import ARM_NAMES, render_predictions, render_tables  # noqa: F401
from .i9_score import METRICS, _ci, _pct, _ratio, _resamples, arm_summary, by_class, by_field, contrast, field_match, sign_flip_p, task_row  # noqa: F401

if __name__ == "__main__":
    cli()
