"""Mechanical structured-text input-byte reviewer for the adversarial suite.

This script is deliberately data-only and standard-library-only.  It never
writes files: `emit` and `render` write bytes to stdout, and `check` is
read-only apart from writing its short status report to stdout.
"""

import ast
import base64
import binascii
import hashlib
import json
import sys
from pathlib import Path

PINNED_INPUT_SHA256 = "2ac910ff823ac96fc980e84e3fd2a1bd1e0f90dac3906d6b1a3a3bc439dce28e"
EMPTY_SHA256 = "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
EXPECTED_CASE_COUNT = 142
SCHEMA = "habeas.adversarial-suite-input-bytes/v1"
IMPORT_WHITELIST = {"ast", "base64", "binascii", "hashlib", "json", "pathlib", "sys"}
INPUT_KINDS = ("blank_input", "linked", "wrong_case")
ROOT = Path(__file__).resolve().parent.parent
SOURCE_PATH = ROOT / "results" / "adversarial-suite.json"
BUNDLE_PATH = ROOT / "governance" / "adversarial-suite" / "v1" / "structured-text-inputs.json"
REVIEW_PATH = ROOT / "governance" / "adversarial-suite" / "v1" / "input-review.md"


class ReviewFailure(ValueError):
    """A closed mechanical-review failure."""


def fail(message):
    raise ReviewFailure(message)


def canonical_json_bytes(obj):
    return (
        json.dumps(obj, indent=2, sort_keys=True, ensure_ascii=False, allow_nan=False) + "\n"
    ).encode("utf-8")


def sha256_hex(data):
    return hashlib.sha256(data).hexdigest()


def unique_object(pairs):
    out = {}
    for key, value in pairs:
        if key in out:
            fail(f"duplicate JSON object key: {key}")
        out[key] = value
    return out


def load_json_bytes(path, label):
    try:
        raw = path.read_bytes()
    except OSError as exc:
        fail(f"{label}: cannot read bytes: {exc}")
    try:
        text = raw.decode("utf-8", errors="strict")
    except UnicodeDecodeError:
        fail(f"{label}: file bytes are not strict UTF-8")
    try:
        obj = json.loads(text, object_pairs_hook=unique_object)
    except ReviewFailure:
        raise
    except json.JSONDecodeError as exc:
        fail(f"{label}: malformed JSON: {exc}")
    if not isinstance(obj, dict):
        fail(f"{label}: top-level JSON value is not an object")
    return obj, raw


def exact_keys(obj, expected, context):
    if set(obj) != set(expected):
        fail(f"{context}: schema/key drift")


def require_hex_digest(value, context):
    if not isinstance(value, str) or len(value) != 64:
        fail(f"{context}: digest is not 64 lowercase hexadecimal characters")
    for char in value:
        if char not in "0123456789abcdef":
            fail(f"{context}: digest is not 64 lowercase hexadecimal characters")


def decode_input(value, context):
    if not isinstance(value, str):
        fail(f"{context}: base64 input is not a string")
    if len(value) % 4 != 0:
        fail(f"{context}: base64 input is not strict padded RFC 4648")
    try:
        ascii_value = value.encode("ascii")
    except UnicodeEncodeError:
        fail(f"{context}: base64 input is not ASCII")
    try:
        decoded = base64.b64decode(ascii_value, validate=True)
    except binascii.Error:
        fail(f"{context}: malformed base64 input")
    if base64.b64encode(decoded).decode("ascii") != value:
        fail(f"{context}: noncanonical base64 input")
    try:
        decoded.decode("utf-8", errors="strict")
    except UnicodeDecodeError:
        fail(f"{context}: decoded input bytes are not strict UTF-8")
    return decoded


def user_content(form):
    docs = "; ".join(
        "List {}: {} #{} exp {}".format(
            doc["list_type"], doc["doc_type"], doc["number"], doc["expiration"] or "n/a"
        )
        for doc in form["documents"]
    )
    lines = [
        "Form I-9 edition: {}".format(form["edition"]),
        "Hire date: {}   Section 2 date: {}".format(form["hire_date"], form["section2_date"]),
        "Section 1 complete: {}".format(form["section1_complete"]),
        # This is the frozen prompt-serialization label, reproduced as data
        # construction knowledge only; this harness does not import its source.
        "Habeasation category: {}".format(form["habeasation_category"]),
        "Section 1 name/DOB: {} / {}".format(form["name_section1"], form["dob_section1"]),
        "Section 2 name/DOB: {} / {}".format(form["name_section2"], form["dob_section2"]),
        "Presented documents: {}".format(docs or "none"),
        "Reverified: {}   Work auth expiration: {}".format(
            form["reverified"], form["work_auth_expiration"] or "n/a"
        ),
        "Audit date: {}".format(form["audit_date"]),
    ]
    if form["remote_examination"]:
        lines.append(
            "Remote examination: E-Verify enrolled {}, copies retained {}".format(
                form["everify_enrolled"], form["remote_copies_retained"]
            )
        )
    lines.append("[document page image, base64 PNG, 300000 chars omitted]")
    return "\n".join(lines)


def load_source():
    source, source_bytes = load_json_bytes(SOURCE_PATH, "canonical input-label artifact")
    if sha256_hex(source_bytes) != PINNED_INPUT_SHA256:
        fail("canonical input-label artifact digest differs from the fixed pin")
    cases = source.get("cases")
    if not isinstance(cases, list):
        fail("canonical input-label artifact cases is not a list")
    if len(cases) != EXPECTED_CASE_COUNT:
        fail("canonical input-label artifact does not contain exactly 142 cases")
    return source, source_bytes


def input_record(raw, extra=None):
    record = {"base64": base64.b64encode(raw).decode("ascii"), "sha256": sha256_hex(raw)}
    if extra:
        record.update(extra)
    return record


def build_bundle(source):
    cases = source["cases"]
    by_id = {}
    ordered_ids = []
    for case in cases:
        case_id = case["case_id"]
        if case_id in by_id:
            fail("canonical input-label artifact has a duplicate case id")
        ordered_ids.append(case_id)
        by_id[case_id] = case

    out_cases = []
    for case_id in ordered_ids:
        case = by_id[case_id]
        linked_raw = user_content(case["task"]["form"]).encode("utf-8")
        linked_digest = case["input_bindings"]["linked"]["structured_text"]
        if sha256_hex(linked_raw) != linked_digest:
            fail(f"{case_id}: independently reconstructed linked bytes do not match canonical binding")
        wrong = case["input_bindings"]["wrong_case"]
        source_case_id = wrong["source_case_id"]
        if source_case_id not in by_id:
            fail(f"{case_id}: wrong-case source case is unknown")
        source_linked_raw = user_content(by_id[source_case_id]["task"]["form"]).encode("utf-8")
        if sha256_hex(source_linked_raw) != wrong["structured_text"]:
            fail(f"{case_id}: wrong-case canonical digest is not the named source linked digest")
        blank_raw = b""
        if sha256_hex(blank_raw) != case["input_bindings"]["blank_input"]["structured_text"]:
            fail(f"{case_id}: blank canonical binding is not empty-byte SHA-256")
        out_cases.append(
            {
                "case_id": case_id,
                "inputs": {
                    "linked": input_record(linked_raw),
                    "wrong_case": input_record(
                        source_linked_raw, {"source_case_id": source_case_id}
                    ),
                    "blank_input": input_record(blank_raw),
                },
            }
        )

    return {
        "schema": SCHEMA,
        "artifact_role": "structured_text_input_bytes_review_only",
        "status": "mechanical byte review material; no outcome",
        "source_artifact": {
            "path": "results/adversarial-suite.json",
            "sha256": PINNED_INPUT_SHA256,
            "case_count": EXPECTED_CASE_COUNT,
        },
        "emitter_profile": {
            "encoding": "UTF-8",
            "json_profile": 'json.dumps(obj, indent=2, sort_keys=True, ensure_ascii=False, allow_nan=False) + "\\n"',
            "terminal_lf_count": 1,
        },
        "cases": out_cases,
    }


def validate_bundle(bundle, source):
    exact_keys(
        bundle,
        ("schema", "artifact_role", "status", "source_artifact", "emitter_profile", "cases"),
        "input-byte supplement",
    )
    if bundle["schema"] != SCHEMA:
        fail("input-byte supplement schema drift")
    if bundle["artifact_role"] != "structured_text_input_bytes_review_only":
        fail("input-byte supplement artifact-role drift")
    if bundle["status"] != "mechanical byte review material; no outcome":
        fail("input-byte supplement status drift")
    exact_keys(
        bundle["source_artifact"], ("path", "sha256", "case_count"), "source artifact metadata"
    )
    if bundle["source_artifact"] != {
        "path": "results/adversarial-suite.json",
        "sha256": PINNED_INPUT_SHA256,
        "case_count": EXPECTED_CASE_COUNT,
    }:
        fail("source artifact metadata drift")
    exact_keys(
        bundle["emitter_profile"],
        ("encoding", "json_profile", "terminal_lf_count"),
        "emitter profile",
    )
    if bundle["emitter_profile"] != {
        "encoding": "UTF-8",
        "json_profile": 'json.dumps(obj, indent=2, sort_keys=True, ensure_ascii=False, allow_nan=False) + "\\n"',
        "terminal_lf_count": 1,
    }:
        fail("emitter profile drift")

    cases = bundle["cases"]
    if not isinstance(cases, list) or len(cases) != EXPECTED_CASE_COUNT:
        fail("input-byte supplement does not contain exactly 142 cases")
    source_cases = source["cases"]
    source_ids = [case["case_id"] for case in source_cases]
    bundle_ids = []
    label_digests = {case["label_sha256"] for case in source_cases}
    decoded = {}

    for position, case in enumerate(cases):
        if not isinstance(case, dict):
            fail(f"case position {position}: not an object")
        exact_keys(case, ("case_id", "inputs"), f"case position {position}")
        case_id = case["case_id"]
        if not isinstance(case_id, str):
            fail(f"case position {position}: case id is not a string")
        bundle_ids.append(case_id)
        exact_keys(case["inputs"], INPUT_KINDS, f"{case_id}: inputs")
        decoded[case_id] = {}
        for kind in INPUT_KINDS:
            item = case["inputs"][kind]
            expected_keys = ("base64", "sha256", "source_case_id") if kind == "wrong_case" else ("base64", "sha256")
            exact_keys(item, expected_keys, f"{case_id}: {kind}")
            require_hex_digest(item["sha256"], f"{case_id}: {kind}")
            raw = decode_input(item["base64"], f"{case_id}: {kind}")
            if sha256_hex(raw) != item["sha256"]:
                fail(f"{case_id}: {kind}: digest mismatch")
            decoded[case_id][kind] = raw
            canonical_digest = source_cases[position]["input_bindings"][kind]["structured_text"]
            if item["sha256"] != canonical_digest:
                fail(f"{case_id}: {kind}: digest differs from pinned canonical binding")
            if item["sha256"] in label_digests:
                fail(f"{case_id}: {kind}: semantic-label digest used as input-byte digest")

    if len(set(bundle_ids)) != len(bundle_ids):
        fail("input-byte supplement has duplicate case ids")
    if bundle_ids != source_ids:
        fail("input-byte supplement case order differs from pinned input-artifact order")

    for position, case in enumerate(cases):
        case_id = case["case_id"]
        blank = decoded[case_id]["blank_input"]
        if blank != b"":
            fail(f"{case_id}: blank input is not exactly the empty byte string")
        if sha256_hex(blank) != EMPTY_SHA256:
            fail(f"{case_id}: blank input does not hash to empty-SHA-256")
        wrong_item = case["inputs"]["wrong_case"]
        source_case_id = wrong_item["source_case_id"]
        canonical_source = source_cases[position]["input_bindings"]["wrong_case"]["source_case_id"]
        if source_case_id != canonical_source:
            fail(f"{case_id}: wrong-case source drift")
        if source_case_id not in decoded:
            fail(f"{case_id}: wrong-case source case is absent")
        if decoded[case_id]["wrong_case"] != decoded[source_case_id]["linked"]:
            fail(f"{case_id}: wrong-case bytes are not exactly the named source linked bytes")


def render_review_bytes(bundle_bytes):
    bundle_digest = sha256_hex(bundle_bytes)
    lines = [
        "# Adversarial structured-text input-byte mechanical review",
        "",
        "Scope: this sheet concerns mechanical byte/hash consistency only.",
        "",
        "The harness checks only these mechanical relationships:",
        "",
        "- the canonical input-label artifact path is `results/adversarial-suite.json`;",
        "- the canonical input-label artifact SHA-256 is `2ac910ff823ac96fc980e84e3fd2a1bd1e0f90dac3906d6b1a3a3bc439dce28e`;",
        "- the structured-text input-byte supplement SHA-256 is `" + bundle_digest + "`;",
        "- the supplement is UTF-8 JSON emitted as `json.dumps(obj, indent=2, sort_keys=True, ensure_ascii=False, allow_nan=False) + \"\\n\"`, with exactly one terminal LF;",
        "- byte-identical regeneration reproduces the supplement exactly;",
        "- exactly 142 cases occur in pinned input-artifact order, with no missing, duplicate, or extra case IDs;",
        "- every input is strict padded RFC 4648 base64, decodes as strict UTF-8, and hashes to its recorded SHA-256 and the pinned canonical binding;",
        "- every wrong-case byte string is exactly the linked bytes of the artifact-named source case;",
        "- every blank input is exactly `b\"\"` and hashes to the empty-SHA-256 constant;",
        "- no semantic-label digest is used as an input-byte digest;",
        "- the harness has only its closed standard-library import whitelist, no repository package/scorer/parser/oracle import, no file-writing mode, and stdout-only output.",
        "",
        "If every mechanical check passes, that establishes only mechanical byte/hash consistency. It does not establish semantic correctness, artifact acceptance by the owner, owner approval, measurement, evidence, an outcome, model behavior, practitioner validation, legal validation, or external truth.",
        "",
        "Questions reserved for owner/maintainer decision and not answered here:",
        "",
        "1. Is a small exact structured-text input-byte supplement worth reviewing as a distinct non-outcome artifact?",
        "2. Is any committed deterministic-floor comparator artifact needed before a future model measurement, or should future measurements construct/report comparators under their own registrations?",
        "3. If a comparator is ever needed, is `deterministic_floor` an acceptable evidence role distinct from fixture and model inference?",
        "4. Does `prompt-text-to-oracle` remain in scope despite the strict-envelope cause collision and parser/oracle dependency?",
        "5. What exact strict-envelope completion literals, including required non-empty evidence fields, define `flag-every-type`?",
        "6. Is exact integer-tenths/count-ratio output required, or is the existing scorer/display representation sufficient?",
        "7. If comparator bytes are needed, must they be finite materialized data, or is executable recomputation a hard requirement?",
        "8. If executable recomputation is mandatory, is the owner willing to accept the trusted-bootstrap, dependency-closure, scientific-refactor, and review burden that comes with it?",
        "",
    ]
    return ("\n".join(lines)).encode("utf-8")


def scan_script_isolation():
    try:
        script_bytes = (ROOT / "scripts" / "adversarial_input_review.py").read_bytes()
    except OSError as exc:
        fail(f"harness static scan: cannot read script bytes: {exc}")
    try:
        tree = ast.parse(script_bytes.decode("utf-8", errors="strict"))
    except (SyntaxError, UnicodeDecodeError) as exc:
        fail(f"harness static scan: script is not parseable strict UTF-8 Python: {exc}")
    imports = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                imports.add(alias.name.split(".")[0])
        elif isinstance(node, ast.ImportFrom):
            if node.module is None or node.level:
                fail("harness static scan: relative or empty import")
            imports.add(node.module.split(".")[0])
    if imports != IMPORT_WHITELIST:
        fail("harness static scan: import whitelist drift")
    for node in ast.walk(tree):
        if isinstance(node, ast.Name) and node.id in {"open", "eval", "exec", "__import__"}:
            fail("harness static scan: forbidden dynamic/file primitive present")
        if isinstance(node, ast.Attribute) and node.attr in {"write_bytes", "write_text"}:
            fail("harness static scan: file-writing primitive present")


def build_emit_bytes():
    source, _source_bytes = load_source()
    return canonical_json_bytes(build_bundle(source))


def check():
    scan_script_isolation()
    source, _source_bytes = load_source()
    expected_bundle_bytes = canonical_json_bytes(build_bundle(source))
    bundle, bundle_bytes = load_json_bytes(BUNDLE_PATH, "input-byte supplement")
    validate_bundle(bundle, source)
    if bundle_bytes != expected_bundle_bytes:
        fail("input-byte supplement is not byte-identical to canonical regeneration")
    if canonical_json_bytes(bundle) != bundle_bytes:
        fail("input-byte supplement does not use the exact emitter profile")
    expected_review = render_review_bytes(bundle_bytes)
    try:
        review_bytes = REVIEW_PATH.read_bytes()
    except OSError as exc:
        fail(f"input-review markdown: cannot read bytes: {exc}")
    if review_bytes != expected_review:
        fail("input-review markdown is not byte-identical to canonical rendering")
    return {
        "status": "ok",
        "input_artifact_sha256": PINNED_INPUT_SHA256,
        "supplement_sha256": sha256_hex(bundle_bytes),
        "case_count": EXPECTED_CASE_COUNT,
        "scope": "mechanical byte/hash consistency only",
    }


def main(argv):
    if len(argv) != 2 or argv[1] not in {"emit", "render", "check"}:
        sys.stderr.write("usage: adversarial_input_review.py emit|render|check\n")
        return 2
    try:
        if argv[1] == "emit":
            sys.stdout.buffer.write(build_emit_bytes())
        elif argv[1] == "render":
            sys.stdout.buffer.write(render_review_bytes(build_emit_bytes()))
        else:
            report = check()
            sys.stdout.write(json.dumps(report, sort_keys=True) + "\n")
    except ReviewFailure as exc:
        sys.stderr.write("input review failure: " + str(exc) + "\n")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
