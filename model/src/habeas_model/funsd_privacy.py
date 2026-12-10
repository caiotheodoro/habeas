"""Deterministic privacy surface for committed FUNSD-derived files.

The scan is a disclosure and drift-control artifact, not a privacy proof.  It
hashes every committed ``results/funsd-kv-*`` file, scans row-level reader
payloads for a small set of machine-recognisable contact-shaped patterns, and
writes counts only.  It never writes a matched string, a row id, or enough
information to reconstruct one.
"""
from __future__ import annotations

import hashlib
import json
import re
from pathlib import Path
from typing import Any

import click

from .funsd_items import FUNSD_SHA256, FUNSD_TERMS, FUNSD_URL

ROOT = Path(__file__).resolve().parents[3]
RESULTS = ROOT / "results"
OUT = RESULTS / "funsd-derived-privacy.json"
GLOB = "funsd-kv-*"
SCANNER_VERSION = "funsd-contact-scan-v1"

EMAIL_PATTERN = r"(?<![\w.+-])[A-Z0-9._%+-]+@[A-Z0-9.-]+\.[A-Z]{2,}(?![\w.-])"
URL_PATTERN = r"\b(?:https?://|www\.)[^\s,;)\]}]+"
# A broad candidate, deliberately followed by digit-count and date-shape
# validation.  Slash-separated dates are outside the candidate alphabet.
PHONE_CANDIDATE_PATTERN = r"(?<![\w/@])\+?\(?\d[\d ().-]{4,}\d(?![\w/])"
LONG_DIGIT_PATTERN = r"(?<!\w)\d{7,15}(?!\w)"

EMAIL_RE = re.compile(EMAIL_PATTERN, re.IGNORECASE)
URL_RE = re.compile(URL_PATTERN, re.IGNORECASE)
PHONE_CANDIDATE_RE = re.compile(PHONE_CANDIDATE_PATTERN)
LONG_DIGIT_RE = re.compile(LONG_DIGIT_PATTERN)
DATE_SHAPES = (
    re.compile(r"\d{4}[-.]\d{1,2}[-.]\d{1,2}"),
    re.compile(r"\d{1,2}[-.]\d{1,2}[-.]\d{2,4}"),
)
PHONE_MIN_DIGITS = 7
PHONE_MAX_DIGITS = 15

CONTACT_CLASSES = ("email_like", "url_like", "phone_or_fax_like", "long_digit_sequence")
CLASS_DEFINITIONS = {
    "email_like": "a string value containing an address-shaped local@domain sequence",
    "url_like": "a string value containing an http(s) or www sequence; often a provenance URL, not personal contact data",
    "phone_or_fax_like": "a string value containing a separator-formatted sequence of 7 to 15 digits after date-shaped candidates are excluded",
    "long_digit_sequence": "a string value containing a contiguous sequence of 7 to 15 digits not already inside a phone/fax-like candidate; this may be an identifier rather than contact data",
}
PROVENANCE_CLASS_DEFINITIONS = {
    "aggregate_metrics": "aggregate study output; no row-level answer payload is expected",
    "committed_evidence": "tracked evidence or evidence metadata in the repository",
    "funsd_derived": "content derived from, or metadata about content derived from, the pinned FUNSD archive",
    "ocr_box_diagnostic": "OCR output read at annotator-supplied answer boxes; diagnostic, not a reader arm",
    "ocr_reader_prediction": "row-level OCR reader answer strings derived from test scans",
    "recorded_vlm_completion": "recorded model completion strings; inference is replayed, not regenerated, by scoring",
    "row_level_reader_output": "one JSONL row per scored item or control item",
    "runtime_metadata": "record metadata such as package versions and timing, with no answer payload expected",
    "unclassified_funsd_file": "a file in scope whose payload shape is not known; scanned fail-closed over every string value",
}


def _canonical(obj: Any) -> str:
    return json.dumps(obj, indent=2, sort_keys=True) + "\n"


def _digest_text(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()


def _regex_spec() -> dict[str, Any]:
    return {
        "version": SCANNER_VERSION,
        "patterns": {
            "email_like": EMAIL_PATTERN,
            "url_like": URL_PATTERN,
            "phone_or_fax_like_candidate": PHONE_CANDIDATE_PATTERN,
            "long_digit_sequence": LONG_DIGIT_PATTERN,
        },
        "phone_or_fax_like_validation": {
            "min_digits": PHONE_MIN_DIGITS,
            "max_digits": PHONE_MAX_DIGITS,
            "requires_separator_or_telephone_punctuation": True,
            "excluded_date_shapes": ["four-digit year first with dash/dot separators", "one/two-digit day or month first with dash/dot separators"],
        },
        "counting_unit": "string value with at least one class match; classes overlap",
    }


REGEX_SHA256 = _digest_text(json.dumps(_regex_spec(), sort_keys=True))


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def _iter_strings(obj: Any):
    if isinstance(obj, str):
        yield obj
    elif isinstance(obj, list):
        for x in obj:
            yield from _iter_strings(x)
    elif isinstance(obj, dict):
        for x in obj.values():
            yield from _iter_strings(x)


def _is_date_shape(candidate: str) -> bool:
    compact = re.sub(r"[()\s]", "", candidate).lstrip("+")
    return any(rx.fullmatch(compact) for rx in DATE_SHAPES)


def _is_phone_candidate(candidate: str) -> bool:
    digits = re.sub(r"\D", "", candidate)
    if not PHONE_MIN_DIGITS <= len(digits) <= PHONE_MAX_DIGITS:
        return False
    if _is_date_shape(candidate):
        return False
    # A contiguous digit run is counted separately as a possible identifier.
    # Telephone punctuation, whitespace, a plus or parentheses are what make
    # this class phone/fax-shaped rather than merely numeric.
    return bool(re.search(r"[+() .-]", candidate))


def _phone_spans(text: str) -> list[tuple[int, int]]:
    return [m.span() for m in PHONE_CANDIDATE_RE.finditer(text)
            if _is_phone_candidate(m.group(0))]


def contact_classes(text: str) -> dict[str, bool]:
    """Class presence in one string.  The returned value is booleans only."""
    phone_spans = _phone_spans(text)

    def in_phone(span: tuple[int, int]) -> bool:
        return any(a <= span[0] and span[1] <= b for a, b in phone_spans)

    long_digit = any(not in_phone(m.span()) for m in LONG_DIGIT_RE.finditer(text))
    return {
        "email_like": bool(EMAIL_RE.search(text)),
        "url_like": bool(URL_RE.search(text)),
        "phone_or_fax_like": bool(phone_spans),
        "long_digit_sequence": long_digit,
    }


def _scan_values(values: list[str]) -> dict[str, Any]:
    matches = {name: 0 for name in CONTACT_CLASSES}
    for text in values:
        flags = contact_classes(text)
        for name, hit in flags.items():
            matches[name] += int(hit)
    return {"string_values_scanned": len(values), "matches": matches}


def _classify(name: str) -> tuple[list[str], str, str | None]:
    """Return provenance classes, scan mode, and row payload field if fixed."""
    classes = ["committed_evidence", "funsd_derived"]
    if name == "funsd-kv-study.json":
        return classes + ["aggregate_metrics"], "none_expected", None
    if name.endswith(".meta.json"):
        return classes + ["runtime_metadata"], "none_expected", None
    if name.endswith(".jsonl"):
        classes.append("row_level_reader_output")
        if "smolvlm" in name:
            return classes + ["recorded_vlm_completion"], "payload_field", "completion"
        if "-ocr-" in name:
            extra = ["ocr_box_diagnostic"] if "goldbox" in name else []
            return classes + ["ocr_reader_prediction"] + extra, "payload_field", "prediction"
        return classes + ["unclassified_funsd_file"], "all_strings", None
    return classes + ["unclassified_funsd_file"], "all_strings", None


def _scan_file(path: Path, results_dir: Path) -> dict[str, Any]:
    data = path.read_bytes()
    classes, mode, payload_field = _classify(path.name)
    entry: dict[str, Any] = {
        "path": path.relative_to(results_dir.parent).as_posix(),
        "sha256": hashlib.sha256(data).hexdigest(),
        "bytes": len(data),
        "provenance_classes": classes,
        "payload_scan": {"mode": mode, "field": payload_field},
    }
    values: list[str] = []
    missing = 0
    if path.suffix == ".jsonl":
        rows = [json.loads(line) for line in data.decode().splitlines() if line.strip()]
        entry["format"] = "jsonl"
        entry["row_count"] = len(rows)
        if mode == "payload_field":
            assert payload_field is not None
            for row in rows:
                value = row.get(payload_field) if isinstance(row, dict) else None
                if isinstance(value, str):
                    values.append(value)
                else:
                    missing += 1
        elif mode == "all_strings":
            values = [s for row in rows for s in _iter_strings(row)]
    elif path.suffix == ".json":
        obj = json.loads(data.decode())
        entry["format"] = "json"
        entry["document_count"] = 1
        if mode == "all_strings":
            values = list(_iter_strings(obj))
    else:
        entry["format"] = "bytes"
        if mode == "all_strings":
            values = [data.decode(errors="replace")]
    scan = _scan_values(values)
    entry["payload_scan"].update({
        "payload_values_missing_or_nonstring": missing,
        **scan,
    })
    return entry


def compute(results_dir: Path = RESULTS) -> dict[str, Any]:
    """Compute the deterministic surface.  No matched value is retained."""
    results_dir = results_dir.resolve()
    paths = sorted(p for p in results_dir.glob(GLOB) if p.is_file())
    if not paths:
        raise ValueError(f"no FUNSD-derived files matched {results_dir / GLOB}")
    files = [_scan_file(p, results_dir) for p in paths]
    total_matches = {name: 0 for name in CONTACT_CLASSES}
    for entry in files:
        for name in CONTACT_CLASSES:
            total_matches[name] += entry["payload_scan"]["matches"][name]
    out = {
        "schema": "habeas-funsd-derived-privacy-v1",
        "purpose": "artifact-adjacent disclosure and drift control for committed FUNSD-derived rows",
        "scope": {
            "directory": "results",
            "include_glob": GLOB,
            "row_payload_fields": {"ocr_reader_prediction": "prediction", "recorded_vlm_completion": "completion"},
            "unknown_files_scan": "every string value",
            "not_a_proof_of_absence": True,
        },
        "scanner": {
            "version": SCANNER_VERSION,
            "regex_sha256": REGEX_SHA256,
            "classes": {name: {"definition": CLASS_DEFINITIONS[name]} for name in CONTACT_CLASSES},
            "provenance_class_definitions": PROVENANCE_CLASS_DEFINITIONS,
            "limitations": [
                "counts pattern classes only and never republishes a matched value",
                "person names, postal addresses, signatures and other handwritten or printed personal data are not reliably detectable by this scanner",
                "a zero count is not proof of absence and a nonzero count is not proof that a value identifies or contacts a person",
                "the scan does not assess licence compliance, minimization, retention necessity, or whether future evidence should be redacted",
            ],
        },
        "summary": {
            "file_count": len(files),
            "jsonl_row_count": sum(int(f.get("row_count", 0)) for f in files),
            "json_document_count": sum(int(f.get("document_count", 0)) for f in files),
            "string_values_scanned": sum(int(f["payload_scan"]["string_values_scanned"]) for f in files),
            "payload_values_missing_or_nonstring": sum(int(f["payload_scan"]["payload_values_missing_or_nonstring"]) for f in files),
            "class_match_counts": total_matches,
        },
        "files": files,
        "provenance": {
            "corpus": "FUNSD",
            "upstream_url": FUNSD_URL,
            "upstream_sha256": FUNSD_SHA256,
            "terms_url": FUNSD_TERMS,
            "terms_summary": "non-commercial research and educational use",
            "protocol_decision": "docs/DECISIONS.md, 2026-12-03, Real scanned forms",
            "notice": "results/FUNSD-NOTICE.md",
            "documentation": "docs/FUNSD.md",
        },
        "privacy_posture": {
            "personal_looking_or_contact_shaped_strings": "may be present in row-level reader answer and completion strings",
            "raw_strings_are_retained_for": "independent exact/ANLS rescoring and audit replay of committed rows",
            "redaction_or_transformation": "not performed in this artifact or lane",
            "policy_decision_deferred_to": "maintainer/legal/data-use decision",
        },
    }
    return json.loads(json.dumps(out))


def canonical_bytes(results_dir: Path = RESULTS) -> bytes:
    return _canonical(compute(results_dir)).encode()


def write_artifact(path: Path = OUT, results_dir: Path = RESULTS) -> None:
    path.write_bytes(canonical_bytes(results_dir))


def check_artifact(path: Path = OUT, results_dir: Path = RESULTS) -> None:
    got = canonical_bytes(results_dir)
    want = path.read_bytes()
    if got != want:
        raise SystemExit(f"{path} differs from regenerated FUNSD privacy surface")


@click.command()
@click.option("--results", "results_dir", default=str(RESULTS), type=click.Path(path_type=Path))
@click.option("--out", "out_path", default=None, type=click.Path(path_type=Path))
@click.option("--check", "check_path", default=None, type=click.Path(path_type=Path))
def cli(results_dir: Path, out_path: Path | None, check_path: Path | None) -> None:
    if check_path:
        check_artifact(check_path, results_dir)
        click.echo(f"ok: {check_path} is byte-identical")
        return
    data = canonical_bytes(results_dir)
    if out_path:
        out_path.write_bytes(data)
        click.echo(f"wrote {out_path}")
    else:
        click.echo(data.decode(), nl=False)


if __name__ == "__main__":
    cli()
