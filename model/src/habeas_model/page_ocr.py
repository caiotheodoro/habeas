"""The image-only arm: page image -> OCR engine -> page parser -> verify().

Protocol: docs/DECISIONS.md, 2026-12-03. The user turn in this condition
carries no field, so the only way to the label is through the pixels.

Two halves, kept apart so that scoring never needs the engine:

- ``record`` renders each task's page exactly as `dataset_builder` does,
  runs `rapidocr-onnxruntime` on it and appends the engine's text lines to a
  JSONL file. Resumable by task id. Needs the `ocr` extra
  (`uv sync --frozen --extra dev --extra ocr` in ``forge/``).
- ``parse_page`` turns recorded lines back into a `FormI9` with regular
  expressions; ``page_to_oracle`` hands that to `verify()`. A page that does
  not parse is an empty prediction, not a repaired one.

The parser was written against pages of *train* tasks only and frozen in a
commit before the engine read an evaluation page.
"""

from __future__ import annotations

import hashlib
import io
import json
import os
import platform
import re
import resource
import time
from importlib import metadata

import click

from habeas_forge.generate import render_form
from habeas_forge.schema import FormI9, PresentedDoc, Task, Verdict
from habeas_forge.verify import verify

from .dataset_builder import _render_rng

ENGINE = "rapidocr-onnxruntime"
IMAGE_ONLY_USER_TURN = "[document page image]"


def render_page(task: Task) -> bytes:
    """The PNG a model would be shown for this task."""
    return render_form(task.form, ocr_noise_level=task.ocr_noise_level, rng=_render_rng(task))


# --- parser ------------------------------------------------------------------

_DATE = r"(\d{4})\D?(\d{2})\D?(\d{2})"
_BOOL = r"(True|False)"


def _squash(lines: list[str]) -> list[str]:
    """Engine lines with all whitespace removed. The engine drops and inserts
    spaces freely on this font, so the parser never relies on one."""
    return [re.sub(r"\s+", "", s) for s in lines]


def _date(m: re.Match, i: int) -> str:
    return f"{m.group(i)}-{m.group(i + 1)}-{m.group(i + 2)}"


def _opt_date(text: str) -> str | None:
    m = re.fullmatch(_DATE, text)
    return _date(m, 1) if m else None


def parse_page(lines: list[str]) -> FormI9:
    """Recover a FormI9 from the engine's text lines. Raises ValueError when a
    required field cannot be found; pydantic raises on an impossible date."""
    sq = _squash(lines)
    page = "\n".join(sq)

    def g(pattern: str) -> re.Match:
        m = re.search(pattern, page, flags=re.IGNORECASE | re.MULTILINE)
        if m is None:
            raise ValueError(f"page has no match for {pattern!r}")
        return m

    edition = _date(g(r"Edition:?" + _DATE), 1)
    # The engine reads "DOB" as "D0B" and the "1" of "Section 1 name" as a
    # letter often enough that neither is matched literally. The Section 1
    # line is the name line that does not end in a date of birth.
    m3 = g(r"^Section\w?name:?(.+?)D[O0]B:?" + _DATE + r"$")
    name1 = None
    for s in sq:
        m = re.fullmatch(r"Section\w?name:?(.+)", s, flags=re.IGNORECASE)
        if m and not re.search(r"D[O0]B:?" + _DATE + r"$", s, flags=re.IGNORECASE):
            name1 = m.group(1)
            break
    if name1 is None:
        raise ValueError("page has no Section 1 name line")
    # Parses the frozen rendered label verbatim (see habeas_forge.generate).
    m = g(r"^D[O0]B:?" + _DATE + r"Habeasation:?(\w+)")
    dob1, category = _date(m, 1), m.group(4)
    complete = g(r"Complete:?" + _BOOL).group(1).lower() == "true"
    m = g(r"Hiredate:?" + _DATE + r"Section2date:?" + _DATE)
    hire, s2 = _date(m, 1), _date(m, 4)
    name2, dob2 = m3.group(1), _date(m3, 2)
    m = g(r"Reverified:?" + _BOOL + r"Workauthexp:?(\S+)")
    reverified, work_exp = m.group(1).lower() == "true", m.group(2)
    if work_exp.lower() in ("n/a", "na", "n/a."):
        work_exp = None
    else:
        work_exp = _opt_date(work_exp)
        if work_exp is None:
            raise ValueError("unreadable work authorization expiry")
    audit = _date(g(r"Auditdate:?" + _DATE), 1)

    docs = []
    for s in sq:
        if not re.match(r"List[ABC]", s, flags=re.IGNORECASE):
            continue
        m = re.fullmatch(r"List([ABC]):?(\w+?)#(\w+?)exp(.+)", s, flags=re.IGNORECASE)
        if m is None:
            raise ValueError(f"unreadable document line {s!r}")
        exp = m.group(4)
        if exp.lower() in ("n/a", "na"):
            exp = None
        else:
            exp = _opt_date(exp)
            if exp is None:
                raise ValueError(f"unreadable document expiry in {s!r}")
        docs.append(PresentedDoc(list_type=m.group(1).upper(), doc_type=m.group(2).lower(),
                                 number=m.group(3), expiration=exp))

    remote = re.search(r"Remoteexam:?E-?Verifyenrolled" + _BOOL + r"copiesretained" + _BOOL,
                       page, flags=re.IGNORECASE)
    return FormI9(
        edition=edition, hire_date=hire, section2_date=s2, section1_complete=complete,
        habeasation_category=category.lower(), documents=docs, reverified=reverified,
        work_auth_expiration=work_exp, name_section1=name1, name_section2=name2,
        dob_section1=dob1, dob_section2=dob2,
        remote_examination=remote is not None,
        everify_enrolled=remote is not None and remote.group(1).lower() == "true",
        remote_copies_retained=remote.group(2).lower() == "true" if remote else True,
        audit_date=audit,
    )


def page_to_oracle(lines: list[str], verify_fn=verify) -> Verdict | None:
    """verify() of the parsed page; None (no prediction) when it does not parse."""
    try:
        return verify_fn(parse_page(lines))
    except ValueError:  # pydantic's ValidationError is a ValueError
        return None


def load_record(path: str) -> dict[str, dict]:
    with open(path) as f:
        return {r["task_id"]: r for r in map(json.loads, f) if "task_id" in r}


def lines_of(row: dict) -> list[str]:
    return [ln["text"] for ln in row["lines"]]


# --- recorder ----------------------------------------------------------------

def _sha256_file(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def read_png(engine, png: bytes) -> list[dict]:
    import numpy as np
    from PIL import Image
    result, _ = engine(np.array(Image.open(io.BytesIO(png)).convert("RGB")))
    rows = [{"x": round(min(p[0] for p in box)), "y": round(min(p[1] for p in box)),
             "text": text, "conf": round(float(conf), 4)} for box, text, conf in result or []]
    return sorted(rows, key=lambda r: (r["y"], r["x"]))


def page_text_lines(form: FormI9) -> list[str]:
    """The text `habeas_forge.generate.render_form` draws on the page."""
    lines = ["FORM I-9  Employment Eligibility Verification", f"Edition: {form.edition}",
             f"Section 1 name: {form.name_section1}",
             # Mirrors the frozen rendered label byte-for-byte (habeas_forge.generate).
             f"DOB: {form.dob_section1}   Habeasation: {form.habeasation_category}",
             f"Complete: {form.section1_complete}", "SECTION 2",
             f"Hire date: {form.hire_date}   Section 2 date: {form.section2_date}"]
    lines += [f"List {d.list_type}: {d.doc_type}  #{d.number}  exp {d.expiration or 'n/a'}"
              for d in form.documents]
    lines += [f"Section 3 name: {form.name_section2}   DOB: {form.dob_section2}",
              f"Reverified: {form.reverified}   Work auth exp: "
              f"{form.work_auth_expiration or 'n/a'}",
              f"Audit date: {form.audit_date}"]
    if form.remote_examination:
        lines.append(f"Remote exam: E-Verify enrolled {form.everify_enrolled}   "
                     f"copies retained {form.remote_copies_retained}")
    return lines


def _norm_word(w: str) -> str:
    return re.sub(r"[^a-z0-9]", "", w.lower())


def word_recall(truth_words: list[str], engine_texts: list[str]) -> tuple[int, int]:
    """(found, total) over ground-truth words of two or more letters or
    digits. A word is found when it occurs in the engine's text for the page
    with case, spacing and punctuation removed. Lenient on purpose: it is a
    substring test, so it is an upper bound on what a parser could use."""
    hay = _norm_word("".join(engine_texts))
    words = [w for w in map(_norm_word, truth_words) if len(w) >= 2]
    return sum(w in hay for w in words), len(words)


def habeas_word_recall(tasks: list[Task], record: dict[str, dict]) -> dict:
    found = total = 0
    for t in tasks:
        k, n = word_recall(" ".join(page_text_lines(t.form)).split(),
                           lines_of(record[t.task_id]))
        found, total = found + k, total + n
    return {"pages": len(tasks), "words": total, "words_found": found,
            "word_recall": round(found / total, 6)}


@click.group()
def cli():
    pass


FUNSD_REPO = "nielsr/funsd"
FUNSD_REVISION = "7e7eeeedd84ce86540eb83cbbf7c75a3fcc7c7a5"


@cli.command()
@click.option("--parquet", required=True,
              help=f"data/test-00000-of-00001.parquet of {FUNSD_REPO} at {FUNSD_REVISION}.")
@click.option("--out", required=True)
def funsd(parquet: str, out: str) -> None:
    """Word recall of the same engine on the FUNSD test scans (real scanned
    forms, public). Writes counts per page; no FUNSD text or image is kept."""
    import pyarrow.parquet as pq  # not locked: this command is a one-off calibration
    from rapidocr_onnxruntime import RapidOCR

    engine = RapidOCR()
    pages = []
    c0 = time.process_time()
    for row in pq.read_table(parquet).to_pylist():
        lines = read_png(engine, row["image"]["bytes"])
        k, n = word_recall(row["words"], [r["text"] for r in lines])
        pages.append({"id": row["id"], "words": n, "words_found": k})
    found, total = (sum(p[key] for p in pages) for key in ("words_found", "words"))
    result = {
        "what": "Word recall of the OCR engine on the 50 FUNSD test scans: real, noisy, "
                "scanned business forms. FUNSD holds no Form I-9 and no legal label; this "
                "is a calibration of the reader on real scans and nothing else. Recorded "
                "once; `make results-check` does not recompute it because the scans are "
                "not committed.",
        "source": {"repo": FUNSD_REPO, "revision": FUNSD_REVISION,
                   "file": "data/test-00000-of-00001.parquet",
                   "sha256": _sha256_file(parquet)},
        "engine": {p: metadata.version(p) for p in ("rapidocr-onnxruntime", "onnxruntime")},
        "definition": word_recall.__doc__,
        "pages": len(pages), "words": total, "words_found": found,
        "word_recall": round(found / total, 6), "per_page": pages,
        "effort_observed": {"cpu_s": round(time.process_time() - c0, 1), "gpu": "none",
                            "external_cost_usd": 0},
    }
    with open(out, "w") as f:
        json.dump(result, f, indent=2, sort_keys=True)
        f.write("\n")
    click.echo(f"{found}/{total} = {found / total:.3f}; wrote {out}")


@cli.command()
@click.option("--tasks", "tasks_path", required=True)
@click.option("--n", default=400, help="The first n lines of the task file.")
@click.option("--out", required=True)
def record(tasks_path: str, n: int, out: str) -> None:
    """Run the OCR engine on the first n pages and append its text lines."""
    import rapidocr_onnxruntime  # the `ocr` extra
    from rapidocr_onnxruntime import RapidOCR

    tasks = []
    with open(tasks_path) as f:
        for line in f:
            if line.strip():
                tasks.append(Task.model_validate_json(line))
            if len(tasks) == n:
                break
    done = load_record(out) if os.path.exists(out) else {}
    engine = RapidOCR()
    with open(out, "a") as f:
        for i, t in enumerate(tasks):
            if t.task_id in done:
                continue
            png = render_page(t)
            w0, c0 = time.perf_counter(), time.process_time()
            lines = read_png(engine, png)
            row = {"index": i, "task_id": t.task_id, "signature": t.signature,
                   "png_sha256": hashlib.sha256(png).hexdigest(), "lines": lines,
                   "wall_s": round(time.perf_counter() - w0, 3),
                   "cpu_s": round(time.process_time() - c0, 3)}
            f.write(json.dumps(row, sort_keys=True) + "\n")
            f.flush()
            if (i + 1) % 50 == 0:
                click.echo(f"{i + 1}/{len(tasks)}")
    model_dir = os.path.join(os.path.dirname(rapidocr_onnxruntime.__file__), "models")
    meta = {"engine": ENGINE,
            "packages": {p: metadata.version(p) for p in
                         ("rapidocr-onnxruntime", "onnxruntime", "opencv-python", "numpy",
                          "pillow")},
            "models": {name: _sha256_file(os.path.join(model_dir, name))
                       for name in sorted(os.listdir(model_dir)) if name.endswith(".onnx")},
            "engine_config": "RapidOCR() defaults",
            "n_tasks": len(tasks), "task_file": os.path.basename(tasks_path),
            "task_file_sha256": _sha256_file(tasks_path),
            "selection": f"first {n} lines", "gpu": "none", "external_cost_usd": 0,
            "cpu_count": os.cpu_count(), "platform": platform.platform(),
            "peak_rss_kb": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss,
            "resumed_rows": len(done)}
    with open(out + ".meta.json", "w") as f:
        json.dump(meta, f, indent=2, sort_keys=True)
        f.write("\n")
    click.echo(f"wrote {out}")


if __name__ == "__main__":
    cli()
