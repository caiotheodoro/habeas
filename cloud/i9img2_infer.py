"""Standalone I9-IMG 2 inference runner. No habeas import, no oracle, no labels.

It reads a job bundle written by `habeas_model.i9img2_recorder export` (a
`job.json` plus page PNGs), asks one pinned model the registered questions,
and appends raw capture rows. It never sees a task, a truth field or a verdict:
the bundle holds page bytes, page hashes, questions and model pins only.
Admission into registered record files is a separate offline step
(`habeas_model.i9img2_recorder admit`).

    python i9img2_infer.py --job job.json --pages pages/ --arm qwen25vl7b \
        --conditions image,wrong_page,blank,audit --out raw/

Greedy decoding everywhere. Resumable by (condition, task_id, field).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import re
import time
from importlib import metadata
from typing import Any

CAPTURE_SCHEMA = "habeas.i9img2-raw-capture/v1"
RUNNER_VERSION = "1"


def sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def load_done(path: str) -> set[tuple[str, str]]:
    if not os.path.exists(path):
        return set()
    with open(path, encoding="utf-8") as f:
        return {(r["task_id"], r["field"]) for r in map(json.loads, filter(str.strip, f))}


def cells(job: dict[str, Any], condition: str, limit: int | None) -> list[dict[str, Any]]:
    """Ordered (task, shown page) units for one condition. `limit` truncates
    the page list for rehearsal; registered runs pass the registered n."""
    pages = job["pages"]
    if condition == "blank":
        return [{"task_id": "blank", "shown": None, "shown_sha256": job["blank_input_sha256"]}]
    n = len(pages) if limit is None else min(limit, len(pages))
    out = []
    for i in range(n):
        src = pages[job["wrong_page"][i]] if condition == "wrong_page" else pages[i]
        out.append({"task_id": pages[i]["task_id"], "shown": src["task_id"], "shown_sha256": src["sha256"]})
    return out


def page_path(job: dict[str, Any], pages_dir: str, cell: dict[str, Any], tmp: str) -> str:
    if cell["shown"] is None:
        from PIL import Image
        path = os.path.join(tmp, "blank.png")
        if not os.path.exists(path):
            Image.new("RGB", tuple(job["page_size"]), "white").save(path)
        return path
    path = os.path.join(pages_dir, cell["shown"] + ".png")
    if sha256_file(path) != cell["shown_sha256"]:
        raise SystemExit(f"{path} is not the page in the job bundle")
    return path


def snapshot(pin: dict[str, Any]) -> tuple[str, str]:
    """Download exactly the pinned revision; return (local path, commit)."""
    from huggingface_hub import snapshot_download
    path = snapshot_download(pin["model"], revision=pin["revision"])
    return path, os.path.basename(os.path.normpath(path))


class ChatReader:
    """Any transformers image-text-to-text chat model, batched greedy."""

    def __init__(self, pin: dict[str, Any]):
        import torch
        from transformers import AutoModelForImageTextToText, AutoProcessor
        self.torch = torch
        dtype = {"float32": torch.float32, "bfloat16": torch.bfloat16}[pin["dtype"]]
        path, self.commit = snapshot(pin)
        self.proc = AutoProcessor.from_pretrained(path)
        self.proc.tokenizer.padding_side = "left"
        self.model = AutoModelForImageTextToText.from_pretrained(path, dtype=dtype).eval()
        self.device = "cuda" if torch.cuda.is_available() else "cpu"
        self.model.to(self.device)
        tok = self.proc.tokenizer
        self.stop_ids = {i for i in [tok.eos_token_id, tok.pad_token_id] if i is not None}
        gen_eos = self.model.generation_config.eos_token_id
        if gen_eos is not None:
            self.stop_ids |= set(gen_eos if isinstance(gen_eos, list) else [gen_eos])

    def ask(self, image_path: str | list[str], texts: list[str], max_new_tokens: int,
            system: str | None = None) -> list[dict[str, Any]]:
        torch = self.torch
        convs = []
        paths = image_path if isinstance(image_path, list) else [image_path] * len(texts)
        for text, image_path in zip(texts, paths, strict=True):
            msgs = []
            if system is not None:
                msgs.append({"role": "system", "content": [{"type": "text", "text": system}]})
            msgs.append({"role": "user", "content": [{"type": "image", "path": image_path},
                                                     {"type": "text", "text": text}]})
            convs.append(msgs)
        inp = self.proc.apply_chat_template(convs, add_generation_prompt=True, tokenize=True,
                                            return_dict=True, return_tensors="pt", padding=True)
        inp = {k: (v.to(self.device) if hasattr(v, "to") else v) for k, v in inp.items()}
        for k, v in list(inp.items()):
            if hasattr(v, "is_floating_point") and v.is_floating_point():
                inp[k] = v.to(self.model.dtype)
        with torch.no_grad():
            gen = self.model.generate(**inp, do_sample=False, num_beams=1, max_new_tokens=max_new_tokens)
        n_in = inp["input_ids"].shape[1]
        out = []
        for row, mask in zip(gen[:, n_in:], inp["attention_mask"], strict=True):
            ids = row.tolist()
            n_out = len(ids)
            for j, tid in enumerate(ids):
                if tid in self.stop_ids:
                    n_out = j + 1
                    break
            out.append({"completion": self.proc.tokenizer.decode(ids[:n_out], skip_special_tokens=True),
                        "prompt_tokens": int(mask.sum()), "completion_tokens": n_out})
        return out


class DonutReader:
    """Donut-DocVQA, encoder run once per shown page, greedy, as in F-KV 2.0."""

    def __init__(self, pin: dict[str, Any]):
        import torch
        from transformers import DonutProcessor, VisionEncoderDecoderModel
        self.torch = torch
        path, self.commit = snapshot(pin)
        self.proc = DonutProcessor.from_pretrained(path)
        self.model = VisionEncoderDecoderModel.from_pretrained(path, dtype=torch.float32).eval()
        self.device = "cuda" if torch.cuda.is_available() else "cpu"
        self.model.to(self.device)
        self.template = pin["task_prompt"]

    def ask(self, image_path: str, texts: list[str], max_new_tokens: int,
            system: str | None = None) -> list[dict[str, Any]]:
        from PIL import Image
        torch = self.torch
        page = Image.open(image_path).convert("RGB")
        pix = self.proc(page, return_tensors="pt").pixel_values.to(self.device)
        with torch.no_grad():
            enc = self.model.encoder(pixel_values=pix)
        out = []
        tok = self.proc.tokenizer
        for text in texts:
            dec = tok(self.template.format(question=text), add_special_tokens=False,
                      return_tensors="pt").input_ids.to(self.device)
            with torch.no_grad():
                ids = self.model.generate(encoder_outputs=enc, decoder_input_ids=dec, do_sample=False,
                                          num_beams=1, max_new_tokens=max_new_tokens)
            raw = self.proc.batch_decode(ids)[0]
            seq = raw.replace(tok.eos_token, "").replace(tok.pad_token, "")
            seq = re.sub(r"<.*?>", "", seq, count=1).strip()
            answer = self.proc.token2json(seq).get("answer", "")
            # A non-string parse (nested or repeated answer tags) is an
            # unparseable completion: an empty prediction, never repaired.
            out.append({"completion": answer if isinstance(answer, str) else "", "raw": raw,
                        "prompt_tokens": int(dec.shape[1]),
                        "completion_tokens": int(ids.shape[1] - dec.shape[1])})
        return out


def run(job_path: str, pages_dir: str, arm: str, conditions: list[str], out_dir: str,
        limit: int | None, batch: int, wrong_limit: int | None = None,
        audit_batch: int = 8) -> dict[str, Any]:
    with open(job_path, encoding="utf-8") as f:
        job = json.load(f)
    pin = job["readers"][arm]
    os.makedirs(out_dir, exist_ok=True)
    tmp = os.path.join(out_dir, "_tmp")
    os.makedirs(tmp, exist_ok=True)
    t_load = time.perf_counter()
    reader: Any = DonutReader(pin) if pin["kind"] == "donut" else ChatReader(pin)
    load_s = time.perf_counter() - t_load
    if reader.commit != pin["revision"]:
        raise SystemExit(f"{arm}: loaded commit {reader.commit} is not the pinned revision")
    fields = job["field_keys"]
    wall: dict[str, float] = {}
    for condition in conditions:
        path = os.path.join(out_dir, f"{arm}.{condition}.raw.jsonl")
        done = load_done(path)
        t0 = time.perf_counter()
        lim = wrong_limit if (condition == "wrong_page" and wrong_limit is not None) else limit
        with open(path, "a", encoding="utf-8") as f:
            if condition == "audit":
                pending = [c for c in cells(job, condition, lim) if (c["task_id"], "audit") not in done]
                for s in range(0, len(pending), audit_batch):
                    group = pending[s:s + audit_batch]
                    w0 = time.perf_counter()
                    answers = reader.ask([page_path(job, pages_dir, c, tmp) for c in group],
                                         [job["audit"]["prompt"]] * len(group),
                                         job["audit"]["max_new_tokens"], job["audit"]["system"])
                    dt = round((time.perf_counter() - w0) / len(group), 4)
                    for cell, ans in zip(group, answers, strict=True):
                        f.write(json.dumps({"schema": CAPTURE_SCHEMA, "arm": arm, "condition": condition,
                                            "task_id": cell["task_id"], "field": "audit",
                                            "shown_sha256": cell["shown_sha256"], "wall_s": dt, **ans},
                                           sort_keys=True, ensure_ascii=False) + "\n")
                    f.flush()
            for cell in ([] if condition == "audit" else cells(job, condition, lim)):
                img = page_path(job, pages_dir, cell, tmp)
                abstain = condition == "image_abstain"
                todo = [k for k in (job["abstain_keys"] if abstain else fields)
                        if (cell["task_id"], k) not in done]
                prompts = [job["questions_abstain" if abstain else "questions"][k] for k in todo]
                system, max_new, step = None, pin["max_new_tokens"], batch
                for s in range(0, len(todo), step):
                    keys = todo[s:s + step]
                    w0 = time.perf_counter()
                    answers = reader.ask(img, prompts[s:s + step], max_new, system)
                    dt = round((time.perf_counter() - w0) / len(keys), 4)
                    for key, ans in zip(keys, answers, strict=True):
                        f.write(json.dumps({"schema": CAPTURE_SCHEMA, "arm": arm, "condition": condition,
                                            "task_id": cell["task_id"], "field": key,
                                            "shown_sha256": cell["shown_sha256"], "wall_s": dt, **ans},
                                           sort_keys=True, ensure_ascii=False) + "\n")
                    f.flush()
        wall[condition] = round(time.perf_counter() - t0, 1)
    import torch
    import transformers
    meta = {"schema": "habeas.i9img2-raw-meta/v1", "runner_version": RUNNER_VERSION,
            "runner_sha256": sha256_file(os.path.abspath(__file__)), "job_sha256": sha256_file(job_path),
            "arm": arm, "model": pin["model"], "revision": pin["revision"], "loaded_commit": reader.commit,
            "dtype": pin.get("dtype", "float32"), "batch": batch, "audit_batch": audit_batch, "conditions": conditions,
            "limit": limit, "wrong_limit": wrong_limit, "decoding": {"do_sample": False, "num_beams": 1},
            "packages": {"torch": torch.__version__, "transformers": transformers.__version__,
                         **{k: metadata.version(k) for k in ("pillow", "torchvision", "accelerate",
                                                              "tokenizers", "numpy")}},
            "platform": platform.platform(), "python": platform.python_version(),
            "gpu": torch.cuda.get_device_name(0) if torch.cuda.is_available() else "none",
            "load_s": round(load_s, 1), "wall_s_this_invocation": wall}
    with open(os.path.join(out_dir, f"{arm}.meta.json"), "w", encoding="utf-8") as f:
        json.dump(meta, f, indent=2, sort_keys=True)
        f.write("\n")
    return meta


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--job", required=True)
    ap.add_argument("--pages", required=True)
    ap.add_argument("--arm", required=True)
    ap.add_argument("--conditions", default="image,wrong_page,blank")
    ap.add_argument("--out", required=True)
    ap.add_argument("--limit", type=int, default=None)
    ap.add_argument("--wrong-limit", type=int, default=None)
    ap.add_argument("--batch", type=int, default=12)
    a = ap.parse_args()
    print(json.dumps(run(a.job, a.pages, a.arm, a.conditions.split(","), a.out, a.limit, a.batch,
                         a.wrong_limit), indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
