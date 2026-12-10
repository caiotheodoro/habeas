"""F-KV 2.0 recorders and scoring for published KIE models.

Protocol: docs/DECISIONS.md, 2026-12-10, "F-KV 2.0 — protocol and
predictions, written before the run". Torch and transformers are imported
only inside the recording commands; importing this module, scoring records,
and running the train-split pilot arithmetic are torch-free.
"""
from __future__ import annotations

import json
import os
import platform
import re
import subprocess
import time
from collections import defaultdict
from typing import Any, cast

import click

from . import funsd_protocol as P1
from . import funsd_protocol_2 as P2
from .funsd_execution import protocol_commit, registered_file_for_output, require_kie_fkv2, require_offline_environment, require_protocol_meta, require_registered_inputs, require_runtime_versions, resume_done, validate_record_rows
from .funsd_items import BLANK_IMAGE_SIZE, FUNSD_SHA256, FUNSD_TERMS, FUNSD_URL, SPLITS, VLM_PROMPT, build_items, form_ids, image_path, norm_label, sha256_file, vlm_form_order, vlm_items, wrong_image_map
from .funsd_kie_core import _diff_row, compute_pilot, fresh_form_ids, holm_adjust, layout_label, majority_label, normalise_box, split_line_words
from .funsd_kv import clean_completion, load_jsonl, load_predictions, ocr_layout_answer, score_answered, score_unlinked, train_prior
from .sysutil import peak_rss_kb

MODEL_ARMS = ("smolvlm500m", "donut_docvqa", "layoutlmv3_funsd_rule")
MAIN_RECORD_KEYS = ("smolvlm500m", "donut_docvqa", "layoutlmv3_funsd_rule")
COMPARED_KEYS = ("corpus", "protocol", "items", "arms", "h1", "secondary", "controls",
                 "determinism", "stratification", "records", "predictions")


# --- pure helpers ---------------------------------------------------------


def _git() -> dict:
    def run(*a: str) -> str:
        return subprocess.run(["git", *a], capture_output=True, text=True).stdout.strip()
    return {"commit": run("rev-parse", "HEAD"), "dirty": bool(run("status", "--porcelain"))}


def _protocol_commit() -> str:
    return protocol_commit()


def _write_json(path: str, obj: dict) -> None:
    os.makedirs(os.path.dirname(path) or ".", exist_ok=True)
    with open(path, "w") as f:
        json.dump(obj, f, indent=2, sort_keys=True)
        f.write("\n")


def _meta_common(out: str, rows: list[dict], registered: int, extra: dict) -> dict:
    meta = {"rows": len(rows), "registered_rows": registered,
            "gpu": "none", "external_cost_usd": 0, "cpu_count": os.cpu_count(),
            "platform": platform.platform(), "protocol_commit": _protocol_commit()}
    for key in ("cpu_s", "wall_s", "prompt_tokens", "completion_tokens"):
        vals = [float(r[key]) for r in rows if isinstance(r.get(key), int | float)]
        if vals:
            meta[key + "_sum"] = round(sum(vals), 1) if key.endswith("_s") else int(sum(vals))
    meta.update(extra)
    with open(out + ".meta.json", "w") as f:
        json.dump(meta, f, indent=2, sort_keys=True)
        f.write("\n")
    return meta


def _page(root: str, split: str, fid: str, condition: str, swap: dict[str, str]):
    from PIL import Image
    if condition == "blank_image":
        return Image.new("RGB", BLANK_IMAGE_SIZE, "white")
    shown = swap[fid] if condition == "wrong_image" else fid
    return Image.open(image_path(root, split, shown)).convert("RGB")


def _strict_predictions(path: str, want: list[dict], *, completion: bool) -> tuple[dict[str, str], list[dict], dict]:
    """Load a record and refuse rows outside or out of the registered order."""
    rows = validate_record_rows(path, want, completion=completion)
    if any(not isinstance(r.get("item_id"), str) for r in rows):
        raise SystemExit(f"{path}: a row has no string item_id")
    ids = [cast(str, r["item_id"]) for r in rows]
    if len(ids) != len(set(ids)):
        raise SystemExit(f"{path}: duplicate item_id rows")
    want_ids = [it["item_id"] for it in want]
    extra = sorted(set(ids) - set(want_ids))
    if extra:
        raise SystemExit(f"{path}: {len(extra)} rows are not registered items")
    if ids != want_ids[:len(ids)]:
        raise SystemExit(f"{path}: rows are not a prefix of the registered order")
    if completion:
        pred = {r["item_id"]: clean_completion(str(r.get("completion", ""))) for r in rows}
    else:
        pred = {r["item_id"]: str(r.get("prediction", "")) for r in rows}
    done = [it for it in want if it["item_id"] in pred]
    missing = {it["item_id"] for it in want if it["item_id"] not in pred}
    full_forms = {it["form_id"] for it in done} - {it["form_id"] for it in want if it["item_id"] in missing}
    done = [it for it in done if it["form_id"] in full_forms]
    meta = {}
    if os.path.exists(path + ".meta.json"):
        with open(path + ".meta.json") as f:
            meta = json.load(f)
    info = {"file": path, "sha256": sha256_file(path), "registered_items": len(want),
            "recorded_items": len(rows), "scored_items": len(done),
            "scored_forms": len(full_forms), "complete": len(done) == len(want),
            "record_meta": meta}
    return pred, done, info


# --- model recorders ------------------------------------------------------


@click.group()
def cli():
    """F-KV 2.0 recorders, train pilot, study and head-to-head summary."""


@cli.command("donut-record")
@click.option("--funsd", "root", default="../forge/data/funsd")
@click.option("--split", type=click.Choice(sorted(SPLITS)), default="test")
@click.option("--condition", type=click.Choice(["image", "wrong_image", "blank_image"]), default="image")
@click.option("--n-forms", type=int, required=True)
@click.option("--order-seed", type=int, required=True)
@click.option("--threads", default=4)
@click.option("--resume", is_flag=True,
              help="Append to a structurally exact interrupted recording only.")
@click.option("--fkv2-registered", is_flag=True,
              help="Enforce the registered F-KV 2.0 output shape and path.")
@click.option("--out", required=True)
def donut_record(root: str, split: str, condition: str, n_forms: int, order_seed: int,
                 threads: int, resume: bool, fkv2_registered: bool, out: str) -> None:
    """Record Donut-DocVQA completions, greedily, in the registered form order."""
    output_arm = registered_file_for_output(out)
    registered = fkv2_registered or output_arm is not None
    if registered:
        require_offline_environment()

    import torch
    import transformers
    from transformers import DonutProcessor, VisionEncoderDecoderModel

    if registered:
        require_runtime_versions(torch.__version__, transformers.__version__)
        protocol_commit()
        require_registered_inputs(root)
    torch.set_num_threads(threads)
    items, _ = build_items(root, split)
    order = vlm_form_order(form_ids(root, split), order_seed)
    want = vlm_items(items, order, n_forms)
    swap = wrong_image_map(form_ids(root, split), P2.WRONG_IMAGE_SEED)
    if registered:
        require_kie_fkv2(str(output_arm), {"split": split, "condition": condition, "n_forms": n_forms,
                                           "order_seed": order_seed, "threads": threads, "output_arm": output_arm})
    done = resume_done(out, want, completion=True, allow_resume=resume)
    proc = DonutProcessor.from_pretrained(P2.DONUT_MODEL, revision=P2.DONUT_REVISION)
    model = VisionEncoderDecoderModel.from_pretrained(P2.DONUT_MODEL, revision=P2.DONUT_REVISION, torch_dtype=torch.float32).eval()
    if registered:
        require_registered_inputs(root)
    page_state: dict[str, Any] = {"key": None, "encoder_outputs": None}
    with open(out, "a") as f:
        for i, it in enumerate(want):
            if it["item_id"] in done:
                continue
            w0, c0 = time.perf_counter(), time.process_time()
            shown = "blank" if condition == "blank_image" else (
                swap[it["form_id"]] if condition == "wrong_image" else it["form_id"])
            if page_state["key"] != shown:
                page = _page(root, split, it["form_id"], condition, swap)
                pix = proc(page, return_tensors="pt").pixel_values
                with torch.no_grad():
                    page_state["encoder_outputs"] = model.encoder(pixel_values=pix)
                page_state["key"] = shown
            task = f"<s_docvqa><s_question>{VLM_PROMPT.format(label=it['label'])}</s_question><s_answer>"
            dec = proc.tokenizer(task, add_special_tokens=False, return_tensors="pt").input_ids
            with torch.no_grad():
                out_ids = model.generate(encoder_outputs=page_state["encoder_outputs"],
                                         decoder_input_ids=dec, do_sample=False, num_beams=1,
                                         max_new_tokens=P2.MAX_NEW_TOKENS)
            raw = proc.batch_decode(out_ids)[0]
            seq = raw.replace(proc.tokenizer.eos_token, "").replace(proc.tokenizer.pad_token, "")
            seq = re.sub(r"<.*?>", "", seq, count=1).strip()
            answer = proc.token2json(seq).get("answer", "")
            f.write(json.dumps({"index": i, "item_id": it["item_id"], "condition": condition,
                                "completion": answer, "raw": raw,
                                "prompt_tokens": int(dec.shape[1]),
                                "completion_tokens": int(out_ids.shape[1] - dec.shape[1]),
                                "wall_s": round(time.perf_counter() - w0, 3),
                                "cpu_s": round(time.process_time() - c0, 3)},
                               sort_keys=True) + "\n")
            f.flush()
    rows = validate_record_rows(out, want, completion=True)
    _meta_common(out, rows, len(want),
                 {"model": P2.DONUT_MODEL, "revision": P2.DONUT_REVISION,
                  "dtype": "float32", "decoding": {"do_sample": False, "num_beams": 1,
                                                   "max_new_tokens": P2.MAX_NEW_TOKENS},
                  "prompt": VLM_PROMPT, "task_wrapper": "<s_docvqa><s_question>...</s_question><s_answer>",
                  "condition": condition, "threads": threads, "encoder_cache": "per shown page",
                  "packages": {"torch": torch.__version__, "transformers": transformers.__version__}})
    click.echo(f"{len(rows)}/{len(want)} rows in {out}")


def _layout_words(lines: list[dict]) -> list[dict]:
    words = []
    for li, line in enumerate(lines):
        for word in split_line_words(line):
            words.append({**word, "line_index": li})
    return words


def _classify_layout_page(processor: Any, model: Any, image: Any, lines: list[dict]) -> list[dict]:
    """Run LayoutLMv3 in independent windows of at most 512 tokens."""
    import torch

    words = _layout_words(lines)
    if not words:
        return [{**ln, "kie_label": "O"} for ln in lines]
    width, height = image.size
    all_labels: list[str] = []
    start = 0
    while start < len(words):
        size = min(256, len(words) - start)
        while size > 1:
            chunk = words[start:start + size]
            boxes = [normalise_box(w, width, height) for w in chunk]
            probe = processor.tokenizer(text=[w["text"] for w in chunk], boxes=boxes, truncation=False)
            if len(probe["input_ids"]) <= 512:
                break
            size //= 2
        chunk = words[start:start + size]
        boxes = [normalise_box(w, width, height) for w in chunk]
        enc = processor(images=image, text=[w["text"] for w in chunk], boxes=boxes,
                        return_tensors="pt", truncation=True, max_length=512, padding="max_length")
        if int(enc["input_ids"].shape[1]) > 512:
            raise RuntimeError("LayoutLMv3 window exceeds 512 tokens")
        with torch.no_grad():
            logits = model(**enc).logits[0]
        ids = logits.argmax(dim=-1).tolist()
        word_ids = enc.word_ids()
        first: dict[int, str] = {}
        for pos, wid in enumerate(word_ids):
            if wid is not None and wid not in first:
                first[wid] = layout_label(model.config.id2label[int(ids[pos])])
        if len(first) < len(chunk):
            raise RuntimeError("LayoutLMv3 window dropped a word")
        all_labels.extend(first.get(i, "O") for i in range(len(chunk)))
        start += len(chunk)
    by_line: defaultdict[int, list[str]] = defaultdict(list)
    for w, lab in zip(words, all_labels, strict=False):
        by_line[w["line_index"]].append(lab)
    return [{**ln, "kie_label": majority_label(by_line[i])} for i, ln in enumerate(lines)]


@cli.command("layoutlmv3-record")
@click.option("--funsd", "root", default="../forge/data/funsd")
@click.option("--split", type=click.Choice(sorted(SPLITS)), default="test")
@click.option("--ocr", "ocr_path", required=True)
@click.option("--threads", default=4)
@click.option("--n-forms", default=None, type=int)
@click.option("--order-seed", default=None, type=int)
@click.option("--resume", is_flag=True,
              help="Append to a structurally exact interrupted recording only.")
@click.option("--fkv2-registered", is_flag=True,
              help="Enforce the registered F-KV 2.0 output shape and path.")
@click.option("--out", required=True)
def layoutlmv3_record(root: str, split: str, ocr_path: str, threads: int,
                      n_forms: int | None, order_seed: int | None, resume: bool,
                      fkv2_registered: bool, out: str) -> None:
    """Classify OCR lines with LayoutLMv3-FUNSD, then apply the layout rule."""
    output_arm = registered_file_for_output(out)
    registered = fkv2_registered or output_arm is not None
    if registered:
        require_offline_environment()

    import torch
    import transformers
    from PIL import Image
    from transformers import AutoTokenizer, LayoutLMv3ForTokenClassification, LayoutLMv3ImageProcessor, LayoutLMv3Processor

    if registered:
        require_runtime_versions(torch.__version__, transformers.__version__)
        protocol_commit()
        require_registered_inputs(root, ocr_path)
    torch.set_num_threads(threads)
    items, _ = build_items(root, split)
    order = vlm_form_order(form_ids(root, split), P2.VLM_ORDER_SEED if order_seed is None else order_seed)
    n_forms = len(order) if n_forms is None else n_forms
    want = vlm_items(items, order, n_forms)
    if registered:
        require_kie_fkv2("layoutlmv3_funsd_rule", {"split": split, "n_forms": n_forms, "threads": threads,
                         "order_seed": P2.VLM_ORDER_SEED if order_seed is None else order_seed,
                         "ocr_sha256": sha256_file(ocr_path), "output_arm": output_arm})
    done = resume_done(out, want, completion=False, allow_resume=resume)
    # The pinned FUNSD fine-tune publishes no preprocessor_config.json. Its
    # tokenizer is pinned to the fine-tune revision; the image processor is
    # pinned separately to the public base model revision recorded in P2.
    image_processor = LayoutLMv3ImageProcessor.from_pretrained(P2.LAYOUTLM_IMAGE_PROCESSOR_MODEL,
        revision=P2.LAYOUTLM_IMAGE_PROCESSOR_REVISION, apply_ocr=False)
    tokenizer = AutoTokenizer.from_pretrained(P2.LAYOUTLM_MODEL, revision=P2.LAYOUTLM_REVISION)
    processor = LayoutLMv3Processor(image_processor=image_processor, tokenizer=tokenizer)
    model = LayoutLMv3ForTokenClassification.from_pretrained(P2.LAYOUTLM_MODEL, revision=P2.LAYOUTLM_REVISION, torch_dtype=torch.float32).eval()
    pages = {r["form_id"]: r["lines"] for r in load_jsonl(ocr_path)}
    if registered:
        require_registered_inputs(root, ocr_path)
    labelled: dict[str, list[dict]] = {}
    with open(out, "a") as f:
        for i, it in enumerate(want):
            if it["item_id"] in done:
                continue
            c0 = time.process_time()
            fid = it["form_id"]
            if fid not in pages:
                raise SystemExit(f"{ocr_path}: no OCR row for {fid}")
            if fid not in labelled:
                image = Image.open(image_path(root, split, fid)).convert("RGB")
                labelled[fid] = _classify_layout_page(processor, model, image, pages[fid])
            prediction = ocr_layout_answer(
                labelled[fid], it["label"],
                candidate=lambda ln: str(ln.get("kie_label", "")).endswith("ANSWER"))
            f.write(json.dumps({"index": i, "item_id": it["item_id"], "prediction": prediction,
                                "ocr_record_sha256": sha256_file(ocr_path),
                                "cpu_s": round(time.process_time() - c0, 3)},
                               sort_keys=True) + "\n")
            f.flush()
    rows = validate_record_rows(out, want, completion=False)
    _meta_common(out, rows, len(want),
                 {"model": P2.LAYOUTLM_MODEL, "revision": P2.LAYOUTLM_REVISION,
                  "image_processor_model": P2.LAYOUTLM_IMAGE_PROCESSOR_MODEL,
                  "image_processor_revision": P2.LAYOUTLM_IMAGE_PROCESSOR_REVISION,
                  "ocr_record_sha256": sha256_file(ocr_path), "word_boxes": "proportional line slices",
                  "line_label": "word majority, ties to O", "candidate": "kie_label endswith ANSWER",
                  "threads": threads,
                  "packages": {"torch": torch.__version__, "transformers": transformers.__version__}})
    click.echo(f"{len(rows)}/{len(want)} rows in {out}")


# --- train-split pilot ----------------------------------------------------


@cli.command()
@click.option("--funsd", "root", default="../forge/data/funsd")
@click.option("--ocr", "ocr_path", default="../forge/data/funsd/ocr-rapidocr-train.jsonl")
@click.option("--donut", "donut_path", default="../forge/data/funsd/pilot-donut-train.jsonl")
@click.option("--layout", "layout_path", default="../forge/data/funsd/pilot-layoutlmv3-train.jsonl")
@click.option("--n-answered-forms", default=10, type=int)
@click.option("--out", required=True)
def pilot(root: str, ocr_path: str, donut_path: str, layout_path: str,
          n_answered_forms: int, out: str) -> None:
    """Compute train-only pilot variances; never read the test split here."""
    r = compute_pilot(root, ocr_path, donut_path, layout_path, n_answered_forms)
    _write_json(out, r)
    click.echo(f"wrote {out}")


# --- study and head-to-head -----------------------------------------------


def _arm_predictions(root: str, split: str, train: list[dict], test: list[dict],
                     results_dir: str) -> tuple[dict[str, dict[str, str]], dict]:
    prior, fallback = train_prior(train)
    preds = {
        "always_empty": {it["item_id"]: "" for it in test},
        "train_prior_text_only": {it["item_id"]: prior.get(norm_label(it["label"]), fallback) for it in test},
    }
    files = {}
    for arm, name in (("ocr_layout", P1.OCR_PRED_FILE), ("ocr_gold_box", P1.OCR_GOLDBOX_FILE)):
        path = os.path.join(results_dir, name)
        if not os.path.exists(path):
            raise SystemExit(f"{path}: required F-KV OCR prediction file is absent")
        rec = load_predictions(path)
        preds[arm] = {k: str(v["prediction"]) for k, v in rec.items()}
        files[arm] = {"file": name, "sha256": sha256_file(path)}
    return preds, files


def _load_main_records(root: str, results_dir: str, test: list[dict]) -> tuple[dict[str, dict[str, str]], dict[str, list[dict]], dict]:
    forms = form_ids(root, "test")
    order = vlm_form_order(forms, P2.VLM_ORDER_SEED)
    want = vlm_items(test, order, P2.N_FORMS_ALL)
    preds: dict[str, dict[str, str]] = {}
    done: dict[str, list[dict]] = {}
    records = {}
    for arm in MAIN_RECORD_KEYS:
        path = os.path.join(results_dir, P2.FILES[arm])
        if not os.path.exists(path):
            raise SystemExit(f"{path}: registered F-KV 2.0 record is absent")
        pred, complete_items, info = _strict_predictions(path, want, completion=(arm != "layoutlmv3_funsd_rule"))
        require_protocol_meta(path, info["record_meta"])
        preds[arm], done[arm], records[arm] = pred, complete_items, info
    return preds, done, records


def _load_controls(results_dir: str, root: str, test: list[dict]) -> dict:
    forms = form_ids(root, "test")
    order = vlm_form_order(forms, P2.VLM_ORDER_SEED)
    want = vlm_items(test, order, P2.N_CONTROL_FORMS)
    out: dict[str, dict] = {"smolvlm500m": {}, "donut_docvqa": {}}
    specs = {
        ("smolvlm500m", "wrong_image"): P1.VLM_FILES["wrong_image"],
        ("smolvlm500m", "blank_image"): P1.VLM_FILES["blank_image"],
        ("donut_docvqa", "wrong_image"): P2.FILES["donut_docvqa_wrong_image"],
        ("donut_docvqa", "blank_image"): P2.FILES["donut_docvqa_blank_image"],
    }
    for (model, condition), name in specs.items():
        path = os.path.join(results_dir, name)
        if not os.path.exists(path):
            raise SystemExit(f"{path}: registered control record is absent")
        pred, done, info = _strict_predictions(path, want, completion=True)
        if name.startswith("funsd-kv2/"):
            require_protocol_meta(path, info["record_meta"])
        out[model][condition] = {**info, "answered": score_answered(done, pred, 2000, 0) if done else None}
    return out


def compute_fkv2(funsd_root: str, results_dir: str, B: int = 2000, seed: int = 0) -> dict:
    wall0, cpu0 = time.perf_counter(), time.process_time()
    train, train_counts = build_items(funsd_root, "train")
    test, test_counts = build_items(funsd_root, "test")
    answered = [it for it in test if it["kind"] == "answered"]
    unlinked = [it for it in test if it["kind"] == "unlinked"]
    preds, arm_files = _arm_predictions(funsd_root, "test", train, test, results_dir)
    model_preds, model_done, records = _load_main_records(funsd_root, results_dir, test)
    preds.update(model_preds)

    arms: dict[str, dict[str, Any]] = {}
    for arm, pred in preds.items():
        items_for_arm = answered if arm not in MODEL_ARMS else model_done[arm]
        row = {"answered": score_answered(items_for_arm, pred, B, seed) if items_for_arm else None}
        if arm not in MODEL_ARMS and arm != "ocr_gold_box":
            row["unlinked"] = score_unlinked(unlinked, pred, B, seed)
        if arm in arm_files:
            row["predictions_file"] = arm_files[arm]
        arms[arm] = row
    arms["ocr_gold_box"]["note"] = "diagnostic: told where the answer is by the gold boxes"

    fresh = set(fresh_form_ids(form_ids(funsd_root, "test")))
    h1_items = [it for it in model_done["smolvlm500m"] if it["form_id"] in fresh]
    h1 = _diff_row(h1_items, preds["smolvlm500m"], preds["ocr_layout"], B, seed) if h1_items else None
    if h1 is not None:
        h1["forms"] = sorted({it["form_id"] for it in h1_items})
        h1["fresh_definition"] = f"positions {P2.FRESH_FROM + 1}..{P2.N_FORMS_ALL} of the seeded order"

    def common(a: str, b: str) -> list[dict]:
        ids = {it["item_id"] for it in model_done[a]} & {it["item_id"] for it in model_done.get(b, answered)}
        return [it for it in answered if it["item_id"] in ids]

    specs = {
        "H2": ("smolvlm500m", "train_prior_text_only"),
        "H3": ("donut_docvqa", "ocr_layout"),
        "H4": ("layoutlmv3_funsd_rule", "ocr_layout"),
        "H5": ("smolvlm500m", "donut_docvqa"),
    }
    raw_secondary: dict[str, dict[str, Any] | None] = {}
    for name, (a, b) in specs.items():
        if a in MODEL_ARMS and b in MODEL_ARMS:
            items = common(a, b)
        elif a in MODEL_ARMS:
            items = model_done[a]
        else:
            items = answered
        raw_secondary[name] = _diff_row(items, preds[a], preds[b], B, seed) if items else None
    adjusted = holm_adjust({k: v["sign_flip_p"] for k, v in raw_secondary.items() if v is not None})
    secondary: dict[str, dict[str, Any] | None] = {}
    for name, srow in raw_secondary.items():
        secondary[name] = None if srow is None else {**srow, "holm_p": adjusted[name],
                                                     "contrast": f"{specs[name][0]} minus {specs[name][1]}"}

    controls = _load_controls(results_dir, funsd_root, test)
    for model, by_condition in controls.items():
        for condition, row in by_condition.items():
            records[f"{model}_{condition}"] = {k: v for k, v in row.items() if k != "answered"}

    old_path = os.path.join(results_dir, P1.VLM_FILES["image"])
    old = load_predictions(old_path) if os.path.exists(old_path) else {}
    new_raw = load_predictions(os.path.join(results_dir, P2.FILES["smolvlm500m"]))
    shared = sorted(set(old) & set(new_raw))
    byte_same = sum(str(old[k].get("completion", "")) == str(new_raw[k].get("completion", "")) for k in shared)
    determinism = {"comparison_file": P1.VLM_FILES["image"], "shared_items": len(shared),
                   "byte_identical_completions": byte_same}

    stratification: dict[str, Any] = {"replicated_form_ids_file": "prior-benchmark-overlap.json", "rows": None}
    overlap_path = os.path.join(results_dir, "prior-benchmark-overlap.json")
    if os.path.exists(overlap_path):
        with open(overlap_path) as f:
            rep = (json.load(f).get("funsd") or {}).get("replicated_form_ids") or {}
            replicated_ids = rep if isinstance(rep, list) else list(rep.get("exact", [])) + list(rep.get("near", []))
            replicated = set(replicated_ids)
        rows = {}
        for replicated_flag in (True, False):
            subset = [it for it in answered if (it["form_id"] in replicated) is replicated_flag]
            rows["replicated" if replicated_flag else "not_replicated"] = {
                arm: score_answered([it for it in subset if it["item_id"] in preds[arm]],
                                    preds[arm], B, seed)
                for arm in MODEL_ARMS if subset}
        stratification["rows"] = rows
        stratification["note"] = "descriptive only; training exposure is not removed by this stratification"

    out: dict[str, Any] = {
        "what": "F-KV 2.0: full-split field reading on FUNSD test scans under the registered protocol. Field reading evidence, not an I-9 compliance result.",
        "corpus": {"url": FUNSD_URL, "sha256": FUNSD_SHA256, "terms": FUNSD_TERMS,
                   "committed": False, "forms": {s: len(form_ids(funsd_root, s)) for s in SPLITS}},
        "protocol": {"module": "habeas_model.funsd_protocol_2", "freeze_tag": "fkv2-protocol",
                     "models": {"smolvlm500m": {"model": P2.VLM_MODEL, "revision": P2.VLM_REVISION},
                                "donut_docvqa": {"model": P2.DONUT_MODEL, "revision": P2.DONUT_REVISION,
                                                 "licence": "MIT"},
                                "layoutlmv3_funsd_rule": {"model": P2.LAYOUTLM_MODEL,
                                                          "revision": P2.LAYOUTLM_REVISION,
                                                          "licence": "CC BY-NC-SA 4.0"}},
                     "order_seed": P2.VLM_ORDER_SEED, "wrong_image_seed": P2.WRONG_IMAGE_SEED,
                     "n_forms_all": P2.N_FORMS_ALL, "fresh_from": P2.FRESH_FROM,
                     "n_control_forms": P2.N_CONTROL_FORMS,
                     "bootstrap": {"B": B, "seed": seed, "unit": "form"},
                     "sign_flip": {"draws": P2.SIGN_FLIP_DRAWS, "seed": seed},
                     "multiplicity": "Holm over H2..H5"},
        "items": {"train": train_counts, "test": test_counts},
        "arms": arms, "h1": h1, "secondary": secondary, "controls": controls,
        "determinism": determinism, "stratification": stratification, "records": records,
        "training_exposure": [
            "Donut's pre-training corpus is IIT-CDIP; FUNSD test pages may have been seen.",
            "LayoutLMv3-FUNSD was fine-tuned on FUNSD train, and some test forms repeat train templates.",
            "SmolVLM's training data is not known."],
    }
    out["predictions"] = P2.evaluate_predictions(out)
    out["effort"] = {"what": "observed, this scoring run only; not compared by --check",
                     "wall_s": round(time.perf_counter() - wall0, 3),
                     "cpu_s": round(time.process_time() - cpu0, 3),
                     "peak_rss_kb": peak_rss_kb(), "gpu": "none", "external_cost_usd": 0,
                     "labels": "FUNSD's published human annotations; 0 new labels"}
    out["provenance"] = {"git": _git(), "python": platform.python_version()}
    return json.loads(json.dumps(out))


@cli.command()
@click.option("--funsd", "root", default="../forge/data/funsd")
@click.option("--results", "results_dir", default="../results")
@click.option("--out", default=None)
@click.option("--check", default=None)
@click.option("--bootstrap", "B", default=2000)
@click.option("--seed", default=0)
def study(root: str, results_dir: str, out: str | None, check: str | None, B: int, seed: int) -> None:
    """Score the committed F-KV 2.0 records against fetched FUNSD gold."""
    r = compute_fkv2(root, results_dir, B, seed)
    if check:
        with open(check) as f:
            want = json.load(f)
        bad = [k for k in COMPARED_KEYS if r.get(k) != want.get(k)]
        if bad:
            raise SystemExit(f"{check} differs on: {', '.join(bad)}")
        click.echo(f"ok: {check} matches on {', '.join(COMPARED_KEYS)}")
        return
    if out:
        _write_json(out, r)
        click.echo(f"wrote {out}")
    else:
        click.echo(json.dumps({k: r[k] for k in ("items", "h1", "predictions")}, indent=2))


def compute_h2h(results_dir: str) -> dict:
    path = os.path.join(results_dir, "funsd-kv2-study.json")
    if not os.path.exists(path):
        return {"what": "Published KIE head-to-head summary under habeas protocols.",
                "funsd_kv2": {"status": "not run", "reason": "results/funsd-kv2-study.json is absent"},
                "i9_image_2": None}
    with open(path) as f:
        r = json.load(f)
    rows = {}
    for arm in MODEL_ARMS:
        row = (r.get("arms") or {}).get(arm) or {}
        rows[arm] = {"answered": row.get("answered"), "record": (r.get("records") or {}).get(arm)}
    return {"what": "Published KIE head-to-head summary under habeas protocols.",
            "funsd_kv2": {"status": "measured", "study_file": "funsd-kv2-study.json",
                          "study_sha256": sha256_file(path), "arms": rows,
                          "h1": r.get("h1"), "secondary": r.get("secondary"),
                          "training_exposure": r.get("training_exposure")},
            "i9_image_2": None}


@cli.command()
@click.option("--results", "results_dir", default="../results")
@click.option("--out", default=None)
@click.option("--check", default=None)
def h2h(results_dir: str, out: str | None, check: str | None) -> None:
    """Write or check the derived KIE head-to-head summary."""
    r = compute_h2h(results_dir)
    if check:
        with open(check) as f:
            want = json.load(f)
        if r != want:
            raise SystemExit(f"{check} differs")
        click.echo(f"ok: {check} matches")
        return
    if out:
        _write_json(out, r)
        click.echo(f"wrote {out}")
    else:
        click.echo(json.dumps(r, indent=2))


if __name__ == "__main__":
    cli()
