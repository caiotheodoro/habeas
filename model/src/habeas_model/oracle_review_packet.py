"""Deterministic synthetic input packet for the pre-practitioner oracle review.

The packet is machinery only. It is not a frozen collection and creates no
reviewer evidence. This module implements only the governed
``oracle_review_packet/v2`` family; the inherited/v1 draft family is quarantined
and is not accepted as a valid collection input. All forms are synthetic; no
real person, employer, packet, customer trace, or secret may enter this
artifact family.
"""
from __future__ import annotations

import csv
import datetime as dt
import io
import os
import platform
import random
import sys
import tempfile
from collections import Counter
from collections.abc import Mapping, Sequence
from concurrent.futures import ThreadPoolExecutor
from importlib import metadata as importlib_metadata
from pathlib import Path

import habeas_forge.generate as generate_module
import habeas_forge.i9_layout as i9_layout_module
import habeas_forge.schema as schema_module
import habeas_forge.verify as verify_module
from habeas_forge.cli import make_tasks
from habeas_forge.generate import signature
from habeas_forge.schema import FormI9, PresentedDoc, Task, ViolationType, task_dump_legacy_json
from habeas_forge.second_checker import check_rows
from habeas_forge.verify import _add_business_days, types_of, verify

from . import i9_common as i9_common_module
from . import i9_image as i9_image_module
from .i9_image import render as render_i9_page
from .oracle_review_custody import canonical_json_bytes, compare_tree_bytes, reject_symlink_components, sha256_bytes, snapshot_tree, write_once

PACKET_FAMILY = "oracle_review_packet/v2"
SEED_SELECTION_TEXT = "habeas-oracle-review/seed/v2"
SEED_SELECTION_RULE = "first eight hexadecimal digits of sha256(SEED_SELECTION_TEXT), base 16"
# 1240536016 is the deterministic result of SEED_SELECTION_RULE; the test suite
# recomputes it and scans the tree so this literal is not reused elsewhere.
REVIEW_SEED = 1240536016
POOL_N = 2000
DOMAIN = "v2"
TYPE_QUOTA = 8
PASS_QUOTA = 20
BOUNDARY_QUOTA = 10
TOTAL_N = len(ViolationType) * TYPE_QUOTA + PASS_QUOTA + BOUNDARY_QUOTA
TYPES = tuple(ViolationType)
TYPE_NAMES = tuple(t.value for t in TYPES)
SHEET_HEADER = ("review_id", "verdict", "minutes") + tuple(
    f"{t}_{field}" for t in TYPE_NAMES for field in ("count", "class"))
LINKAGE_HEADER = ("review_id", "task_id", "form_sha256", "source", "oracle_verdict") + tuple(
    f"{t}_oracle_count" for t in TYPE_NAMES)
METADATA_HEADER = ("reviewer_index", "qualification_category", "relationship_to_owner_category",
                   "blank_sheet_sha256", "returned_sheet_sha256")
CLASSES = {"technical", "substantive", "uncertain"}
QUALIFICATIONS = {"attorney", "paralegal", "hr_practitioner", "other_qualified"}
RELATIONSHIPS = {"independent", "employee", "contractor", "other"}


def _module_sha256(module: object) -> str:
    filename = getattr(module, "__file__", None)
    if not filename:
        raise ValueError("module has no source file for input custody")
    return sha256_bytes(Path(filename).read_bytes())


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
    """Ten fixed synthetic boundary forms covering the owner-listed boundary families.

    The ten-form cap cannot represent every elementary boundary as a clean
    one-violation form, so the final forms deliberately combine document,
    remote-procedure, edition, category, and suffix boundaries. Their labels
    are only ``verify()`` labels.
    """
    base = _base_boundary_form()
    hire = dt.date.fromisoformat(base.hire_date)
    deadline = _add_business_days(hire, 3)
    s2 = dt.date.fromisoformat(base.section2_date)
    audit = dt.date.fromisoformat(base.audit_date)
    day = dt.timedelta(days=1)

    def edit(key: str, **changes: object) -> tuple[str, FormI9]:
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
    forms = (at, after, exp_before, exp_on, exp_after, work_at, work_before, missing, under, over)
    if len(forms) != BOUNDARY_QUOTA:
        raise ValueError("boundary form count does not match the governed quota")
    return forms


def _boundary_tasks() -> list[Task]:
    return [Task(task_id=f"boundary-{key}", seed=REVIEW_SEED, form=form,
                 image_form_sha256="not-rendered", expected=verify(form),
                 signature=signature(form), ocr_noise_level=0.0)
            for key, form in boundary_forms()]


def _counts(verdict: object) -> Counter[str]:
    return Counter(v.type.value for v in verdict.violations)  # type: ignore[attr-defined]


def _checker_rows_match(tasks: list[Task]) -> None:
    bad = []
    for task in tasks:
        if task.expected != verify(task.form):
            bad.append(task.task_id + ":corrected-verify")
            continue
        dumped = task.form.model_dump(mode="json")
        oracle = Counter((v.type.value, v.severity.value, v.cause) for v in task.expected.violations)
        if check_rows(dumped) != oracle:
            bad.append(task.task_id + ":second-checker")
    if bad:
        raise ValueError("oracle label consistency failure: " + ",".join(bad))


def select_sample(seed: int = REVIEW_SEED, pool_n: int = POOL_N,
                  type_quota: int = TYPE_QUOTA, pass_quota: int = PASS_QUOTA) -> tuple[list[Task], dict]:
    """Select the exact governed 110-form synthetic sample in deterministic order."""
    if (seed, pool_n, type_quota, pass_quota) != (REVIEW_SEED, POOL_N, TYPE_QUOTA, PASS_QUOTA):
        raise ValueError("oracle-review sampling constants are fixed; non-governed samples are forbidden")
    pool = make_tasks(seed, pool_n, False, DOMAIN)
    if len(pool) != pool_n:
        raise ValueError("pool construction returned the wrong number of tasks")
    if len({t.task_id for t in pool}) != len(pool):
        raise ValueError("generated pool contains duplicate task_id values")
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
    boundaries = _boundary_tasks()
    if {t.task_id for t in selected} & {t.task_id for t in boundaries}:
        raise ValueError("generated and boundary task_id namespaces overlap")
    selected.extend(boundaries)
    if len(selected) != TOTAL_N or len({t.task_id for t in selected}) != TOTAL_N:
        raise ValueError("selected sample count or task_id uniqueness violated")
    _checker_rows_match(selected)
    metadata = {
        "status": "pre-practitioner instrument construction only; not a frozen sample and not evidence",
        "packet_family": PACKET_FAMILY,
        "seed": seed,
        "seed_selection": {"text": SEED_SELECTION_TEXT, "rule": SEED_SELECTION_RULE},
        "pool_n": pool_n,
        "domain": DOMAIN,
        "generation_render": False,
        "generation": "make_tasks(REVIEW_SEED, 2000, False, 'v2') with corrected verify() and distinct injection",
        "type_quota": type_quota,
        "pass_quota": pass_quota,
        "boundary_quota": len(boundaries),
        "total_n": len(selected),
        "counts": {"generated_type_rows": len(TYPES) * type_quota, "generated_pass_rows": pass_quota,
                   "boundary_rows": len(boundaries), "total_rows": len(selected)},
        "exclusions": {
            "type_rows": "for each type, forms already consumed by an earlier type quota are skipped",
            "pass_rows": "forms already consumed by any type quota are skipped",
            "boundary_rows": "fixed synthetic boundary forms are outside both generated quotas",
        },
        "selection": "outer loop over ViolationType declaration order; first unselected forms containing each type; then first unselected PASS forms; then ten fixed boundary forms; presentation order is a seed deterministic shuffle",
        "violation_type_order": list(TYPE_NAMES),
        "selected_task_ids_by_type": per_type,
        "boundary_task_ids": [t.task_id for t in boundaries],
        "pass_task_ids": [t.task_id for t in passes],
        "blinding": "presentation-blinded honor system only; public deterministic artifacts permit unblinding",
        "minutes_policy": "minutes are required for every row in this pre-practitioner instrument; blank minutes are invalid",
        "source_sha256": {
            "verify_py": _module_sha256(verify_module),
            "generate_py": _module_sha256(generate_module),
            "schema_py": _module_sha256(schema_module),
            "oracle_review_packet_py": _module_sha256(sys.modules[__name__]),
            "oracle_review_custody_py": _module_sha256(sys.modules["habeas_model.oracle_review_custody"]),
            "i9_image_py": _module_sha256(i9_image_module),
            "i9_common_py": _module_sha256(i9_common_module),
            "i9_layout_py": _module_sha256(i9_layout_module),
        },
    }
    return selected, metadata


def _write_csv_bytes(header: tuple[str, ...], rows: Sequence[Mapping[str, object]]) -> bytes:
    buf = io.StringIO(newline="")
    writer = csv.DictWriter(buf, fieldnames=header, lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    return buf.getvalue().encode("utf-8")


def _render_page(task: Task) -> bytes:
    """Reviewer page bytes: exactly the governed I-9-layout renderer."""
    return render_i9_page(task)


def _canonical_tasks_bytes(tasks: list[Task]) -> tuple[bytes, list[dict[str, object]]]:
    lines = []
    rows = []
    for index, task in enumerate(tasks):
        line = task_dump_legacy_json(task)
        if "\n" in line or "\r" in line or not line:
            raise ValueError("task serialization is not one canonical JSON line")
        if task_dump_legacy_json(Task.model_validate_json(line)) != line:
            raise ValueError("task serialization does not round-trip byte-exactly")
        lines.append(line)
        rows.append({"selection_index": index, "task_id": task.task_id, "sha256": sha256_bytes((line + "\n").encode("utf-8"))})
    return ("\n".join(lines) + "\n").encode("utf-8"), rows


def write_sample(out: str | os.PathLike[str], seed: int = REVIEW_SEED,
                 type_quota: int = TYPE_QUOTA, pass_quota: int = PASS_QUOTA) -> dict:
    """Write the write-once reviewer/internal packet under an empty directory."""
    root = reject_symlink_components(out, "oracle-review output directory")
    if root.exists() and (root.is_symlink() or not root.is_dir()):
        raise ValueError(f"output path is not a non-symlinked directory: {root}")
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
    if len(set(ids.values())) != TOTAL_N:
        raise ValueError("review ID construction is not unique")

    written: dict[str, bytes] = {}

    def emit(relative: str, data: bytes) -> None:
        write_once(root / relative, data)
        written[relative] = data

    with ThreadPoolExecutor(max_workers=8) as pool:
        pngs = list(pool.map(_render_page, shuffled))
    page_rows = []
    linkage_rows = []
    for task, png in zip(shuffled, pngs, strict=True):
        rid = ids[id(task)]
        filename = f"{rid}.png"
        emit(f"reviewer/pages/{filename}", png)
        page_sha = sha256_bytes(png)
        page_rows.append({"review_id": rid, "page_file": f"pages/{filename}", "page_sha256": page_sha})
        counts = _counts(task.expected)
        row: dict[str, object] = {"review_id": rid, "task_id": task.task_id, "form_sha256": task.signature,
               "source": "boundary" if task.task_id.startswith("boundary-") else "generated",
               "oracle_verdict": task.expected.verdict}
        row.update({f"{t}_oracle_count": counts[t] for t in TYPE_NAMES})
        linkage_rows.append(row)
    blank_rows = [{"review_id": ids[id(task)]} for task in shuffled]
    sheet_bytes = _write_csv_bytes(SHEET_HEADER, blank_rows)
    linkage_bytes = _write_csv_bytes(LINKAGE_HEADER, linkage_rows)
    tasks_bytes, task_rows = _canonical_tasks_bytes(selected)
    platform_info = {"python": platform.python_version(), "platform": platform.platform(),
                     "pillow": importlib_metadata.version("pillow")}
    pages_doc = {"schema": "habeas.oracle-review-pages/v2", "packet_family": PACKET_FAMILY, "row_count": len(page_rows),
                 "ordering": "review_id ascending in presentation order R0001..R0110",
                 "renderer": "habeas_model.i9_image.render(task)",
                 "platform": platform_info, "rows": page_rows}
    input_manifest = {"schema": "habeas.oracle-review-input/v2", "packet_family": PACKET_FAMILY,
                      "sample_tasks_jsonl": {"path": "internal/sample.tasks.jsonl", "rows": len(task_rows),
                                             "sha256": sha256_bytes(tasks_bytes)},
                      "task_row_sha256": task_rows,
                      "selection_counts": metadata["counts"], "exclusions": metadata["exclusions"],
                      "seed_selection": metadata["seed_selection"], "source_sha256": metadata["source_sha256"]}
    metadata["blank_sheet_sha256"] = sha256_bytes(sheet_bytes)
    metadata["platform"] = platform_info
    metadata["reviewer_files"] = ["README.txt", "pages.json", "pages/", "review-sheet.blank.csv"]
    metadata["internal_files"] = ["input-manifest.json", "oracle-linkage.csv", "packet-manifest.json", "sample.tasks.jsonl", "sampling-metadata.json"]
    emit("reviewer/review-sheet.blank.csv", sheet_bytes)
    emit("reviewer/pages.json", canonical_json_bytes(pages_doc))
    emit("internal/oracle-linkage.csv", linkage_bytes)
    emit("internal/sample.tasks.jsonl", tasks_bytes)
    emit("internal/input-manifest.json", canonical_json_bytes(input_manifest))
    emit("internal/sampling-metadata.json", canonical_json_bytes(metadata))
    emit("reviewer/README.txt", (
        b"Synthetic I-9 practitioner-review packet. Fill only review-sheet.blank.csv. "
        b"For each row choose verdict PASS or FLAG, enter nonnegative integer counts for every violation-type column, "
        b"and use technical, substantive, or uncertain as the class only where that type count is positive. "
        b"Leave class cells blank for zero counts. Enter total minutes for the row. Do not add columns or identifiers.\n"
    ))
    packet_manifest = {"schema": "habeas.oracle-review-packet-manifest/v2", "packet_family": PACKET_FAMILY,
                       "ordering": "POSIX relative path ascending",
                       "self_hash": "omitted because a manifest cannot hash its own final bytes",
                       "files": [{"path": rel, "bytes": len(data), "sha256": sha256_bytes(data)}
                                  for rel, data in sorted(written.items())]}
    emit("internal/packet-manifest.json", canonical_json_bytes(packet_manifest))
    metadata["packet_manifest_sha256"] = sha256_bytes(written["internal/packet-manifest.json"])
    return metadata


def verify_packet(root: str | os.PathLike[str]) -> dict[str, object]:
    """Regenerate the governed packet and require exact relative paths and bytes."""
    actual = snapshot_tree(root, "oracle-review packet")
    with tempfile.TemporaryDirectory(prefix="habeas-oracle-review-") as tmp:
        # macOS returns system temporary directories through the symlinked
        # `/var` alias. Canonicalize only this process-created directory before
        # applying the strict no-symlink-parent custody check; caller-supplied
        # packet/input paths are still rejected exactly as supplied.
        expected_root = Path(os.path.realpath(tmp)) / "packet"
        metadata = write_sample(expected_root)
        expected = snapshot_tree(expected_root, "regenerated oracle-review packet")
    compare_tree_bytes(expected, actual, "oracle-review packet")
    return {"status": "verified deterministic regeneration; input custody only, not reviewer evidence",
            "files": len(actual), "rows": metadata["total_n"],
            "packet_manifest_sha256": metadata["packet_manifest_sha256"]}
