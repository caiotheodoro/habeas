"""Deterministic practitioner-review instrument for the synthetic I-9 oracle.

This module builds a draft review packet, validates a returned sheet, and
scores reviewer/oracle agreement. It creates no human evidence by itself and
must not be run into ``results/``: only a real qualified reviewer returning a
frozen sheet can create review evidence. Everything here is synthetic and
deterministic; scoring calls no model, OCR, network, or legal authority.
"""
from __future__ import annotations

import csv
import datetime as dt
import hashlib
import io
import json
import math
import os
import random
import re
from collections import Counter
from collections.abc import Mapping, Sequence
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import cast

import click
from habeas_forge.cli import make_tasks
from habeas_forge.generate import render_form, signature
from habeas_forge.schema import FormI9, PresentedDoc, Task, ViolationType
from habeas_forge.score import exact_binomial_ci as clopper_pearson
from habeas_forge.second_checker import check_rows
from habeas_forge.verify import _add_business_days, types_of, verify

from .oracle_review_score import bootstrap_kappa as _bootstrap_kappa
from .oracle_review_score import cohens_kappa as _kappa

DRAFT_REVIEW_SEED = 4213
POOL_N = 2000
DOMAIN = "v2"
TYPE_QUOTA = 8
PASS_QUOTA = 20
BOOTSTRAP_REPLICATES = 2000
BOOTSTRAP_SEED = 0
TYPES = tuple(ViolationType)
TYPE_NAMES = tuple(t.value for t in TYPES)
CLASSES = {"technical", "substantive", "uncertain"}
QUALIFICATIONS = {"attorney", "paralegal", "hr_practitioner", "other_qualified"}
RELATIONSHIPS = {"independent", "employee", "contractor", "other"}
EMAIL_RE = re.compile(r"\b[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}\b", re.I)
HEX64_RE = re.compile(r"[0-9a-f]{64}\Z")
SHEET_HEADER = ("review_id", "verdict", "minutes") + tuple(
    f"{t}_{field}" for t in TYPE_NAMES for field in ("count", "class"))
LINKAGE_HEADER = ("review_id", "task_id", "form_sha256", "source", "oracle_verdict") + tuple(
    f"{t}_oracle_count" for t in TYPE_NAMES)
METADATA_HEADER = ("reviewer_index", "qualification_category", "relationship_to_owner_category",
                   "blank_sheet_sha256", "returned_sheet_sha256")


def _doc(doc_type: str, list_type: str, expiration: str | None = None, number: str = "X00000000") -> PresentedDoc:
    return PresentedDoc(doc_type=doc_type, list_type=list_type, number=number, expiration=expiration)


def _base_boundary_form() -> FormI9:
    hire = "2026-08-07"  # Friday; the third business day is Wednesday 2026-08-12.
    s2 = _add_business_days(dt.date.fromisoformat(hire), 3).isoformat()
    return FormI9(
        edition="2023-08-01", hire_date=hire, section2_date=s2, section1_complete=True,
        habeasation_category="citizen", documents=[_doc("passport", "A", "2030-01-01")],
        reverified=False, work_auth_expiration=None,
        name_section1="Alex Example", name_section2="Alex Example",
        dob_section1="1990-01-01", dob_section2="1990-01-01",
        remote_examination=False, everify_enrolled=False, remote_copies_retained=True,
        audit_date="2027-02-01")


def boundary_forms() -> tuple[tuple[str, FormI9], ...]:
    """Ten fixed boundary forms covering the owner-listed boundary families.

    The ten-form cap cannot represent every elementary boundary as a clean
    one-violation form, so the final three forms deliberately combine document,
    remote-procedure, edition, category, and suffix boundaries. Their labels are
    still only ``verify()`` labels and the unresolved quota remains explicit.
    """
    base = _base_boundary_form()
    hire = dt.date.fromisoformat(base.hire_date)
    deadline = _add_business_days(hire, 3)
    s2 = dt.date.fromisoformat(base.section2_date)
    audit = dt.date.fromisoformat(base.audit_date)
    day = dt.timedelta(days=1)

    def edit(key: str, **changes) -> tuple[str, FormI9]:
        form = base.model_copy(deep=True)
        for name, value in changes.items():
            setattr(form, name, value)
        return key, form

    at = edit("timeliness-at-business-deadline", section2_date=deadline.isoformat())
    after = edit("timeliness-after-business-deadline", section2_date=(deadline + day).isoformat())
    exp_before = edit("document-expiry-day-before-section2")
    exp_before[1].documents[0].expiration = (s2 - day).isoformat()
    exp_on = edit("document-expiry-on-section2")
    exp_on[1].documents[0].expiration = s2.isoformat()
    exp_after = edit("document-expiry-day-after-section2")
    exp_after[1].documents[0].expiration = (s2 + day).isoformat()
    work_at = edit("work-authorization-expiry-at-audit", habeasation_category="authorized",
                   work_auth_expiration=audit.isoformat())
    work_before = edit("work-authorization-expiry-before-audit-valid-remote",
                       habeasation_category="authorized", work_auth_expiration=(audit - day).isoformat(),
                       remote_examination=True, everify_enrolled=True, remote_copies_retained=True)
    missing = edit("missing-expiration-remote-no-enrollment", remote_examination=True,
                   everify_enrolled=False, remote_copies_retained=True)
    missing[1].documents[0].expiration = None
    under = edit("undercombination-remote-neither-old-edition", edition="2021-10-21",
                 documents=[_doc("ssn_card", "C")], remote_examination=True,
                 everify_enrolled=False, remote_copies_retained=False)
    overdocs = [_doc("driver_license", "C", "2030-01-01"), _doc("ssn_card", "C"),
                _doc("birth_certificate", "C")]
    over = edit("overcombination-miscolumned-remote-no-copies-category-suffix",
                habeasation_category="student", documents=overdocs, name_section2="Alex Example Jr.",
                remote_examination=True, everify_enrolled=True, remote_copies_retained=False)
    return (at, after, exp_before, exp_on, exp_after, work_at, work_before, missing, under, over)


def _boundary_tasks() -> list[Task]:
    out = []
    for key, form in boundary_forms():
        out.append(Task(task_id=f"boundary-{key}", seed=DRAFT_REVIEW_SEED, form=form,
                        image_form_sha256="not-rendered", expected=verify(form),
                        signature=signature(form), ocr_noise_level=0.0))
    return out


def _counts(verdict) -> Counter:
    return Counter(v.type.value for v in verdict.violations)


def _checker_rows_match(tasks: list[Task]) -> None:
    bad = []
    for task in tasks:
        dumped = task.form.model_dump(mode="json")
        oracle = Counter((v.type.value, v.severity.value, v.cause) for v in task.expected.violations)
        if check_rows(dumped) != oracle:
            bad.append(task.task_id)
    if bad:
        raise ValueError("verifier/second-checker row disagreement: " + ",".join(bad))


def select_sample(seed: int = DRAFT_REVIEW_SEED, pool_n: int = POOL_N,
                  type_quota: int = TYPE_QUOTA, pass_quota: int = PASS_QUOTA) -> tuple[list[Task], dict]:
    """Outer-loop type sample in ``ViolationType`` declaration order.

    This literal construction yields ``len(TYPES) * type_quota + pass_quota +
    len(boundary_forms())`` rows. That is 110 at the draft constants and is not
    declared the final frozen n: the owner must resolve the inconsistent quota
    wording before any sample freeze.
    """
    pool = make_tasks(seed, pool_n, False, DOMAIN)
    selected: list[Task] = []
    used: set[int] = set()
    per_type = {}
    for wanted in TYPES:
        got = []
        for index, task in enumerate(pool):
            if index not in used and wanted in types_of(task.expected):
                got.append(task)
                used.add(index)
                if len(got) == type_quota:
                    break
        if len(got) != type_quota:
            raise ValueError(f"insufficient {wanted.value} instances: {len(got)} < {type_quota}")
        per_type[wanted.value] = [t.task_id for t in got]
        selected.extend(got)
    passes = []
    for index, task in enumerate(pool):
        if index not in used and task.expected.verdict == "PASS":
            passes.append(task)
            if len(passes) == pass_quota:
                break
    if len(passes) != pass_quota:
        raise ValueError(f"insufficient PASS forms: {len(passes)} < {pass_quota}")
    selected.extend(passes)
    selected.extend(_boundary_tasks())
    _checker_rows_match(selected)
    metadata = {
        "status": "draft instrument; not a frozen sample and not evidence",
        "seed": seed, "pool_n": pool_n, "domain": DOMAIN, "generation_render": False,
        "generation": "make_tasks(seed, pool_n, False, 'v2') with corrected verify() and distinct injection",
        "type_quota": type_quota, "pass_quota": pass_quota, "boundary_quota": len(boundary_forms()),
        "literal_packet_rows": len(selected), "final_n": "UNRESOLVED: owner must reconcile 8*10+20+10=110 with the issue's 100-forms wording",
        "selection": "outer loop over ViolationType declaration order; first unselected forms containing each type; then first PASS forms; then ten fixed boundary forms",
        "violation_type_order": list(TYPE_NAMES), "selected_task_ids_by_type": per_type,
        "boundary_task_ids": [t.task_id for t in selected[-len(boundary_forms()):]],
        "pass_task_ids": [t.task_id for t in passes],
        "blinding": "presentation-blinded honor system only; public deterministic artifacts permit unblinding",
        "minutes_policy": "minutes are required for every row in this draft; blank minutes are invalid",
    }
    return selected, metadata


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _write_csv(path: Path, header: tuple[str, ...], rows: Sequence[Mapping[str, object]]) -> bytes:
    buf = io.StringIO(newline="")
    writer = csv.DictWriter(buf, fieldnames=header, lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    data = buf.getvalue().encode("utf-8")
    path.write_bytes(data)
    return data


def _render_page(task: Task) -> bytes:
    rng = random.Random(int(task.signature[:16], 16))
    return render_form(task.form, 0.0, rng)


def write_sample(out: str | os.PathLike[str], seed: int = DRAFT_REVIEW_SEED,
                 type_quota: int = TYPE_QUOTA, pass_quota: int = PASS_QUOTA) -> dict:
    """Write reviewer and internal packet artifacts under a caller-supplied directory."""
    root = Path(out)
    if root.exists() and any(root.iterdir()):
        raise ValueError(f"output directory is not empty: {root}")
    reviewer = root / "reviewer"
    internal = root / "internal"
    pages = reviewer / "pages"
    pages.mkdir(parents=True, exist_ok=False)
    internal.mkdir(parents=True, exist_ok=False)
    selected, metadata = select_sample(seed=seed, type_quota=type_quota, pass_quota=pass_quota)
    shuffled = list(selected)
    random.Random(seed).shuffle(shuffled)
    ids = {id(task): f"R{i:04d}" for i, task in enumerate(shuffled, 1)}

    with ThreadPoolExecutor(max_workers=8) as pool:
        pngs = list(pool.map(_render_page, shuffled))
    manifest_rows = []
    linkage_rows = []
    for task, png in zip(shuffled, pngs, strict=True):
        rid = ids[id(task)]
        filename = f"{rid}.png"
        (pages / filename).write_bytes(png)
        page_sha = _sha256_bytes(png)
        manifest_rows.append({"review_id": rid, "page_file": f"pages/{filename}", "page_sha256": page_sha})
        counts = _counts(task.expected)
        row: dict[str, object] = {"review_id": rid, "task_id": task.task_id, "form_sha256": task.signature,
               "source": "boundary" if task.task_id.startswith("boundary-") else "generated",
               "oracle_verdict": task.expected.verdict}
        row.update({f"{t}_oracle_count": counts[t] for t in TYPE_NAMES})
        linkage_rows.append(row)
    blank_rows = [{"review_id": ids[id(task)]} for task in shuffled]
    sheet_bytes = _write_csv(reviewer / "review-sheet.blank.csv", SHEET_HEADER, blank_rows)
    _write_csv(reviewer / "page-manifest.csv", ("review_id", "page_file", "page_sha256"), manifest_rows)
    _write_csv(internal / "oracle-linkage.csv", LINKAGE_HEADER, linkage_rows)
    metadata["blank_sheet_sha256"] = _sha256_bytes(sheet_bytes)
    metadata["reviewer_files"] = ["review-sheet.blank.csv", "page-manifest.csv", "pages/", "README.txt"]
    metadata["internal_files"] = ["oracle-linkage.csv", "sampling-metadata.json"]
    (internal / "sampling-metadata.json").write_text(json.dumps(metadata, indent=2, sort_keys=True) + "\n")
    (reviewer / "README.txt").write_text(
        "Synthetic I-9 practitioner-review packet. Fill only review-sheet.blank.csv. "
        "For each row choose verdict PASS or FLAG, enter nonnegative integer counts for every violation-type column, "
        "and use technical, substantive, or uncertain as the class only where that type count is positive. "
        "Leave class cells blank for zero counts. Enter total minutes for the row. Do not add columns or identifiers.\n")
    return metadata


def _read_bytes_no_email(path: str | os.PathLike[str], label: str) -> bytes:
    data = Path(path).read_bytes()
    if EMAIL_RE.search(data.decode("utf-8", errors="replace")):
        raise ValueError(f"{label}: email-shaped string is forbidden")
    return data


def _read_csv_strict(path: str | os.PathLike[str], header: tuple[str, ...], label: str) -> tuple[bytes, list[dict[str, str]]]:
    data = _read_bytes_no_email(path, label)
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise ValueError(f"{label}: not valid UTF-8") from exc
    rows_raw = list(csv.reader(io.StringIO(text, newline="")))
    if not rows_raw:
        raise ValueError(f"{label}: blank sheet")
    got = tuple(rows_raw[0])
    if got != header or len(set(got)) != len(got):
        raise ValueError(f"{label}: header must be exactly {header}")
    rows = []
    for line_number, values in enumerate(rows_raw[1:], 2):
        if len(values) != len(header):
            raise ValueError(f"{label}: row {line_number} has {len(values)} fields, expected {len(header)}")
        if any(v != v.strip() for v in values):
            raise ValueError(f"{label}: row {line_number} has leading or trailing whitespace")
        rows.append(dict(zip(header, values, strict=True)))
    return data, rows


def _load_linkage(path: str | os.PathLike[str]) -> dict[str, dict[str, object]]:
    _, rows = _read_csv_strict(path, LINKAGE_HEADER, "oracle linkage")
    out = {}
    for row in rows:
        if row["review_id"] in out:
            raise ValueError("oracle linkage: duplicate review_id")
        parsed: dict[str, object] = dict(row)
        oracle_counts: dict[str, int] = {}
        for t in TYPE_NAMES:
            value = row[f"{t}_oracle_count"]
            if not value.isdigit():
                raise ValueError(f"oracle linkage: bad count for {t}")
            oracle_counts[t] = int(value)
        parsed["oracle_counts"] = oracle_counts
        expected = sum(oracle_counts.values())
        if (row["oracle_verdict"] == "PASS") != (expected == 0):
            raise ValueError("oracle linkage: verdict/count inconsistency")
        out[row["review_id"]] = parsed
    return out


def _validate_sheet_rows(rows: list[dict[str, str]], linkage: dict[str, dict[str, object]],
                         allow_blank_minutes: bool) -> dict[str, dict[str, object]]:
    if not rows:
        raise ValueError("returned sheet: blank sheet")
    seen = set()
    parsed = {}
    response_columns = [c for c in SHEET_HEADER if c != "review_id"]
    if all(all(row[c] == "" for c in response_columns) for row in rows):
        raise ValueError("returned sheet: blank sheet")
    for row in rows:
        rid = row["review_id"]
        if rid in seen:
            raise ValueError(f"returned sheet: duplicate review_id {rid}")
        seen.add(rid)
        if rid not in linkage:
            raise ValueError(f"returned sheet: unknown review_id {rid}")
        if row["verdict"] not in {"PASS", "FLAG"}:
            raise ValueError(f"{rid}: verdict must be PASS or FLAG")
        counts: dict[str, int] = {}
        classes: dict[str, str] = {}
        for t in TYPE_NAMES:
            raw_count = row[f"{t}_count"]
            if not raw_count.isdigit():
                raise ValueError(f"{rid}: {t} count must be a nonnegative integer")
            count = int(raw_count)
            counts[t] = count
            cls = row[f"{t}_class"]
            if count == 0 and cls != "":
                raise ValueError(f"{rid}: {t} class must be blank when count is zero")
            if count > 0:
                if cls not in CLASSES:
                    raise ValueError(f"{rid}: {t} class must be technical, substantive, or uncertain")
                classes[t] = cls
        total = sum(counts.values())
        if row["verdict"] == "PASS" and total != 0:
            raise ValueError(f"{rid}: nonzero counts on PASS")
        if row["verdict"] == "FLAG" and total == 0:
            raise ValueError(f"{rid}: FLAG requires a positive count")
        minutes_raw = row["minutes"]
        if minutes_raw == "":
            if not allow_blank_minutes:
                raise ValueError(f"{rid}: minutes are required")
            minutes = None
        else:
            try:
                minutes = float(minutes_raw)
            except ValueError:
                raise ValueError(f"{rid}: minutes must be a nonnegative number") from None
            if not math.isfinite(minutes) or minutes < 0:
                raise ValueError(f"{rid}: minutes must be a nonnegative number")
        parsed[rid] = {"counts": counts, "classes": classes, "verdict": row["verdict"], "minutes": minutes}
    missing = sorted(set(linkage) - seen)
    if missing:
        raise ValueError("returned sheet: missing review_id " + ",".join(missing))
    return parsed


def _validate_metadata(path: str | os.PathLike[str], sheet_data: bytes, blank_sha256: str) -> dict[str, str]:
    data, rows = _read_csv_strict(path, METADATA_HEADER, "reviewer metadata")
    del data
    if len(rows) != 1:
        raise ValueError("reviewer metadata: exactly one row is required")
    row = rows[0]
    if not row["reviewer_index"].isdigit() or int(row["reviewer_index"]) < 1:
        raise ValueError("reviewer metadata: reviewer_index must be a positive integer")
    if row["qualification_category"] not in QUALIFICATIONS:
        raise ValueError("reviewer metadata: uncontrolled qualification category")
    if row["relationship_to_owner_category"] not in RELATIONSHIPS:
        raise ValueError("reviewer metadata: uncontrolled relationship category")
    if not HEX64_RE.fullmatch(row["blank_sheet_sha256"]) or row["blank_sheet_sha256"] != blank_sha256:
        raise ValueError("reviewer metadata: blank sheet sha256 does not match the frozen blank sheet")
    if not HEX64_RE.fullmatch(row["returned_sheet_sha256"]) or row["returned_sheet_sha256"] != _sha256_bytes(sheet_data):
        raise ValueError("reviewer metadata: returned-sheet byte hash does not match the sheet bytes")
    return row


def validate_sheet(sheet_path: str | os.PathLike[str], metadata_path: str | os.PathLike[str],
                   linkage_path: str | os.PathLike[str], allow_blank_minutes: bool = False) -> dict[str, dict[str, object]]:
    linkage = _load_linkage(linkage_path)
    blank_sha = _blank_sha256(Path(linkage_path))
    sheet_data, rows = _read_csv_strict(sheet_path, SHEET_HEADER, "returned sheet")
    parsed = _validate_sheet_rows(rows, linkage, allow_blank_minutes)
    _validate_metadata(metadata_path, sheet_data, blank_sha)
    return parsed


def _blank_sha256(linkage_path: Path) -> str:
    metadata_path = linkage_path.with_name("sampling-metadata.json")
    try:
        metadata = json.loads(metadata_path.read_text())
        value = metadata["blank_sheet_sha256"]
    except (OSError, json.JSONDecodeError, KeyError) as exc:
        raise ValueError("sampling metadata with blank_sheet_sha256 must sit beside oracle-linkage.csv") from exc
    if not isinstance(value, str) or not HEX64_RE.fullmatch(value):
        raise ValueError("sampling metadata: bad blank_sheet_sha256")
    return value


def score_sheet(sheet_path: str | os.PathLike[str], metadata_path: str | os.PathLike[str],
                linkage_path: str | os.PathLike[str],
                second_sheet_path: str | os.PathLike[str] | None = None,
                second_metadata_path: str | os.PathLike[str] | None = None) -> dict:
    """Rescore one or two validated sheets against the internal oracle linkage."""
    linkage = _load_linkage(linkage_path)
    first = validate_sheet(sheet_path, metadata_path, linkage_path)
    sheets = [first]
    if second_sheet_path or second_metadata_path:
        if not (second_sheet_path and second_metadata_path):
            raise ValueError("second sheet and second metadata must be supplied together")
        sheets.append(validate_sheet(second_sheet_path, second_metadata_path, linkage_path))
        first_meta = _read_csv_strict(metadata_path, METADATA_HEADER, "reviewer metadata")[1][0]
        second_meta = _read_csv_strict(second_metadata_path, METADATA_HEADER, "reviewer metadata")[1][0]
        if first_meta["reviewer_index"] == second_meta["reviewer_index"]:
            raise ValueError("second reviewer metadata must use a distinct reviewer_index")
    order = sorted(linkage)
    oracle_counts = {rid: linkage[rid]["oracle_counts"] for rid in order}
    pred = sheets[0]
    exact_set_hits: list[bool] = []
    count_vector_hits: list[bool] = []
    oracle_positive_count_hits: list[bool] = []
    cell_count_hits: list[bool] = []
    paired_kappa: list[tuple[list[int], list[int]]] = []
    per_type = {}
    minutes: list[float | None] = []
    for t in TYPE_NAMES:
        per_type[t] = {"oracle_positive_reviewer_zero": 0, "oracle_zero_reviewer_positive": 0,
                       "positive_count_mismatch": 0, "oracle_instances": 0, "reviewer_instances": 0}
    for rid in order:
        gold_counts = cast(dict[str, int], oracle_counts[rid])
        mine = cast(dict[str, int], pred[rid]["counts"])
        minutes_value = cast(float | None, pred[rid]["minutes"])
        gold_set = {t for t, n in gold_counts.items() if n}
        pred_set = {t for t, n in mine.items() if n}
        exact_set_hits.append(gold_set == pred_set)
        count_vector_hits.append(all(gold_counts[t] == mine[t] for t in TYPE_NAMES))
        paired_kappa.append(([int(t in gold_set) for t in TYPE_NAMES], [int(t in pred_set) for t in TYPE_NAMES]))
        minutes.append(minutes_value)
        for t in TYPE_NAMES:
            gold_n, pred_n = gold_counts[t], mine[t]
            cell_count_hits.append(gold_n == pred_n)
            per_type[t]["oracle_instances"] += gold_n
            per_type[t]["reviewer_instances"] += pred_n
            if gold_n and not pred_n:
                per_type[t]["oracle_positive_reviewer_zero"] += 1
            elif pred_n and not gold_n:
                per_type[t]["oracle_zero_reviewer_positive"] += 1
            elif gold_n and pred_n and gold_n != pred_n:
                per_type[t]["positive_count_mismatch"] += 1
            if gold_n:
                oracle_positive_count_hits.append(gold_n == pred_n)
    n = len(order)
    exact_k = sum(exact_set_hits)
    vector_k = sum(count_vector_hits)
    positive_count_k = sum(oracle_positive_count_hits)
    cell_count_k = sum(cell_count_hits)
    floor_k = sum(not any(cast(dict[str, int], pred[rid]["counts"]).values()) for rid in order)
    kappa = _kappa(paired_kappa)
    reported_minutes = [x for x in minutes if x is not None]
    out = {
        "status": "pre-fix agreement only; not legal validation; no oracle, claims, or results edited",
        "n_forms": n,
        "exact_type_set_agreement": {"k": exact_k, "n": n, "value": exact_k / n,
                                     "clopper_pearson_95": clopper_pearson(exact_k, n)},
        "form_count_vector_agreement": {"k": vector_k, "n": n, "value": vector_k / n,
                                        "clopper_pearson_95": clopper_pearson(vector_k, n)},
        "form_type_cell_count_agreement": {
            "k": cell_count_k, "n": len(cell_count_hits), "value": cell_count_k / len(cell_count_hits),
            "clopper_pearson_95": clopper_pearson(cell_count_k, len(cell_count_hits))},
        "oracle_positive_cell_count_agreement": {
            "k": positive_count_k, "n": len(oracle_positive_count_hits),
            "value": positive_count_k / len(oracle_positive_count_hits) if oracle_positive_count_hits else None,
            "clopper_pearson_95": clopper_pearson(positive_count_k, len(oracle_positive_count_hits)) if oracle_positive_count_hits else None},
        "all_pass_floor_exact_type_set": {"k": floor_k, "n": n, "value": floor_k / n,
                                          "clopper_pearson_95": clopper_pearson(floor_k, n)},
        "cohens_kappa_form_type_cells": None if kappa is None else round(kappa, 6),
        "cohens_kappa_form_cluster_bootstrap_95": _bootstrap_kappa(paired_kappa, BOOTSTRAP_REPLICATES),
        "bootstrap_replicates": BOOTSTRAP_REPLICATES, "bootstrap_seed": BOOTSTRAP_SEED,
        "reviewer_minutes": {"total": sum(reported_minutes),
                             "mean": sum(reported_minutes) / len(reported_minutes) if reported_minutes else None,
                             "n_reported": len(reported_minutes)},
        "per_type_disagreements": per_type,
    }
    if len(sheets) == 2:
        second = sheets[1]
        pair = []
        for rid in order:
            a = cast(dict[str, int], first[rid]["counts"])
            b = cast(dict[str, int], second[rid]["counts"])
            pair.append(([int(a[t] > 0) for t in TYPE_NAMES], [int(b[t] > 0) for t in TYPE_NAMES]))
        second_kappa = _kappa(pair)
        out["second_reviewer_cohens_kappa_form_type_cells"] = None if second_kappa is None else round(second_kappa, 6)
    return out


@click.group()
def cli() -> None:
    """Draft oracle-review instrument."""


@cli.command()
@click.option("--out", required=True, type=click.Path(file_okay=False), help="Empty caller-specified packet directory.")
def sample(out: str) -> None:
    """Write the draft-seed deterministic reviewer packet and internal linkage."""
    try:
        metadata = write_sample(out)
    except ValueError as exc:
        raise click.ClickException(str(exc)) from exc
    click.echo(json.dumps({"status": metadata["status"], "rows": metadata["literal_packet_rows"],
                           "blank_sheet_sha256": metadata["blank_sheet_sha256"]}, sort_keys=True))


@cli.command("validate-sheet")
@click.option("--sheet", required=True, type=click.Path(exists=True, dir_okay=False))
@click.option("--metadata", required=True, type=click.Path(exists=True, dir_okay=False))
@click.option("--linkage", required=True, type=click.Path(exists=True, dir_okay=False))
@click.option("--allow-blank-minutes", is_flag=True, help="Only for an explicitly approved partial pilot response.")
def validate_sheet_cli(sheet: str, metadata: str, linkage: str, allow_blank_minutes: bool) -> None:
    """Strictly validate a returned sheet and its categorical metadata."""
    try:
        rows = validate_sheet(sheet, metadata, linkage, allow_blank_minutes)
    except ValueError as exc:
        raise click.ClickException(str(exc)) from exc
    click.echo(json.dumps({"status": "valid", "rows": len(rows)}, sort_keys=True))


@cli.command()
@click.option("--sheet", required=True, type=click.Path(exists=True, dir_okay=False))
@click.option("--metadata", required=True, type=click.Path(exists=True, dir_okay=False))
@click.option("--linkage", required=True, type=click.Path(exists=True, dir_okay=False))
@click.option("--second-sheet", type=click.Path(exists=True, dir_okay=False))
@click.option("--second-metadata", type=click.Path(exists=True, dir_okay=False))
@click.option("--out", type=click.Path(dir_okay=False), help="Write score JSON here instead of only stdout.")
def score(sheet: str, metadata: str, linkage: str, second_sheet: str | None,
          second_metadata: str | None, out: str | None) -> None:
    """Score reviewer/oracle agreement without model, OCR, network, or authority calls."""
    try:
        result = score_sheet(sheet, metadata, linkage, second_sheet, second_metadata)
    except ValueError as exc:
        raise click.ClickException(str(exc)) from exc
    text = json.dumps(result, indent=2, sort_keys=True) + "\n"
    if out:
        Path(out).write_text(text)
    click.echo(text, nl=False)


if __name__ == "__main__":
    cli()
