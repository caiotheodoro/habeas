"""Focused execution-governance tests for the F-KV 2.0 pre-outcome harness."""

import hashlib
import json
import subprocess
import zipfile
from pathlib import Path

import pytest

from habeas_model import funsd_execution as X
from habeas_model import funsd_kie as KIE
from habeas_model import funsd_protocol_2 as P2

ROOT = Path(__file__).resolve().parents[2]


def _want(n=3):
    return [{"item_id": f"test/f/{i}", "form_id": "f", "kind": "answered", "gold": "x", "label": "x"}
            for i in range(n)]


def _write(path, rows):
    path.write_text("".join(json.dumps(r, sort_keys=True) + "\n" for r in rows))


def _row(i, payload="x"):
    return {"index": i, "item_id": f"test/f/{i}", "completion": payload, "cpu_s": 0.1}


def _git(repo: Path, *args: str) -> str:
    return subprocess.run(["git", *args], cwd=repo, check=True,
                          capture_output=True, text=True).stdout.strip()


def _hermetic_repo(tmp_path: Path) -> tuple[Path, str]:
    """A disposable git repository whose refs have no relation to the checkout's."""
    repo = tmp_path / "repo"
    repo.mkdir()
    _git(repo, "init", "-q")
    _git(repo, "config", "user.name", "hermetic fixture")
    _git(repo, "config", "user.email", "fixture@example.invalid")
    _git(repo, "config", "commit.gpgsign", "false")
    _git(repo, "config", "tag.gpgsign", "false")
    (repo / "fixture.txt").write_text("fixture\n")
    _git(repo, "add", "fixture.txt")
    _git(repo, "commit", "-q", "-m", "fixture base")
    return repo, _git(repo, "rev-parse", "HEAD")


def test_registered_protocol_target_constant_is_exact():
    assert X.FKV2_PROTOCOL_COMMIT == "15f1a4b440f0572f1e30601d7a65f97ef7e92af7"


def test_protocol_commit_accepts_exact_annotated_tag_in_hermetic_repo(tmp_path, monkeypatch):
    repo, commit = _hermetic_repo(tmp_path)
    _git(repo, "tag", "-a", X.FKV2_PROTOCOL_TAG, "-m", "fixture protocol")
    monkeypatch.setattr(X, "FKV2_PROTOCOL_COMMIT", commit)
    monkeypatch.chdir(repo)
    assert X.protocol_commit() == commit


def test_protocol_commit_fails_closed_in_hermetic_repo_when_tag_is_absent(tmp_path, monkeypatch):
    repo, commit = _hermetic_repo(tmp_path)
    monkeypatch.setattr(X, "FKV2_PROTOCOL_COMMIT", commit)
    monkeypatch.chdir(repo)
    with pytest.raises(RuntimeError, match="tag is absent"):
        X.protocol_commit()


def test_protocol_commit_fails_closed_in_hermetic_repo_when_annotated_tag_is_moved(tmp_path, monkeypatch):
    repo, first = _hermetic_repo(tmp_path)
    _git(repo, "tag", "-a", X.FKV2_PROTOCOL_TAG, "-m", "fixture protocol")
    (repo / "fixture.txt").write_text("moved target\n")
    _git(repo, "commit", "-qam", "moved fixture target")
    second = _git(repo, "rev-parse", "HEAD")
    _git(repo, "tag", "-f", "-a", X.FKV2_PROTOCOL_TAG, "-m", "moved fixture protocol", second)
    monkeypatch.setattr(X, "FKV2_PROTOCOL_COMMIT", first)
    monkeypatch.chdir(repo)
    with pytest.raises(RuntimeError, match="expected"):
        X.protocol_commit()


def test_protocol_commit_fails_closed_in_hermetic_repo_for_lightweight_tag(tmp_path, monkeypatch):
    repo, commit = _hermetic_repo(tmp_path)
    _git(repo, "tag", X.FKV2_PROTOCOL_TAG)
    monkeypatch.setattr(X, "FKV2_PROTOCOL_COMMIT", commit)
    monkeypatch.chdir(repo)
    with pytest.raises(RuntimeError, match="lightweight"):
        X.protocol_commit()


def test_meta_carries_protocol_commit_from_provenance_seam(tmp_path, monkeypatch):
    monkeypatch.setattr(KIE, "_protocol_commit", lambda: X.FKV2_PROTOCOL_COMMIT)
    out = tmp_path / "rows.jsonl"
    meta = KIE._meta_common(str(out), [], 0, {})
    assert meta["protocol_commit"] == X.FKV2_PROTOCOL_COMMIT
    assert json.loads((tmp_path / "rows.jsonl.meta.json").read_text())["protocol_commit"] == X.FKV2_PROTOCOL_COMMIT


def test_smolvlm_registered_meta_writes_exact_protocol_commit():
    src = (ROOT / "model" / "src" / "habeas_model" / "funsd_kv.py").read_text()
    assert 'meta["protocol_commit"] = protocol_commit()' in src
    assert 'if registered:' in src


def test_registered_output_file_set_is_exact_and_commands_bind_output_paths(monkeypatch):
    monkeypatch.chdir(ROOT / "model")
    assert set(P2.FILES.values()) == {
        "funsd-kv2/smolvlm500m-test-all.jsonl",
        "funsd-kv2/donut-docvqa-test.jsonl",
        "funsd-kv2/donut-docvqa-test-wrong-image.jsonl",
        "funsd-kv2/donut-docvqa-test-blank-image.jsonl",
        "funsd-kv2/layoutlmv3-funsd-test.jsonl"}
    plan = X.execution_commands("python")
    assert [x["arm"] for x in plan] == ["smolvlm500m", "donut_docvqa",
                                        "donut_docvqa_wrong_image", "donut_docvqa_blank_image",
                                        "layoutlmv3_funsd_rule"]
    for spec in plan:
        rel = P2.FILES[spec["arm"]]
        assert "../results/" + rel in spec["command"]
        assert X.registered_file_for_output("../results/" + rel) == spec["arm"]
        assert "--threads 4" in spec["command"] and "--order-seed 20261203" in spec["command"]


def test_canonical_output_binding_rejects_external_suffix_lexical_and_symlink_escape(tmp_path, monkeypatch):
    root = (tmp_path / "repo").resolve()
    (root / "model").mkdir(parents=True)
    (root / "results").mkdir()
    rel = P2.FILES["smolvlm500m"]
    monkeypatch.setattr(X, "_repo_root", lambda: root)
    monkeypatch.chdir(root / "model")
    assert X.registered_file_for_output("../results/" + rel) == "smolvlm500m"
    assert X.registered_file_for_output(str(root / "results" / rel)) == "smolvlm500m"
    external = tmp_path / "external" / "results" / rel
    external.parent.mkdir(parents=True)
    assert X.registered_file_for_output(str(external)) is None
    assert X.registered_file_for_output("../results/../results/" + rel) is None
    assert X.registered_file_for_output("../results/./" + rel) is None
    (root / "results").rmdir()
    (root / "results").symlink_to(tmp_path / "external" / "results", target_is_directory=True)
    assert X.registered_file_for_output("../results/" + rel) is None
    assert X.registered_file_for_output(str(root / "results" / rel)) is None


def _funsd_fixture(tmp_path, monkeypatch):
    root = tmp_path / "funsd"
    dataset = root / "dataset"
    files = {
        "testing_data/annotations/f.json": b'{"form": []}',
        "testing_data/images/f.png": b"png-bytes",
        "training_data/annotations/t.json": b'{"form": []}',
    }
    root.mkdir(parents=True)
    zpath = root / "dataset.zip"
    with zipfile.ZipFile(zpath, "w") as z:
        for rel, data in files.items():
            z.writestr("dataset/" + rel, data)
    for rel, data in files.items():
        path = dataset / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(data)
    monkeypatch.setattr(X, "FUNSD_SHA256", hashlib.sha256(zpath.read_bytes()).hexdigest())
    return root, files


def test_invocation_input_binding_accepts_exact_archive_and_extraction(tmp_path, monkeypatch):
    root, files = _funsd_fixture(tmp_path, monkeypatch)
    assert X.require_registered_inputs(str(root)) == {"files": len(files), "bytes": sum(map(len, files.values()))}


def test_invocation_input_binding_rejects_mutated_archive_mutated_missing_or_extra_input(tmp_path, monkeypatch):
    root, files = _funsd_fixture(tmp_path, monkeypatch)
    zpath = root / "dataset.zip"
    original = zpath.read_bytes()
    zpath.write_bytes(original + b"mutated")
    with pytest.raises(SystemExit, match="dataset.zip sha256"):
        X.require_registered_inputs(str(root))

    root, files = _funsd_fixture(tmp_path / "missing-archive", monkeypatch)
    (root / "dataset.zip").unlink()
    with pytest.raises(SystemExit, match="absent"):
        X.require_registered_inputs(str(root))

    root, files = _funsd_fixture(tmp_path / "second", monkeypatch)
    (root / "dataset" / "testing_data" / "images" / "f.png").write_bytes(b"mutated")
    with pytest.raises(SystemExit, match="bytes differ"):
        X.require_registered_inputs(str(root))

    root, files = _funsd_fixture(tmp_path / "third", monkeypatch)
    (root / "dataset" / "testing_data" / "annotations" / "f.json").unlink()
    with pytest.raises(SystemExit, match="file set differs"):
        X.require_registered_inputs(str(root))

    root, files = _funsd_fixture(tmp_path / "fourth", monkeypatch)
    (root / "dataset" / "training_data" / "annotations" / "extra.json").write_text("{}")
    with pytest.raises(SystemExit, match="file set differs"):
        X.require_registered_inputs(str(root))


def test_invocation_input_binding_rejects_symlinked_corpus_file_and_bad_ocr(tmp_path, monkeypatch):
    root, files = _funsd_fixture(tmp_path, monkeypatch)
    target = root / "dataset" / "testing_data" / "images" / "f.png"
    outside = tmp_path / "outside.png"
    outside.write_bytes(b"png-bytes")
    target.unlink()
    target.symlink_to(outside)
    with pytest.raises(SystemExit, match="symlinked file"):
        X.require_registered_inputs(str(root))

    root, files = _funsd_fixture(tmp_path / "second", monkeypatch)
    ocr = root / "ocr-rapidocr-test.jsonl"
    ocr.write_bytes(b"{}\n")
    monkeypatch.setattr(X, "REQUIRED_OCR_TEST_SHA256", hashlib.sha256(b"{}\n").hexdigest())
    assert X.require_registered_inputs(str(root), str(ocr))["files"] == len(files)
    ocr.write_bytes(b"mutated\n")
    with pytest.raises(SystemExit, match="OCR input sha256"):
        X.require_registered_inputs(str(root), str(ocr))


def test_registered_offline_environment_is_exact_and_fails_closed(monkeypatch):
    monkeypatch.delenv("HF_HUB_OFFLINE", raising=False)
    monkeypatch.delenv("TRANSFORMERS_OFFLINE", raising=False)
    with pytest.raises(SystemExit, match="offline model loading"):
        X.require_offline_environment()
    monkeypatch.setenv("HF_HUB_OFFLINE", "1")
    monkeypatch.setenv("TRANSFORMERS_OFFLINE", "0")
    with pytest.raises(SystemExit, match="TRANSFORMERS_OFFLINE"):
        X.require_offline_environment()
    monkeypatch.setenv("TRANSFORMERS_OFFLINE", "1")
    X.require_offline_environment()


def test_registered_recorders_wire_controls_before_model_loading_and_recheck_before_inference():
    kv = (ROOT / "model" / "src" / "habeas_model" / "funsd_kv.py").read_text()
    kie = (ROOT / "model" / "src" / "habeas_model" / "funsd_kie.py").read_text()
    vlm = kv[kv.index("def vlm_record("):kv.index("@cli.command()", kv.index("def vlm_record("))]
    assert vlm.index("require_offline_environment()") < vlm.index("AutoProcessor.from_pretrained")
    assert vlm.count("require_registered_inputs(root)") == 2
    assert vlm.rindex("require_registered_inputs(root)") > vlm.index("AutoModelForVision2Seq.from_pretrained")
    donut = kie[kie.index("def donut_record("):kie.index("def _layout_words")]
    assert donut.index("require_offline_environment()") < donut.index("DonutProcessor.from_pretrained")
    assert donut.count("require_registered_inputs(root)") == 2
    assert donut.rindex("require_registered_inputs(root)") > donut.index("VisionEncoderDecoderModel.from_pretrained")
    layout = kie[kie.index("def layoutlmv3_record("):kie.index("# --- train-split pilot")]
    assert layout.index("require_offline_environment()") < layout.index("LayoutLMv3ImageProcessor.from_pretrained")
    assert layout.count("require_registered_inputs(root, ocr_path)") == 2
    assert layout.rindex("require_registered_inputs(root, ocr_path)") > layout.index("pages =")
    assert layout.rindex("require_registered_inputs(root, ocr_path)") < layout.index('with open(out, "a")')


def test_output_shape_binding_rejects_wrong_smolvlm_and_layout_invocations():
    good_smol = {"split": "test", "condition": "image", "n_forms": 50,
                 "order_seed": P2.VLM_ORDER_SEED, "max_new_tokens": 24,
                 "model": P2.VLM_MODEL, "revision": P2.VLM_REVISION, "threads": 4,
                 "output_arm": "smolvlm500m"}
    X.require_smolvlm_fkv2(good_smol)
    with pytest.raises(SystemExit, match="not the registered"):
        X.require_smolvlm_fkv2(dict(good_smol, n_forms=20))
    with pytest.raises(SystemExit, match="not the registered"):
        X.require_smolvlm_fkv2(dict(good_smol, revision="0" * 40))
    good_layout = {"split": "test", "n_forms": 50, "threads": 4,
                   "order_seed": P2.VLM_ORDER_SEED,
                   "ocr_sha256": X.REQUIRED_OCR_TEST_SHA256,
                   "output_arm": "layoutlmv3_funsd_rule"}
    X.require_kie_fkv2("layoutlmv3_funsd_rule", good_layout)
    with pytest.raises(SystemExit, match="50 forms"):
        X.require_kie_fkv2("layoutlmv3_funsd_rule", dict(good_layout, n_forms=8))
    with pytest.raises(SystemExit, match="OCR input hash"):
        X.require_kie_fkv2("layoutlmv3_funsd_rule", dict(good_layout, ocr_sha256="0" * 64))


def test_registered_runtime_is_exact_and_fails_closed():
    X.require_runtime_versions("2.15.0+cpu", "4.49.0")
    with pytest.raises(SystemExit, match="expected torch"):
        X.require_runtime_versions("2.5.1+cpu", "4.49.0")
    with pytest.raises(SystemExit, match="expected torch"):
        X.require_runtime_versions("2.15.0+cpu", "4.50.0")


def test_resume_requires_explicit_attestation_and_accepts_only_exact_prefix(tmp_path):
    want = _want()
    path = tmp_path / "rows.jsonl"
    _write(path, [_row(0)])
    with pytest.raises(SystemExit, match="fresh registered run refuses"):
        X.resume_done(str(path), want, completion=True, allow_resume=False)
    done = X.resume_done(str(path), want, completion=True, allow_resume=True)
    assert list(done) == [want[0]["item_id"]]


def test_stale_or_inconsistent_meta_fails_closed(tmp_path):
    want = _want()
    out = tmp_path / "rows.jsonl"
    (tmp_path / "rows.jsonl.meta.json").write_text("{}")
    with pytest.raises(SystemExit, match="stale meta"):
        X.resume_done(str(out), want, completion=True, allow_resume=True)
    (tmp_path / "rows.jsonl.meta.json").unlink()
    _write(out, [_row(0)])
    (tmp_path / "rows.jsonl.meta.json").write_text("{}")
    with pytest.raises(SystemExit, match="incomplete record has meta"):
        X.resume_done(str(out), want, completion=True, allow_resume=True)


def test_required_record_meta_must_carry_exact_protocol_commit(tmp_path):
    X.require_protocol_meta(str(tmp_path / "rows.jsonl"), {"protocol_commit": X.FKV2_PROTOCOL_COMMIT})
    with pytest.raises(SystemExit, match="protocol_commit"):
        X.require_protocol_meta(str(tmp_path / "rows.jsonl"), {})


def test_inherited_exact_smolvlm_rows_are_rejected(tmp_path):
    want = _want()
    inherited = tmp_path / "inherited.jsonl"
    rows = [_row(0, payload="copied"), dict(_row(1), wall_s=9.0)]
    _write(inherited, rows)
    out = tmp_path / "new.jsonl"
    _write(out, [rows[0]])
    with pytest.raises(SystemExit, match="inherited 98-row"):
        X.resume_done(str(out), want, completion=True, allow_resume=True,
                      inherited_path=str(inherited))
    altered = dict(rows[0], cpu_s=0.2)
    _write(out, [altered])
    assert X.resume_done(str(out), want, completion=True, allow_resume=True,
                         inherited_path=str(inherited))


@pytest.mark.parametrize("bad,match", [
    ("not json\n", "invalid JSON"),
    ("\n", "blank line"),
    (json.dumps({"index": 0, "completion": "x"}) + "\n", "string item_id"),
    (json.dumps({"index": 1, "item_id": "test/f/0", "completion": "x"}) + "\n", "wrong index"),
    (json.dumps({"index": 0, "item_id": "test/f/0"}) + "\n", "no string completion"),
    (json.dumps({"index": 0, "item_id": "test/zz/0", "completion": "x"}) + "\n", "not registered"),
])
def test_malformed_incomplete_or_unregistered_output_invalidates(tmp_path, bad, match):
    path = tmp_path / "rows.jsonl"
    path.write_text(bad)
    with pytest.raises(SystemExit, match=match):
        X.validate_record_rows(str(path), _want(), completion=True)


def test_study_loader_does_not_turn_a_missing_payload_into_an_empty_prediction(tmp_path):
    path = tmp_path / "rows.jsonl"
    path.write_text(json.dumps({"index": 0, "item_id": "test/f/0"}) + "\n")
    with pytest.raises(SystemExit, match="no string completion"):
        KIE._strict_predictions(str(path), _want(), completion=True)


def test_nonprefix_and_duplicate_rows_invalidate(tmp_path):
    path = tmp_path / "rows.jsonl"
    _write(path, [_row(1)])
    with pytest.raises(SystemExit, match="prefix"):
        X.validate_record_rows(str(path), _want(), completion=True)
    _write(path, [_row(0), _row(0)])
    with pytest.raises(SystemExit, match="duplicate"):
        X.validate_record_rows(str(path), _want(), completion=True)
