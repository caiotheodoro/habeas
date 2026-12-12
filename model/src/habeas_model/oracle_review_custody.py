"""Fail-closed byte custody helpers for the oracle-review instrument.

These helpers are deliberately small and deterministic. They do not create or
score reviewer evidence; they only make input-byte substitution, symlinked
files, duplicate JSON keys, and noncanonical CSV bytes explicit validation
failures.
"""
from __future__ import annotations

import csv
import hashlib
import io
import json
import os
import stat
from pathlib import Path
from typing import Any


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def canonical_json_bytes(value: Any) -> bytes:
    return (json.dumps(value, indent=2, sort_keys=True) + "\n").encode("utf-8")


def canonical_csv_bytes(rows: list[list[str]]) -> bytes:
    """Byte-exact minimal CSV serialization for already parsed logical rows."""
    buf = io.StringIO(newline="")
    writer = csv.writer(buf, lineterminator="\n", quoting=csv.QUOTE_MINIMAL)
    writer.writerows(rows)
    return buf.getvalue().encode("utf-8")


def write_once(path: Path, data: bytes) -> None:
    """Write bytes only to a newly created regular file."""
    try:
        with path.open("xb") as handle:
            handle.write(data)
    except FileExistsError as exc:
        raise ValueError(f"write-once output already exists: {path}") from exc


def _absolute(path: str | os.PathLike[str]) -> Path:
    p = Path(path)
    return p if p.is_absolute() else Path.cwd() / p


def reject_symlink_components(path: str | os.PathLike[str], label: str) -> Path:
    """Return an absolute path after rejecting every symlink component.

    Existence is intentionally not required here: the leaf is checked by the
    regular-file reader. This keeps parent custody explicit instead of letting
    ``resolve()`` silently follow a substituted directory.
    """
    p = _absolute(path)
    current = Path(p.anchor)
    for part in p.parts[1:]:
        current /= part
        try:
            mode = current.lstat().st_mode
        except FileNotFoundError:
            continue
        if stat.S_ISLNK(mode):
            raise ValueError(f"{label}: symlinked path component is forbidden: {current}")
    return p


def read_regular_file(path: str | os.PathLike[str], label: str) -> bytes:
    """Read exactly one single-link regular file, failing closed."""
    p = reject_symlink_components(path, label)
    try:
        st = p.lstat()
    except FileNotFoundError as exc:
        raise ValueError(f"{label}: absent file") from exc
    if stat.S_ISLNK(st.st_mode):
        raise ValueError(f"{label}: symlinked file is forbidden")
    if not stat.S_ISREG(st.st_mode):
        raise ValueError(f"{label}: not a regular file")
    if st.st_nlink != 1:
        raise ValueError(f"{label}: hardlinked input is custody-ambiguous")
    try:
        return p.read_bytes()
    except OSError as exc:
        raise ValueError(f"{label}: unreadable file") from exc


def strict_utf8_lf(data: bytes, label: str) -> str:
    """Decode canonical UTF-8/LF text and reject hidden byte conventions."""
    if data.startswith(b"\xef\xbb\xbf"):
        raise ValueError(f"{label}: UTF-8 byte-order mark is forbidden")
    if b"\x00" in data:
        raise ValueError(f"{label}: NUL byte is forbidden")
    if b"\r" in data:
        raise ValueError(f"{label}: carriage-return line endings are forbidden")
    if not data.endswith(b"\n"):
        raise ValueError(f"{label}: terminal LF is required")
    try:
        return data.decode("utf-8")
    except UnicodeDecodeError as exc:
        raise ValueError(f"{label}: not valid UTF-8") from exc


def parse_json_strict(data: bytes, label: str) -> Any:
    """Parse canonical JSON bytes while rejecting duplicate object keys."""

    def no_duplicates(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
        keys = [key for key, _ in pairs]
        if len(keys) != len(set(keys)):
            raise ValueError(f"{label}: duplicate JSON object key")
        return dict(pairs)

    text = strict_utf8_lf(data, label)
    try:
        return json.loads(text, object_pairs_hook=no_duplicates)
    except json.JSONDecodeError as exc:
        raise ValueError(f"{label}: malformed JSON") from exc


def snapshot_tree(root: str | os.PathLike[str], label: str = "packet") -> dict[str, bytes]:
    """Hash-read a regular-file tree without following symlinks.

    The returned mapping is keyed by sorted POSIX relative paths. Any symlink,
    nonregular file, unsafe relative name, or unreadable byte stream is a
    validation error rather than a skipped file.
    """
    root_path = reject_symlink_components(root, label)
    try:
        st = root_path.lstat()
    except FileNotFoundError as exc:
        raise ValueError(f"{label}: absent directory") from exc
    if stat.S_ISLNK(st.st_mode) or not stat.S_ISDIR(st.st_mode):
        raise ValueError(f"{label}: root must be a non-symlinked directory")
    out: dict[str, bytes] = {}

    def walk(directory: Path, prefix: str) -> None:
        try:
            entries = sorted(os.scandir(directory), key=lambda entry: entry.name)
        except OSError as exc:
            raise ValueError(f"{label}: unreadable directory {directory}") from exc
        for entry in entries:
            rel = f"{prefix}/{entry.name}" if prefix else entry.name
            if entry.name in {"", ".", ".."} or "\\" in entry.name or any(ord(c) < 32 for c in entry.name):
                raise ValueError(f"{label}: unsafe file name {rel!r}")
            try:
                mode = entry.stat(follow_symlinks=False).st_mode
            except OSError as exc:
                raise ValueError(f"{label}: cannot stat {rel}") from exc
            path = Path(entry.path)
            if stat.S_ISLNK(mode):
                raise ValueError(f"{label}: symlinked entry is forbidden: {rel}")
            if stat.S_ISDIR(mode):
                walk(path, rel)
            elif stat.S_ISREG(mode):
                out[rel] = read_regular_file(path, f"{label} file {rel}")
            else:
                raise ValueError(f"{label}: nonregular entry is forbidden: {rel}")

    walk(root_path, "")
    return dict(sorted(out.items()))


def compare_tree_bytes(expected: dict[str, bytes], actual: dict[str, bytes], label: str) -> None:
    """Require exact relative-path sets and exact bytes."""
    missing = sorted(set(expected) - set(actual))
    extra = sorted(set(actual) - set(expected))
    if missing or extra:
        detail = []
        if missing:
            detail.append("missing=" + ",".join(missing))
        if extra:
            detail.append("extra=" + ",".join(extra))
        raise ValueError(f"{label}: file-set mismatch ({'; '.join(detail)})")
    changed = [name for name in expected if expected[name] != actual[name]]
    if changed:
        raise ValueError(f"{label}: byte mismatch: " + ",".join(changed))
