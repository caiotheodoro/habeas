#!/usr/bin/env python3
"""Build a local Hugging Face-style export of habeas' synthetic I-9 tasks.

The exporter is CPU-only and calls no network.  It packages only rows derived
from this repository's synthetic generators and committed I9-IMG task records.
It deliberately has no upload mode.

The default shard format is Parquet when ``pyarrow`` is already installed.
``--format jsonl`` is a deterministic local inspection fallback (base64 page
bytes), not the preferred Hub package.  Either way, ``export-manifest.json``
binds every input and output shard by sha256.

Refusals are part of the contract: absent or byte-mismatched regenerated data,
an I9-IMG page that does not re-render to its committed manifest, unavailable
Parquet support for the default format, or a forbidden FUNSD/LayoutLM-derived
input or row stops the export before a package is written.
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
import re
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

REPO = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(REPO / "forge/src"), str(REPO / "model/src")]

from habeas_forge.contamination import structural_signature  # noqa: E402
from habeas_forge.generate import render_form  # noqa: E402
from habeas_forge.schema import Task  # noqa: E402
from habeas_forge.verify import verify  # noqa: E402

from habeas_model import leakage  # noqa: E402
from habeas_model.dataset_builder import _render_rng, _user_content  # noqa: E402
from habeas_model.i9_common import render as render_i9_page  # noqa: E402

FORBIDDEN_MARKERS = ("funsd", "layoutlm")
EXPORT_SCHEMA_VERSION = 1


class ExportRefusal(RuntimeError):
    """The export is not evidence-clean enough to package."""


@dataclass(frozen=True)
class SplitSpec:
    name: str
    source: Path
    domain: str
    layout: str


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def canonical_json(value: Any) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"), ensure_ascii=False)


def load_tasks(path: Path) -> list[Task]:
    try:
        with path.open() as f:
            return [Task.model_validate_json(line) for line in f if line.strip()]
    except FileNotFoundError as exc:
        raise ExportRefusal(f"required input is absent: {path}") from exc


def refuse_forbidden_text(text: str, where: str) -> None:
    lowered = text.lower()
    for marker in FORBIDDEN_MARKERS:
        if marker in lowered:
            raise ExportRefusal(f"forbidden {marker}-derived marker appears in {where}")


def validate_data_manifest(root: Path, required: list[Path]) -> dict[str, str]:
    """Bind regenerated inputs to the committed data manifest.

    This is the exporter's local precondition. It is deliberately not a rerun
    of the benchmark: the bytes being packaged must exactly be the bytes named
    by results/data-manifest.json before any export is written.
    """
    manifest_path = root / "results/data-manifest.json"
    try:
        manifest = json.loads(manifest_path.read_text())
    except FileNotFoundError as exc:
        raise ExportRefusal("results/data-manifest.json is absent") from exc
    committed = manifest.get("files", {})
    out: dict[str, str] = {}
    for path in required:
        rel = path.relative_to(root / "forge/data").as_posix()
        want = committed.get(rel, {}).get("sha256")
        if want is None:
            raise ExportRefusal(f"results/data-manifest.json has no entry for {rel}")
        if not path.exists():
            raise ExportRefusal(f"{path} is absent; regenerate the committed inputs with make data")
        got = sha256_file(path)
        if got != want:
            raise ExportRefusal(f"{path} sha256 differs from results/data-manifest.json")
        out[f"forge/data/{rel}"] = got
    return out


def validate_i9_pages(tasks: list[Task], pages_manifest: Path) -> dict[str, str]:
    try:
        recorded = json.loads(pages_manifest.read_text())["pages"]
    except (FileNotFoundError, KeyError, json.JSONDecodeError) as exc:
        raise ExportRefusal(f"cannot read committed I9-IMG page manifest {pages_manifest}") from exc
    for task in tasks:
        got = sha256_bytes(render_i9_page(task))
        want = recorded.get(task.task_id)
        if want is None:
            raise ExportRefusal(f"{pages_manifest} has no page hash for {task.task_id}")
        if got != want:
            raise ExportRefusal(f"{task.task_id} does not re-render to its committed I9-IMG page hash")
    return {"task_pages_verified": len(tasks)}


def row_for_task(task: Task, split: str, domain: str, png: bytes) -> dict[str, Any]:
    row = {
        "split": split,
        "task_id": task.task_id,
        "seed": task.seed,
        "domain": domain,
        "structural_template": structural_signature(task.form),
        "form": task.form.model_dump_json(),
        "user_turn": _user_content(task, ""),
        "expected_legacy": task.expected.model_dump_json(),
        "expected_corrected": verify(task.form).model_dump_json(),
        "page": png,
        "page_sha256": sha256_bytes(png),
    }
    for key in ("split", "task_id", "domain", "structural_template", "form", "user_turn", "expected_legacy", "expected_corrected"):
        refuse_forbidden_text(str(row[key]), f"row {task.task_id} field {key}")
    return row


def rows_for_spec(spec: SplitSpec, tasks: list[Task]) -> list[dict[str, Any]]:
    rows = []
    for task in tasks:
        if spec.layout == "i9-v2":
            png = render_i9_page(task)
        elif spec.layout == "text-form":
            png = render_form(task.form, ocr_noise_level=task.ocr_noise_level, rng=_render_rng(task))
        else:
            raise ExportRefusal(f"unknown layout {spec.layout!r}")
        rows.append(row_for_task(task, spec.name, spec.domain, png))
    return rows


def discover_i9_spec(root: Path, seed: int) -> SplitSpec | None:
    directory = root / "results/i9-image"
    matches = sorted(directory.glob(f"v2-seed{seed}-n*.tasks.jsonl"))
    if not matches:
        return None
    if len(matches) != 1:
        raise ExportRefusal(f"ambiguous seed {seed} I9-IMG task files: {[m.name for m in matches]}")
    return SplitSpec(f"i9img_seed{seed}", matches[0], "i9-layout-v2", "i9-v2")


def build_specs(root: Path, only_splits: set[str] | None = None) -> list[tuple[SplitSpec, list[Task]]]:
    data = root / "forge/data"
    golden_path = data / "golden.jsonl"
    train_path = data / "train.jsonl"
    r0_path = data / "r0-seed2777.jsonl"
    wanted = only_splits or {"golden", "g_disjoint", "g_m5", "r0", "i9img_seed1009"}
    known = {"golden", "g_disjoint", "g_m5", "r0", "i9img_seed1009", "i9img_seed4409"}
    if not wanted <= known:
        raise ExportRefusal(f"unknown split(s): {sorted(wanted - known)}")

    required_data = []
    if wanted & {"golden", "g_disjoint", "g_m5"}:
        required_data.append(golden_path)
    if "g_disjoint" in wanted:
        required_data.append(train_path)
    if "r0" in wanted:
        required_data.append(r0_path)
    if required_data:
        validate_data_manifest(root, required_data)

    specs = []
    golden: list[Task] | None = None
    if wanted & {"golden", "g_disjoint", "g_m5"}:
        golden = load_tasks(golden_path)
    if "golden" in wanted:
        specs.append((SplitSpec("golden", golden_path, "fixed", "text-form"), golden or []))
    if "g_disjoint" in wanted:
        train = load_tasks(train_path)
        train_templates = {structural_signature(t.form) for t in train}
        disjoint = [t for t in (golden or []) if structural_signature(t.form) not in train_templates]
        specs.append((SplitSpec("g_disjoint", golden_path, "fixed", "text-form"), disjoint))
    if "g_m5" in wanted:
        specs.append((SplitSpec("g_m5", golden_path, "fixed", "text-form"), leakage.mutate_label_preserving(golden or [])))
    if "r0" in wanted:
        specs.append((SplitSpec("r0", r0_path, "randomized", "text-form"), load_tasks(r0_path)))

    def add_i9(seed: int, required: bool) -> None:
        spec = discover_i9_spec(root, seed)
        if spec is None:
            if required:
                raise ExportRefusal(f"the seed {seed} I9-IMG committed task file is absent")
            return
        tasks = load_tasks(spec.source)
        pages = spec.source.with_name(spec.source.name.replace(".tasks.jsonl", ".pages.json"))
        validate_i9_pages(tasks, pages)
        specs.append((spec, tasks))

    if "i9img_seed1009" in wanted:
        add_i9(1009, required=True)
    if "i9img_seed4409" in wanted or (only_splits is None and discover_i9_spec(root, 4409) is not None):
        add_i9(4409, required="i9img_seed4409" in wanted)
    return specs


def pyarrow_schema():
    try:
        import pyarrow as pa
    except ImportError as exc:
        raise ExportRefusal("pyarrow is not installed; use the locked `export` extra or choose --format jsonl") from exc
    return pa, pa.schema([
        ("split", pa.string()), ("task_id", pa.string()), ("seed", pa.int64()),
        ("domain", pa.string()), ("structural_template", pa.string()),
        ("form", pa.string()), ("user_turn", pa.string()),
        ("expected_legacy", pa.string()), ("expected_corrected", pa.string()),
        ("page", pa.binary()), ("page_sha256", pa.string()),
    ])


def write_shards(rows: list[dict[str, Any]], split: str, out_dir: Path, fmt: str, rows_per_shard: int) -> list[dict[str, Any]]:
    if not rows:
        raise ExportRefusal(f"split {split} has no rows")
    count = (len(rows) + rows_per_shard - 1) // rows_per_shard
    written = []
    out_dir.mkdir(parents=True, exist_ok=True)
    for index in range(count):
        part = rows[index * rows_per_shard:(index + 1) * rows_per_shard]
        stem = f"{split}-{index:05d}-of-{count:05d}"
        if fmt == "parquet":
            pa, schema = pyarrow_schema()
            import pyarrow.parquet as pq
            path = out_dir / f"{stem}.parquet"
            columns = {name: [row[name] for row in part] for name in schema.names}
            table = pa.Table.from_pydict(columns, schema=schema)
            pq.write_table(table, path, compression="NONE")
        elif fmt == "jsonl":
            path = out_dir / f"{stem}.jsonl"
            with path.open("w", encoding="utf-8", newline="\n") as f:
                for row in part:
                    encoded = dict(row)
                    encoded["page_b64"] = base64.b64encode(encoded.pop("page")).decode("ascii")
                    f.write(canonical_json(encoded) + "\n")
        else:
            raise ExportRefusal(f"unknown shard format {fmt!r}")
        digest = sha256_file(path)
        written.append({"file": path.name, "rows": len(part), "sha256": digest,
                        "first_task_id": part[0]["task_id"], "last_task_id": part[-1]["task_id"]})
    return written


def prepare_output_dir(out_dir: Path) -> None:
    """Reuse only files this exporter names; never delete unrelated output."""
    if not out_dir.exists():
        return
    shard_name = re.compile(r"^(?:golden|g_disjoint|g_m5|r0|i9img_seed\d+)-\d{5}-of-\d{5}\.(?:parquet|jsonl)$")
    reusable = {"export-manifest.json", "README.md"}
    existing = [p for p in out_dir.iterdir() if p.is_file()]
    unexpected = [p.name for p in existing if p.name not in reusable and not shard_name.fullmatch(p.name)]
    if unexpected:
        raise ExportRefusal(f"output directory contains non-export file(s): {sorted(unexpected)}")
    for old in existing:
        old.unlink()


def build_export(root: Path, out_dir: Path, fmt: str = "parquet", rows_per_shard: int = 256,
                 only_splits: set[str] | None = None) -> dict[str, Any]:
    if fmt not in {"parquet", "jsonl"}:
        raise ExportRefusal("format must be parquet or jsonl")
    if rows_per_shard <= 0:
        raise ExportRefusal("rows-per-shard must be positive")
    for p in (out_dir,):
        refuse_forbidden_text(str(p), "output path")
    specs = build_specs(root, only_splits)
    prepare_output_dir(out_dir)
    manifest: dict[str, Any] = {
        "schema_version": EXPORT_SCHEMA_VERSION,
        "format": fmt,
        "network": "not used",
        "upload": "not performed; owner action only",
        "forbidden_content_policy": "no FUNSD-derived rows and no LayoutLM predictions; markers are refusals, not filters",
        "columns": ["split", "task_id", "seed", "domain", "structural_template", "form", "user_turn",
                    "expected_legacy", "expected_corrected", "page", "page_sha256"],
        "splits": {},
        "shard_count": 0,
        "row_count": 0,
    }
    for spec, tasks in specs:
        rows = rows_for_spec(spec, tasks)
        shards = write_shards(rows, spec.name, out_dir, fmt, rows_per_shard)
        manifest["splits"][spec.name] = {
            "source": spec.source.relative_to(root).as_posix(),
            "source_sha256": sha256_file(spec.source),
            "domain": spec.domain,
            "layout": spec.layout,
            "rows": len(rows),
            "shards": shards,
        }
        manifest["shard_count"] += len(shards)
        manifest["row_count"] += len(rows)
    card = root / "docs/hf/dataset-card.md"
    if card.exists() and fmt == "parquet":
        (out_dir / "README.md").write_text(card.read_text(), encoding="utf-8")
    manifest_path = out_dir / "export-manifest.json"
    manifest_path.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    return manifest


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=REPO)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--format", choices=["parquet", "jsonl"], default="parquet")
    parser.add_argument("--rows-per-shard", type=int, default=256)
    parser.add_argument("--split", action="append", choices=["golden", "g_disjoint", "g_m5", "r0", "i9img_seed1009", "i9img_seed4409"],
                        help="restrict the export; repeatable. Default is every available required split.")
    args = parser.parse_args(argv)
    try:
        manifest = build_export(args.root.resolve(), args.out.resolve(), args.format, args.rows_per_shard,
                            set(args.split) if args.split else None)
    except ExportRefusal as exc:
        print(f"export refused: {exc}", file=sys.stderr)
        return 2
    print(json.dumps({"out": str(args.out), "splits": sorted(manifest["splits"]),
                      "rows": manifest["row_count"], "shards": manifest["shard_count"]}, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
