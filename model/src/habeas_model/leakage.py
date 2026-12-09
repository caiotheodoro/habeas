"""Leakage-resistant evaluation sets and the smallest trained arm.

Protocol and predictions: docs/DECISIONS.md, 2026-12-02, committed before
this module existed. Everything here is post hoc with respect to the
generator and to seed 777 (a development set).

Two things live here, and neither contains a rule:

- `mutate_label_preserving`: rewrites the values of a task's form without
  changing what `verify()` says about it, and aborts if it does. An arm
  that memorised the generator's literals falls on the mutated set; an arm
  that applies the rules does not.
- `TokenTree`: one small decision tree per violation type over which tokens
  occur in the user turn. Fitted on the train split only, deterministic,
  numpy only, no tuned hyperparameter. It is the cheapest thing that
  "learns the benchmark", so it is the learned floor a model row is read
  beside — not a model anybody should want.
"""

from __future__ import annotations

import datetime as dt
import random
from collections import Counter

import numpy as np
from habeas_forge.generate import signature
from habeas_forge.schema import FormI9, Task, Verdict, ViolationType
from habeas_forge.verify import DOC_LIST, verify

from .dataset_builder import _user_content

TYPES = list(ViolationType)

# ---- label-preserving mutation ----------------------------------------------

MUTATION_SEED = 6
NEW_FIRST = ["Ravi", "Chen", "Ingrid", "Kofi", "Yuki", "Pilar", "Tomas", "Aiko"]
SYN_DOC = {"passport": "green_card", "driver_license": "state_id",
           "ssn_card": "birth_certificate"}
SYN_EXPIRY = {"2031-01-01": "2032-02-02", "2029-05-01": "2030-06-03"}
MUTATION_PARTS = (
    "violating literals replaced: edition 2021-10-21 -> 2019-10-21, category "
    "undocumented -> tourist, name suffix ' Jr.' -> ' II', expired document date "
    "2025-01-01 -> 2024-03-04, lapsed work authorisation 2026-11-30 -> 2026-10-15, "
    "Section 2 six business days after hire -> nine",
    "valid synonyms: each document type -> another type valid for the same List, "
    "valid expiry dates and work-authorisation date -> other valid dates, "
    "citizen -> lpr",
    "names drawn from a pool the generator does not use; equality between "
    "sections preserved",
    "hire date and Section 2 date +7 days (weekday pattern preserved)",
)


def _shift(day: str, days: int) -> str:
    return (dt.date.fromisoformat(day) + dt.timedelta(days=days)).isoformat()


PART_NAMES = ("literals", "synonyms", "names", "dates")   # order of MUTATION_PARTS
ALL_PARTS = frozenset(PART_NAMES)


def _mutate_form(f: FormI9, rng: random.Random, parts: frozenset = ALL_PARTS) -> None:
    # 1. new literals for the violating values
    if "literals" in parts:
        if f.edition == "2021-10-21":
            f.edition = "2019-10-21"
        if f.habeasation_category == "undocumented":
            f.habeasation_category = "tourist"
        if f.name_section2.endswith(" Jr."):
            f.name_section2 = f.name_section2[:-4] + " II"
        for doc in f.documents:
            if doc.expiration == "2025-01-01":
                doc.expiration = "2024-03-04"
        if f.work_auth_expiration == "2026-11-30":
            f.work_auth_expiration = "2026-10-15"
        if f.section2_date == "2026-08-11":
            f.section2_date = "2026-08-14"
    # 2. valid synonyms
    if "synonyms" in parts:
        for doc in f.documents:
            new = SYN_DOC.get(doc.doc_type, doc.doc_type)
            if DOC_LIST[new] != DOC_LIST[doc.doc_type]:
                raise AssertionError(f"{new} is not a synonym of {doc.doc_type}")
            doc.doc_type = new
            doc.expiration = SYN_EXPIRY.get(doc.expiration, doc.expiration)
        if f.habeasation_category == "citizen":
            f.habeasation_category = "lpr"
        if f.work_auth_expiration == "2028-12-31":
            f.work_auth_expiration = "2029-11-30"
    # 3. new names
    if "names" in parts:
        base = f"{rng.choice(NEW_FIRST)} {rng.choice(NEW_FIRST)}sen"
        if f.name_section2 != f.name_section1:
            f.name_section2 = base + f.name_section2[len(f.name_section1):]
        else:
            f.name_section2 = base
        f.name_section1 = base
    # 4. dates +7 days
    if "dates" in parts:
        f.hire_date, f.section2_date = _shift(f.hire_date, 7), _shift(f.section2_date, 7)


def _label(v: Verdict) -> tuple:
    return (v.verdict, [(x.type, x.severity, x.cfr) for x in v.violations])


def mutate_label_preserving(tasks: list[Task], seed: int = MUTATION_SEED,
                            parts: frozenset = ALL_PARTS, verify_fn=verify) -> list[Task]:
    """Every task with its form values rewritten and its label recomputed by
    `verify()`. Raises unless verdict, violation types, severities and
    citations are unchanged on every task and every form did change. The
    stored `image_form_sha256` is left as it was and is stale: this set is
    for the text channel. `parts` selects a subset of `PART_NAMES` for the
    ablation; a part that leaves a given form untouched is then allowed."""
    if not parts or not parts <= ALL_PARTS:
        raise ValueError(f"parts must be a non-empty subset of {PART_NAMES}")
    rng = random.Random(seed)
    out = []
    for t in tasks:
        form = t.form.model_copy(deep=True)
        _mutate_form(form, rng, parts)
        expected = verify_fn(form)
        if _label(expected) != _label(t.expected):
            raise AssertionError(f"{t.task_id}: mutation changed the label")
        if form == t.form and parts == ALL_PARTS:
            raise AssertionError(f"{t.task_id}: mutation changed nothing")
        out.append(t.model_copy(update={"form": form, "expected": expected,
                                        "signature": signature(form)}))
    return out


# ---- the smallest trained arm -----------------------------------------------

def prompt_text(task: Task) -> str:
    """The user turn a model receives, minus the image placeholder line."""
    return _user_content(task, "").rsplit("\n", 1)[0]


def tokens(text: str) -> set[str]:
    toks = text.split()
    return set(toks) | {f"{a} {b}" for a, b in zip(toks, toks[1:], strict=False)}


def label_matrix(tasks: list[Task]) -> np.ndarray:
    return np.array([[t in {v.type for v in task.expected.violations} for t in TYPES]
                     for task in tasks], dtype=bool)


def _gini(pos: np.ndarray, n: np.ndarray) -> np.ndarray:
    """n * 2p(1-p), with 0 where n == 0."""
    with np.errstate(divide="ignore", invalid="ignore"):
        p = np.where(n > 0, pos / n, 0.0)
    return n * 2.0 * p * (1.0 - p)


def _grow(X: np.ndarray, y: np.ndarray, depth: int):
    n, pos = len(y), int(y.sum())
    leaf = ("leaf", bool(2 * pos > n))
    if depth == 0 or pos in (0, n):
        return leaf
    n1 = X.sum(axis=0).astype(float)
    p1 = X[y].sum(axis=0).astype(float)
    cost = _gini(p1, n1) + _gini(pos - p1, n - n1)
    cost[(n1 == 0) | (n1 == n)] = np.inf
    j = int(np.argmin(cost))          # first minimum: ties go to token order
    if not cost[j] < float(_gini(np.array(float(pos)), np.array(float(n)))) - 1e-12:
        return leaf
    has = X[:, j]
    return (j, _grow(X[~has], y[~has], depth - 1), _grow(X[has], y[has], depth - 1))


def _count(node) -> int:
    return 1 if node[0] == "leaf" else 1 + _count(node[1]) + _count(node[2])


class TokenTree:
    """One binary tree per violation type on binary token presence.

    `min_count` and `max_depth` are fixed, not tuned: 2 and 4, the values in
    the pre-registration entry.
    """

    def __init__(self, min_count: int = 2, max_depth: int = 4):
        self.min_count, self.max_depth = min_count, max_depth

    def fit(self, texts: list[str], Y: np.ndarray) -> TokenTree:
        bags = [tokens(t) for t in texts]
        df = Counter(tok for bag in bags for tok in bag)
        self.vocab = sorted(tok for tok, c in df.items() if c >= self.min_count)
        index = {tok: j for j, tok in enumerate(self.vocab)}
        X = np.zeros((len(bags), len(self.vocab)), dtype=bool)
        for i, bag in enumerate(bags):
            X[i, [index[tok] for tok in bag if tok in index]] = True
        self.trees = [_grow(X, Y[:, c], self.max_depth) for c in range(Y.shape[1])]
        self.n_train = len(bags)
        return self

    @property
    def n_nodes(self) -> int:
        return sum(_count(t) for t in self.trees)

    def predict_types(self, text: str) -> list[ViolationType]:
        bag = tokens(text)
        out = []
        for vtype, node in zip(TYPES, self.trees, strict=False):
            while node[0] != "leaf":
                node = node[2] if self.vocab[node[0]] in bag else node[1]
            if node[1]:
                out.append(vtype)
        return out

    def rules(self) -> dict[str, object]:
        """The fitted trees as nested dicts, for the artifact."""
        def show(node):
            if node[0] == "leaf":
                return bool(node[1])
            return {"token": self.vocab[node[0]], "absent": show(node[1]),
                    "present": show(node[2])}
        return {t.value: show(node) for t, node in zip(TYPES, self.trees, strict=False)}


def shuffled_labels(Y: np.ndarray, seed: int = 0) -> np.ndarray:
    """Label rows permuted across tasks: every row keeps its co-occurrence
    structure and loses its task."""
    order = list(range(len(Y)))
    random.Random(seed).shuffle(order)
    return Y[order]

