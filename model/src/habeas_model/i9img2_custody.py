"""Freeze, seed-custody, and ancestry guards for I9-IMG 2 prefreeze machinery."""
from __future__ import annotations

import ast
import hashlib
import json
import os
import re
import stat
import subprocess
from collections.abc import Callable
from pathlib import Path

from . import i9_protocol_2 as P2
from .i9_image_2_paths import paths_v2

GitRunner = Callable[[list[str]], subprocess.CompletedProcess[str]]


class FreezePreconditionError(RuntimeError):
    """Raised when generation or measurement custody is not exactly proven."""


def _git_runner(args: list[str]) -> subprocess.CompletedProcess[str]:
    # Replacement refs are object-input laundering machinery. Disable them for
    # every real object read; admission also rejects their presence.
    return subprocess.run(["git", "--no-replace-objects", *args], capture_output=True, text=True, check=False)


def _runner_text(runner: GitRunner, args: list[str]) -> tuple[int, str]:
    r = runner(args)
    return r.returncode, (r.stdout or "").strip()


_SEED_USE_RE = re.compile(r"(?i)\bseed[\"'=:_\s-]*4409\b")
_COMMIT_RE = re.compile(r"^[0-9a-f]{40}$")

# The freeze target cannot be a future commit hash: none exists yet. These
# immutable bytes/digests are fixed by the 2026-12-12 correction governance.
FREEZE_TARGET_CONTRACT_SHA256 = "811dc2575f018973ef889ede2fd8829ec7de6241925cc43f4fcdb8903a4353ae"
PREFREEZE_CONTRACT_SHA256 = "147087f7087df2002a245bb003cce90c2e3c00216c8d20610330682d41308f33"
PREFREEZE_PROTOCOL_DRAFT_SHA256 = "e8141d575b0bfe4f2ebc2d4cc7fcae1b5c5653d2bc11270d2100178fab5fa8ed"
FROZEN_DEPENDENCY_SHA256 = {
    "model/src/habeas_model/i9_protocol.py": "4e0f2d869c49091d29c275bbf395f6392095506554a4f1ed37aa49ed326cfc27",
    "model/src/habeas_model/funsd_protocol_2.py": "296754345220444a37429f223fa5749fcb649077ada548a99d24f994b40304e0",
    "forge/src/habeas_forge/score.py": "593e56982ad88e4f59e100f8950c2f6c6ff1746763cf6fd2a72db233439dfe22",
}
REQUIRED_DECISION_HEADINGS = (
    "I9-IMG 2 registration-draft machinery — prefreeze boundary before implementation",
    "I9-IMG 2 prefreeze power and model-pin limitation — arithmetic fixed, base revision unresolved",
    "I9-IMG 2 freeze-target correction — immutable tagged-tree and admission binding",
    "I9-IMG 2 correction-schema constants — reader and head-to-head bindings fixed before implementation commit",
    "I9-IMG 2 correction admission tightening — status-only tagged transition and scorer dependency",
    "I9-IMG 2 correction-2 exact canonical data boundary — path custody and byte-exact task JSONL",
)
REQUIRED_DECISION_SHA256 = {
    "I9-IMG 2 registration-draft machinery — prefreeze boundary before implementation": "40b4203678682009923cd6b6aacb1511a80a4a469abe90f1a03b35a94a493616",
    "I9-IMG 2 prefreeze power and model-pin limitation — arithmetic fixed, base revision unresolved": "f88fd288cb5ff057162edc610ed395443e9bbc34fe28086183e1a2ebeac3bb92",
    "I9-IMG 2 freeze-target correction — immutable tagged-tree and admission binding": "40efdb334fc763056244967341e3b0dd03847b9d479c817e6f72a75c9802d09e",
    "I9-IMG 2 correction-schema constants — reader and head-to-head bindings fixed before implementation commit": "2c9f961af419ac34417ed493d4908fd49c082f72e69f8b6b772a3e4837fe63dd",
    "I9-IMG 2 correction admission tightening — status-only tagged transition and scorer dependency": "9a2d541bfd954db4e55a175bf6e509fdef3c9ae25c90654baafd16beaa92c944",
    "I9-IMG 2 correction-2 exact canonical data boundary — path custody and byte-exact task JSONL": "662ecceb2fc457fe7cdbc44ed060a66d54ce67bb70ac86052ca73cb87c1f98c5",
}
_REQUIRED_CONSTANTS = {
    "TEST_SEED": 4409,
    "TEST_N": 240,
    "VLM_N": 40,
    "DELTA": 0.15,
    "ALPHA": 0.05,
    "BOOTSTRAP_B": 2000,
    "BOOTSTRAP_SEED": 0,
    "SIGN_FLIP_DRAWS": 10000,
    "SIGN_FLIP_SEED": 0,
}


def _sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def _git_file_bytes(runner: GitRunner, commit: str, path: str) -> bytes | None:
    """Read one immutable UTF-8 file blob from a commit, or None on ambiguity."""
    try:
        r = runner(["show", f"{commit}:{path}"])
    except (OSError, UnicodeError):
        return None
    if r.returncode != 0 or r.stdout is None:
        return None
    return r.stdout.encode("utf-8")


def _controlled_protocol_bytes() -> bytes:
    return Path(__file__).with_name("i9_protocol_2.py").read_bytes()


def _literal_assignments(source: bytes) -> dict[str, object]:
    try:
        tree = ast.parse(source.decode("utf-8"))
    except (SyntaxError, UnicodeDecodeError):
        return {}
    out: dict[str, object] = {}
    duplicates: list[str] = []
    seen: set[str] = set()
    for node in tree.body:
        if not isinstance(node, ast.Assign) or len(node.targets) != 1 or not isinstance(node.targets[0], ast.Name):
            continue
        name = node.targets[0].id
        if name in seen:
            duplicates.append(name)
        seen.add(name)
        try:
            out[name] = ast.literal_eval(node.value)
        except (ValueError, TypeError, SyntaxError, MemoryError):
            if name == "USED_SEEDS" and isinstance(node.value, ast.Call):
                func = node.value.func
                if isinstance(func, ast.Name) and func.id == "frozenset" and len(node.value.args) == 1:
                    try:
                        out[name] = frozenset(ast.literal_eval(node.value.args[0]))
                    except (ValueError, TypeError, SyntaxError, MemoryError):
                        pass
    if duplicates:
        out["__duplicates__"] = tuple(sorted(set(duplicates)))
    return out


def _decision_entry(text: str, heading: str) -> bytes | None:
    marker = "## 2026-12-12 — " + heading
    start = text.find(marker)
    if start < 0:
        return None
    nxt = text.find("\n## ", start + len(marker))
    end = len(text) if nxt < 0 else nxt + 1
    # Canonicalize only blank separator newlines so later append-only entries do
    # not change the digest of an unchanged historical entry. Trailing spaces or
    # other bytes inside the entry remain digest-significant.
    entry = text[start:end]
    while entry.endswith("\n\n"):
        entry = entry[:-1]
    return entry.encode("utf-8")


def freeze_tag_object_errors(tag_commit: str, runner: GitRunner = _git_runner) -> list[str]:
    """Require the freeze ref itself to be an annotated/signed tag object.

    Git cannot prove a signature without owner key policy; the machine-checkable
    custody requirement here is that the ref is a tag object whose immutable
    object header points exactly at the inspected target commit.
    """
    try:
        code, out = _runner_text(runner, ["replace", "-l"])
    except (OSError, UnicodeError):
        return ["git replacement refs could not be inspected; custody is ambiguous"]
    if code != 0:
        return ["git replacement refs could not be inspected; custody is ambiguous"]
    if out.strip():
        return ["git replacement refs are present; freeze-tag custody is ambiguous"]
    try:
        code, tag_object = _runner_text(runner, ["rev-parse", f"{P2.FREEZE_TAG}^{{tag}}"])
    except (OSError, UnicodeError):
        return ["freeze ref is not an annotated/signed tag object"]
    if code != 0 or not _COMMIT_RE.fullmatch(tag_object):
        return ["freeze ref is not an annotated/signed tag object"]
    try:
        code, body = _runner_text(runner, ["cat-file", "-p", tag_object])
    except (OSError, UnicodeError):
        return ["annotated freeze tag object cannot be read"]
    if code != 0:
        return ["annotated freeze tag object cannot be read"]
    headers = body.split("\n\n", 1)[0].splitlines()
    fields: dict[str, str] = {}
    for line in headers:
        key, sep, value = line.partition(" ")
        if sep and key in {"object", "type", "tag"}:
            fields[key] = value
    if fields.get("object") != tag_commit or fields.get("type") != "commit" or fields.get("tag") != P2.FREEZE_TAG:
        return ["annotated freeze tag object does not immutably name the inspected target commit"]
    return []


def freeze_target_tree_errors(tag_commit: str, runner: GitRunner = _git_runner) -> list[str]:
    """Validate immutable scientific/governance bytes in the tag target tree."""
    errors: list[str] = []
    code, replacements = _runner_text(runner, ["replace", "-l"])
    if code != 0:
        errors.append("git replacement-ref scan is ambiguous")
    elif replacements.strip():
        errors.append("git replacement refs are present; tagged-object custody is ambiguous")
    if not tag_commit:
        return errors + ["tag target commit is unavailable"]
    if not _COMMIT_RE.fullmatch(tag_commit):
        return errors + ["tag target commit is malformed; object custody is ambiguous"]

    contract = _git_file_bytes(runner, tag_commit, "docs/I9IMG2-FREEZE-TARGET.md")
    if contract is None:
        errors.append("tag target lacks docs/I9IMG2-FREEZE-TARGET.md")
    elif _sha256_bytes(contract) != FREEZE_TARGET_CONTRACT_SHA256:
        errors.append("tag target freeze-contract bytes do not match the governed digest")

    prefreeze = _git_file_bytes(runner, tag_commit, "docs/I9IMG2-PREFREEZE.md")
    if prefreeze is None:
        errors.append("tag target lacks docs/I9IMG2-PREFREEZE.md")
    elif _sha256_bytes(prefreeze) != PREFREEZE_CONTRACT_SHA256:
        errors.append("tag target prefreeze-contract bytes do not match the governed digest")

    decisions = _git_file_bytes(runner, tag_commit, "docs/DECISIONS.md")
    if decisions is None:
        errors.append("tag target lacks docs/DECISIONS.md")
    else:
        try:
            text = decisions.decode("utf-8", errors="strict")
        except UnicodeDecodeError:
            errors.append("tag target decision history is not UTF-8")
        else:
            for heading in REQUIRED_DECISION_HEADINGS:
                entry = _decision_entry(text, heading)
                if entry is None:
                    errors.append(f"tag target decision history lacks required entry: {heading}")
                elif _sha256_bytes(entry) != REQUIRED_DECISION_SHA256[heading]:
                    errors.append(f"tag target decision entry bytes differ: {heading}")

    for path, digest in FROZEN_DEPENDENCY_SHA256.items():
        blob = _git_file_bytes(runner, tag_commit, path)
        if blob is None:
            errors.append(f"tag target lacks frozen dependency {path}")
        elif _sha256_bytes(blob) != digest:
            errors.append(f"tag target frozen dependency bytes differ: {path}")

    protocol = _git_file_bytes(runner, tag_commit, "model/src/habeas_model/i9_protocol_2.py")
    if protocol is None:
        errors.append("tag target lacks model/src/habeas_model/i9_protocol_2.py")
    else:
        values = _literal_assignments(protocol)
        if values.get("__duplicates__"):
            errors.append("tagged protocol bytes contain duplicate controlled assignments")
        if values.get("PROTOCOL_STATUS") != "registered":
            errors.append("tagged protocol bytes are missing or are not statically registered")
        registered_marker = b'PROTOCOL_STATUS = "registered"'
        draft_marker = b'PROTOCOL_STATUS = "prefreeze_draft_not_registered"'
        if protocol.count(registered_marker) != 1:
            errors.append("tagged protocol bytes do not contain exactly one registered status assignment")
        else:
            normalized = protocol.replace(registered_marker, draft_marker, 1)
            if _sha256_bytes(normalized) != PREFREEZE_PROTOCOL_DRAFT_SHA256:
                errors.append("tagged protocol bytes differ from the prefreeze draft beyond the allowed registration-status transition")
        for key, want in _REQUIRED_CONSTANTS.items():
            if values.get(key) != want:
                errors.append(f"tagged protocol constant {key} is missing or differs from the freeze contract")
        used = values.get("USED_SEEDS")
        if not isinstance(used, frozenset) or 4409 in used:
            errors.append("tagged protocol USED_SEEDS is unparsesable or already contains seed 4409")
        if protocol != _controlled_protocol_bytes():
            errors.append("controlled working-tree protocol bytes differ from immutable tagged protocol bytes")
    return errors


def _symlink_components(path: str) -> list[str]:
    """Every existing symlink component in a path, including the leaf."""
    path = os.path.abspath(path)
    parts = Path(path).parts
    cur = parts[0] if parts else os.sep
    out: list[str] = []
    for part in parts[1:]:
        cur = os.path.join(cur, part)
        try:
            if stat.S_ISLNK(os.lstat(cur).st_mode):
                out.append(cur)
        except OSError:
            pass
    return out


def _inside(root: str, path: str) -> bool:
    try:
        real_root = os.path.realpath(root)
        return os.path.commonpath([real_root, os.path.realpath(path)]) == real_root
    except (OSError, ValueError):
        return False


def _scan_regular_file(path: str, hits: list[str]) -> None:
    try:
        st = os.stat(path, follow_symlinks=False)
    except OSError:
        hits.append(path + " (unreadable custody scan)")
        return
    if not stat.S_ISREG(st.st_mode):
        hits.append(path + " (nonregular custody path)")
        return
    if st.st_nlink > 1:
        hits.append(path + " (hardlinked custody artifact)")
    name = os.path.basename(path)
    if "seed4409" in name or _SEED_USE_RE.search(name):
        hits.append(path)
        return
    try:
        if st.st_size <= 2_000_000:
            with open(path, encoding="utf-8", errors="strict") as f:
                if _SEED_USE_RE.search(f.read()):
                    hits.append(path)
    except (OSError, UnicodeDecodeError):
        hits.append(path + " (unreadable custody scan)")


def _scan_root(root: str, hits: list[str]) -> None:
    if not os.path.lexists(root):
        return
    if _symlink_components(root):
        hits.append(root + " (symlinked custody root component)")
        return
    try:
        st = os.stat(root, follow_symlinks=False)
    except OSError:
        hits.append(root + " (unreadable custody scan)")
        return
    if not stat.S_ISDIR(st.st_mode):
        hits.append(root + " (nonregular custody root)")
        return
    stack = [root]
    while stack:
        current = stack.pop()
        try:
            entries = list(os.scandir(current))
        except OSError:
            hits.append(current + " (unreadable custody scan)")
            continue
        for entry in entries:
            path = entry.path
            try:
                mode = entry.stat(follow_symlinks=False).st_mode
            except OSError:
                hits.append(path + " (unreadable custody scan)")
                continue
            if stat.S_ISLNK(mode):
                hits.append(path + " (symlinked custody path)")
            elif stat.S_ISDIR(mode):
                stack.append(path)
            else:
                _scan_regular_file(path, hits)


def seed_use_filesystem_hits(results_dir: str) -> list[str]:
    """Fail-closed local custody scan for contextual seed-4409 use.

    A symlink, nonregular path, hardlink, or permission ambiguity is reported
    as a custody hit rather than silently skipped. This deliberately is not a
    bare substring scan: random hashes and sizes can contain 4409 without
    being a seed. Exact `seed4409`-style generation uses and filenames are
    custody evidence.
    """
    roots = [os.path.abspath(results_dir)]
    parent = os.path.dirname(roots[0])
    # Only forge/data is a mutable record/output root. The forge source tree
    # and its virtualenv are not measurement custody; tracked source text is
    # covered by the separate git grep scan.
    forge_data = os.path.join(parent, "forge", "data")
    if os.path.lexists(forge_data):
        roots.append(forge_data)
    hits: list[str] = []
    for root in roots:
        _scan_root(root, hits)
    return sorted(set(hits))


def _output_path_errors(path: str, errors: list[str]) -> None:
    if os.path.lexists(path):
        errors.append(f"seed-custody path already exists: {path}")
        try:
            mode = os.lstat(path).st_mode
        except OSError:
            errors.append(f"seed-custody path type is ambiguous: {path}")
        else:
            if not stat.S_ISREG(mode):
                errors.append(f"seed-custody path is not a regular file: {path}")
            elif os.stat(path, follow_symlinks=False).st_nlink > 1:
                errors.append(f"seed-custody path is hardlinked/shared-mutable: {path}")
    for component in _symlink_components(path):
        errors.append(f"seed-custody path has a symlink component: {component}")


def generation_precondition_errors(results_dir: str, page_dir: str, spend_test_seed: bool,
                                   runner: GitRunner = _git_runner) -> list[str]:
    """Every locally checkable seed/freeze/custody precondition failure."""
    errors: list[str] = []
    if P2.PROTOCOL_STATUS != "registered":
        errors.append("controlled working-tree protocol bytes remain draft/not registered")
    for hit in seed_use_filesystem_hits(results_dir):
        errors.append(f"seed-use custody scan hit: {hit}")
    if not spend_test_seed:
        errors.append("explicit --spend-test-seed is absent")
    p = paths_v2(results_dir)
    for key in ("tasks", "pages", "ocr", "vlm", "donut", "donut_wrong", "donut_blank"):
        _output_path_errors(p[key], errors)
    seed_tag = os.path.basename(p["tasks"]).removesuffix(".tasks.jsonl")
    image_dir = os.path.dirname(p["tasks"])
    if os.path.lexists(image_dir):
        for component in _symlink_components(image_dir):
            errors.append(f"record directory has a symlink component: {component}")
        if os.path.isdir(image_dir) and not os.path.islink(image_dir):
            try:
                prior = sorted(name for name in os.listdir(image_dir) if name.startswith(seed_tag))
            except OSError:
                errors.append(f"record directory cannot be scanned: {image_dir}")
            else:
                for name in prior:
                    errors.append(f"seed-custody path already exists: {os.path.join(image_dir, name)}")
    study_artifact = os.path.join(os.path.abspath(results_dir), "i9-image-2-study.json")
    _output_path_errors(study_artifact, errors)

    for component in _symlink_components(page_dir):
        errors.append(f"page directory has a symlink component: {component}")
    if os.path.lexists(page_dir):
        if not os.path.isdir(page_dir) or os.path.islink(page_dir):
            errors.append(f"page directory is nonregular or symlinked: {page_dir}")
        else:
            try:
                nonempty = bool(os.listdir(page_dir))
            except OSError:
                errors.append(f"page directory cannot be scanned: {page_dir}")
            else:
                if nonempty:
                    errors.append(f"page directory is not empty: {page_dir}")
    code, checkout_root = _runner_text(runner, ["rev-parse", "--show-toplevel"])
    if code != 0 or not checkout_root:
        errors.append("intended checkout root is unavailable; realpath custody is ambiguous")
    else:
        for label, path in (("results", results_dir), ("page output", page_dir)):
            if not _inside(checkout_root, path):
                errors.append(f"{label} realpath escapes the intended checkout: {path}")

    code, tag_type = _runner_text(runner, ["cat-file", "-t", P2.FREEZE_TAG])
    if code != 0 or tag_type != "tag":
        errors.append(f"{P2.FREEZE_TAG} is not a local annotated/signed tag object")
    code, tag_object = _runner_text(runner, ["rev-parse", f"refs/tags/{P2.FREEZE_TAG}"])
    if code != 0 or not tag_object:
        errors.append(f"{P2.FREEZE_TAG} object cannot be resolved")
    code, tag_commit = _runner_text(runner, ["rev-parse", f"{P2.FREEZE_TAG}^{{commit}}"])
    if code != 0 or not tag_commit:
        errors.append(f"{P2.FREEZE_TAG} does not resolve to a commit")
    else:
        errors.extend(freeze_tag_object_errors(tag_commit, runner))
        errors.extend(freeze_target_tree_errors(tag_commit, runner))
    code, head = _runner_text(runner, ["rev-parse", "HEAD"])
    if code != 0 or not head:
        errors.append("HEAD cannot be resolved")
    else:
        if tag_commit and head == tag_commit:
            errors.append("HEAD is the protocol tag commit rather than strictly descending from it")
        code, _ = _runner_text(runner, ["merge-base", "--is-ancestor", P2.FREEZE_TAG, "HEAD"])
        if code != 0:
            errors.append("HEAD does not descend from the protocol tag")
    code, remote = _runner_text(runner, ["ls-remote", "origin", f"refs/tags/{P2.FREEZE_TAG}"])
    remote_fields = remote.split()
    if code != 0 or len(remote_fields) < 2:
        errors.append(f"{P2.FREEZE_TAG} is not visible on origin; push proof is absent")
    elif tag_object and remote_fields[0] != tag_object:
        errors.append("origin tag object differs from the local annotated tag object")
    code, status = _runner_text(runner, ["status", "--porcelain"])
    if code != 0 or status:
        errors.append("the generation tree is dirty or git status is ambiguous")

    code, seed_hits = _runner_text(runner, ["grep", "-n", "-i", "-E", r"seed([\"' :=_-]*)4409([^0-9]|$)", "--", ":(top)results", ":(top)forge"])
    if code == 0 and seed_hits:
        errors.append("seed 4409 already appears under results/ or forge/: custody is not unused")
    elif code not in (0, 1):
        errors.append("seed-use scan is ambiguous")
    return errors


def require_generation_preconditions(results_dir: str, page_dir: str, spend_test_seed: bool,
                                     runner: GitRunner = _git_runner) -> None:
    errors = generation_precondition_errors(results_dir, page_dir, spend_test_seed, runner)
    if errors:
        raise FreezePreconditionError("seed 4409 generation refuses custody: " + "; ".join(errors))


def seed_file_ancestry_errors(results_dir: str, runner: GitRunner = _git_runner) -> list[str]:
    """Fail-closed git ancestry check for the future spent-seed files."""
    errors: list[str] = []
    p = paths_v2(results_dir)
    if not os.path.exists(p["tasks"]):
        return ["seed-4409 task file is absent; no spent seed exists to validate"]
    code, root = _runner_text(runner, ["rev-parse", "--show-toplevel"])
    if code != 0 or not root:
        return ["git checkout root is unavailable"]
    rel = os.path.relpath(os.path.abspath(p["tasks"]), root)
    _code, tag_commit = _runner_text(runner, ["rev-parse", f"{P2.FREEZE_TAG}^{{commit}}"])
    code, file_commit = _runner_text(runner, ["rev-list", "-1", "HEAD", "--", rel])
    if code != 0 or not file_commit:
        errors.append("no commit adding the seed-4409 task file is visible")
    else:
        if tag_commit and file_commit == tag_commit:
            errors.append("the commit adding the task file is the tag commit, not a post-freeze descent")
        code, _ = _runner_text(runner, ["merge-base", "--is-ancestor", P2.FREEZE_TAG, file_commit])
        if code != 0:
            errors.append("the commit adding the task file does not descend from the protocol tag")
    if os.path.exists(p["pages"]):
        with open(p["pages"], encoding="utf-8") as f:
            manifest = json.load(f)
        generated = manifest.get("generated_at_commit")
        if not generated:
            errors.append("pages manifest has no generated_at_commit")
        else:
            if tag_commit and str(generated) == tag_commit:
                errors.append("manifest generated_at_commit is the tag commit, not a post-freeze descent")
            code, _ = _runner_text(runner, ["merge-base", "--is-ancestor", P2.FREEZE_TAG, str(generated)])
            if code != 0:
                errors.append("manifest generated_at_commit does not descend from the protocol tag")
    else:
        errors.append("pages manifest is absent")
    return errors


def measurement_custody_errors(results_dir: str, runner: GitRunner = _git_runner) -> list[str]:
    """Post-generation measurement custody facts required before any recorder."""
    errors = seed_file_ancestry_errors(results_dir, runner)
    code, status = _runner_text(runner, ["status", "--porcelain"])
    if code != 0 or status:
        errors.append("measurement tree is dirty or git status is ambiguous")
    return errors
