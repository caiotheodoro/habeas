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

import hashlib
import json
import os
import platform
import random
import re
import resource
import subprocess
import time
import zipfile
from collections import Counter, defaultdict

import click

FUNSD_URL = "https://guillaumejaume.github.io/FUNSD/dataset.zip"
FUNSD_SHA256 = "c31735649e4f441bcbb4fd0f379574f7520b42286e80b01d80b445649d54761f"
FUNSD_TERMS = "https://guillaumejaume.github.io/FUNSD/work/"
SPLITS = {"train": "training_data", "test": "testing_data"}

# Item rules. Frozen with the protocol; changing one is a new decision entry.
MIN_LABEL_ALNUM = 3      # a label needs this many letters or digits
MAX_GOLD_CHARS = 40      # gold answers longer than this are free text, not field values
ANLS_THRESHOLD = 0.5     # DocVQA convention

VLM_PROMPT = ('What is written in the field labelled "{label}" on this form? '
              "Answer with the field's value only.")
BLANK_IMAGE_SIZE = (762, 1000)  # the size of every FUNSD page; white pixels only


# --- corpus ------------------------------------------------------------------

def sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def norm_label(s: str) -> str:
    """A field label as compared within a page: case, spacing and trailing
    punctuation removed."""
    return re.sub(r"[\s:.\-_]+$", "", re.sub(r"\s+", " ", s.strip().lower()))


def alnum(s: str) -> str:
    return re.sub(r"[^a-z0-9]", "", s.lower())


def norm_answer(s: str) -> str:
    """The primary comparison form: case-folded, all whitespace removed. Scans
    and engines both insert and drop spaces ("9/ 3/ 92"), and a space is never
    what a field value turns on."""
    return re.sub(r"\s+", "", s.lower())


def split_dir(root: str, split: str) -> str:
    return os.path.join(root, "dataset", SPLITS[split])


def form_ids(root: str, split: str) -> list[str]:
    d = os.path.join(split_dir(root, split), "annotations")
    return sorted(f[:-5] for f in os.listdir(d) if f.endswith(".json"))


def image_path(root: str, split: str, form_id: str) -> str:
    return os.path.join(split_dir(root, split), "images", form_id + ".png")


def load_form(root: str, split: str, form_id: str) -> list[dict]:
    with open(os.path.join(split_dir(root, split), "annotations", form_id + ".json")) as f:
        return json.load(f)["form"]


def build_items(root: str, split: str) -> tuple[list[dict], dict]:
    """Every eligible item of a split, and the counts of what was excluded.

    ``answered``: the label is linked to exactly one `answer` entity whose
    text is 1..MAX_GOLD_CHARS characters. A label linked to several answers
    is a table row or a multi-part field and is excluded and counted.
    ``unlinked``: the label has no link of any kind. An unlinked label is not known to be an empty
    field: it can be a checkbox caption, a column header, or a link the
    annotator missed. It is used only for the false-fill rate.
    """
    items, counts = [], Counter()
    for fid in form_ids(root, split):
        ents = load_form(root, split, fid)
        by_id = {e["id"]: e for e in ents}
        labels = Counter(norm_label(e["text"]) for e in ents if e["label"] == "question")
        for e in ents:
            if e["label"] != "question":
                continue
            counts["question_entities"] += 1
            lab = norm_label(e["text"])
            if len(alnum(lab)) < MIN_LABEL_ALNUM:
                counts["excluded_label_too_short"] += 1
                continue
            if labels[lab] > 1:
                counts["excluded_label_repeated_on_page"] += 1
                continue
            linked = [by_id[b] for a, b in e["linking"] if a == e["id"] and b in by_id]
            answers = [x for x in linked if x["label"] == "answer"]
            base = {"item_id": f"{split}/{fid}/{e['id']}", "form_id": fid, "split": split,
                    "label": re.sub(r"\s+", " ", e["text"].strip()), "label_box": e["box"]}
            if len(answers) > 1:
                counts["excluded_several_answers"] += 1
            elif answers:
                gold = answers[0]["text"].strip()
                if not norm_answer(gold):
                    counts["excluded_gold_empty_text"] += 1
                elif len(gold) > MAX_GOLD_CHARS:
                    counts["excluded_gold_long_text"] += 1
                else:
                    counts["answered"] += 1
                    items.append({**base, "kind": "answered", "gold": gold,
                                  "gold_boxes": [x["box"] for x in answers]})
            elif not e["linking"]:
                counts["unlinked"] += 1
                items.append({**base, "kind": "unlinked", "gold": "", "gold_boxes": []})
            else:
                counts["excluded_linked_to_non_answer_only"] += 1
    return items, dict(sorted(counts.items()))


def vlm_form_order(forms: list[str], seed: int) -> list[str]:
    """A seeded random order of the forms. The model works through whole forms
    in this order, so a stopped run is a random sample of forms, which is the
    unit the intervals resample."""
    order = sorted(forms)
    random.Random(seed).shuffle(order)
    return order


def vlm_items(items: list[dict], order: list[str], n_forms: int) -> list[dict]:
    """Every answered item of the first `n_forms` forms of the order, form by
    form, items in annotation order."""
    by_form = defaultdict(list)
    for it in items:
        if it["kind"] == "answered":
            by_form[it["form_id"]].append(it)
    return [it for fid in order[:n_forms] for it in by_form.get(fid, [])]


def wrong_image_map(forms: list[str], seed: int) -> dict[str, str]:
    """A seeded derangement: each form is paired with another form's page."""
    rng = random.Random(seed)
    forms = sorted(forms)
    while True:
        perm = forms[:]
        rng.shuffle(perm)
        if all(a != b for a, b in zip(forms, perm)):
            return dict(zip(forms, perm))


# --- scoring -----------------------------------------------------------------

def levenshtein(a: str, b: str) -> int:
    if a == b:
        return 0
    if not a or not b:
        return len(a) + len(b)
    prev = list(range(len(b) + 1))
    for i, ca in enumerate(a, 1):
        cur = [i]
        for j, cb in enumerate(b, 1):
            cur.append(min(prev[j] + 1, cur[j - 1] + 1, prev[j - 1] + (ca != cb)))
        prev = cur
    return prev[-1]


def anls(pred: str, gold: str) -> float:
    """1 - normalised edit distance on `norm_answer` strings, 0 at or past the
    threshold. An empty prediction scores 0 against a non-empty gold."""
    p, g = norm_answer(pred), norm_answer(gold)
    if not g:
        raise ValueError("anls is defined for answered items only")
    if not p:
        return 0.0
    nld = levenshtein(p, g) / max(len(p), len(g))
    return 1.0 - nld if nld < ANLS_THRESHOLD else 0.0


def exact(pred: str, gold: str) -> bool:
    """Equal after removing everything but letters and digits."""
    return alnum(pred) == alnum(gold) and bool(alnum(gold))


def clean_completion(text: str) -> str:
    """The first line of a model completion, with surrounding quotes and one
    trailing full stop removed. Nothing else is repaired."""
    line = text.strip().splitlines()[0].strip() if text.strip() else ""
    line = line.strip("\"'` ")
    return line[:-1].rstrip() if line.endswith(".") else line


def is_fill(pred: str) -> bool:
    return bool(alnum(pred))


def cluster_bootstrap(values_by_form: dict[str, list[float]], B: int, seed: int) -> list[float]:
    """Percentile 95% interval for the item mean, resampling forms."""
    rng = random.Random(seed)
    forms = sorted(values_by_form)
    sums = [(sum(values_by_form[f]), len(values_by_form[f])) for f in forms]
    stats = []
    for _ in range(B):
        s = n = 0.0
        for _ in forms:
            a, b = sums[rng.randrange(len(sums))]
            s, n = s + a, n + b
        stats.append(s / n if n else 0.0)
    stats.sort()
    return [round(stats[int(0.025 * B)], 4), round(stats[min(B - 1, int(0.975 * B))], 4)]


def paired_bootstrap(a_by_form: dict[str, list[float]], b_by_form: dict[str, list[float]],
                     B: int, seed: int) -> list[float]:
    """Percentile 95% interval for mean(a) - mean(b) over the same items,
    resampling forms."""
    diff = {f: [x - y for x, y in zip(a_by_form[f], b_by_form[f])] for f in a_by_form}
    return cluster_bootstrap(diff, B, seed)


# --- arms that need no engine ---------------------------------------------------

def train_prior(train_items: list[dict]) -> tuple[dict[str, str], str]:
    """Text channel only: the most frequent train answer for each label text,
    and the most frequent train answer overall as the fallback."""
    by_label, overall = defaultdict(Counter), Counter()
    for it in train_items:
        if it["kind"] == "answered":
            by_label[norm_label(it["label"])][norm_answer(it["gold"])] += 1
            overall[norm_answer(it["gold"])] += 1

    def top(c: Counter) -> str:
        return sorted(c.items(), key=lambda kv: (-kv[1], kv[0]))[0][0]

    return {k: top(c) for k, c in by_label.items()}, top(overall)


# --- OCR arm ---------------------------------------------------------------------

def _vov(a: dict, b: dict) -> float:
    """Vertical overlap as a fraction of the shorter box."""
    ov = min(a["y1"], b["y1"]) - max(a["y0"], b["y0"])
    return ov / max(1, min(a["y1"] - a["y0"], b["y1"] - b["y0"]))


def _hov(a: dict, b: dict) -> float:
    ov = min(a["x1"], b["x1"]) - max(a["x0"], b["x0"])
    return ov / max(1, min(a["x1"] - a["x0"], b["x1"] - b["x0"]))


def _strip_value(s: str) -> str:
    return s.strip().lstrip(":.;-_ ").strip()


def _looks_like_label(s: str) -> bool:
    return s.rstrip().endswith(":")


def ocr_layout_answer(lines: list[dict], label: str) -> str:
    """The value an OCR page gives for a printed label, by position alone.

    1. Find the engine box whose text best contains the label.
    2. If that box continues past the label, the continuation is the value.
    3. Otherwise the nearest box to the right on the same row is the value,
       unless it looks like another label.
    4. Otherwise the nearest box directly below is the value, under the same
       condition.
    A label that is not found, or has nothing beside or below it, yields "".
    """
    want = alnum(label)
    if not want:
        return ""
    best, best_key = None, None
    for ln in lines:
        have = alnum(ln["text"])
        pos = have.find(want)
        if pos < 0:
            continue
        key = (pos, len(have) - len(want))   # label at the start, least extra text
        if best_key is None or key < best_key:
            best, best_key = ln, key
    if best is None:
        # the engine misread a character: accept one box within edit distance
        # of a fifth of the label, compared against the box's leading text
        tol = max(1, len(want) // 5)
        for ln in lines:
            have = alnum(ln["text"])[: len(want)]
            d = levenshtein(have, want)
            if d <= tol and (best_key is None or d < best_key):
                best, best_key = ln, d
        if best is None:
            return ""
        need = len(want)
    else:
        need = best_key[0] + len(want)
    # cut the box text after the label, counting only letters and digits
    seen, cut, text = 0, len(best["text"]), best["text"]
    for i, ch in enumerate(text):
        if ch.isalnum():
            seen += 1
            if seen == need:
                cut = i + 1
                break
    rest = _strip_value(text[cut:])
    if alnum(rest):
        return rest
    right = [ln for ln in lines if ln is not best and ln["x0"] >= best["x1"] - 5
             and _vov(best, ln) >= 0.5]
    if right:
        cand = min(right, key=lambda ln: ln["x0"])
        height = best["y1"] - best["y0"]
        if cand["x0"] - best["x1"] <= 12 * height and not _looks_like_label(cand["text"]):
            return _strip_value(cand["text"])
    below = [ln for ln in lines if ln is not best and ln["y0"] >= best["y1"] - 3
             and ln["y0"] - best["y1"] <= 2.0 * (best["y1"] - best["y0"])
             and _hov(best, ln) >= 0.3]
    if below:
        cand = min(below, key=lambda ln: (ln["y0"], abs(ln["x0"] - best["x0"])))
        if not _looks_like_label(cand["text"]):
            return _strip_value(cand["text"])
    return ""


def ocr_goldbox_answer(lines: list[dict], gold_boxes: list[list[int]], pad: int = 4) -> str:
    """Diagnostic, not an arm: the engine's text inside the annotators' answer
    boxes. It is told where the value is, so it isolates character reading
    from finding the field."""
    out = []
    for ln in lines:
        cx, cy = (ln["x0"] + ln["x1"]) / 2, (ln["y0"] + ln["y1"]) / 2
        if any(b[0] - pad <= cx <= b[2] + pad and b[1] - pad <= cy <= b[3] + pad
               for b in gold_boxes):
            out.append(ln)
    out.sort(key=lambda ln: (ln["y0"], ln["x0"]))
    return " ".join(ln["text"] for ln in out)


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
    out = {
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
    preds = {
        "always_empty": {it["item_id"]: "" for it in test},
        "train_prior_text_only": {it["item_id"]: prior.get(norm_label(it["label"]), fallback)
                                  for it in test},
    }
    files = {}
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
    arms = {}
    for arm, p in preds.items():
        row = {"answered": score_answered(answered, p, B, seed)}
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
    vlm = {}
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
                          _by_form(d_ans, lambda it: anls(p[it["item_id"]], it["gold"])),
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
                    _by_form(both, lambda it: anls(pi[it["item_id"]], it["gold"])),
                    _by_form(both, lambda it: anls(p[it["item_id"]], it["gold"])), B, seed),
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
                     "peak_rss_kb": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
                     "gpu": "none", "external_cost_usd": 0,
                     "labels": "FUNSD's published human annotations; 0 new labels"}
    out["provenance"] = {"git": _git(), "python": platform.python_version()}
    return json.loads(json.dumps(out))


# --- commands ----------------------------------------------------------------------

def _ci(ci) -> str:
    return f"[{ci[0]:.3f}, {ci[1]:.3f}]"


def render_tables(r: dict) -> str:
    """The F-KV tables of docs/BENCHMARK.md, from the study artifact."""
    names = {"always_empty": "Always empty (no reader)",
             "train_prior_text_only": "Train prior, label text only (no image)",
             "ocr_layout": "RapidOCR + fixed layout rule (image only)",
             "ocr_gold_box": "RapidOCR at the gold answer box (diagnostic, not a reader)"}
    t = r["items"]["test"]
    L = ["| FUNSD test split | Count |", "|---|---|",
         f"| forms | {r['corpus']['forms']['test']} |",
         f"| `question` entities | {t['question_entities']} |"]
    L += [f"| {k.replace('_', ' ')} | {v} |" for k, v in t.items() if k.startswith("excluded")]
    L += [f"| answered items (scored) | {t['answered']} |",
          f"| unlinked labels (false-fill rate only) | {t['unlinked']} |", "",
          "| Arm, all answered test items | Items | Forms | ANLS | 95% CI by form | "
          "Exact match | 95% CI by form | False-fill on unlinked |",
          "|---|---|---|---|---|---|---|---|"]
    for arm, row in r["arms"].items():
        a, u = row["answered"], row.get("unlinked")
        L.append(f"| {names[arm]} | {a['n_items']} | {a['n_forms']} | {a['anls']:.3f} | "
                 f"{_ci(a['anls_ci95_by_form'])} | {a['exact']:.3f} | "
                 f"{_ci(a['exact_ci95_by_form'])} | "
                 + (f"{u['false_fill_rate']:.3f} {_ci(u['false_fill_ci95_by_form'])}"
                    if u else "—") + " |")
    img = r["vlm"].get("image")
    if img and img["answered"]:
        m = r["protocol"]["vlm"]["model"].split("/")[-1]
        state = "complete" if img["complete"] else "**incomplete**"
        L += ["", f"| Arm, the {img['answered']['n_items']} items of {img['scored_forms']} "
                  f"forms the model answered ({img['recorded_items']} of "
                  f"{img['registered_items']} registered rows recorded, {state}) | ANLS | "
                  "95% CI by form | Exact match | Model minus arm, ANLS | 95% CI by form |",
              "|---|---|---|---|---|---|"]
        a = img["answered"]
        L.append(f"| {m}, shown the page | {a['anls']:.3f} | {_ci(a['anls_ci95_by_form'])} | "
                 f"{a['exact']:.3f} | — | — |")
        for arm, x in img["same_items"].items():
            d = img["paired_anls_minus"][arm]
            L.append(f"| {names[arm]} | {x['anls']:.3f} | {_ci(x['anls_ci95_by_form'])} | "
                     f"{x['exact']:.3f} | {d['difference']:+.3f} | {_ci(d['ci95_by_form'])} |")
        ctl = [(c, r["vlm"].get(c)) for c in ("wrong_image", "blank_image")]
        if any(v and v["answered"] for _, v in ctl):
            L += ["", "| Control on the model | Items | Forms | ANLS | 95% CI by form | "
                      "Shown the page, same items | Page minus control | 95% CI by form |",
                  "|---|---|---|---|---|---|---|---|"]
            label = {"wrong_image": "another test form's page", "blank_image": "a blank page"}
            for c, v in ctl:
                if not (v and v["answered"]):
                    continue
                a, d = v["answered"], v["paired_anls_image_minus_control"]
                L.append(f"| {m}, shown {label[c]}"
                         + ("" if v["complete"] else " (**incomplete**)")
                         + f" | {a['n_items']} | {a['n_forms']} | {a['anls']:.3f} | "
                           f"{_ci(a['anls_ci95_by_form'])} | "
                           f"{v['image_arm_same_items']['anls']:.3f} | "
                           f"{d['difference']:+.3f} | {_ci(d['ci95_by_form'])} |")
    return "\n".join(L)


def render_predictions(r: dict) -> str:
    L = ["| # | Quantity | Predicted | Observed | Verdict |", "|---|---|---|---|---|"]
    for p in r["predictions"]:
        o = p["observed"]

        def fmt(x):
            if isinstance(x, bool) or x is None:
                return {True: "yes", False: "no", None: "—"}[x]
            if isinstance(x, float):
                return f"{x:.3f}"
            if isinstance(x, list):
                if x and all(isinstance(y, float) for y in x):
                    return _ci(x)
                return "; ".join(fmt(y) for y in x)
            return str(x)
        v = p["verdict"] if p["verdict"] == "met" else f"**{p['verdict']}**"
        L.append(f"| {p['n']} | {p['what']} | {p['predicted']} | {fmt(o)} | {v} |")
    return "\n".join(L)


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
@click.option("--out", required=True)
def vlm_record(root, split, condition, model_id, revision, threads, max_new_tokens,
               n_forms, order_seed, no_prefix_cache, out):
    """Ask a vision-language model for each field. Greedy decoding. Resumable
    by item id; rows are appended in the registered order.

    The page comes before the question in the chat template, so the page is
    encoded once and the language model's key-value cache for that prefix is
    reused for every question about the same page.
    """
    import copy

    import torch
    import transformers
    from PIL import Image
    from transformers import AutoModelForVision2Seq, AutoProcessor

    from . import funsd_protocol as P

    model_id, revision = model_id or P.VLM_MODEL, revision or P.VLM_REVISION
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
    done = load_predictions(out) if os.path.exists(out) else {}
    proc = AutoProcessor.from_pretrained(model_id, revision=revision)
    model = AutoModelForVision2Seq.from_pretrained(model_id, revision=revision,
                                                   torch_dtype=torch.float32).eval()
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
    rows = load_jsonl(out)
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


if __name__ == "__main__":
    cli()
