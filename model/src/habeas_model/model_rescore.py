"""Prefreeze model-prediction rescore scaffolding.

This module calls no model. It contains the deterministic pieces later used by
the registered replay: adapter provenance hashing, exact raw-completion
reparsing, corrected-label scoring, coverage validation, and deterministic
model-set writing. Until ``model_protocol.require_frozen_protocol()`` stops
raising, the CLI ``run`` path refuses to produce a rescore artifact.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

import click
from habeas_forge.contamination import structural_signature
from habeas_forge.schema import Task, Verdict, task_dump_legacy_json
from habeas_forge.score import SCORERS
from habeas_forge.verify import verify

from . import leakage, model_protocol
from .schema import to_forge_verdict_with_diagnostics

ADAPTER_SCHEMA_VERSION = "habeas.model-adapter-manifest/v1"
ADAPTER_SCAN_SCHEMA_VERSION = "habeas.model-adapters-scan/v1"
SET_MANIFEST_SCHEMA_VERSION = "habeas.model-set-manifest/v1"
ADAPTER_PROVENANCE = {"documented", "reconstructed", "unknown"}


class CoverageError(ValueError):
    """A prediction file does not cover its task set exactly once."""


class ProtocolNotFrozenError(RuntimeError):
    """Measurement-like replay was requested before the protocol freeze."""


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_file(path: str | Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def json_text(obj: dict[str, Any]) -> str:
    return json.dumps(obj, indent=2, sort_keys=True) + "\n"


def write_json(path: str | Path, obj: dict[str, Any]) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json_text(obj), encoding="utf-8")


def check_json(obj: dict[str, Any], path: str | Path, *, exclude_top_level: tuple[str, ...] = ("effort",)) -> None:
    """Byte-check a deterministic JSON artifact, ignoring volatile top-level keys."""
    def scrub(row: dict[str, Any]) -> dict[str, Any]:
        return {k: v for k, v in row.items() if k not in exclude_top_level}

    path = Path(path)
    if not path.is_file():
        raise ValueError(f"check artifact does not exist: {path}")
    try:
        stored = json.loads(path.read_text(encoding="utf-8"))
    except Exception as exc:
        raise ValueError(f"check artifact is not JSON: {path}") from exc
    if not isinstance(stored, dict):
        raise ValueError(f"check artifact is not a JSON object: {path}")
    if json_text(scrub(obj)) != json_text(scrub(stored)):
        raise ValueError(f"check artifact differs: {path}")


def adapter_lost_status(entry: str) -> dict[str, str]:
    """Closed status shape for a future owner-documented lost-adapter decision.

    The entry string is required so this function cannot invent the owner
    decision, date, or provenance that the status depends on.
    """
    if not entry:
        raise ValueError("adapter-lost status requires the dated owner decision entry")
    return {"status": "adapter lost", "entry": entry}


def check_adapter_lost_status(obj: dict[str, Any], path: str | Path) -> None:
    if obj.get("status") != "adapter lost" or not obj.get("entry"):
        raise ValueError("not a closed adapter-lost status object")
    check_json(obj, path)


def _file_tree(root: Path) -> dict[str, dict[str, Any]]:
    files: dict[str, dict[str, Any]] = {}
    for path in sorted(p for p in root.rglob("*") if p.is_file()):
        rel = path.relative_to(root).as_posix()
        files[rel] = {"sha256": sha256_file(path), "bytes": path.stat().st_size}
    return files


def _tree_digest(files: dict[str, dict[str, Any]]) -> str:
    compact = json.dumps(files, sort_keys=True, separators=(",", ":")).encode()
    return sha256_bytes(compact)


def _read_adapter_config(path: Path) -> tuple[dict[str, Any] | None, str | None]:
    if not path.is_file():
        return None, None
    try:
        config = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return None, sha256_file(path)
    keys = ("base_model_name_or_path", "r", "lora_alpha", "target_modules")
    return {k: config.get(k) for k in keys if k in config}, sha256_file(path)


def _trainer_state_summary(path: Path) -> dict[str, Any] | None:
    if not path.is_file():
        return None
    try:
        state = json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {"parse_error": True}
    history = state.get("log_history") if isinstance(state, dict) else None
    last_loss = None
    if isinstance(history, list):
        for row in reversed(history):
            if isinstance(row, dict) and "loss" in row:
                last_loss = row["loss"]
                break
    return {"global_step": state.get("global_step") if isinstance(state, dict) else None,
            "last_loss": last_loss,
            "sha256": sha256_file(path)}


def adapter_record(path: str | Path, *, name: str | None = None,
                   provenance_status: str = "unknown") -> dict[str, Any]:
    """Hash one adapter directory's bytes without loading weights into a model."""
    root = Path(path)
    if provenance_status not in ADAPTER_PROVENANCE:
        raise ValueError(f"provenance_status must be one of {sorted(ADAPTER_PROVENANCE)}")
    if not root.is_dir():
        raise FileNotFoundError(f"adapter directory does not exist: {root}")
    files = _file_tree(root)
    config_summary, config_hash = _read_adapter_config(root / "adapter_config.json")
    weights = root / "adapter_model.safetensors"
    required_missing = [p for p in ("adapter_model.safetensors", "adapter_config.json") if p not in files]
    return {
        "schema_version": ADAPTER_SCHEMA_VERSION,
        "name": name or root.name,
        "path": str(root),
        "provenance_status": provenance_status,
        "complete": not required_missing,
        "required_missing": required_missing,
        "directory_manifest_sha256": _tree_digest(files),
        "adapter_model_safetensors_sha256": sha256_file(weights) if weights.is_file() else None,
        "adapter_config_sha256": config_hash,
        "adapter_config": config_summary,
        "trainer_state": _trainer_state_summary(root / "trainer_state.json"),
        "files": files,
    }


def validate_adapter_record(record: dict[str, Any]) -> None:
    """Fail closed unless an adapter record has the closed provenance shape."""
    if record.get("schema_version") != ADAPTER_SCHEMA_VERSION:
        raise ValueError("adapter record schema_version is absent or unknown")
    if record.get("provenance_status") not in ADAPTER_PROVENANCE:
        raise ValueError("adapter provenance_status is absent or unknown")
    for key in ("name", "directory_manifest_sha256", "complete", "required_missing", "files"):
        if key not in record:
            raise ValueError(f"adapter record missing {key}")
    for key in ("directory_manifest_sha256", "adapter_model_safetensors_sha256", "adapter_config_sha256"):
        value = record.get(key)
        if value is not None and not model_protocol.is_sha256(value):
            raise ValueError(f"adapter record field {key} is not a sha256")
    if record["complete"] and not model_protocol.is_sha256(record.get("adapter_model_safetensors_sha256")):
        raise ValueError("complete adapter record lacks adapter_model.safetensors sha256")


def scan_adapters(checkpoints: str | Path) -> dict[str, Any]:
    """Hash immediate child directories under checkpoints; never untar or infer."""
    root = Path(checkpoints)
    if not root.is_dir():
        return {"schema_version": ADAPTER_SCAN_SCHEMA_VERSION,
                "status": "checkpoints_absent",
                "note": "no local adapter directories were supplied to this scan; absence here is not a lost-adapter decision",
                "adapters": {}, "archives": {}}
    adapters = {}
    for child in sorted(p for p in root.iterdir() if p.is_dir()):
        rec = adapter_record(child, name=child.name)
        validate_adapter_record(rec)
        adapters[child.name] = rec
    archives = {}
    for child in sorted(p for p in root.iterdir() if p.is_file() and
                        (p.name.endswith(".tar") or p.name.endswith(".tar.gz") or p.name.endswith(".tgz"))):
        archives[child.name] = {"archive_sha256": sha256_file(child), "bytes": child.stat().st_size,
                                "status": "opaque_archive_not_an_adapter_hash",
                                "note": "never untarred or inferred by this scan; only unpacked adapter file hashes can register an adapter"}
    return {"schema_version": ADAPTER_SCAN_SCHEMA_VERSION,
            "status": "scanned" if adapters else "no_adapter_directories",
            "note": "hashes of local directories only; provenance remains unknown unless an independent record documents it",
            "adapters": adapters,
            "archives": archives}


def load_tasks_jsonl(path: str | Path) -> list[Task]:
    out = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            if line.strip():
                out.append(Task.model_validate_json(line))
    return out


def write_tasks_jsonl(path: str | Path, tasks: list[Task]) -> None:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        for task in tasks:
            f.write(task_dump_legacy_json(task) + "\n")


def eval_sets(data_dir: str | Path) -> tuple[dict[str, list[Task]], list[Task]]:
    """Load the registered model-eval inputs and derive the two golden subsets."""
    data = Path(data_dir)
    golden = load_tasks_jsonl(data / "golden.jsonl")
    train = load_tasks_jsonl(data / "train.jsonl")
    r0 = load_tasks_jsonl(data / "r0-seed2777.jsonl")
    seen = {structural_signature(t.form) for t in train}
    return {
        "golden": golden,
        "g_disjoint": [t for t in golden if structural_signature(t.form) not in seen],
        "g_m5": leakage.mutate_label_preserving(golden),
        "r0": r0,
    }, train


def write_eval_sets(data_dir: str | Path, out_dir: str | Path) -> dict[str, Any]:
    """Deterministically write the four eval sets and their sha256 manifest."""
    sets, _train = eval_sets(data_dir)
    out = Path(out_dir)
    files: dict[str, dict[str, Any]] = {}
    definitions = {
        "golden": "golden tasks exactly as loaded, normalized through the legacy task serializer",
        "g_disjoint": "golden tasks whose structural template is absent from train",
        "g_m5": "golden under the registered label-preserving mutation; labels recomputed by verify()",
        "r0": "randomized-domain R0 tasks exactly as loaded, normalized through the legacy task serializer",
    }
    for name in ("golden", "g_disjoint", "g_m5", "r0"):
        path = out / f"{name}.jsonl"
        write_tasks_jsonl(path, sets[name])
        files[name] = {"path": path.name, "sha256": sha256_file(path), "n_tasks": len(sets[name]),
                       "definition": definitions[name]}
    data = Path(data_dir)
    sources = {name: sha256_file(data / name)
               for name in ("golden.jsonl", "train.jsonl", "r0-seed2777.jsonl")}
    manifest = {"schema_version": SET_MANIFEST_SCHEMA_VERSION,
                "status": "deterministic eval-set writing scaffold; not a model outcome",
                "sources": sources,
                "mutation": {"seed": leakage.MUTATION_SEED,
                             "note": "g_m5 image_form_sha256 is stale by design because the form text changed"},
                "sets": files}
    write_json(out / "manifest.json", manifest)
    return manifest


def model_arm(path: str | Path) -> dict[str, Verdict | None]:
    """Reparse exact raw completions by task id; never trust stored verdicts."""
    out: dict[str, Verdict | None] = {}
    with open(path, encoding="utf-8") as f:
        for line_number, line in enumerate(f, start=1):
            if not line.strip():
                continue
            record = json.loads(line)
            task_id = record.get("task_id")
            if not isinstance(task_id, str) or not task_id:
                raise ValueError(f"{path}:{line_number}: missing task_id")
            if task_id in out:
                raise ValueError(f"{path}:{line_number}: duplicate task_id {task_id}")
            raw = record.get("raw_completion", record.get("raw"))
            parsed = None
            if isinstance(raw, str):
                parsed, _diagnostics = to_forge_verdict_with_diagnostics(raw)
            out[task_id] = parsed
    return out


def template_groups(tasks: list[Task]) -> list[str]:
    """Structural template cluster for each task, in task order."""
    return [structural_signature(t.form) for t in tasks]


def validate_exact_coverage(tasks: list[Task], predictions: dict[str, Any]) -> None:
    expected = [t.task_id for t in tasks]
    missing = [task_id for task_id in expected if task_id not in predictions]
    extra = sorted(task_id for task_id in predictions if task_id not in set(expected))
    duplicate_inputs = len(expected) - len(set(expected))
    if missing or extra or duplicate_inputs:
        parts = []
        if missing:
            parts.append(f"missing={len(missing)} first={missing[:3]}")
        if extra:
            parts.append(f"extra={len(extra)} first={extra[:3]}")
        if duplicate_inputs:
            parts.append(f"duplicate_task_ids_in_set={duplicate_inputs}")
        raise CoverageError("prediction coverage is not exact: " + "; ".join(parts))


def score_rows(tasks: list[Task], predicted: dict[str, Verdict | None],
               labels: str) -> dict[str, list[dict[str, float]]]:
    """Score rows under corrected oracle labels or stored legacy labels."""
    if labels not in {"corrected", "legacy"}:
        raise ValueError("labels must be 'corrected' or 'legacy'")
    validate_exact_coverage(tasks, predicted)
    rows = {name: [] for name in SCORERS}
    for task in tasks:
        expected = verify(task.form) if labels == "corrected" else task.expected
        for name, scorer in SCORERS.items():
            rows[name].append(scorer(expected, predicted[task.task_id]))
    return rows


def validate_meta_against_protocol(meta: dict[str, Any]) -> None:
    """Check record provenance against the frozen protocol, failing closed prefreeze."""
    try:
        model_protocol.require_frozen_protocol()
    except RuntimeError as exc:
        raise ProtocolNotFrozenError(str(exc)) from exc
    base = meta.get("base_model") or {}
    if base.get("name") != model_protocol.BASE_MODEL or base.get("revision") != model_protocol.BASE_REVISION:
        raise ValueError("record base model does not match the registered protocol")
    prompt = meta.get("prompt") or {}
    set_name = meta.get("set_name")
    prompt_name = meta.get("prompt_name")
    if prompt_name not in model_protocol.PROMPTS or prompt.get("sha256") != model_protocol.PROMPTS.get(prompt_name):
        raise ValueError("record prompt hash does not match the registered protocol")
    adapter = meta.get("adapter") or {}
    adapter_name = meta.get("adapter_name")
    if adapter_name not in model_protocol.ADAPTERS:
        raise ValueError("record adapter is not registered")
    if adapter.get("adapter_model_safetensors_sha256") != model_protocol.ADAPTERS.get(adapter_name):
        raise ValueError("record adapter hash does not match the registered protocol")
    if set_name not in model_protocol.SETS:
        raise ValueError("record set is not registered")
    if meta.get("seed") != model_protocol.TORCH_SEED:
        raise ValueError("record seed does not match the registered protocol")
    decoding = meta.get("decoding") or {}
    if decoding.get("max_new_tokens") != model_protocol.MAX_NEW_TOKENS:
        raise ValueError("record max_new_tokens does not match the registered protocol")


def require_frozen_before_run() -> None:
    try:
        model_protocol.require_frozen_protocol()
    except RuntimeError as exc:
        raise ProtocolNotFrozenError(str(exc)) from exc


@click.group()
def main() -> None:
    """Model provenance/rescore utilities."""


@main.command("adapters")
@click.option("--checkpoints", required=True, help="Directory containing unpacked adapter subdirectories")
@click.option("--out", required=True, help="Output adapters.json path")
def adapters_command(checkpoints: str, out: str) -> None:
    """Hash local adapter directories; archives are never untarred or invented."""
    result = scan_adapters(checkpoints)
    write_json(out, result)
    click.echo(json.dumps({"status": result["status"], "n_adapters": len(result["adapters"])}))


@main.command("sets")
@click.option("--data-dir", default="../forge/data", show_default=True,
              help="Directory containing golden.jsonl, train.jsonl and r0-seed2777.jsonl")
@click.option("--out-dir", required=True, help="Output directory for deterministic eval sets")
def sets_command(data_dir: str, out_dir: str) -> None:
    manifest = write_eval_sets(data_dir, out_dir)
    click.echo(json.dumps({"status": "written", "sets": {k: v["sha256"] for k, v in manifest["sets"].items()}}, sort_keys=True))


@main.command("run")
@click.option("--data", "data_dir", default="../forge/data", show_default=True)
@click.option("--results", default="../results/model", show_default=True)
@click.option("--check", "check_path", default=None)
def run_command(data_dir: str, results: str, check_path: str | None) -> None:
    """Future registered replay entry point; prefreeze it must fail closed."""
    del data_dir, results, check_path
    try:
        require_frozen_before_run()
    except ProtocolNotFrozenError as exc:
        raise click.ClickException(str(exc)) from exc
    raise click.ClickException("registered model rescore is not implemented in the prefreeze scaffold")


if __name__ == "__main__":
    main()
