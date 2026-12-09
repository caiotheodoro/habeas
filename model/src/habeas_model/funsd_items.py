"""FUNSD corpus loaders and item construction for F-KV."""
from __future__ import annotations

import hashlib
import json
import os
import random
import re
from collections import Counter, defaultdict

FUNSD_URL = "https://guillaumejaume.github.io/FUNSD/dataset.zip"


FUNSD_SHA256 = "c31735649e4f441bcbb4fd0f379574f7520b42286e80b01d80b445649d54761f"


FUNSD_TERMS = "https://guillaumejaume.github.io/FUNSD/work/"


SPLITS = {"train": "training_data", "test": "testing_data"}


MIN_LABEL_ALNUM = 3      # a label needs this many letters or digits


MAX_GOLD_CHARS = 40      # gold answers longer than this are free text, not field values


ANLS_THRESHOLD = 0.5     # DocVQA convention


VLM_PROMPT = ('What is written in the field labelled "{label}" on this form? '
              "Answer with the field's value only.")


BLANK_IMAGE_SIZE = (762, 1000)  # the size of every FUNSD page; white pixels only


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
    items: list[dict] = []
    counts: Counter[str] = Counter()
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
        if all(a != b for a, b in zip(forms, perm, strict=False)):
            return dict(zip(forms, perm, strict=False))
