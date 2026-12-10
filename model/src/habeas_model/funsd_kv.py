"""F-KV: field reading on real scanned forms, image-only, human-annotated gold.

Protocol: docs/DECISIONS.md, 2026-12-03, "Real scanned forms". The corpus is
FUNSD (Jaume et al., 2019): 199 scanned forms whose key and value boxes, and
the links between them, were drawn by human annotators. It holds no Form I-9
and no legal label. What it has that nothing else in this repository has is a
label that `verify()` did not produce and a page that
`habeas_forge.generate.render_form` did not draw.

An item is one printed field label (a FUNSD `question` entity) on one page.
The gold answer is the text of the one `answer` entity the annotators linked
to it. A reader is given the page image and the label text and must return the
value. The gold answer is never in the prompt, and the page prints no boolean.

Record and replay are kept apart, as in `page_ocr`:

- ``fetch`` downloads the FUNSD archive from its authors' site and checks its
  sha256. FUNSD is licensed for non-commercial research use and is never
  committed.
- ``ocr-record`` and ``vlm-record`` run an engine and write its raw output.
  They need the scratch environment in ``docs/FUNSD.md``.
- ``predict-ocr`` turns the recorded OCR boxes into per-item answers.
- ``study`` scores committed per-item predictions against the fetched gold.
  It imports no engine and no model.
"""

from __future__ import annotations

import json
import os
import platform
import subprocess
import time
import zipfile
from collections import defaultdict
from typing import Any

import click

from .funsd_execution import INHERITED_SMOLVLM_RECORD, protocol_commit, registered_file_for_output, require_offline_environment, require_registered_inputs, require_runtime_versions, require_smolvlm_fkv2, resume_done, validate_record_rows

# Explicit backwards-compatible re-exports after the F-KV split; private
# geometry helpers are named because import * would skip them.
from .funsd_items import ANLS_THRESHOLD, BLANK_IMAGE_SIZE, FUNSD_SHA256, FUNSD_TERMS, FUNSD_URL, MAX_GOLD_CHARS, MIN_LABEL_ALNUM, SPLITS, VLM_PROMPT, alnum, build_items, form_ids, image_path, load_form, norm_answer, norm_label, sha256_file, split_dir, vlm_form_order, vlm_items, wrong_image_map  # noqa: F401
from .funsd_metrics import anls, clean_completion, cluster_bootstrap, exact, is_fill, levenshtein, paired_bootstrap  # noqa: F401
from .funsd_ocr import _hov, _looks_like_label, _strip_value, _vov, ocr_goldbox_answer, ocr_layout_answer, train_prior  # noqa: F401
from .sysutil import peak_rss_kb

# Item rules. Frozen with the protocol; changing one is a new decision entry.



# --- corpus ------------------------------------------------------------------

























# --- scoring -----------------------------------------------------------------















# --- arms that need no engine ---------------------------------------------------



# --- OCR arm ---------------------------------------------------------------------













def load_jsonl(path: str) -> list[dict]:
    with open(path) as f:
        return [json.loads(line) for line in f if line.strip()]


def load_predictions(path: str) -> dict[str, dict]:
    return {r["item_id"]: r for r in load_jsonl(path)}


# --- study -------------------------------------------------------------------------

def _by_form(items: list[dict], value) -> dict[str, list[float]]:
    out = defaultdict(list)
    for it in items:
        out[it["form_id"]].append(float(value(it)))
    return dict(out)


def score_answered(items: list[dict], pred: dict[str, str], B: int, seed: int) -> dict:
    a = _by_form(items, lambda it: anls(pred[it["item_id"]], it["gold"]))
    e = _by_form(items, lambda it: exact(pred[it["item_id"]], it["gold"]))
    n = len(items)
    return {"n_items": n, "n_forms": len(a),
            "anls": round(sum(map(sum, a.values())) / n, 4),
            "anls_ci95_by_form": cluster_bootstrap(a, B, seed),
            "exact": round(sum(map(sum, e.values())) / n, 4),
            "exact_ci95_by_form": cluster_bootstrap(e, B, seed),
            "empty_predictions": sum(not is_fill(pred[it["item_id"]]) for it in items)}


def score_unlinked(items: list[dict], pred: dict[str, str], B: int, seed: int) -> dict:
    f = _by_form(items, lambda it: is_fill(pred[it["item_id"]]))
    n = len(items)
    return {"n_items": n, "n_forms": len(f),
            "false_fill_rate": round(sum(map(sum, f.values())) / n, 4),
            "false_fill_ci95_by_form": cluster_bootstrap(f, B, seed)}


def _git() -> dict:
    def run(*a):
        return subprocess.run(["git", *a], capture_output=True, text=True).stdout.strip()
    return {"commit": run("rev-parse", "HEAD"), "dirty": bool(run("status", "--porcelain"))}


COMPARED_KEYS = ("corpus", "protocol", "items", "arms", "vlm", "contrasts", "predictions")


def _arm_file(results_dir: str, name: str) -> str:
    return os.path.join(results_dir, name)


def compute(funsd_root: str, results_dir: str, B: int = 2000, seed: int = 0) -> dict:
    from . import funsd_protocol as P

    wall0, cpu0 = time.perf_counter(), time.process_time()
    train, train_counts = build_items(funsd_root, "train")
    test, test_counts = build_items(funsd_root, "test")
    answered = [it for it in test if it["kind"] == "answered"]
    unlinked = [it for it in test if it["kind"] == "unlinked"]
    out: dict[str, Any] = {
        "what": "F-KV: field reading on the FUNSD test scans. Real scanned forms, gold "
                "from FUNSD's human annotators, image-only. No Form I-9, no legal "
                "label, no verify(). Protocol and predictions: docs/DECISIONS.md, "
                "2026-12-03, 'Real scanned forms'.",
        "corpus": {"url": FUNSD_URL, "sha256": FUNSD_SHA256, "terms": FUNSD_TERMS,
                   "committed": False,
                   "forms": {s: len(form_ids(funsd_root, s)) for s in SPLITS}},
        "protocol": {"min_label_alnum": MIN_LABEL_ALNUM, "max_gold_chars": MAX_GOLD_CHARS,
                     "anls_threshold": ANLS_THRESHOLD, "vlm_prompt": VLM_PROMPT,
                     "bootstrap": {"B": B, "seed": seed, "unit": "form"},
                     "vlm": {"model": P.VLM_MODEL, "revision": P.VLM_REVISION,
                             "form_order_seed": P.VLM_ORDER_SEED, "n_forms": P.VLM_N_FORMS,
                             "n_control_forms": P.VLM_N_CONTROL_FORMS,
                             "wrong_image_seed": P.WRONG_IMAGE_SEED}},
        "items": {"train": train_counts, "test": test_counts},
    }

    # arms on every answered test item
    prior, fallback = train_prior(train)
    preds: dict[str, dict[str, str]] = {
        "always_empty": {it["item_id"]: "" for it in test},
        "train_prior_text_only": {it["item_id"]: prior.get(norm_label(it["label"]), fallback)
                                  for it in test},
    }
    files: dict[str, dict[str, str]] = {}
    for arm, name in (("ocr_layout", P.OCR_PRED_FILE), ("ocr_gold_box", P.OCR_GOLDBOX_FILE)):
        path = _arm_file(results_dir, name)
        if os.path.exists(path):
            rec = load_predictions(path)
            missing = [it["item_id"] for it in test if it["item_id"] not in rec]
            if arm == "ocr_gold_box":
                missing = [i for i in missing if i in {it["item_id"] for it in answered}]
            if missing:
                raise SystemExit(f"{path}: {len(missing)} test items have no prediction")
            preds[arm] = {k: v["prediction"] for k, v in rec.items()}
            files[arm] = {"file": name, "sha256": sha256_file(path)}
    arms: dict[str, dict[str, Any]] = {}
    for arm, p in preds.items():
        row: dict[str, Any] = {"answered": score_answered(answered, p, B, seed)}
        if arm != "ocr_gold_box":
            row["unlinked"] = score_unlinked(unlinked, p, B, seed)
        if arm in files:
            row["predictions_file"] = files[arm]
        arms[arm] = row
    if "ocr_gold_box" in arms:
        arms["ocr_gold_box"]["note"] = "diagnostic: told where the answer is by the gold boxes"
    out["arms"] = arms

    # the vision-language model, form by form in the registered order
    order = vlm_form_order(form_ids(funsd_root, "test"), P.VLM_ORDER_SEED)
    vlm: dict[str, Any] = {}
    for cond, name in P.VLM_FILES.items():
        path = _arm_file(results_dir, name)
        if not os.path.exists(path):
            vlm[cond] = None
            continue
        rec = load_predictions(path)
        want = vlm_items(test, order, P.VLM_N_FORMS if cond == "image"
                         else P.VLM_N_CONTROL_FORMS)
        done = [it for it in want if it["item_id"] in rec]
        extra = set(rec) - {it["item_id"] for it in want}
        if extra:
            raise SystemExit(f"{path}: {len(extra)} rows are not registered items")
        # a stopped run must be a prefix of the registered order
        if [it["item_id"] for it in want[: len(done)]] != [it["item_id"] for it in done]:
            raise SystemExit(f"{path}: rows are not a prefix of the registered order")
        full_forms = {it["form_id"] for it in done} - \
            {it["form_id"] for it in want if it["item_id"] not in rec}
        done = [it for it in done if it["form_id"] in full_forms]
        p = {k: clean_completion(v["completion"]) for k, v in rec.items()}
        d_ans = done
        row = {"file": name, "sha256": sha256_file(path),
               "registered_items": len(want), "recorded_items": len(rec),
               "scored_items": len(done), "scored_forms": len(full_forms),
               "complete": len(done) == len(want),
               "answered": score_answered(d_ans, p, B, seed) if d_ans else None}
        if cond == "image":
            # the other arms on exactly the items the model completed
            row["same_items"] = {arm: score_answered(d_ans, preds[arm], B, seed)
                                 for arm in preds if d_ans}
            row["paired_anls_minus"] = {
                arm: {"difference": round(row["answered"]["anls"]
                                          - row["same_items"][arm]["anls"], 4),
                      "ci95_by_form": paired_bootstrap(
                          _by_form(d_ans, lambda it, p=p: anls(p[it["item_id"]], it["gold"])),
                          _by_form(d_ans, lambda it, a=arm: anls(preds[a][it["item_id"]],
                                                                 it["gold"])), B, seed)}
                for arm in preds if d_ans}
        else:
            img = load_predictions(_arm_file(results_dir, P.VLM_FILES["image"]))
            both = [it for it in d_ans if it["item_id"] in img]
            pi = {k: clean_completion(v["completion"]) for k, v in img.items()}
            row["image_arm_same_items"] = score_answered(both, pi, B, seed) if both else None
            row["paired_anls_image_minus_control"] = {
                "difference": round(row["image_arm_same_items"]["anls"]
                                    - score_answered(both, p, B, seed)["anls"], 4),
                "ci95_by_form": paired_bootstrap(
                    _by_form(both, lambda it, pi=pi: anls(pi[it["item_id"]], it["gold"])),
                    _by_form(both, lambda it, p=p: anls(p[it["item_id"]], it["gold"])), B, seed),
            } if both else None
        meta = path + ".meta.json"
        if os.path.exists(meta):
            with open(meta) as f:
                row["record_meta"] = json.load(f)
        vlm[cond] = row
    out["vlm"] = vlm
    out["contrasts"] = None
    if "ocr_layout" in arms:
        a = _by_form(answered, lambda it: anls(preds["ocr_layout"][it["item_id"]], it["gold"]))
        out["contrasts"] = {
            "ocr_layout_minus_" + other: {
                "difference": round(arms["ocr_layout"]["answered"]["anls"]
                                    - arms[other]["answered"]["anls"], 4),
                "ci95_by_form": paired_bootstrap(a, _by_form(
                    answered, lambda it, o=other: anls(preds[o][it["item_id"]], it["gold"])),
                    B, seed)}
            for other in ("train_prior_text_only", "ocr_gold_box") if other in arms}
    out["predictions"] = P.evaluate_predictions(out)
    out["effort"] = {"what": "observed, this scoring run only; not compared by --check",
                     "wall_s": round(time.perf_counter() - wall0, 3),
                     "cpu_s": round(time.process_time() - cpu0, 3),
                     "peak_rss_kb": peak_rss_kb(),
                     "gpu": "none", "external_cost_usd": 0,
                     "labels": "FUNSD's published human annotations; 0 new labels"}
    out["provenance"] = {"git": _git(), "python": platform.python_version()}
    return json.loads(json.dumps(out))


# --- commands ----------------------------------------------------------------------







@click.group()
def cli():
    pass


@cli.command()
@click.option("--dir", "dest", default="../forge/data/funsd")
def fetch(dest: str) -> None:
    """Download FUNSD from its authors' site, check the sha256, unpack."""
    import urllib.request

    os.makedirs(dest, exist_ok=True)
    zpath = os.path.join(dest, "dataset.zip")
    if not (os.path.exists(zpath) and sha256_file(zpath) == FUNSD_SHA256):
        urllib.request.urlretrieve(FUNSD_URL, zpath)
    got = sha256_file(zpath)
    if got != FUNSD_SHA256:
        raise SystemExit(f"{zpath}: sha256 {got}, expected {FUNSD_SHA256}")
    with zipfile.ZipFile(zpath) as z:
        z.extractall(dest, [m for m in z.namelist() if m.startswith("dataset/")])
    n = {s: len(form_ids(dest, s)) for s in SPLITS}
    click.echo(f"ok: FUNSD at {dest}, sha256 verified, forms {n}. Use is governed by "
               f"{FUNSD_TERMS} (non-commercial research); do not commit it.")


@cli.command("ocr-record")
@click.option("--funsd", "root", default="../forge/data/funsd")
@click.option("--split", type=click.Choice(sorted(SPLITS)), required=True)
@click.option("--out", required=True)
def ocr_record(root: str, split: str, out: str) -> None:
    """Run the OCR engine on every page of a split; keep boxes and text.
    Resumable. The output holds page text and is not committed."""
    import numpy as np
    from PIL import Image
    from rapidocr_onnxruntime import RapidOCR

    done = {r["form_id"] for r in load_jsonl(out)} if os.path.exists(out) else set()
    engine = RapidOCR()
    with open(out, "a") as f:
        for fid in form_ids(root, split):
            if fid in done:
                continue
            c0 = time.process_time()
            result, _ = engine(np.array(Image.open(image_path(root, split, fid)).convert("RGB")))
            lines = [{"x0": round(min(p[0] for p in box)), "y0": round(min(p[1] for p in box)),
                      "x1": round(max(p[0] for p in box)), "y1": round(max(p[1] for p in box)),
                      "text": text, "conf": round(float(conf), 4)}
                     for box, text, conf in result or []]
            lines.sort(key=lambda r: (r["y0"], r["x0"]))
            f.write(json.dumps({"form_id": fid, "split": split, "lines": lines,
                                "image_sha256": sha256_file(image_path(root, split, fid)),
                                "cpu_s": round(time.process_time() - c0, 3)},
                               sort_keys=True) + "\n")
            f.flush()
    click.echo(f"wrote {out}")


@cli.command("predict-ocr")
@click.option("--funsd", "root", default="../forge/data/funsd")
@click.option("--split", type=click.Choice(sorted(SPLITS)), required=True)
@click.option("--record", required=True, help="Output of ocr-record for this split.")
@click.option("--out", required=True)
@click.option("--goldbox-out", default=None)
def predict_ocr(root: str, split: str, record: str, out: str, goldbox_out: str | None) -> None:
    """Per-item answers of the OCR-plus-position arm, from recorded boxes."""
    pages = {r["form_id"]: r["lines"] for r in load_jsonl(record)}
    items, _ = build_items(root, split)
    record_sha = sha256_file(record)
    with open(out, "w") as f:
        for it in items:
            f.write(json.dumps({"item_id": it["item_id"], "ocr_record_sha256": record_sha,
                                "prediction": ocr_layout_answer(pages[it["form_id"]],
                                                                it["label"])},
                               sort_keys=True) + "\n")
    if goldbox_out:
        with open(goldbox_out, "w") as f:
            for it in items:
                if it["kind"] == "answered":
                    f.write(json.dumps(
                        {"item_id": it["item_id"], "ocr_record_sha256": record_sha,
                         "prediction": ocr_goldbox_answer(pages[it["form_id"]],
                                                          it["gold_boxes"])},
                        sort_keys=True) + "\n")
    click.echo(f"wrote {out}" + (f" and {goldbox_out}" if goldbox_out else ""))


def encode_page(model, pixel_values, pixel_attention_mask):
    """The image tokens for one page: the vision encoder and connector, exactly
    as `Idefics3Model.forward` runs them (transformers 4.49). Computed once
    per page and reused for every question about it."""
    m = model.model
    b, n, c, h, w = pixel_values.shape
    pv = pixel_values.to(dtype=m.dtype).view(b * n, c, h, w)
    real = (pv == 0.0).sum(dim=(-1, -2, -3)) != pv.shape[1:].numel()
    pv = pv[real].contiguous()
    pam = pixel_attention_mask.view(b * n, *pixel_attention_mask.shape[2:])[real].contiguous()
    ps = m.config.vision_config.patch_size
    sub = pam.unfold(1, ps, ps).unfold(2, ps, ps)
    patch_mask = (sub.sum(dim=(-1, -2)) > 0).bool()
    return m.connector(m.vision_model(pixel_values=pv,
                                      patch_attention_mask=patch_mask).last_hidden_state)


@cli.command("vlm-record")
@click.option("--funsd", "root", default="../forge/data/funsd")
@click.option("--split", type=click.Choice(sorted(SPLITS)), default="test")
@click.option("--condition", type=click.Choice(["image", "blank_image", "wrong_image"]),
              default="image")
@click.option("--model", "model_id", default=None)
@click.option("--revision", default=None)
@click.option("--threads", default=4)
@click.option("--max-new-tokens", default=24)
@click.option("--n-forms", default=None, type=int)
@click.option("--order-seed", default=None, type=int)
@click.option("--no-prefix-cache", is_flag=True,
              help="Recompute the page for every question (slow; for the equivalence check).")
@click.option("--resume", is_flag=True,
              help="Append to a structurally exact interrupted recording only.")
@click.option("--fkv2-registered", is_flag=True,
              help="Enforce the registered F-KV 2.0 SmolVLM invocation and provenance.")
@click.option("--out", required=True)
def vlm_record(root, split, condition, model_id, revision, threads, max_new_tokens,
               n_forms, order_seed, no_prefix_cache, resume, fkv2_registered, out):
    """Ask a vision-language model for each field. Greedy decoding. Resumable
    by item id; rows are appended in the registered order.

    The page comes before the question in the chat template, so the page is
    encoded once and the language model's key-value cache for that prefix is
    reused for every question about the same page.
    """
    import copy

    from . import funsd_protocol as P

    model_id, revision = model_id or P.VLM_MODEL, revision or P.VLM_REVISION
    output_arm = registered_file_for_output(out)
    registered = fkv2_registered or output_arm is not None
    if registered:
        require_offline_environment()

    import torch
    import transformers
    from PIL import Image
    from transformers import AutoModelForVision2Seq, AutoProcessor

    if registered:
        require_runtime_versions(torch.__version__, transformers.__version__)
        protocol_commit()
        require_registered_inputs(root)
    torch.set_num_threads(threads)
    items, _ = build_items(root, split)
    order = vlm_form_order(form_ids(root, split),
                           P.VLM_ORDER_SEED if order_seed is None else order_seed)
    if n_forms is None:
        n_forms = P.VLM_N_FORMS if condition == "image" else P.VLM_N_CONTROL_FORMS
    sample = vlm_items(items, order, n_forms)
    if condition != "image":
        sample = [it for it in sample if it["kind"] == "answered"]
    wrong = wrong_image_map(form_ids(root, split), P.WRONG_IMAGE_SEED)
    if registered:
        require_smolvlm_fkv2({"split": split, "condition": condition, "n_forms": n_forms,
                              "order_seed": P.VLM_ORDER_SEED if order_seed is None else order_seed,
                              "max_new_tokens": max_new_tokens, "model": model_id,
                              "revision": revision, "threads": threads, "output_arm": output_arm})
    inherited = os.path.join(os.path.dirname(os.path.dirname(out)), INHERITED_SMOLVLM_RECORD)
    done = resume_done(out, sample, completion=True, allow_resume=resume,
                       inherited_path=inherited if registered else None)
    proc = AutoProcessor.from_pretrained(model_id, revision=revision)
    model = AutoModelForVision2Seq.from_pretrained(model_id, revision=revision,
                                                   torch_dtype=torch.float32).eval()
    if registered:
        require_registered_inputs(root)
    image_token = proc.tokenizer.convert_tokens_to_ids("<image>")
    state = {"shown": None}
    page_cost = {"cpu_s": 0.0, "pages": 0}

    def shown_for(it):
        if condition == "image":
            return it["form_id"]
        return wrong[it["form_id"]] if condition == "wrong_image" else "blank"

    def load_page(shown: str):
        if shown == "blank":
            return Image.new("RGB", BLANK_IMAGE_SIZE, "white")
        return Image.open(image_path(root, split, shown)).convert("RGB")

    with open(out, "a") as f:
        for i, it in enumerate(sample):
            if it["item_id"] in done:
                continue
            shown = shown_for(it)
            msgs = [{"role": "user", "content": [
                {"type": "image"},
                {"type": "text", "text": VLM_PROMPT.format(label=it["label"])}]}]
            prompt = proc.apply_chat_template(msgs, add_generation_prompt=True)
            w0, c0 = time.perf_counter(), time.process_time()
            if state["shown"] != shown:
                inp = proc(text=prompt, images=[load_page(shown)], return_tensors="pt")
                with torch.no_grad():
                    feats = encode_page(model, inp["pixel_values"], inp["pixel_attention_mask"])
                    ids = inp["input_ids"]
                    n_prefix = int((ids[0] == image_token).nonzero().max()) + 1
                    past = None
                    if not no_prefix_cache:
                        past = model(input_ids=ids[:, :n_prefix], image_hidden_states=feats,
                                     use_cache=True).past_key_values
                state.update(shown=shown, feats=feats, prefix=ids[:, :n_prefix].clone(),
                             past=past, n_images=int(feats.shape[0]))
                page_cost["cpu_s"] += time.process_time() - c0
                page_cost["pages"] += 1
            # the processor expands one <image> into the same tokens for the
            # same page size, so the text after the prefix is all that differs
            tail = proc.tokenizer(prompt.split("<image>", 1)[1], return_tensors="pt",
                                  add_special_tokens=False)["input_ids"]
            ids = torch.cat([state["prefix"], tail], dim=1)
            with torch.no_grad():
                kw = {"past_key_values": copy.deepcopy(state["past"])} if state["past"] \
                    is not None else {}
                gen = model.generate(input_ids=ids, attention_mask=torch.ones_like(ids),
                                     image_hidden_states=state["feats"],
                                     max_new_tokens=max_new_tokens, do_sample=False, **kw)
            n_in = ids.shape[1]
            text = proc.batch_decode(gen[:, n_in:], skip_special_tokens=True)[0]
            f.write(json.dumps({"index": i, "item_id": it["item_id"], "condition": condition,
                                "image_shown": shown, "completion": text,
                                "prompt_tokens": n_in,
                                "completion_tokens": int(gen.shape[1] - n_in),
                                "wall_s": round(time.perf_counter() - w0, 3),
                                "cpu_s": round(time.process_time() - c0, 3)},
                               sort_keys=True) + "\n")
            f.flush()
    rows = validate_record_rows(out, sample, completion=True)
    meta = {"model": model_id, "revision": revision, "dtype": "float32",
            "decoding": {"do_sample": False, "max_new_tokens": max_new_tokens},
            "prompt": VLM_PROMPT, "condition": condition, "threads": threads,
            "prefix_cache": not no_prefix_cache,
            "packages": {"torch": torch.__version__, "transformers": transformers.__version__},
            "rows": len(rows), "registered_rows": len(sample),
            "cpu_s_sum": round(sum(r["cpu_s"] for r in rows), 1),
            "wall_s_sum": round(sum(r["wall_s"] for r in rows), 1),
            "prompt_tokens_sum": sum(r["prompt_tokens"] for r in rows),
            "completion_tokens_sum": sum(r["completion_tokens"] for r in rows),
            "gpu": "none", "external_cost_usd": 0, "cpu_count": os.cpu_count(),
            "platform": platform.platform()}
    if registered:
        meta["protocol_commit"] = protocol_commit()
    with open(out + ".meta.json", "w") as f:
        json.dump(meta, f, indent=2, sort_keys=True)
        f.write("\n")
    click.echo(f"{len(rows)}/{len(sample)} rows in {out}")


@cli.command()
@click.option("--funsd", "root", default="../forge/data/funsd")
@click.option("--results", "results_dir", default="../results")
@click.option("--out", default=None)
@click.option("--check", default=None)
@click.option("--bootstrap", "B", default=2000)
@click.option("--seed", default=0)
def study(root, results_dir, out, check, B, seed):
    """Score the committed predictions against the fetched FUNSD gold."""
    r = compute(root, results_dir, B, seed)
    if check:
        with open(check) as f:
            want = json.load(f)
        bad = [k for k in COMPARED_KEYS if r.get(k) != want.get(k)]
        if bad:
            raise SystemExit(f"{check} differs on: {', '.join(bad)}")
        click.echo(f"ok: {check} matches on {', '.join(COMPARED_KEYS)}")
        return
    if out:
        with open(out, "w") as f:
            json.dump(r, f, indent=2, sort_keys=True)
            f.write("\n")
        click.echo(f"wrote {out}")
    else:
        click.echo(json.dumps({k: r[k] for k in ("items", "arms")}, indent=2))


# Explicit backwards-compatible re-exports after the report split.
from .funsd_report import render_predictions, render_tables  # noqa: F401

if __name__ == "__main__":
    cli()
