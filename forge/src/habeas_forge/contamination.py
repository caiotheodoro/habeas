"""Contamination monitoring per CONTRACTS.md §5.

Two signatures:

- the **exact** signature (`Task.signature`, `generate.signature`) hashes
  every field, including the randomly drawn names and document numbers. It
  catches a copied task and nothing else.
- the **structural** signature (`structural_signature`) drops the document
  numbers and replaces the two names by whether they are equal — the only
  thing the oracle reads from them. Two tasks with the same structural
  signature have the same expected verdict by construction, so a lookup table
  keyed on it answers them without any rule.

The structural probe is report-only. It is computed on the fly and is not a
`Task` field, so adding it changed no task id, signature or golden byte.
"""

from __future__ import annotations

import hashlib
import json
from collections import Counter

from .schema import FormI9, Task


def structural_template(form: FormI9) -> dict:
    """The form with oracle-irrelevant randomness removed."""
    d = form.model_dump(mode="json")
    d["name_equal"] = d.pop("name_section1") == d.pop("name_section2")
    for doc in d["documents"]:
        doc.pop("number")
    return d


def structural_signature(form: FormI9) -> str:
    return hashlib.sha256(
        json.dumps(structural_template(form), sort_keys=True,
                   separators=(",", ":")).encode()).hexdigest()


def structural_probe(train: list[Task], eval_tasks: list[Task]) -> dict:
    """How much of `eval_tasks` has a structural twin in `train`."""
    train_sigs = {structural_signature(t.form) for t in train}
    eval_sigs = [structural_signature(t.form) for t in eval_tasks]
    counts = Counter(eval_sigs)
    shared = [s in train_sigs for s in eval_sigs]
    disjoint = [t for t, s in zip(eval_tasks, shared, strict=False) if not s]
    return {
        "n_eval": len(eval_tasks),
        "n_train": len(train),
        "train_distinct_templates": len(train_sigs),
        "eval_distinct_templates": len(counts),
        "eval_tasks_sharing_template_with_train": sum(shared),
        "eval_fraction_sharing_template_with_train":
            round(sum(shared) / len(eval_tasks), 6) if eval_tasks else 0.0,
        "eval_template_disjoint_tasks": len(disjoint),
        "eval_template_disjoint_flag": sum(
            1 for t in disjoint if t.expected.verdict == "FLAG"),
        "eval_template_disjoint_pass": sum(
            1 for t in disjoint if t.expected.verdict == "PASS"),
        "eval_top_template_multiplicities": [c for _, c in counts.most_common(5)],
    }


def build_train_index(tasks: list[Task]) -> dict[str, str]:
    return {t.signature: t.task_id for t in tasks}


def probe(index: dict[str, str], eval_tasks: list[Task]) -> dict:
    leaked = [t.task_id for t in eval_tasks if t.signature in index]
    return {"leaked": leaked, "n_leaked": len(leaked), "n_eval": len(eval_tasks)}


def split_overlap(train: list[Task], eval_tasks: list[Task]) -> int:
    return len(probe(build_train_index(train), eval_tasks)["leaked"])
