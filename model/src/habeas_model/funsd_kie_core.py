"""Torch-free arithmetic and pure helpers for F-KV 2.0."""
from __future__ import annotations

import json
import os
import re
import statistics
from collections import Counter, defaultdict
from typing import Any

from . import funsd_protocol_2 as P2
from .funsd_items import build_items, form_ids, sha256_file, vlm_form_order
from .funsd_kv import _by_form, clean_completion, load_jsonl, load_predictions, ocr_layout_answer, paired_bootstrap, score_answered
from .funsd_metrics import anls
from .i9_score import sign_flip_p


def split_line_words(line: dict) -> list[dict]:
    """Split an OCR line into words whose boxes tile the line box.

    The box boundary after each word is proportional to the cumulative number
    of non-space characters before it. This is a registered approximation:
    OCR does not report word boxes, and character width is not uniform.
    """
    words = line["text"].split()
    total = sum(len(w) for w in words)
    if not words or not total:
        return []
    x0, x1 = int(line["x0"]), int(line["x1"])
    width = x1 - x0
    out = []
    used = 0
    for word in words:
        left = x0 + round(width * used / total)
        used += len(word)
        right = x0 + round(width * used / total)
        out.append({"text": word, "x0": left, "y0": int(line["y0"]),
                    "x1": right, "y1": int(line["y1"])})
    if out:
        out[0]["x0"], out[-1]["x1"] = x0, x1
    return out


def normalise_box(box: dict, width: int, height: int) -> list[int]:
    """Normalize a pixel box to LayoutLM's 0..1000 integer coordinate frame."""
    return [
        max(0, min(1000, round(1000 * box["x0"] / width))),
        max(0, min(1000, round(1000 * box["y0"] / height))),
        max(0, min(1000, round(1000 * box["x1"] / width))),
        max(0, min(1000, round(1000 * box["y1"] / height))),
    ]


def layout_label(raw: str) -> str:
    """Map a LayoutLMv3 output label to the registered FUNSD label name.

    Semantic fine-tune labels are used as written. HYPJUDY's generic LABEL_i
    names are positional FUNSD ClassLabel ids.
    """
    if re.fullmatch(r"LABEL_[0-6]", raw):
        return P2.LAYOUTLM_DATASET_LABELS[int(raw[-1])]
    return raw


def majority_label(labels: list[str]) -> str:
    """Majority label, with every tie going to O."""
    if not labels:
        return "O"
    counts = Counter(labels)
    top = counts.most_common(1)[0][1]
    winners = [k for k, v in counts.items() if v == top]
    return winners[0] if len(winners) == 1 else "O"


def holm_adjust(p_values: dict[str, float]) -> dict[str, float]:
    """Holm-adjusted p-values for a named family."""
    m = len(p_values)
    running = 0.0
    out: dict[str, float] = {}
    for rank, (name, p) in enumerate(sorted(p_values.items(), key=lambda kv: (kv[1], kv[0])), 1):
        running = max(running, min(1.0, (m - rank + 1) * p))
        out[name] = round(running, 4)
    return out


def fresh_form_ids(forms: list[str], seed: int = P2.VLM_ORDER_SEED) -> list[str]:
    """The registered H1 forms: positions 21..50 of the seeded test order."""
    return vlm_form_order(forms, seed)[P2.FRESH_FROM:P2.N_FORMS_ALL]


def _sum_by_form(items: list[dict], value: Any) -> dict[str, float]:
    out: defaultdict[str, float] = defaultdict(float)
    for it in items:
        out[it["form_id"]] += float(value(it))
    return dict(out)


def _diff_row(items: list[dict], pred_a: dict[str, str], pred_b: dict[str, str],
              B: int, seed: int) -> dict:
    """a minus b on exactly `items`, with form bootstrap and sign-flip p."""
    if not items:
        raise ValueError("paired contrast needs at least one item")
    aa = _by_form(items, lambda it: anls(pred_a[it["item_id"]], it["gold"]))
    bb = _by_form(items, lambda it: anls(pred_b[it["item_id"]], it["gold"]))
    diffs = []
    for f in sorted(aa):
        diffs.append(sum(x - y for x, y in zip(aa[f], bb[f], strict=False)))
    sa, sb = score_answered(items, pred_a, B, seed), score_answered(items, pred_b, B, seed)
    return {"n_items": len(items), "n_forms": len(aa), "a": sa, "b": sb,
            "difference": round(sa["anls"] - sb["anls"], 4),
            "ci95_by_form": paired_bootstrap(aa, bb, B, seed),
            "sign_flip_p": sign_flip_p(diffs, P2.SIGN_FLIP_DRAWS, seed)}


def pilot_forms(root: str, n_answered_forms: int, seed: int = P2.PILOT_ORDER_SEED) -> list[str]:
    items, _ = build_items(root, "train")
    have = {it["form_id"] for it in items if it["kind"] == "answered"}
    chosen = [fid for fid in vlm_form_order(form_ids(root, "train"), seed) if fid in have]
    return chosen[:n_answered_forms]


def _sigma_by_form(items: list[dict], pred_a: dict[str, str], pred_b: dict[str, str]) -> tuple[float, dict[str, float]]:
    aa = _by_form(items, lambda it: anls(pred_a[it["item_id"]], it["gold"]))
    bb = _by_form(items, lambda it: anls(pred_b[it["item_id"]], it["gold"]))
    means = {f: (sum(x - y for x, y in zip(aa[f], bb[f], strict=False)) / len(aa[f])) for f in sorted(aa)}
    sigma = statistics.stdev(means.values()) if len(means) > 1 else 0.0
    return round(sigma, 5), {k: round(v, 5) for k, v in means.items()}


def compute_pilot(root: str, ocr_path: str, donut_path: str, layout_path: str,
                  n_answered_forms: int) -> dict:
    """Compute train-only pilot variances without reading any test form."""
    forms = pilot_forms(root, n_answered_forms)
    if len(forms) != n_answered_forms:
        raise SystemExit(f"pilot needs {n_answered_forms} answered train forms, found {len(forms)}")
    items, counts = build_items(root, "train")
    sample = [it for it in items if it["kind"] == "answered" and it["form_id"] in forms]
    pages = {r["form_id"]: r["lines"] for r in load_jsonl(ocr_path)}
    ocr = {it["item_id"]: ocr_layout_answer(pages[it["form_id"]], it["label"]) for it in sample}
    donut_rows = load_predictions(donut_path)
    layout_rows = load_predictions(layout_path)
    missing = {"donut": [it["item_id"] for it in sample if it["item_id"] not in donut_rows],
               "layoutlmv3": [it["item_id"] for it in sample if it["item_id"] not in layout_rows]}
    if missing["donut"] or missing["layoutlmv3"]:
        raise SystemExit("pilot records are incomplete: " + json.dumps({k: len(v) for k, v in missing.items()}))
    donut = {k: clean_completion(str(v.get("completion", ""))) for k, v in donut_rows.items()}
    layout = {k: str(v.get("prediction", "")) for k, v in layout_rows.items()}
    sig_d, means_d = _sigma_by_form(sample, donut, ocr)
    sig_l, means_l = _sigma_by_form(sample, layout, ocr)
    registered_l = max(sig_l, 0.37792)
    return {"what": "F-KV 2.0 train-split pilot variance evidence. It uses no test form and is pre-registration evidence, never a test outcome.",
            "split": "train", "order_seed": P2.PILOT_ORDER_SEED,
            "forms": forms, "n_answered_forms": len(forms), "n_items": len(sample),
            "item_counts_train": counts,
            "commands": {
                "ocr": "python -m habeas_model.funsd_kv ocr-record --split train --out forge/data/funsd/ocr-rapidocr-train.jsonl",
                "donut": "python -m habeas_model.funsd_kie donut-record --split train --condition image --n-forms 10 --order-seed 20261205 --out forge/data/funsd/pilot-donut-train.jsonl",
                "layoutlmv3": "python -m habeas_model.funsd_kie layoutlmv3-record --split train --ocr forge/data/funsd/ocr-rapidocr-train.jsonl --n-forms 10 --order-seed 20261205 --out forge/data/funsd/pilot-layoutlmv3-train.jsonl"},
            "revisions": {"donut": {"model": P2.DONUT_MODEL, "revision": P2.DONUT_REVISION},
                          "layoutlmv3": {"model": P2.LAYOUTLM_MODEL, "revision": P2.LAYOUTLM_REVISION},
                          "layoutlmv3_image_processor": {"model": P2.LAYOUTLM_IMAGE_PROCESSOR_MODEL,
                                                         "revision": P2.LAYOUTLM_IMAGE_PROCESSOR_REVISION}},
            "files": {"ocr": {"file": os.path.basename(ocr_path), "sha256": sha256_file(ocr_path)},
                      "donut": {"file": os.path.basename(donut_path), "sha256": sha256_file(donut_path)},
                      "layoutlmv3": {"file": os.path.basename(layout_path), "sha256": sha256_file(layout_path)}},
            "variance": {
                "donut_minus_ocr_layout": {"sigma_by_form": sig_d, "per_form_mean_difference": means_d},
                "layoutlmv3_minus_ocr_layout": {"sigma_by_form": sig_l,
                                                "registered_sigma": round(registered_l, 5),
                                                "floor_sigma": 0.37792,
                                                "per_form_mean_difference": means_l}},
            "privacy": "contains form ids, counts, hashes and variances only; no page text or completions"}
