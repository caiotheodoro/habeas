"""Execution-governance helpers for the registered F-KV 2.0 recording run.

These helpers are harness/provenance controls only. They do not score outputs
and must never be used to inspect row content as a tuning signal.
"""
from __future__ import annotations

import json
import os
import subprocess
import zipfile
from pathlib import Path
from typing import Any

from . import funsd_protocol_2 as P2
from .funsd_items import FUNSD_SHA256, sha256_file

FKV2_PROTOCOL_TAG = "fkv2-protocol"
FKV2_PROTOCOL_COMMIT = "15f1a4b440f0572f1e30601d7a65f97ef7e92af7"
INHERITED_SMOLVLM_RECORD = "funsd-kv-smolvlm500m-test.jsonl"
REQUIRED_TORCH = "2.15.0+cpu"
REQUIRED_TRANSFORMERS = "4.49.0"
REQUIRED_OCR_TEST_SHA256 = "ebdcb2ba4a82f8fce2c7430345131651b70aab21700d184a9ca82fe752998dff"
REQUIRED_OFFLINE_ENV = {"HF_HUB_OFFLINE": "1", "TRANSFORMERS_OFFLINE": "1"}


def require_runtime_versions(torch_version: str, transformers_version: str) -> None:
    """Fail before inference unless the registered execution runtime is exact."""
    if torch_version != REQUIRED_TORCH or transformers_version != REQUIRED_TRANSFORMERS:
        raise SystemExit(f"F-KV 2.0 runtime is torch {torch_version}, transformers {transformers_version}; "
                         f"expected torch {REQUIRED_TORCH}, transformers {REQUIRED_TRANSFORMERS}")


def protocol_commit() -> str:
    """Return the exact pushed-tag target or fail closed.

    A recording made in a tree without the tag, with a tag moved to another
    commit, or with only a lightweight ref is not F-KV 2.0 evidence. Falling
    back to HEAD would manufacture plausible but wrong provenance, so this
    function deliberately has no fallback.
    """
    got = subprocess.run(["git", "rev-parse", FKV2_PROTOCOL_TAG + "^{commit}"],
                         capture_output=True, text=True)
    if got.returncode != 0:
        raise RuntimeError("fkv2-protocol tag is absent; refusing to write F-KV 2.0 provenance")
    commit = got.stdout.strip()
    if commit != FKV2_PROTOCOL_COMMIT:
        raise RuntimeError(f"fkv2-protocol target is {commit}, expected {FKV2_PROTOCOL_COMMIT}")
    kind = subprocess.run(["git", "cat-file", "-t", FKV2_PROTOCOL_TAG],
                          capture_output=True, text=True)
    if kind.returncode != 0 or kind.stdout.strip() != "tag":
        raise RuntimeError("fkv2-protocol is lightweight or otherwise not an annotated tag object; "
                           "refusing to write F-KV 2.0 provenance")
    return commit


def _repo_root() -> Path:
    """The current source checkout root, resolved through any import-path symlinks."""
    return Path(__file__).resolve().parents[3]


def registered_file_for_output(path: str) -> str | None:
    """The registered arm whose canonical repository output path is `path`.

    Registered output recognition is deliberately narrow: either the exact
    canonical absolute path in this checkout, or the registered relative
    spelling `../results/<path>` invoked from this checkout's `model/`
    directory. Anything else -- including a suffix lookalike under /tmp, an
    extra `..` segment, or a symlink that resolves outside the governed
    results tree -- fails closed by returning no arm.
    """
    raw = os.fspath(path)
    root = _repo_root()
    model_dir = root / "model"
    try:
        cwd = Path.cwd().resolve()
    except OSError:
        return None
    for arm, rel in P2.FILES.items():
        expected = root / "results" / rel
        if os.path.isabs(raw):
            if raw != str(expected):
                continue
            candidate = Path(raw)
        else:
            if raw != "../results/" + rel or cwd != model_dir:
                continue
            candidate = Path.cwd() / raw
        try:
            resolved = candidate.resolve(strict=False)
        except OSError:
            continue
        if resolved == expected:
            return arm
    return None


def require_offline_environment() -> None:
    """Fail before registered model loading unless HF/Transformers are offline."""
    bad = [f"{k}={os.environ.get(k)!r}, expected '1'" for k, v in REQUIRED_OFFLINE_ENV.items()
           if os.environ.get(k) != v]
    if bad:
        raise SystemExit("registered F-KV 2.0 execution requires offline model loading: " + "; ".join(bad))


def _input_refusal(why: str) -> SystemExit:
    return SystemExit("registered F-KV 2.0 input binding failed: " + why)


def verify_funsd_extraction_binding(root: str) -> dict[str, int]:
    """Verify the pinned archive and byte-exact extracted dataset tree.

    The uncompressed corpus is small enough (tens of MiB) that a snapshot
    manifest would add a second trusted object without saving meaningful
    time. This therefore performs the stronger direct binding at recorder
    invocation: archive sha256 first, exact file-name set second, and every
    extracted file byte-for-byte against the pinned archive member. Symlinks
    are not followed as corpus input.
    """
    zpath = os.path.join(root, "dataset.zip")
    dataset = os.path.join(root, "dataset")
    if os.path.islink(zpath) or not os.path.isfile(zpath):
        raise _input_refusal(f"{zpath} is absent, not a regular file, or a symlink")
    got = sha256_file(zpath)
    if got != FUNSD_SHA256:
        raise _input_refusal(f"dataset.zip sha256 is {got}, expected {FUNSD_SHA256}")
    if os.path.islink(dataset) or not os.path.isdir(dataset):
        raise _input_refusal(f"{dataset} is absent, not a directory, or a symlink")
    try:
        archive = zipfile.ZipFile(zpath)
    except (OSError, zipfile.BadZipFile) as e:
        raise _input_refusal(f"dataset.zip cannot be opened: {e}") from e
    with archive:
        entries = {info.filename[len("dataset/"):]: info for info in archive.infolist()
                   if info.filename.startswith("dataset/") and not info.is_dir()}
        actual: dict[str, str] = {}
        for dirpath, dirnames, filenames in os.walk(dataset, followlinks=False):
            for d in dirnames:
                if os.path.islink(os.path.join(dirpath, d)):
                    raise _input_refusal("extracted corpus contains a symlinked directory")
            for name in filenames:
                path = os.path.join(dirpath, name)
                if os.path.islink(path):
                    raise _input_refusal("extracted corpus contains a symlinked file")
                rel = os.path.relpath(path, dataset).replace(os.sep, "/")
                actual[rel] = path
        if set(actual) != set(entries):
            raise _input_refusal(f"extracted corpus file set differs from the pinned archive "
                                 f"({len(actual)} local files, {len(entries)} archive files)")
        total = 0
        for rel, info in entries.items():
            try:
                with archive.open(info) as zf, open(actual[rel], "rb") as lf:
                    while True:
                        zchunk = zf.read(1 << 20)
                        lchunk = lf.read(1 << 20)
                        if zchunk != lchunk:
                            raise _input_refusal(f"extracted corpus bytes differ from the archive at file {rel!r}")
                        if not zchunk:
                            break
            except OSError as e:
                raise _input_refusal(f"cannot read extracted corpus input: {e}") from e
            total += int(info.file_size)
    return {"files": len(entries), "bytes": total}


def require_registered_inputs(root: str, ocr_path: str | None = None) -> dict[str, int]:
    """Fail closed unless every registered fixed corpus input is exact now."""
    info = verify_funsd_extraction_binding(root)
    if ocr_path is not None:
        if os.path.islink(ocr_path) or not os.path.isfile(ocr_path):
            raise _input_refusal(f"{ocr_path} is absent, not a regular file, or a symlink")
        got = sha256_file(ocr_path)
        if got != REQUIRED_OCR_TEST_SHA256:
            raise _input_refusal(f"OCR input sha256 is {got}, expected {REQUIRED_OCR_TEST_SHA256}")
    return info


def _malformed(path: str, why: str) -> SystemExit:
    return SystemExit(f"{path}: malformed or incomplete record: {why}")


def validate_record_rows(path: str, want: list[dict], *, completion: bool) -> list[dict]:
    """Fail closed unless existing rows are an exact registered-order prefix.

    This is structural validation only. It checks parseability, uniqueness,
    identity/order, indices and the presence/type of the prediction field; it
    does not score or otherwise interpret answer content.
    """
    rows: list[dict[str, Any]] = []
    with open(path) as f:
        for line_no, line in enumerate(f, 1):
            if not line.strip():
                raise _malformed(path, f"blank line at {line_no}")
            try:
                row = json.loads(line)
            except json.JSONDecodeError as e:
                raise _malformed(path, f"invalid JSON at line {line_no}") from e
            if not isinstance(row, dict):
                raise _malformed(path, f"line {line_no} is not an object")
            rows.append(row)
    ids: list[Any] = [r.get("item_id") for r in rows]
    if any(not isinstance(x, str) for x in ids):
        raise _malformed(path, "a row has no string item_id")
    if len(ids) != len(set(ids)):
        raise _malformed(path, "duplicate item_id rows")
    want_ids = [it["item_id"] for it in want]
    extra = sorted(set(ids) - set(want_ids))
    if extra:
        raise _malformed(path, f"{len(extra)} rows are not registered items")
    if ids != want_ids[:len(ids)]:
        raise _malformed(path, "rows are not a prefix of the registered order")
    payload = "completion" if completion else "prediction"
    for pos, row in enumerate(rows):
        if row.get("index") != pos:
            raise _malformed(path, f"row {pos} has missing or wrong index")
        if not isinstance(row.get(payload), str):
            raise _malformed(path, f"row {pos} has no string {payload}")
        if "cpu_s" in row and not isinstance(row["cpu_s"], int | float):
            raise _malformed(path, f"row {pos} has non-numeric cpu_s")
    return rows


def inherited_exact_rows(rows: list[dict], inherited_path: str) -> list[str]:
    """Item ids whose complete rows are byte-equivalent to the inherited F-KV artifact."""
    if not os.path.exists(inherited_path):
        return []
    try:
        old = validate_inherited_jsonl(inherited_path)
    except (OSError, json.JSONDecodeError):
        return []
    by_id = {r.get("item_id"): r for r in old if isinstance(r, dict)}
    return [str(r["item_id"]) for r in rows if r.get("item_id") in by_id and r == by_id[r.get("item_id")]]


def validate_inherited_jsonl(path: str) -> list[dict]:
    with open(path) as f:
        return [json.loads(line) for line in f if line.strip()]


def require_protocol_meta(path: str, meta: dict) -> None:
    """Fail scoring/preparation when a required record's provenance is absent or wrong."""
    if meta.get("protocol_commit") != FKV2_PROTOCOL_COMMIT:
        raise SystemExit(f"{path}.meta.json: protocol_commit is absent or not {FKV2_PROTOCOL_COMMIT}")


def resume_done(path: str, want: list[dict], *, completion: bool, allow_resume: bool,
                inherited_path: str | None = None) -> dict[str, dict]:
    """Return validated rows for an explicitly attested infrastructure resume.

    A fresh registered run refuses any pre-existing output. Resume is permitted
    only with `--resume`; it still accepts only an exact never-before-registered
    prefix. Exact rows copied from the prior 98-row SmolVLM artifact are rejected.
    This cannot prove provenance of a hand-forged file; the initial-absence
    preflight and execution decision are the procedural control for that.
    """
    meta_path = path + ".meta.json"
    if not os.path.exists(path):
        if os.path.exists(meta_path):
            raise SystemExit(f"{meta_path}: stale meta exists without its record file")
        return {}
    if not allow_resume:
        raise SystemExit(f"{path}: output already exists; a fresh registered run refuses it. "
                         "Use --resume only after a documented infrastructure interruption")
    rows = validate_record_rows(path, want, completion=completion)
    if len(rows) < len(want) and os.path.exists(meta_path):
        raise SystemExit(f"{meta_path}: incomplete record has meta; the recording state is inconsistent")
    if inherited_path:
        copied = inherited_exact_rows(rows, inherited_path)
        if copied:
            raise SystemExit(f"{path}: {len(copied)} rows exactly match the inherited 98-row "
                             "SmolVLM artifact and are not fresh recordings")
    return {str(r["item_id"]): r for r in rows}


def require_smolvlm_fkv2(shape: dict[str, object]) -> None:
    """Fail closed unless a SmolVLM invocation is exactly the registered main arm."""
    want = {"split": "test", "condition": "image", "n_forms": P2.N_FORMS_ALL,
            "order_seed": P2.VLM_ORDER_SEED, "max_new_tokens": P2.MAX_NEW_TOKENS,
            "model": P2.VLM_MODEL, "revision": P2.VLM_REVISION, "threads": 4}
    bad = [f"{k}={shape.get(k)!r}, expected {v!r}" for k, v in want.items() if shape.get(k) != v]
    if shape.get("output_arm") != "smolvlm500m":
        bad.append("output is not results/funsd-kv2/smolvlm500m-test-all.jsonl")
    if bad:
        raise SystemExit("not the registered F-KV 2.0 SmolVLM invocation: " + "; ".join(bad))


def require_kie_fkv2(arm: str, shape: dict[str, object]) -> None:
    """Fail closed unless a Donut/LayoutLM invocation matches its registered output."""
    if shape.get("split") != "test":
        raise SystemExit("not the registered F-KV 2.0 invocation: split is not test")
    if shape.get("output_arm") != arm:
        raise SystemExit(f"output path is not the registered {arm} file")
    if arm.startswith("donut_docvqa"):
        condition = "image" if arm == "donut_docvqa" else arm.removeprefix("donut_docvqa_")
        n = P2.N_FORMS_ALL if condition == "image" else P2.N_CONTROL_FORMS
        if shape.get("condition") != condition or shape.get("n_forms") != n:
            raise SystemExit(f"donut invocation does not match registered {condition}/{n}-form arm")
    if shape.get("order_seed") != P2.VLM_ORDER_SEED:
        raise SystemExit("order seed is not the registered seed")
    if shape.get("threads") != 4:
        raise SystemExit("registered execution fixes torch threads at 4")
    if arm == "layoutlmv3_funsd_rule" and shape.get("n_forms") != P2.N_FORMS_ALL:
        raise SystemExit("LayoutLMv3 invocation does not cover the registered 50 forms")
    if arm == "layoutlmv3_funsd_rule" and shape.get("ocr_sha256") != REQUIRED_OCR_TEST_SHA256:
        raise SystemExit("LayoutLMv3 OCR input hash is not the registered execution input")


def execution_commands(vlm_py: str = "$VLM_PY") -> list[dict[str, str]]:
    """The exact serialized registered recording plan, in arm order.

    Paths are relative to `model/`, matching the Makefile's other F-KV commands.
    The caller must preflight inputs, pin models offline, and never inspect row
    content before all commands structurally complete.
    """
    common = "--funsd ../forge/data/funsd --split test --threads 4"
    return [
        {"arm": "smolvlm500m", "command": f"{vlm_py} -m habeas_model.funsd_kv vlm-record {common} "
         "--condition image --max-new-tokens 24 --n-forms 50 --order-seed 20261203 "
         "--fkv2-registered --out ../results/funsd-kv2/smolvlm500m-test-all.jsonl"},
        {"arm": "donut_docvqa", "command": f"{vlm_py} -m habeas_model.funsd_kie donut-record {common} "
         "--condition image --n-forms 50 --order-seed 20261203 --fkv2-registered "
         "--out ../results/funsd-kv2/donut-docvqa-test.jsonl"},
        {"arm": "donut_docvqa_wrong_image", "command": f"{vlm_py} -m habeas_model.funsd_kie donut-record {common} "
         "--condition wrong_image --n-forms 8 --order-seed 20261203 --fkv2-registered "
         "--out ../results/funsd-kv2/donut-docvqa-test-wrong-image.jsonl"},
        {"arm": "donut_docvqa_blank_image", "command": f"{vlm_py} -m habeas_model.funsd_kie donut-record {common} "
         "--condition blank_image --n-forms 8 --order-seed 20261203 --fkv2-registered "
         "--out ../results/funsd-kv2/donut-docvqa-test-blank-image.jsonl"},
        {"arm": "layoutlmv3_funsd_rule", "command": f"{vlm_py} -m habeas_model.funsd_kie layoutlmv3-record {common} "
         "--ocr ../forge/data/funsd/ocr-rapidocr-test.jsonl --n-forms 50 --order-seed 20261203 "
         "--fkv2-registered --out ../results/funsd-kv2/layoutlmv3-funsd-test.jsonl"},
    ]
