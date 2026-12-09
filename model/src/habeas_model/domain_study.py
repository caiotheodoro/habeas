"""Label audit, randomised value domains and the image-only condition.

Protocol and the sixteen predictions: docs/DECISIONS.md, 2026-12-03, written
and pushed before any number here existed. Post hoc with respect to the
generator; seeds 777 and 2777 are development sets.

Four parts, one artifact:

- ``label_audit``: REVERIFICATION labels by attestation category in every
  data file, and `habeas_forge.second_checker` against `verify()` on every
  generated label and on a fuzz.
- ``text_channel``: the no-model arms on R0, the randomised-domain eval set.
- ``image_only``: recorded OCR lines -> page parser -> `verify()` on the
  first 400 pages of golden and of R0. Replays the committed record; the
  engine is never called here.
- ``predictions``: each prediction of the entry, evaluated by this code.

Nothing here calls a language or vision model.

    python -m habeas_model.domain_study run --out ../results/domain-image-study.json
    python -m habeas_model.domain_study run --check ../results/domain-image-study.json
"""

from __future__ import annotations

import json
import os
import platform
import resource
import time
from collections import Counter

import click

from habeas_forge import second_checker
from habeas_forge.contamination import structural_signature
from habeas_forge.schema import Task, ViolationType
from habeas_forge.score import (SCORERS, bootstrap_ci, exact_binomial_ci,
                                frozen_divergence,
                                score_contract_type_coarse, score_type_severity_coarse,
                                summarize)
from habeas_forge.verify import DOC_LIST, verify_legacy_missing_expiration

from . import leakage, page_ocr
from .baselines import (_file_info, _git, _load, _verdict_of_types, make_arms,
                        prompt_text_to_oracle)

ARTIFACT_SCORERS = {"strict": score_type_severity_coarse,
                    "contract": score_contract_type_coarse}

RECALL = "severity_weighted_recall"
TYPES = list(ViolationType)
FUZZ_SEED, FUZZ_N = 0, 20000
SHUFFLE_SEEDS = tuple(range(20))
OCR_N = 400
FUNSD_FILE = "ocr-word-recall-funsd-test50.json"
BONFERRONI_ALPHA = 0.05 / len(TYPES)

# One test per class on the fixed domain's literals (prediction 5). Written
# against the fixed-domain *train* split, where it scores 1.000, before it
# was run on any eval set. COMBINATION_INVALID needs two substrings: the
# fixed domain's only valid combinations contain "passport" or "ssn_card".
LITERAL_RULES = {
    ViolationType.EDITION_WRONG: lambda s: "edition: 2021-10-21" in s,
    ViolationType.FIELD_INCOMPLETE: lambda s: "complete: False" in s,
    ViolationType.DATA_INCONSISTENT: lambda s: " Jr." in s,
    ViolationType.CATEGORY_MISMATCH: lambda s: "category: undocumented" in s,
    ViolationType.COMBINATION_INVALID:
        lambda s: "List A: passport" not in s and "List C: ssn_card" not in s,
    ViolationType.DOC_INVALID:
        lambda s: "List B: passport" in s or "List A: driver_license" in s,
    ViolationType.DOC_EXPIRED: lambda s: "exp 2025-01-01" in s,
    ViolationType.TIMELINESS: lambda s: "Section 2 date: 2026-08-11" in s,
    ViolationType.REVERIFICATION: lambda s: "expiration: 2026-11-30" in s,
    ViolationType.REMOTE_EXAM_INVALID: lambda s: "enrolled False" in s or "retained False" in s,
}


def _prompt_document_counts(text: str) -> dict[str, int]:
    """Regulatory-list counts of the document lines in a fixed-domain prompt."""
    counts = {"A": 0, "B": 0, "C": 0}
    for line in text.lower().splitlines():
        if "list a:" not in line and "list b:" not in line and "list c:" not in line:
            continue
        for doc_type, regulatory_list in DOC_LIST.items():
            if f": {doc_type}" in line:
                counts[regulatory_list] += 1
    return counts


def _exact_combination_from_prompt(text: str) -> bool:
    counts = _prompt_document_counts(text)
    return ((counts["A"] == 1 and counts["B"] == 0 and counts["C"] == 0)
            or (counts["A"] == 0 and counts["B"] == 1 and counts["C"] == 1))


def literal_heuristic(task: Task, combination_semantics: str = "legacy"):
    """Fixed-domain substring heuristic.

    The default is the artifact-frozen pre-round-82 column-presence reading,
    because `domain_study` replays a committed artifact measured under it.
    Pass `combination_semantics="exact"` for current-generation tasks: the
    oracle counts regulatory document categories exactly and charges a wrong
    column separately as DOC_INVALID.
    """
    if combination_semantics not in ("legacy", "exact"):
        raise ValueError("combination_semantics must be 'legacy' or 'exact'")
    text = leakage.prompt_text(task)
    types = [t for t in TYPES if LITERAL_RULES[t](text)]
    if combination_semantics == "exact":
        has_combination = ViolationType.COMBINATION_INVALID in types
        valid = _exact_combination_from_prompt(text)
        if valid and has_combination:
            types.remove(ViolationType.COMBINATION_INVALID)
        elif not valid and not has_combination:
            types.append(ViolationType.COMBINATION_INVALID)
    return _verdict_of_types(types)


def literal_heuristic_exact(task: Task):
    """The same substring heuristic under the round-82 exact-combination oracle."""
    return literal_heuristic(task, combination_semantics="exact")


def _prop(k: int, n: int, alpha: float = 0.05) -> dict:
    return {"k": k, "n": n, "value": round(k / n, 6) if n else None,
            "ci_exact": exact_binomial_ci(k, n, alpha) if n else None,
            "level": round(1 - alpha, 6)}


def _score(arm, tasks: list[Task], B: int, seed: int, keep: dict | None = None) -> dict:
    """Strict and contract summaries, the template bootstrap on strict, exact
    intervals for the task-level proportions, per-class recall."""
    preds = [arm(t) for t in tasks]
    # This module replays a pre-round-13 committed artifact. The artifact's
    # "strict" and "contract" columns are therefore the explicitly named
    # legacy type/severity-set scorers, not the corrected instance multiset.
    rows = {name: [fn(t.expected, p) for t, p in zip(tasks, preds)]
            for name, fn in ARTIFACT_SCORERS.items()}
    out = {}
    for name in ARTIFACT_SCORERS:
        s = summarize(rows[name], scorer=name)
        out[name] = {k: round(v, 6) if isinstance(v, float) else v for k, v in s.items()}
    sigs = [structural_signature(t.form) for t in tasks]
    out["ci95_strict_by_template"] = bootstrap_ci(rows["strict"], sigs, B=B, seed=seed)
    n = len(tasks)
    out["exact"] = {
        "verdict_accuracy": _prop(int(sum(r["verdict_correct"] for r in rows["strict"])), n),
        "parse_rate": _prop(int(sum(r["parsed"] for r in rows["strict"])), n),
        "tasks_all_types_right": _prop(sum(
            1 for t, p in zip(tasks, preds) if p is not None
            and {v.type for v in p.violations} == {v.type for v in t.expected.violations}), n),
    }
    per_class = {}
    for c in TYPES:
        idx = [i for i, t in enumerate(tasks) if c in {v.type for v in t.expected.violations}]
        hit = sum(1 for i in idx if preds[i] is not None
                  and c in {v.type for v in preds[i].violations})
        raised = sum(1 for p in preds if p is not None and c in {v.type for v in p.violations})
        per_class[c.value] = {"recall": _prop(hit, len(idx), BONFERRONI_ALPHA),
                              "n_predicted": raised,
                              "precision": round(hit / raised, 6) if raised else None}
    out["per_class"] = per_class
    if keep is not None:
        keep["preds"], keep["rows"] = preds, rows["strict"]
    return out


def _tree_arm(model: leakage.TokenTree):
    return lambda t: _verdict_of_types(model.predict_types(leakage.prompt_text(t)))


# --- part 1: labels ----------------------------------------------------------

def label_audit(files: dict[str, list[Task]]) -> dict:
    by_file = {}
    forms = []
    for name, tasks in files.items():
        cats = Counter(t.form.habeasation_category for t in tasks
                       if ViolationType.REVERIFICATION in {v.type for v in t.expected.violations})
        by_file[name] = {"n_tasks": len(tasks), "reverification_labels": sum(cats.values()),
                         "by_category": dict(sorted(cats.items())),
                         "on_non_authorized": sum(v for k, v in cats.items()
                                                  if k != "authorized")}
        forms += [t.form.model_dump(mode="json") for t in tasks]
    return {
        "reverification_by_file": by_file,
        "before_this_change": {
            "what": "the same count on the data of commit 63e6364, measured before the "
                    "change and recorded in docs/DECISIONS.md, 2026-12-03; those files "
                    "are not regenerable from this tree",
            "golden.jsonl": {"citizen": 55, "authorized": 33, "undocumented": 5},
            "train.jsonl": {"citizen": 93, "authorized": 64, "undocumented": 6},
            "val.jsonl": {"citizen": 21, "authorized": 18, "undocumented": 2}},
        "second_checker": {
            "what": "habeas_forge.second_checker.check against verify(); same author, "
                    "same reading of the rules; a differential test, not an independent "
                    "label source",
            "generated": second_checker.differential(
                forms, second_checker.check_legacy_missing_expiration,
                verify_legacy_missing_expiration),
            "fuzz": {"seed": FUZZ_SEED,
                     **second_checker.differential(
                         second_checker.fuzz_forms(FUZZ_SEED, FUZZ_N),
                         second_checker.check_legacy_missing_expiration,
                         verify_legacy_missing_expiration)}},
    }


# --- part 2: text channel on the randomised domain ---------------------------

def text_channel(golden, train, r_eval, r_train, B: int, seed: int) -> dict:
    fixed_texts = [leakage.prompt_text(t) for t in train]
    r_texts = [leakage.prompt_text(t) for t in r_train]
    Y_fixed, Y_r = leakage.label_matrix(train), leakage.label_matrix(r_train)
    tree_fixed = leakage.TokenTree().fit(fixed_texts, Y_fixed)
    tree_r = leakage.TokenTree().fit(r_texts, Y_r)
    controls = {s: leakage.TokenTree().fit(r_texts, leakage.shuffled_labels(Y_r, seed=s))
                for s in SHUFFLE_SEEDS}
    r_arms, fixed_arms = make_arms(r_train), make_arms(train)

    def point(arm, tasks):
        s = _score(arm, tasks, B, seed)
        return s

    control_recall = {str(s): point(_tree_arm(m), r_eval)["strict"][RECALL]
                      for s, m in controls.items()}
    r_sigs = {structural_signature(t.form) for t in r_train}
    return {
        "sets": {
            "golden": {"domain": "fixed", "n_tasks": len(golden),
                       "n_templates": len({structural_signature(t.form) for t in golden})},
            "R0": {"domain": "randomized", "n_tasks": len(r_eval),
                   "n_flag": sum(t.expected.verdict == "FLAG" for t in r_eval),
                   "n_templates": len({structural_signature(t.form) for t in r_eval}),
                   "tasks_sharing_template_with_r_train":
                       sum(structural_signature(t.form) in r_sigs for t in r_eval)}},
        "learner": {"n_nodes_fixed_train": tree_fixed.n_nodes,
                    "n_nodes_randomized_train": tree_r.n_nodes,
                    "n_train_fixed": len(train), "n_train_randomized": len(r_train),
                    "rules_randomized_train": tree_r.rules()},
        "arms": {
            "always_flag": {"R0": point(r_arms["always_flag"], r_eval)},
            "flag_every_type": {"R0": point(r_arms["flag_every_type"], r_eval)},
            "prompt_text_to_oracle": {"R0": point(
                lambda t: prompt_text_to_oracle(t, verify_legacy_missing_expiration), r_eval)},
            "train_template_lookup": {"R0": point(r_arms["train_template_lookup"], r_eval),
                                      "golden": point(fixed_arms["train_template_lookup"],
                                                      golden)},
            "literal_heuristic": {"train_fixed": point(literal_heuristic, train),
                                  "golden": point(literal_heuristic, golden),
                                  "R0": point(literal_heuristic, r_eval)},
            "token_tree_fixed_train": {"golden": point(_tree_arm(tree_fixed), golden),
                                       "R0": point(_tree_arm(tree_fixed), r_eval)},
            "token_tree_randomized_train": {"R0": point(_tree_arm(tree_r), r_eval)},
        },
        "control_shuffled_labels_R0": {
            "seeds": control_recall, "max": max(control_recall.values()),
            "mean": round(sum(control_recall.values()) / len(control_recall), 6)},
    }


# --- part 3: image only ------------------------------------------------------

_FIELDS = ("edition", "hire_date", "section2_date", "section1_complete",
           "habeasation_category", "reverified", "work_auth_expiration", "dob_section1",
           "dob_section2", "remote_examination", "everify_enrolled",
           "remote_copies_retained", "audit_date")


def _nospace(s: str) -> str:
    return "".join(s.split())


def _field_errors(task: Task, lines: list[str]) -> list[str] | None:
    """Which fields of the parsed page differ from the form. None when the
    page does not parse. Names are compared with whitespace removed, which
    is how the parser reads them."""
    try:
        got = page_ocr.parse_page(lines)
    except ValueError:
        return None
    want = task.form
    bad = [f for f in _FIELDS if getattr(got, f) != getattr(want, f)]
    for f in ("name_section1", "name_section2"):
        if getattr(got, f) != _nospace(getattr(want, f)):
            bad.append(f)
    if [(d.list_type, d.doc_type, d.expiration) for d in got.documents] != \
            [(d.list_type, d.doc_type, d.expiration) for d in want.documents]:
        bad.append("documents")
    return bad


def image_only_set(tasks: list[Task], record_path: str, B: int, seed: int) -> dict:
    tasks = tasks[:OCR_N]
    record = page_ocr.load_record(record_path)
    missing = [t.task_id for t in tasks if t.task_id not in record]
    if missing:
        raise SystemExit(f"{record_path}: no OCR record for {len(missing)} of "
                         f"{len(tasks)} tasks (first {missing[0]})")
    stale = [t.task_id for t in tasks if record[t.task_id]["signature"] != t.signature]
    if stale:
        raise SystemExit(f"{record_path}: {len(stale)} records were made for other forms")
    lines = {t.task_id: page_ocr.lines_of(record[t.task_id]) for t in tasks}

    def ocr_arm(t):
        return page_ocr.page_to_oracle(lines[t.task_id], verify_legacy_missing_expiration)

    arms = make_arms([])
    keep: dict = {}
    out = {
        "n_tasks": len(tasks),
        "n_flag": sum(t.expected.verdict == "FLAG" for t in tasks),
        "n_templates": len({structural_signature(t.form) for t in tasks}),
        "user_turn": page_ocr.IMAGE_ONLY_USER_TURN,
        "arms": {"always_flag": _score(arms["always_flag"], tasks, B, seed),
                 "flag_every_type": _score(arms["flag_every_type"], tasks, B, seed),
                 "ocr_parse_verify": _score(ocr_arm, tasks, B, seed, keep),
                 "prompt_text_to_oracle_text_channel":
                     _score(lambda t: prompt_text_to_oracle(
                         t, verify_legacy_missing_expiration), tasks, B, seed)},
    }
    # Noise terciles by rank within the set (ties broken by position).
    order = sorted(range(len(tasks)), key=lambda i: (tasks[i].ocr_noise_level, i))
    third = len(order) // 3
    groups = {"low": order[:third], "mid": order[third:len(order) - third],
              "high": order[len(order) - third:]}
    by_noise = {}
    for name, idx in groups.items():
        rows = [keep["rows"][i] for i in idx]
        s = summarize(rows, scorer="strict")
        by_noise[name] = {
            "n_tasks": len(idx),
            "noise_range": [tasks[idx[0]].ocr_noise_level, tasks[idx[-1]].ocr_noise_level],
            RECALL: round(s[RECALL], 6),
            "ci95_by_template": bootstrap_ci(
                rows, [structural_signature(tasks[i].form) for i in idx], B=B, seed=seed)[RECALL],
            "false_positives_per_task": round(s["false_positives_per_task"], 6),
            "verdict_accuracy": _prop(int(sum(r["verdict_correct"] for r in rows)), len(idx)),
            "parse_rate": _prop(int(sum(r["parsed"] for r in rows)), len(idx))}
    out["ocr_by_noise_tercile"] = by_noise
    errs = Counter()
    unparsed = clean = 0
    for t in tasks:
        e = _field_errors(t, lines[t.task_id])
        if e is None:
            unparsed += 1
        elif not e:
            clean += 1
        else:
            errs.update(e)
    out["ocr_field_errors"] = {
        "what": "parsed page against the form it was rendered from; a page can have "
                "several wrong fields",
        "pages_unparsed": unparsed, "pages_every_field_right": clean,
        "pages_with_wrong_field": dict(errs.most_common())}
    out["ocr_word_recall"] = page_ocr.habeas_word_recall(tasks, record)
    meta_path = record_path + ".meta.json"
    with open(meta_path) as f:
        meta = json.load(f)
    out["record"] = {"file": os.path.basename(record_path),
                     "sha256": page_ocr._sha256_file(record_path),
                     "engine": meta["engine"], "packages": meta["packages"],
                     "models": meta["models"], "task_file_sha256": meta["task_file_sha256"]}
    out["effort_observed"] = {
        "what": "the recorder's own timings, read from the record; not compared by --check",
        "ocr_cpu_s": round(sum(record[t.task_id]["cpu_s"] for t in tasks), 1),
        "ocr_wall_s": round(sum(record[t.task_id]["wall_s"] for t in tasks), 1),
        "peak_rss_kb": meta["peak_rss_kb"], "gpu": "none", "external_cost_usd": 0}
    return out


# --- part 4: predictions -----------------------------------------------------

def _predictions(r: dict) -> list[dict]:
    la, tc, im = r["label_audit"], r["text_channel"], r["image_only"]
    a = tc["arms"]

    def rec(arm, s):
        return a[arm][s]["strict"][RECALL]

    def cls(arm, s, c):
        return a[arm][s]["per_class"][c]["recall"]["value"]

    def p(n, quantity, predicted, observed, met):
        return {"n": n, "quantity": quantity, "predicted": predicted,
                "observed": observed, "met": bool(met)}

    non_auth = sum(f["on_non_authorized"] for f in la["reverification_by_file"].values())
    sc = la["second_checker"]
    dis = sc["generated"]["n_forms_disagreeing"] + sc["fuzz"]["n_forms_disagreeing"]
    rt = "token_tree_randomized_train"
    hard = {c: cls(rt, "R0", c) for c in ("DOC_EXPIRED", "TIMELINESS", "REVERIFICATION")}
    easy = {c: cls(rt, "R0", c) for c in ("FIELD_INCOMPLETE", "REMOTE_EXAM_INVALID")}
    out = [
        p(1, "REVERIFICATION labels on a non-authorized category, all files", "0",
          non_auth, non_auth == 0),
        p(2, "second checker vs verify(), forms disagreeing (generated + fuzz)", "0",
          dis, dis == 0),
        p(3, "regex -> verify(), text channel, R0 recall", "1.000",
          rec("prompt_text_to_oracle", "R0"), rec("prompt_text_to_oracle", "R0") == 1.0),
        p(4, "train-template lookup, R0 recall", "<= 0.05",
          rec("train_template_lookup", "R0"), rec("train_template_lookup", "R0") <= 0.05),
        p(5, "literal heuristic, golden recall", ">= 0.99",
          rec("literal_heuristic", "golden"), rec("literal_heuristic", "golden") >= 0.99),
        p(6, "literal heuristic, R0 recall", "<= 0.50",
          rec("literal_heuristic", "R0"), rec("literal_heuristic", "R0") <= 0.50),
        p(7, "token tree fitted on fixed-domain train, R0 recall", "<= 0.40",
          rec("token_tree_fixed_train", "R0"), rec("token_tree_fixed_train", "R0") <= 0.40),
        p(8, "token tree fitted on randomised train, R0 recall", "in [0.30, 0.75]",
          rec(rt, "R0"), 0.30 <= rec(rt, "R0") <= 0.75),
        p(9, "that tree, class recall on DOC_EXPIRED, TIMELINESS, REVERIFICATION",
          "each <= 0.50", hard, all(v <= 0.50 for v in hard.values())),
        p(10, "that tree, class recall on FIELD_INCOMPLETE, REMOTE_EXAM_INVALID",
          "each >= 0.90", easy, all(v >= 0.90 for v in easy.values())),
        p(11, "shuffled-label control on R0, max of 20 seeds", "<= 0.10",
          tc["control_shuffled_labels_R0"]["max"],
          tc["control_shuffled_labels_R0"]["max"] <= 0.10),
    ]
    if im is None:
        return out

    def ocr(s, k=RECALL):
        return im[s]["arms"]["ocr_parse_verify"]["strict"][k]

    terc = {s: {t: im[s]["ocr_by_noise_tercile"][t][RECALL] for t in ("low", "high")}
            for s in im}
    acc = {s: {"ocr": ocr(s, "verdict_accuracy"),
               "always_flag": im[s]["arms"]["always_flag"]["strict"]["verdict_accuracy"]}
           for s in im}
    fp = {s: ocr(s, "false_positives_per_task") for s in im}
    out += [
        p(12, "OCR -> parser -> verify(), image only, golden-400 recall", "in [0.50, 0.97]",
          ocr("golden"), 0.50 <= ocr("golden") <= 0.97),
        p(13, "same, R0-400 recall", "in [0.40, 0.97]", ocr("R0"), 0.40 <= ocr("R0") <= 0.97),
        p(14, "same, both sets: recall in the top noise tercile below the bottom tercile",
          "yes", terc, all(v["high"] < v["low"] for v in terc.values())),
        p(15, "same, both sets: verdict accuracy above always-FLAG", "yes", acc,
          all(v["ocr"] > v["always_flag"] for v in acc.values())),
        p(16, "same, both sets: false positives per task", ">= 0.05", fp,
          all(v >= 0.05 for v in fp.values())),
    ]
    return out


def compute(data_dir: str, results_dir: str, B: int = 2000, seed: int = 0) -> dict:
    wall0, cpu0 = time.perf_counter(), time.process_time()
    names = ("golden.jsonl", "train.jsonl", "val.jsonl", "r0-seed2777.jsonl",
             "r-train.jsonl", "r-val.jsonl")
    paths = {n: os.path.join(data_dir, n) for n in names}
    files = {n: _load(p) for n, p in paths.items()}
    golden, train = files["golden.jsonl"], files["train.jsonl"]
    r_eval, r_train = files["r0-seed2777.jsonl"], files["r-train.jsonl"]
    records = {"golden": os.path.join(results_dir, "ocr-rapidocr-golden400.jsonl"),
               "R0": os.path.join(results_dir, "ocr-rapidocr-r0-400.jsonl")}
    out = {
        "what": "Label audit, randomised value domains, image-only condition. Post hoc; "
                "seeds 777 and 2777 are development sets. No language or vision model "
                "is called. Protocol and predictions: docs/DECISIONS.md, 2026-12-03.",
        "inputs": {n: _file_info(paths[n], files[n]) for n in names},
        "bootstrap": {"B": B, "seed": seed,
                      "unit": "structural template (strict scorer)",
                      "exact": "Clopper-Pearson for task-level proportions; "
                               f"per-class recall at level {1 - BONFERRONI_ALPHA:.3f} "
                               "(Bonferroni, ten classes)"},
        "label_audit": label_audit(files),
        "text_channel": text_channel(golden, train, r_eval, r_train, B, seed),
    }
    if all(os.path.exists(p) for p in records.values()):
        out["image_only"] = {"golden": image_only_set(golden, records["golden"], B, seed),
                             "R0": image_only_set(r_eval, records["R0"], B, seed)}
    else:
        out["image_only"] = None
    out["predictions"] = _predictions(out)
    funsd = os.path.join(results_dir, FUNSD_FILE)
    if os.path.exists(funsd):
        with open(funsd) as f:
            fu = json.load(f)
        if fu["words_found"] != sum(p["words_found"] for p in fu["per_page"]) or \
                fu["words"] != sum(p["words"] for p in fu["per_page"]):
            raise SystemExit(f"{funsd}: totals do not match its per-page counts")
        out["funsd_calibration"] = {
            "what": "copied from the recorded file; the scans are not committed, so this "
                    "is not recomputed here",
            "file": FUNSD_FILE, "sha256": page_ocr._sha256_file(funsd),
            "source": fu["source"], "pages": fu["pages"], "words": fu["words"],
            "words_found": fu["words_found"], "word_recall": fu["word_recall"]}
    else:
        out["funsd_calibration"] = None
    out["effort"] = {
        "what": "observed, this run, single process; not compared by --check",
        "wall_s": round(time.perf_counter() - wall0, 3),
        "cpu_s": round(time.process_time() - cpu0, 3),
        "peak_rss_kb": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
        "gpu": "none", "external_cost_usd": 0, "labels": "all from verify(); 0 human",
        "cpu_count": os.cpu_count(), "platform": platform.platform()}
    out["provenance"] = {"git": _git(), "python": platform.python_version()}
    return json.loads(json.dumps(out))


COMPARED_KEYS = ("inputs", "bootstrap", "label_audit", "text_channel", "image_only",
                 "funsd_calibration",
                 "predictions")


def _strip(x):
    if isinstance(x, dict):
        return {k: _strip(v) for k, v in x.items() if k != "effort_observed"}
    return x


def _f(x) -> str:
    return "—" if x is None else f"{x:.3f}"


def _ci(ci) -> str:
    return "—" if ci is None else f"[{ci[0]:.3f}, {ci[1]:.3f}]"


def render_tables(r: dict) -> str:
    """The tables for docs/BENCHMARK.md section 1d, generated, never typed."""
    la = r["label_audit"]
    L = ["| File | Tasks | REVERIFICATION labels | On `authorized` | On any other category |",
         "|---|---|---|---|---|"]
    for name, f in la["reverification_by_file"].items():
        L.append(f"| `{name}` | {f['n_tasks']} | {f['reverification_labels']} | "
                 f"{f['by_category'].get('authorized', 0)} | {f['on_non_authorized']} |")
    sc = la["second_checker"]
    L += ["", "| Second checker against `verify()` | Forms | Labels raised | Forms disagreeing |",
          "|---|---|---|---|"]
    for k, label in (("generated", "every generated form above"),
                     ("fuzz", f"fuzz, seed {sc['fuzz']['seed']}")):
        L.append(f"| {label} | {sc[k]['n_forms']} | "
                 f"{sum(sc[k]['labels_by_class'].values())} | {sc[k]['n_forms_disagreeing']} |")

    tc = r["text_channel"]
    labels = {"always_flag": "Always FLAG, no violations",
              "flag_every_type": "Flag every type",
              "train_template_lookup": "Train-template lookup",
              "literal_heuristic": "Literal heuristic (fixed-domain substrings)",
              "token_tree_fixed_train": "Token tree, fitted on fixed-domain train",
              "token_tree_randomized_train": "Token tree, fitted on randomised train",
              "prompt_text_to_oracle": "Prompt text → regex → `verify()`"}
    sets = {"golden": "golden (fixed)", "R0": "R0 (randomised)"}
    L += ["", "| Arm, text channel — legacy coarse scorer/oracle | Set | Legacy coarse sev-weighted recall | 95% CI by template | "
              "Verdict accuracy (exact 95%) | FP / task |", "|---|---|---|---|---|---|"]
    for arm, label in labels.items():
        for s, sl in sets.items():
            x = tc["arms"][arm].get(s)
            if x is None:
                continue
            va = x["exact"]["verdict_accuracy"]
            L.append(f"| {label} | {sl} | {_f(x['strict'][RECALL])} | "
                     f"{_ci(x['ci95_strict_by_template'][RECALL])} | "
                     f"{_f(va['value'])} {_ci(va['ci_exact'])} | "
                     f"{x['strict']['false_positives_per_task']:.2f} |")
    c = tc["control_shuffled_labels_R0"]
    L += ["", f"Shuffled-label control on R0 under the legacy coarse scorer, {len(c['seeds'])} seeds: mean "
              f"{_f(c['mean'])}, max {_f(c['max'])}."]
    pc = tc["arms"]["token_tree_randomized_train"]["R0"]["per_class"]
    L += ["", "| Class (tree fitted on randomised train, R0) | Expected | Recall | "
              "Exact interval, Bonferroni | Precision |", "|---|---|---|---|---|"]
    for t, x in pc.items():
        L.append(f"| {t} | {x['recall']['n']} | {_f(x['recall']['value'])} | "
                 f"{_ci(x['recall']['ci_exact'])} | {_f(x['precision'])} |")

    im = r["image_only"]
    if im:
        arm_labels = {"always_flag": "Always FLAG, no violations",
                      "flag_every_type": "Flag every type",
                      "ocr_parse_verify": "OCR → page parser → `verify()`",
                      "prompt_text_to_oracle_text_channel":
                          "(text channel, same tasks) regex → `verify()`"}
        L += ["", "| Arm, image only — legacy coarse scorer/oracle | Set (n / templates) | Legacy coarse sev-weighted recall | "
                  "95% CI by template | Verdict accuracy (exact 95%) | FP / task | "
                  "Parse (exact 95%) | Every type right |", "|---|---|---|---|---|---|---|---|"]
        for s, sl in sets.items():
            for arm, label in arm_labels.items():
                x = im[s]["arms"][arm]
                va, pr = x["exact"]["verdict_accuracy"], x["exact"]["parse_rate"]
                L.append(f"| {label} | {sl} ({im[s]['n_tasks']} / {im[s]['n_templates']}) | "
                         f"{_f(x['strict'][RECALL])} | "
                         f"{_ci(x['ci95_strict_by_template'][RECALL])} | "
                         f"{_f(va['value'])} {_ci(va['ci_exact'])} | "
                         f"{x['strict']['false_positives_per_task']:.2f} | "
                         f"{_f(pr['value'])} {_ci(pr['ci_exact'])} | "
                         f"{_f(x['exact']['tasks_all_types_right']['value'])} |")
        L += ["", "| OCR arm by render-noise tercile | Set | Noise | Tasks | Recall | "
                  "95% CI by template | Parse (exact 95%) | FP / task |",
              "|---|---|---|---|---|---|---|---|"]
        for s, sl in sets.items():
            for t, x in im[s]["ocr_by_noise_tercile"].items():
                L.append(f"| {t} | {sl} | {x['noise_range'][0]:.2f}–{x['noise_range'][1]:.2f} | "
                         f"{x['n_tasks']} | {_f(x[RECALL])} | {_ci(x['ci95_by_template'])} | "
                         f"{_f(x['parse_rate']['value'])} {_ci(x['parse_rate']['ci_exact'])} | "
                         f"{x['false_positives_per_task']:.2f} |")
        L += ["", "| OCR arm, pages | Set | Unparsed | Every field right | "
                  "Most often wrong (pages) |", "|---|---|---|---|---|"]
        for s, sl in sets.items():
            e = im[s]["ocr_field_errors"]
            top = ", ".join(f"{k} {v}" for k, v in list(e["pages_with_wrong_field"].items())[:4])
            L.append(f"| parsed against the rendered form | {sl} | {e['pages_unparsed']} | "
                     f"{e['pages_every_field_right']} | {top or '—'} |")
        L += ["", "| OCR engine word recall | Pages | Words | Found | Recall |",
              "|---|---|---|---|---|"]
        for s, sl in sets.items():
            w = im[s]["ocr_word_recall"]
            L.append(f"| habeas rendered pages, {sl} | {w['pages']} | {w['words']} | "
                     f"{w['words_found']} | {_f(w['word_recall'])} |")
        fu = r.get("funsd_calibration")
        if fu:
            L.append(f"| FUNSD test scans (real scanned forms; no I-9, no label) | "
                     f"{fu['pages']} | {fu['words']} | {fu['words_found']} | "
                     f"{_f(fu['word_recall'])} |")
    return "\n".join(L)


def render_predictions(r: dict) -> str:
    L = ["| # | Quantity | Predicted | Observed | Met |", "|---|---|---|---|---|"]
    for p in r["predictions"]:
        o = p["observed"]
        if isinstance(o, float):
            o = f"{o:.3f}"
        elif isinstance(o, dict):
            o = "; ".join(
                f"{k} " + ("/".join(f"{x:.3f}" for x in v.values()) if isinstance(v, dict)
                           else f"{v:.3f}") for k, v in o.items())
        L.append(f"| {p['n']} | {p['quantity']} | {p['predicted']} | {o} | "
                 f"{'yes' if p['met'] else '**no**'} |")
    return "\n".join(L)


@click.group()
def cli():
    pass


@cli.command()
@click.option("--data", "data_dir", default="../forge/data")
@click.option("--results", "results_dir", default="../results")
@click.option("--out", default=None)
@click.option("--check", default=None)
@click.option("--bootstrap", "B", default=2000)
@click.option("--seed", default=0)
def run(data_dir, results_dir, out, check, B, seed):
    result = compute(data_dir, results_dir, B=B, seed=seed)
    click.echo(render_tables(result))
    click.echo("")
    click.echo(render_predictions(result))
    if check:
        with open(check) as f:
            committed = json.load(f)
        stripped_result = {k: _strip(result.get(k)) for k in COMPARED_KEYS}
        stripped_committed = {k: _strip(committed.get(k)) for k in COMPARED_KEYS}
        hard, legacy = frozen_divergence(stripped_result, stripped_committed)
        if hard:
            raise SystemExit(f"{check}: regenerated study differs on {len(hard)} cell(s), "
                             f"first: {hard[0]}")
        click.echo(f"ok: {check} matches on {', '.join(COMPARED_KEYS)}")
        if legacy:
            click.echo(f"note: {len(legacy)} frozen cell(s) are the pre-2026-12-08 vacuous "
                       "perfect-1.0 encoding of zero-denominator ratios and recompute as "
                       f"null under the corrected scorer (frozen bytes unchanged): "
                       f"{', '.join(legacy)}")
    if out:
        with open(out, "w") as f:
            json.dump(result, f, indent=2, sort_keys=True)
            f.write("\n")
        click.echo(f"wrote {out}")


@cli.command()
@click.option("--results", default="../results/domain-image-study.json")
@click.option("--predictions", is_flag=True)
def table(results, predictions):
    with open(results) as f:
        r = json.load(f)
    click.echo(render_predictions(r) if predictions else render_tables(r))


if __name__ == "__main__":
    cli()
