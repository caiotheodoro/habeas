import ast
import base64
import hashlib
import json
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
SCRIPT_REL = Path("scripts/adversarial_input_review.py")
SOURCE_REL = Path("results/adversarial-suite.json")
BUNDLE_REL = Path("governance/adversarial-suite/v1/structured-text-inputs.json")
REVIEW_REL = Path("governance/adversarial-suite/v1/input-review.md")
RELS = (SCRIPT_REL, SOURCE_REL, BUNDLE_REL, REVIEW_REL)
PINNED_INPUT_SHA256 = "2ac910ff823ac96fc980e84e3fd2a1bd1e0f90dac3906d6b1a3a3bc439dce28e"
EMPTY_SHA256 = "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"
IMPORT_WHITELIST = {"ast", "base64", "binascii", "hashlib", "json", "pathlib", "sys"}


def canonical_bytes(obj):
    return (
        json.dumps(obj, indent=2, sort_keys=True, ensure_ascii=False, allow_nan=False) + "\n"
    ).encode("utf-8")


def copy_review_tree(tmp_path):
    for rel in RELS:
        target = tmp_path / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes((REPO / rel).read_bytes())
    return tmp_path


def run_harness(root, command="check"):
    return subprocess.run(
        [sys.executable, str(root / SCRIPT_REL), command],
        capture_output=True,
        check=False,
    )


def load_bundle(root):
    return json.loads((root / BUNDLE_REL).read_text(encoding="utf-8"))


def write_bundle(root, obj):
    (root / BUNDLE_REL).write_bytes(canonical_bytes(obj))


def mutate_bundle(root, mutation):
    obj = load_bundle(root)
    mutation(obj)
    write_bundle(root, obj)


def assert_fails_closed(result):
    assert result.returncode != 0
    assert result.stdout == b""
    assert result.stderr.startswith(b"input review failure: ")


def assert_mutation_fails(tmp_path, mutation):
    root = copy_review_tree(tmp_path)
    mutate_bundle(root, mutation)
    assert_fails_closed(run_harness(root))


def test_pinned_input_artifact_and_exact_case_order():
    raw = (REPO / SOURCE_REL).read_bytes()
    assert hashlib.sha256(raw).hexdigest() == PINNED_INPUT_SHA256
    source = json.loads(raw.decode("utf-8"))
    bundle = json.loads((REPO / BUNDLE_REL).read_text(encoding="utf-8"))
    source_ids = [case["case_id"] for case in source["cases"]]
    bundle_ids = [case["case_id"] for case in bundle["cases"]]
    assert len(source_ids) == 142
    assert len(set(source_ids)) == 142
    assert bundle_ids == source_ids


def test_check_passes_on_exact_copied_tree_and_creates_no_file(tmp_path):
    root = copy_review_tree(tmp_path)
    before = {
        str(path.relative_to(root)): hashlib.sha256(path.read_bytes()).hexdigest()
        for path in sorted(root.rglob("*"))
        if path.is_file()
    }
    result = run_harness(root)
    after = {
        str(path.relative_to(root)): hashlib.sha256(path.read_bytes()).hexdigest()
        for path in sorted(root.rglob("*"))
        if path.is_file()
    }
    assert result.returncode == 0, result.stderr.decode("utf-8")
    assert b'"status": "ok"' in result.stdout
    assert after == before


def test_emit_and_render_are_byte_identical_across_fresh_invocations(tmp_path):
    root = copy_review_tree(tmp_path)
    emit_one = run_harness(root, "emit")
    emit_two = run_harness(root, "emit")
    render_one = run_harness(root, "render")
    render_two = run_harness(root, "render")
    assert emit_one.returncode == emit_two.returncode == 0
    assert render_one.returncode == render_two.returncode == 0
    assert emit_one.stdout == emit_two.stdout == (root / BUNDLE_REL).read_bytes()
    assert render_one.stdout == render_two.stdout == (root / REVIEW_REL).read_bytes()


def test_static_import_whitelist_and_no_file_writing_mode():
    tree = ast.parse((REPO / SCRIPT_REL).read_text(encoding="utf-8"))
    imports = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            imports.update(alias.name.split(".")[0] for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            assert node.module is not None and not node.level
            imports.add(node.module.split(".")[0])
    assert imports == IMPORT_WHITELIST
    forbidden_imports = {
        "habeas_model",
        "habeas_forge",
        "random",
        "secrets",
        "socket",
        "urllib",
        "requests",
        "pydantic",
    }
    assert imports.isdisjoint(forbidden_imports)
    for node in ast.walk(tree):
        assert not (isinstance(node, ast.Name) and node.id in {"open", "eval", "exec", "__import__"})
        assert not (isinstance(node, ast.Attribute) and node.attr in {"write_bytes", "write_text"})


def test_all_inputs_decode_and_hash_and_wrong_and_blank_relationships():
    source = json.loads((REPO / SOURCE_REL).read_text(encoding="utf-8"))
    bundle = json.loads((REPO / BUNDLE_REL).read_text(encoding="utf-8"))
    by_id = {case["case_id"]: case for case in bundle["cases"]}
    label_digests = {case["label_sha256"] for case in source["cases"]}
    assert len(by_id) == 142
    for position, case in enumerate(bundle["cases"]):
        source_case = source["cases"][position]
        decoded = {}
        for kind in ("linked", "wrong_case", "blank_input"):
            item = case["inputs"][kind]
            assert len(item["base64"]) % 4 == 0
            raw = base64.b64decode(item["base64"], validate=True)
            assert base64.b64encode(raw).decode("ascii") == item["base64"]
            raw.decode("utf-8", errors="strict")
            assert hashlib.sha256(raw).hexdigest() == item["sha256"]
            assert item["sha256"] == source_case["input_bindings"][kind]["structured_text"]
            assert item["sha256"] not in label_digests
            decoded[kind] = raw
        assert decoded["blank_input"] == b""
        assert hashlib.sha256(decoded["blank_input"]).hexdigest() == EMPTY_SHA256
        source_id = case["inputs"]["wrong_case"]["source_case_id"]
        assert source_id == source_case["input_bindings"]["wrong_case"]["source_case_id"]
        assert decoded["wrong_case"] == base64.b64decode(
            by_id[source_id]["inputs"]["linked"]["base64"], validate=True
        )


def test_mutation_payload_byte_change_fails_closed(tmp_path):
    def mutation(obj):
        item = obj["cases"][0]["inputs"]["linked"]
        raw = bytearray(base64.b64decode(item["base64"], validate=True))
        raw[0] = ord("X") if raw[0] != ord("X") else ord("Y")
        item["base64"] = base64.b64encode(bytes(raw)).decode("ascii")
        item["sha256"] = hashlib.sha256(bytes(raw)).hexdigest()

    assert_mutation_fails(tmp_path, mutation)


def test_mutation_case_reordering_fails_closed(tmp_path):
    def mutation(obj):
        obj["cases"][0], obj["cases"][1] = obj["cases"][1], obj["cases"][0]

    assert_mutation_fails(tmp_path, mutation)


def test_mutation_missing_case_id_fails_closed(tmp_path):
    def mutation(obj):
        del obj["cases"][0]

    assert_mutation_fails(tmp_path, mutation)


def test_mutation_extra_case_id_fails_closed(tmp_path):
    def mutation(obj):
        extra = json.loads(json.dumps(obj["cases"][-1]))
        extra["case_id"] = "extra-case"
        obj["cases"].append(extra)

    assert_mutation_fails(tmp_path, mutation)


def test_mutation_duplicate_case_id_fails_closed(tmp_path):
    def mutation(obj):
        obj["cases"][-1] = json.loads(json.dumps(obj["cases"][0]))

    assert_mutation_fails(tmp_path, mutation)


def test_mutation_wrong_source_substitution_fails_closed(tmp_path):
    def mutation(obj):
        first = obj["cases"][0]
        named_source = first["inputs"]["wrong_case"]["source_case_id"]
        other = next(case for case in obj["cases"] if case["case_id"] != named_source)
        replacement = other["inputs"]["linked"]
        first["inputs"]["wrong_case"]["base64"] = replacement["base64"]
        first["inputs"]["wrong_case"]["sha256"] = replacement["sha256"]

    assert_mutation_fails(tmp_path, mutation)


def test_mutation_blank_substitution_fails_closed(tmp_path):
    def mutation(obj):
        first = obj["cases"][0]
        first["inputs"]["blank_input"] = dict(first["inputs"]["linked"])

    assert_mutation_fails(tmp_path, mutation)


def test_mutation_schema_key_drift_fails_closed(tmp_path):
    def mutation(obj):
        obj["unexpected"] = True

    assert_mutation_fails(tmp_path, mutation)


def test_mutation_malformed_base64_fails_closed(tmp_path):
    def mutation(obj):
        obj["cases"][0]["inputs"]["linked"]["base64"] = "!!!!"

    root = copy_review_tree(tmp_path)
    mutate_bundle(root, mutation)
    result = run_harness(root)
    assert_fails_closed(result)
    assert b"malformed base64" in result.stderr


def test_mutation_noncanonical_base64_fails_closed(tmp_path):
    def mutation(obj):
        obj["cases"][0]["inputs"]["blank_input"]["base64"] = "YR=="

    root = copy_review_tree(tmp_path)
    mutate_bundle(root, mutation)
    result = run_harness(root)
    assert_fails_closed(result)
    assert b"noncanonical base64" in result.stderr


def test_mutation_digest_mismatch_fails_closed(tmp_path):
    def mutation(obj):
        obj["cases"][0]["inputs"]["linked"]["sha256"] = "0" * 64

    assert_mutation_fails(tmp_path, mutation)


def test_mutation_duplicate_keys_fails_closed(tmp_path):
    root = copy_review_tree(tmp_path)
    path = root / BUNDLE_REL
    raw = path.read_bytes()
    needle = b'{\n  "artifact_role":'
    replacement = (
        b'{\n  "artifact_role": "structured_text_input_bytes_review_only",\n'
        b'  "artifact_role":\n'
    )
    assert raw.startswith(needle)
    path.write_bytes(raw.replace(needle, replacement, 1))
    result = run_harness(root)
    assert_fails_closed(result)
    assert b"duplicate JSON object key" in result.stderr


def test_mutation_malformed_utf8_fails_closed(tmp_path):
    def mutation(obj):
        obj["cases"][0]["inputs"]["linked"]["base64"] = base64.b64encode(b"\xff").decode("ascii")

    root = copy_review_tree(tmp_path)
    mutate_bundle(root, mutation)
    result = run_harness(root)
    assert_fails_closed(result)
    assert b"not strict UTF-8" in result.stderr


def test_input_review_markdown_is_exactly_rendered_and_bounded():
    text = (REPO / REVIEW_REL).read_text(encoding="utf-8")
    assert "mechanical byte/hash consistency only" in text
    assert "does not establish semantic correctness" in text
    assert "artifact acceptance by the owner" in text
    assert "measurement, evidence, an outcome" in text
    assert "practitioner validation, legal validation, or external truth" in text
    assert "Questions reserved for owner/maintainer decision and not answered here:" in text
