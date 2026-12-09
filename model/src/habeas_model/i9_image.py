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
import random
import re
import resource
import subprocess
import time
from importlib import metadata

import click

from habeas_forge import i9_layout as L
from habeas_forge.schema import (SEVERITY_WEIGHTS, Task, Verdict,
                                 task_dump_legacy, task_dump_legacy_json)
from habeas_forge.score import (exact_binomial_ci, score_contract, score_predictions,
                                score_contract_type_coarse, score_type_severity_coarse, summarize)
from habeas_forge.verify import verify, verify_legacy_missing_expiration

from . import i9_protocol as P

TEXT_KEYS = tuple(L.LABELS)
MARK_KEYS = tuple(L.MARKS)
DATE_KEYS = ("s1_dob", "work_until", "s1_signed", "hire", "s2_signed", "sb_dob", "inspection")
EXP_KEYS = ("a_exp", "b_exp", "c_exp")
MARK_BOXES = ("category_1", "category_2", "category_3", "category_4", "alt_procedure",
              "everify_yes", "everify_no", "copies_yes", "copies_no")
EMPTY_WORDS = {"", "empty", "none", "nothing", "blank"}
NO_DATE_WORDS = {"n/a", "na", "none"}
_DATE = re.compile(r"(?<!\d)(\d{1,2})/(\d{1,2})/(\d{4})(?!\d)")
_EDITION = re.compile(r"(?<![\d/])(\d{1,2})/(\d{1,2})/(\d{2})(?![\d/])")
_SQ_OVERFLOW = re.compile(r"secondlist(\w)document:(.+?),expires(\d{1,2}/\d{1,2}/\d{4}|none)")
_SQ_OVERFLOW_VALID = re.compile(r"secondlist([abc])document:(.+?),expires(\d{1,2}/\d{1,2}/\d{4}|none)")
_SQ_OVERFLOW_MARKER = re.compile(r"secondlist\wdocument")
OPTIONAL_DATE_KEYS = ("work_until", "s1_signed") + EXP_KEYS


def squash(s: str) -> str:
    return re.sub(r"\s+", "", s).lower()


def title_key(s: str) -> str:
    """The engine reads the I of "I-94" as l or 1 (dev seed 3101); a title is
    matched with the three made one letter. No two titles collide."""
    return squash(s).replace("l", "i").replace("1", "i")


SQ_LABELS = {squash(v) for v in L.LABELS.values()}
SQ_TITLES = {title_key(v): v for v in L.DOC_TITLES.values()}
assert len(SQ_TITLES) == len(L.DOC_TITLES)


def sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def load_jsonl(path: str) -> list[dict]:
    with open(path) as f:
        return [json.loads(line) for line in f if line.strip()]


def load_tasks(path: str) -> list[Task]:
    with open(path) as f:
        return [Task.model_validate_json(line) for line in f if line.strip()]


def page_rng(task: Task) -> random.Random:
    """The render stream `dataset_builder._render_rng` uses."""
    return random.Random(int(task.signature[:16], 16))


def render(task: Task) -> bytes:
    return L.render_i9_page(task.form, task.ocr_noise_level, page_rng(task))


def wrong_page_perm(n: int, seed: int) -> list[int]:
    """A seeded derangement of range(n): perm[i] != i for every i."""
    rng = random.Random(seed)
    while True:
        perm = list(range(n))
        rng.shuffle(perm)
        if all(i != p for i, p in enumerate(perm)):
            return perm


# --- completions -> field values ----------------------------------------------

def _clean(text: str) -> str:
    return text.strip().strip("\"'").rstrip(".").strip()


def _date_in(text: str) -> str:
    m = _DATE.search(text)
    return f"{int(m[1]):02d}/{int(m[2]):02d}/{m[3]}" if m else ""


def _full_date(text: str) -> str:
    m = _DATE.fullmatch(text.strip())
    return f"{int(m[1]):02d}/{int(m[2]):02d}/{m[3]}" if m else ""


def _label_noise_only(text: str) -> bool:
    """True only for complete printed-label text, which is layout noise rather
    than evidence in the box. A partial label fragment is ambiguous visible
    text, not a deliberate absence."""
    return squash(text) in SQ_LABELS


def _strip_printed_label(text: str) -> str:
    """Remove an exact printed-label echo surrounding a value. This is the
    narrow reader normalization needed because a model sometimes repeats the
    question's label; it never removes non-label evidence."""
    out = text.strip()
    for label in sorted(L.LABELS.values(), key=len, reverse=True):
        out = re.sub(re.escape(label), "", out, flags=re.IGNORECASE).strip()
    return out.strip(" :")


def _strict_date_evidence(key: str, text: str) -> str:
    """Strict-reader normalization for date/expiration evidence.

    A clean complete date is canonicalized; explicit empty/N-A wording and
    complete printed-label-only echoes remain absence. Any other visible text is
    preserved verbatim enough for strict assembly to reject it, rather than
    being silently converted to an empty box. Unlike the frozen legacy reader,
    a valid date is not extracted out of surrounding prose: the evidence is
    then ambiguous and fail-closed.
    """
    visible = _strip_printed_label(_clean(text))
    if not visible or _label_noise_only(visible):
        return ""
    low = visible.lower()
    if key in EXP_KEYS and low in NO_DATE_WORDS:
        return "N/A"
    if low in EMPTY_WORDS or low in NO_DATE_WORDS:
        return ""
    return _full_date(visible) or visible


def optional_date_evidence_status(key: str, text: str) -> str:
    """Raw-reader audit class for optional date evidence, before strict assembly."""
    value = _strict_date_evidence(key, text)
    if not value:
        return "absent_or_label_noise"
    if key in EXP_KEYS and value == "N/A":
        return "explicit_no_date"
    if _full_date(value):
        try:
            L.iso_date(value)
        except ValueError:
            return "malformed"
        return "valid_date"
    return "malformed"


def read_completion(key: str, text: str, strict_evidence: bool = True) -> str:
    """One completion -> one field value in the vocabulary of `fields()`.

    With the default strict evidence semantics, a date/expiration field is a
    clean complete mm/dd/yyyy, explicit absence, or the malformed visible text
    itself so strict assembly can fail closed. With ``strict_evidence=False``
    the frozen legacy reader instead takes the first mm/dd/yyyy in the
    completion, or empty; that mode exists for byte-for-byte replay of frozen
    artifacts. A text field is the completion without its final period; a
    completion that is a printed label, or a word for nothing, is an empty box.
    A mark field is read by its first word.
    """
    t = _clean(text)
    low = t.lower()
    if key in DATE_KEYS or key in EXP_KEYS:
        if strict_evidence:
            return _strict_date_evidence(key, t)
    if key in DATE_KEYS:
        return _date_in(t)
    if key in EXP_KEYS:
        return _date_in(t) or ("N/A" if low in NO_DATE_WORDS else "")
    if key == "edition":
        m = _EDITION.search(t)
        return f"{int(m[1]):02d}/{int(m[2]):02d}/{m[3]}" if m else ""
    if key == "category":
        m = re.search(r"(?<!\d)([1-4])(?!\d)", t)
        return m[1] if m else "none"
    if key == "alt_procedure":
        return "yes" if low.startswith("yes") else "no"
    if key in ("everify", "copies"):
        return "yes" if low.startswith("yes") else "no" if low.startswith("no") else ""
    if low in EMPTY_WORDS or squash(t) in SQ_LABELS:
        return ""
    return t


def vlm_fields(completions: dict[str, str], strict_evidence: bool = True) -> dict[str, str]:
    return {k: read_completion(k, completions.get(k, ""), strict_evidence=strict_evidence)
            for k in L.FIELD_KEYS}


# --- OCR tokens -> field values -----------------------------------------------

def ink(img, box) -> int:
    """Pixels darker than MARK_DARK in a check box and MARK_PAD around it."""
    import numpy as np
    x0, y0, x1, y1 = box
    a = np.asarray(img.convert("L").crop((x0 - P.MARK_PAD, y0 - P.MARK_PAD,
                                          x1 + P.MARK_PAD // 2, y1 + P.MARK_PAD)))
    return int((a < P.MARK_DARK).sum())


def template_boxes() -> dict[str, tuple[int, int, int, int]]:
    """Box coordinates. They do not depend on the form."""
    from habeas_forge.generate import _valid_packet
    return L.draw(_valid_packet(random.Random(0)))[1]


def _canon_overflow(sq: str, strict_evidence: bool = True) -> str:
    """Canonicalize OCR'd overflow entries without dropping evidence.

    The frozen legacy path keeps only complete valid-looking entries. In
    strict-evidence mode every document-marker segment is represented: valid
    entries keep the legacy canonical form, while malformed/truncated entries
    are reconstructed in a marker-preserving form that strict assembly rejects.
    Non-document noise before the first marker is not overflow evidence.
    """
    if not strict_evidence:
        out = []
        for lst, title, exp in _SQ_OVERFLOW.findall(sq):
            out.append(f"Second List {lst.upper()} document: "
                       f"{SQ_TITLES.get(title_key(title), title)}, "
                       f"expires {exp}")
        return "; ".join(out)

    marks = list(_SQ_OVERFLOW_MARKER.finditer(sq))
    if not marks:
        return ""
    pieces = []
    for i, mark in enumerate(marks):
        end = marks[i + 1].start() if i + 1 < len(marks) else len(sq)
        seg = sq[mark.start():end]
        had_delimiter = seg.endswith(";")
        if i + 1 < len(marks) and had_delimiter:
            seg = seg[:-1]
        valid = _SQ_OVERFLOW_VALID.fullmatch(seg)
        if valid:
            lst, title, exp = valid.groups()
            piece = (f"Second List {lst.upper()} document: "
                     f"{SQ_TITLES.get(title_key(title), title)}, expires {exp}")
        else:
            m = re.match(r"secondlist(\w)document(.*)", seg)
            if not m:  # defensive: finditer and this prefix are the same evidence
                continue
            lst, rest = m.groups()
            colon = rest.startswith(":")
            if colon:
                rest = rest[1:]
            # Keep the malformed text in the entry shape it evidences. Do not
            # invent a missing expires clause or repair a bad date; strict
            # assembly fails on either. A missing colon is preserved as a
            # missing colon after the canonical marker words.
            if ",expires" in rest:
                title, exp = rest.split(",expires", 1)
                body = f"{title}, expires {exp}"
            else:
                body = rest
            piece = f"Second List {lst.upper()} document"
            piece += (": " if colon else " ") + body
            if i + 1 == len(marks) and had_delimiter and not body.endswith(";"):
                piece += ";"
        pieces.append((piece, had_delimiter))
    # A missing internal delimiter is not repaired: concatenating the entries
    # leaves one malformed expiration tail rather than two well-formed docs.
    out = pieces[0][0] if pieces else ""
    for idx in range(1, len(pieces)):
        out += ("; " if pieces[idx - 1][1] else "") + pieces[idx][0]
    return out


def ocr_text_fields(row: dict, boxes: dict) -> dict[str, str]:
    """Raw text observed in each text box before reader normalization."""
    raw_out: dict[str, str] = {}
    for k in TEXT_KEYS:
        x0, y0, x1, y1 = boxes[k]
        toks = []
        for t in row["lines"]:
            cx, cy = (t["x0"] + t["x1"]) / 2, (t["y0"] + t["y1"]) / 2
            if x0 <= cx < x1 and y0 + P.LABEL_BAND <= cy < y1 and squash(t["text"]) not in SQ_LABELS:
                toks.append((t["x0"], t["text"]))
        raw_out[k] = " ".join(t for _, t in sorted(toks))
    return raw_out


def ocr_fields(row: dict, boxes: dict, strict_evidence: bool = True) -> dict[str, str]:
    """`row` is one line of an ocr-record file: tokens with their boxes and
    the ink count of each check box. A token belongs to the box that holds its
    centre, below the label band; a token that is a printed label is dropped.
    The engine drops spaces, so titles are matched without them. With the
    default strict evidence semantics malformed dates and overflow entries are
    preserved for strict assembly; ``strict_evidence=False`` is the frozen
    legacy normalization used only to replay frozen artifacts."""
    out: dict[str, str] = {}
    raw_fields = ocr_text_fields(row, boxes)
    for k in TEXT_KEYS:
        raw = raw_fields[k]
        if strict_evidence and (k in DATE_KEYS or k in EXP_KEYS):
            out[k] = _strict_date_evidence(k, raw)
        elif k in DATE_KEYS:
            out[k] = _date_in(raw)
        elif k in EXP_KEYS:
            out[k] = _date_in(raw) or ("N/A" if raw.strip().lower() in NO_DATE_WORDS else "")
        elif k == "edition":
            m = _EDITION.search(raw)
            out[k] = f"{int(m[1]):02d}/{int(m[2]):02d}/{m[3]}" if m else ""
        elif k == "additional":
            out[k] = _canon_overflow(squash(raw), strict_evidence=strict_evidence)
        elif k.endswith("_title"):
            out[k] = SQ_TITLES.get(title_key(raw), raw)
        else:
            out[k] = raw
    on = {b: row["ink"][b] >= P.MARK_THRESHOLD for b in MARK_BOXES}
    cats = [c for c in "1234" if on[f"category_{c}"]]
    out["category"] = cats[0] if len(cats) == 1 else "none"
    out["alt_procedure"] = "yes" if on["alt_procedure"] else "no"
    for k in ("everify", "copies"):
        y, n = on[f"{k}_yes"], on[f"{k}_no"]
        out[k] = "yes" if y and not n else "no" if n and not y else ""
    return out


# --- field values -> verdict -> score ------------------------------------------

def predict(f: dict[str, str], verify_fn=verify) -> Verdict | None:
    """None when the page does not assemble: an unparsed prediction."""
    try:
        return verify_fn(L.assemble(f))
    except ValueError:
        return None


def field_match(pred: str, truth: str) -> bool:
    return squash(pred) == squash(truth)


def task_row(task: Task, f: dict[str, str] | None, pred: Verdict | None,
             strict_scorer=score_predictions, contract_scorer=score_contract) -> dict:
    """Per-task numerators and denominators; every reported rate is a ratio of
    sums of these over tasks."""
    s = strict_scorer(task.expected, pred)
    c = contract_scorer(task.expected, pred)
    exp = {(v.type, v.severity) for v in task.expected.violations}
    got = None if pred is None else {(v.type, v.severity) for v in pred.violations}
    coarse_exact = float(got == exp)
    row = {"task_id": task.task_id, "strict": s, "contract": c,
           "exact_coarse_type_severity": coarse_exact,
           "one": 1.0,
           "caught": s["caught"], "total": s["total"], "fp": float(s["fp"]),
           "verdict_correct": s["verdict_correct"], "parsed": s["parsed"],
           "expected": sorted(t.value for t, _ in exp),
           "predicted": None if got is None else sorted(t.value for t, _ in got)}
    if "exact_instance_multiset" in s:
        row["exact_instance_multiset"] = float(s["exact_instance_multiset"])
    if strict_scorer is score_type_severity_coarse:
        # Historical artifact replay only. New rows use the explicit name above.
        row["exact_set"] = coarse_exact
    truth = L.fields(task.form)
    groups = {"all": L.FIELD_KEYS, "marks": MARK_KEYS,
              "filled": [k for k in TEXT_KEYS if truth[k]],
              "empty": [k for k in TEXT_KEYS if not truth[k]]}
    for g, keys in groups.items():
        row[f"n_{g}"] = float(len(keys))
        row[f"m_{g}"] = float(sum(field_match(f[k], truth[k]) for k in keys)) if f else 0.0
    row["field_hits"] = {k: bool(f and field_match(f[k], truth[k])) for k in L.FIELD_KEYS}
    return row


# (name, numerator, denominator)
METRICS = (("exact_set", "exact_set", "one"),
           ("severity_weighted_recall", "caught", "total"),
           ("false_positives_per_task", "fp", "one"),
           ("verdict_accuracy", "verdict_correct", "one"),
           ("parse_rate", "parsed", "one"),
           ("field_match_all", "m_all", "n_all"),
           ("field_match_filled", "m_filled", "n_filled"),
           ("field_match_empty", "m_empty", "n_empty"),
           ("field_match_marks", "m_marks", "n_marks"))


def _ratio(rows: list[dict], num: str, den: str) -> float | None:
    d = sum(r[den] for r in rows)
    return sum(r[num] for r in rows) / d if d else None


def _pct(xs: list[float], q: float) -> float:
    xs = sorted(xs)
    i = q * (len(xs) - 1)
    lo, hi = int(i), min(int(i) + 1, len(xs) - 1)
    return xs[lo] + (xs[hi] - xs[lo]) * (i - lo)


def _resamples(n: int, B: int, seed: int) -> list[list[int]]:
    rng = random.Random(seed)
    return [[rng.randrange(n) for _ in range(n)] for _ in range(B)]


def _ci(vals: list[float | None]) -> list[float] | None:
    vals = [v for v in vals if v is not None]
    if not vals:
        return None
    return [round(_pct(vals, P.ALPHA / 2), 4), round(_pct(vals, 1 - P.ALPHA / 2), 4)]


def arm_summary(rows: list[dict], B: int, seed: int) -> dict:
    """Point values with percentile bootstrap intervals; tasks are resampled."""
    idx = _resamples(len(rows), B, seed)
    out: dict = {"n_tasks": len(rows)}
    exact_num = "exact_set" if rows and "exact_set" in rows[0] else "exact_instance_multiset"
    for name, num, den in METRICS:
        if name == "exact_set":
            name = num = exact_num
        v = _ratio(rows, num, den)
        out[name] = {"value": None if v is None else round(v, 4),
                     "ci95": _ci([_ratio([rows[i] for i in ix], num, den) for ix in idx])}
    k = int(sum(r[exact_num] for r in rows))
    out[exact_num]["k"] = k
    out[exact_num]["exact_binomial_ci95"] = [round(x, 4) for x in exact_binomial_ci(k, len(rows))]
    out["strict"] = {k2: round(v, 4) if isinstance(v, float) else v
                     for k2, v in summarize([r["strict"] for r in rows]).items()}
    out["contract"] = {k2: round(v, 4) if isinstance(v, float) else v
                       for k2, v in summarize([r["contract"] for r in rows]).items()}
    return out


def sign_flip_p(d: list[float], draws: int, seed: int) -> float:
    """Two-sided Monte Carlo sign-flip test of sum(d) == 0 over tasks."""
    obs = abs(sum(d))
    rng = random.Random(seed)
    hit = sum(1 for _ in range(draws)
              if abs(sum(x if rng.random() < 0.5 else -x for x in d)) >= obs - 1e-12)
    return round((1 + hit) / (1 + draws), 4)


def contrast(a: list[dict], b: list[dict], B: int, seed: int) -> dict:
    """a minus b on the same tasks, in the same order. The interval is a
    paired percentile bootstrap over tasks; the p-value is a sign-flip test on
    the per-task numerator differences (the denominators are the tasks')."""
    assert [r["task_id"] for r in a] == [r["task_id"] for r in b]
    idx = _resamples(len(a), B, seed)
    out = {"n_tasks": len(a)}
    exact_num = "exact_set" if a and "exact_set" in a[0] else "exact_instance_multiset"
    for name, num, den in METRICS:
        if name == "exact_set":
            name = num = exact_num
        va, vb = _ratio(a, num, den), _ratio(b, num, den)
        if va is None or vb is None:
            out[name] = None
            continue
        diffs = []
        for ix in idx:
            ra, rb = _ratio([a[i] for i in ix], num, den), _ratio([b[i] for i in ix], num, den)
            diffs.append(None if ra is None or rb is None else ra - rb)
        out[name] = {"a": round(va, 4), "b": round(vb, 4), "diff": round(va - vb, 4),
                     "ci95": _ci(diffs),
                     "sign_flip_p": sign_flip_p([x[num] - y[num] for x, y in zip(a, b)],
                                                P.SIGN_FLIP_DRAWS, seed)}
    return out


def by_class(tasks: list[Task], rows: list[dict]) -> dict:
    """Expected, caught and falsely predicted counts per violation type."""
    out: dict[str, dict[str, int]] = {}
    for t, r in zip(tasks, rows):
        pred = set(r["predicted"] or [])
        for v in r["expected"]:
            c = out.setdefault(v, {"expected": 0, "caught": 0, "false": 0})
            c["expected"] += 1
            c["caught"] += v in pred
        for v in pred - set(r["expected"]):
            out.setdefault(v, {"expected": 0, "caught": 0, "false": 0})["false"] += 1
    return dict(sorted(out.items()))


def by_field(rows: list[dict]) -> dict:
    return {k: round(sum(r["field_hits"][k] for r in rows) / len(rows), 4)
            for k in L.FIELD_KEYS}


def _git() -> dict:
    def run(*a):
        return subprocess.run(["git", *a], capture_output=True, text=True).stdout.strip()
    return {"commit": run("rev-parse", "HEAD"), "dirty": bool(run("status", "--porcelain"))}


def paths(results_dir: str, tag: str) -> dict[str, str]:
    d = os.path.join(results_dir, "i9-image")
    return {"tasks": os.path.join(d, f"{tag}.tasks.jsonl"),
            "pages": os.path.join(d, f"{tag}.pages.json"),
            "ocr": os.path.join(d, f"{tag}.ocr-template.jsonl"),
            "vlm": os.path.join(d, f"{tag}.smolvlm500m.jsonl"),
            "blank": os.path.join(d, "blank.smolvlm500m.jsonl")}


def tag_of(seed: int, n: int) -> str:
    return f"{P.DOMAIN}-seed{seed}-n{n}"


COMPARED_KEYS = ("protocol", "data", "arms", "contrasts", "by_class", "by_field",
                 "predictions", "records")

def frozen_divergence(got: dict, want: dict,
                      keys: tuple[str, ...] = COMPARED_KEYS) -> tuple[list[str], list[str]]:
    """Cell-level comparison against a frozen artifact — see
    `habeas_forge.score.frozen_divergence`. `hard` paths are true mismatches;
    `legacy` paths are exactly the pre-2026-12-08 vacuous perfect-1.0 cells of
    zero-denominator ratios, which the corrected scorer recomputes as null."""
    from habeas_forge.score import frozen_divergence as _divergence
    return _divergence(got, want, keys)


def compute(results_dir: str, seed: int, n: int, vlm_n: int,
            B: int = P.BOOTSTRAP_B, bseed: int = P.BOOTSTRAP_SEED) -> dict:
    from habeas_forge.cli import make_tasks
    from habeas_forge.generate import INJECTION_LEGACY_WITH_REPLACEMENT

    legacy_verify = verify_legacy_missing_expiration
    legacy_score = score_type_severity_coarse
    legacy_contract = score_contract_type_coarse
    p = paths(results_dir, tag_of(seed, n))
    tasks = load_tasks(p["tasks"])
    regenerated = make_tasks(seed, n, False, P.DOMAIN, verify_fn=legacy_verify,
                             injection_mode=INJECTION_LEGACY_WITH_REPLACEMENT)
    if [task_dump_legacy(t) for t in tasks] != [task_dump_legacy(t) for t in regenerated]:
        raise SystemExit(f"{p['tasks']} is not what seed {seed} generates")
    with open(p["pages"]) as f:
        manifest = json.load(f)
    boxes = template_boxes()

    truth_rows = []
    for t in tasks:
        f = L.fields(t.form)
        truth_rows.append(task_row(t, f, predict(f, legacy_verify), strict_scorer=legacy_score, contract_scorer=legacy_contract))
    pass_rows = [task_row(t, None, Verdict(verdict="PASS", violations=[]), strict_scorer=legacy_score, contract_scorer=legacy_contract) for t in tasks]

    ocr = {r["task_id"]: r for r in load_jsonl(p["ocr"])}
    for t in tasks:
        if t.task_id not in ocr:
            raise SystemExit(f"{p['ocr']} has no row for {t.task_id}")
        if ocr[t.task_id]["page_sha256"] != manifest["pages"][t.task_id]:
            raise SystemExit(f"OCR row for {t.task_id} was read from another page")
    ocr_rows = []
    for t in tasks:
        f = ocr_fields(ocr[t.task_id], boxes, strict_evidence=False)
        ocr_rows.append(task_row(t, f, predict(f, legacy_verify), strict_scorer=legacy_score, contract_scorer=legacy_contract))

    sub = tasks[:vlm_n]
    comp: dict[str, dict[str, str]] = {}
    for r in load_jsonl(p["vlm"]):
        if r["page_sha256"] != manifest["pages"][r["task_id"]]:
            raise SystemExit(f"model row for {r['task_id']} was read from another page")
        comp.setdefault(r["task_id"], {})[r["field"]] = r["completion"]
    for t in sub:
        if set(comp.get(t.task_id, {})) != set(L.FIELD_KEYS):
            raise SystemExit(f"{p['vlm']} is incomplete for {t.task_id}")
    blank = {r["field"]: r["completion"] for r in load_jsonl(p["blank"])}
    if set(blank) != set(L.FIELD_KEYS):
        raise SystemExit(f"{p['blank']} is incomplete")
    perm = wrong_page_perm(vlm_n, P.WRONG_PAGE_SEED)
    read = {t.task_id: vlm_fields(comp[t.task_id], strict_evidence=False) for t in sub}
    vlm_rows, wrong_rows, blank_rows = [], [], []
    blank_f = vlm_fields(blank, strict_evidence=False)
    for i, t in enumerate(sub):
        f = read[t.task_id]
        vlm_rows.append(task_row(t, f, predict(f, legacy_verify), strict_scorer=legacy_score, contract_scorer=legacy_contract))
        w = read[sub[perm[i]].task_id]
        wrong_rows.append(task_row(t, w, predict(w, legacy_verify), strict_scorer=legacy_score, contract_scorer=legacy_contract))
        blank_rows.append(task_row(t, blank_f, predict(blank_f, legacy_verify), strict_scorer=legacy_score, contract_scorer=legacy_contract))

    arms_rows = {"truth_fields": truth_rows, "pass_always": pass_rows,
                 "ocr_template": ocr_rows, "ocr_template_vlm_pages": ocr_rows[:vlm_n],
                 "pass_always_vlm_pages": pass_rows[:vlm_n],
                 "vlm": vlm_rows, "vlm_wrong_page": wrong_rows, "vlm_blank_page": blank_rows}
    r = {
        "study": "I9-IMG",
        "protocol": {
            "entry": "docs/DECISIONS.md, 2026-12-04", "seed": seed, "n": n, "domain": P.DOMAIN,
            "vlm_n": vlm_n, "is_test_seed": seed == P.TEST_SEED,
            "model": P.VLM_MODEL, "revision": P.VLM_REVISION,
            "max_new_tokens": P.VLM_MAX_NEW_TOKENS, "questions": P.QUESTIONS,
            "wrong_page_seed": P.WRONG_PAGE_SEED, "wrong_page_perm": perm,
            "ocr_engine": P.OCR_ENGINE, "label_band": P.LABEL_BAND, "mark_pad": P.MARK_PAD,
            "mark_dark": P.MARK_DARK, "mark_threshold": P.MARK_THRESHOLD,
            "bootstrap": {"B": B, "seed": bseed, "unit": "task"},
            "sign_flip_draws": P.SIGN_FLIP_DRAWS, "primary": P.PRIMARY,
            "scorer": "strict (habeas_forge.score.score_predictions); contract beside it",
        },
        "data": {
            "tasks_sha256": sha256_file(p["tasks"]),
            "n_tasks": len(tasks),
            "n_flag": sum(t.expected.verdict == "FLAG" for t in tasks),
            "n_flag_vlm_pages": sum(t.expected.verdict == "FLAG" for t in sub),
            "n_violations": sum(len(t.expected.violations) for t in tasks),
            "edition_2025_before_2025": sum(
                t.form.edition == "2025-01-20"
                and min(t.form.hire_date, t.form.section2_date) < "2025-01-20" for t in tasks),
            "severity_weight_total": sum(SEVERITY_WEIGHTS[v.severity] for t in tasks
                                         for v in t.expected.violations),
            "pages_manifest_sha256": sha256_file(p["pages"]),
            "page_size": list(L.PAGE),
        },
        "arms": {k: arm_summary(v, B, bseed) for k, v in arms_rows.items()},
        "contrasts": {
            "vlm_minus_wrong_page": contrast(vlm_rows, wrong_rows, B, bseed),
            "vlm_minus_blank_page": contrast(vlm_rows, blank_rows, B, bseed),
            "vlm_minus_pass_always": contrast(vlm_rows, pass_rows[:vlm_n], B, bseed),
            "ocr_minus_vlm": contrast(ocr_rows[:vlm_n], vlm_rows, B, bseed),
        },
        "by_class": {"ocr_template": by_class(tasks, ocr_rows), "vlm": by_class(sub, vlm_rows),
                     "vlm_wrong_page": by_class(sub, wrong_rows)},
        "by_field": {"ocr_template": by_field(ocr_rows), "vlm": by_field(vlm_rows),
                     "vlm_wrong_page": by_field(wrong_rows),
                     "vlm_blank_page": by_field(blank_rows)},
        "records": {k: {"file": os.path.relpath(p[k], results_dir),
                        "sha256": sha256_file(p[k])} for k in ("ocr", "vlm", "blank")},
        "git": _git(),
    }
    r["predictions"] = {k: {**P.PREDICTIONS[k], **v}
                        for k, v in P.evaluate_predictions(r).items()} \
        if seed == P.TEST_SEED else "dev seed: the registered predictions are not evaluated"
    r["tasks"] = {name: [{k: row[k] for k in ("task_id", "exact_set", "caught", "total", "fp",
                                              "parsed", "m_all", "expected", "predicted")}
                         for row in rows]
                  for name, rows in arms_rows.items()
                  if name in ("ocr_template", "vlm", "vlm_wrong_page", "vlm_blank_page")}
    return r


# --- tables --------------------------------------------------------------------

ARM_NAMES = {
    "truth_fields": "`fields(form)` through `assemble` (no reader)",
    "ocr_template": "RapidOCR tokens + the page's box coordinates",
    "pass_always": "PASS on every page",
    "ocr_template_vlm_pages": "RapidOCR tokens + box coordinates, the model's pages",
    "pass_always_vlm_pages": "PASS on every page, the model's pages",
    "vlm": "SmolVLM-500M, the task's page",
    "vlm_wrong_page": "SmolVLM-500M, another task's page",
    "vlm_blank_page": "SmolVLM-500M, a white page",
}


def _f(x, nd=3) -> str:
    return "n/a" if x is None else f"{x:.{nd}f}"


def _vc(m: dict, nd=3) -> str:
    if m["value"] is None:
        return "n/a"
    # Exact violation-set cells are task-level Bernoulli proportions. At 0/n
    # or n/n the bootstrap displays a zero-width interval; print the exact
    # Clopper-Pearson boundary interval instead. Tasks remain the resampling
    # unit for every ratio that is not a boundary exact-set cell.
    ci = m.get("exact_binomial_ci95", m["ci95"])
    return f"{m['value']:.{nd}f} [{ci[0]:.{nd}f}, {ci[1]:.{nd}f}]"


def render_tables(r: dict) -> str:
    pr = r["protocol"]
    out = [f"Seed {pr['seed']}, {pr['n']} tasks, domain `{pr['domain']}`; "
           f"{r['data']['n_flag']} FLAG. Model pages: the first {pr['vlm_n']} "
           f"({r['data']['n_flag_vlm_pages']} FLAG). 95% percentile bootstrap intervals, "
           f"{pr['bootstrap']['B']} resamples of tasks, except exact-proportion cells displayed with exact Clopper-Pearson intervals. Frozen historical replay: legacy missing-expiration oracle and legacy coarse type/severity-set scorer (corrected primary results are reported separately in the round-13 additive analysis).", "",
           "| Reader | Pages | Legacy coarse exact type/severity set | Severity-weighted recall | "
           "False positives per page | Verdict accuracy | Pages parsed |",
           "|---|---|---|---|---|---|---|"]
    for k, name in ARM_NAMES.items():
        a = r["arms"][k]
        out.append(f"| {name} | {a['n_tasks']} | {_vc(a['exact_set'])} | "
                   f"{_vc(a['severity_weighted_recall'])} | "
                   f"{_vc(a['false_positives_per_task'], 2)} | {_vc(a['verdict_accuracy'])} | "
                   f"{_f(a['parse_rate']['value'])} |")
    out += ["", "| Reader | Pages | Field match, all 24 | Filled boxes | Empty boxes | "
            "Check-box fields |", "|---|---|---|---|---|---|"]
    for k in ("ocr_template", "ocr_template_vlm_pages", "vlm", "vlm_wrong_page",
              "vlm_blank_page"):
        a = r["arms"][k]
        out.append(f"| {ARM_NAMES[k]} | {a['n_tasks']} | {_vc(a['field_match_all'])} | "
                   f"{_vc(a['field_match_filled'])} | {_vc(a['field_match_empty'])} | "
                   f"{_vc(a['field_match_marks'])} |")
    out += ["", "| Contrast (same pages) | Measure | Difference | 95% interval | Sign-flip p |",
            "|---|---|---|---|---|"]
    for cname, label in (("vlm_minus_wrong_page", "model: task's page minus another's"),
                         ("vlm_minus_blank_page", "model: task's page minus white page"),
                         ("vlm_minus_pass_always", "model minus PASS on every page"),
                         ("ocr_minus_vlm", "OCR template minus model")):
        for m in ("exact_set", "severity_weighted_recall", "false_positives_per_task",
                  "field_match_filled", "field_match_marks"):
            c = r["contrasts"][cname][m]
            # PASS-on-every-page reads no field; a field contrast against it is the arm's own rate.
            if c is None or (cname == "vlm_minus_pass_always" and m.startswith("field_match")):
                continue
            metric_label = "legacy coarse exact type/severity set" if m == "exact_set" else m.replace("_", " ")
            interval = f"[{c['ci95'][0]:+.3f}, {c['ci95'][1]:+.3f}]"
            if c['ci95'][0] == c['ci95'][1]:
                interval = f"degenerate paired bootstrap {interval}"
            out.append(f"| {label} | {metric_label} | {c['diff']:+.3f} | "
                       f"{interval} | {c['sign_flip_p']:.4f} |")
    return "\n".join(out)


def render_predictions(r: dict) -> str:
    out = ["| | Registered before seed 1009 was generated | Observed | Held |", "|---|---|---|---|"]
    if not isinstance(r["predictions"], dict):
        return str(r["predictions"])
    for k, v in r["predictions"].items():
        o = v["observed"]
        obs = (f"{o['diff']:+.3f} [{o['ci95'][0]:+.3f}, {o['ci95'][1]:+.3f}]"
               if isinstance(o, dict) else f"{o:.3f}")
        out.append(f"| {k} | {v['claim']} | {obs} | {'yes' if v['held'] else '**no**'} |")
    return "\n".join(out)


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
            "peak_rss_kb": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}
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
            "peak_rss_kb": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss}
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


if __name__ == "__main__":
    cli()
