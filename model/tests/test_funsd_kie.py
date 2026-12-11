"""Torch-free unit tests for the F-KV 2.0 prefreeze machinery."""

import json
import subprocess
from pathlib import Path

import pytest

from habeas_model import funsd_kie as KIE
from habeas_model import funsd_kv as K
from habeas_model import funsd_protocol_2 as P2

ROOT = Path(__file__).resolve().parents[2]


def _ln(text, x0, y0, x1, y1, **kw):
    return {"text": text, "x0": x0, "y0": y0, "x1": x1, "y1": y1, "conf": 1.0, **kw}


def test_layout_rule_candidate_filter_defaults_to_old_behaviour():
    lines = [_ln("Name: Ada Lovelace", 10, 10, 200, 20),
             _ln("Date", 10, 40, 50, 50), _ln("9/3/92", 60, 40, 110, 50),
             _ln("Signed by", 10, 80, 80, 90), _ln("C. Babbage", 10, 94, 90, 104)]
    for label in ("Name:", "DATE", "Signed by", "Absent label"):
        assert K.ocr_layout_answer(lines, label) == K.ocr_layout_answer(lines, label, candidate=None)


def test_candidate_filter_skips_non_answer_lines():
    lines = [_ln("Date", 10, 40, 50, 50, kie_label="B-QUESTION"),
             _ln("Other", 60, 40, 110, 50, kie_label="B-QUESTION"),
             _ln("9/3/92", 120, 40, 170, 50, kie_label="B-ANSWER")]
    def answer_only(ln):
        return ln["kie_label"].endswith("ANSWER")
    assert K.ocr_layout_answer(lines, "Date", candidate=answer_only) == "9/3/92"
    assert K.ocr_layout_answer(lines[:2], "Date", candidate=answer_only) == ""


def test_word_boxes_partition_the_line_box():
    line = _ln("aa bbb c dddd", 11, 20, 111, 40)
    words = KIE.split_line_words(line)
    assert [w["text"] for w in words] == ["aa", "bbb", "c", "dddd"]
    assert words[0]["x0"] == line["x0"] and words[-1]["x1"] == line["x1"]
    for left, right in zip(words, words[1:], strict=False):
        assert left["x1"] == right["x0"]
        assert left["x0"] < left["x1"]
        assert (left["y0"], left["y1"]) == (line["y0"], line["y1"])


def test_generic_layoutlm_labels_use_the_registered_funsd_order():
    assert KIE.layout_label("LABEL_5") == "B-ANSWER"
    assert KIE.layout_label("LABEL_6") == "I-ANSWER"
    assert KIE.layout_label("B-ANSWER") == "B-ANSWER"


def test_normalise_box_uses_the_page_coordinate_frame():
    box = {"x0": 381, "y0": 500, "x1": 762, "y1": 1000}
    assert KIE.normalise_box(box, 762, 1000) == [500, 500, 1000, 1000]


def test_majority_label_ties_go_to_o():
    assert KIE.majority_label(["B-ANSWER", "B-ANSWER", "I-ANSWER"]) == "B-ANSWER"
    assert KIE.majority_label(["B-ANSWER", "B-QUESTION"]) == "O"


def test_fresh_forms_are_the_order_after_position_20():
    forms = [f"f{i:02d}" for i in range(50)]
    order = K.vlm_form_order(forms, P2.VLM_ORDER_SEED)
    assert KIE.fresh_form_ids(forms) == order[P2.FRESH_FROM:]
    assert len(KIE.fresh_form_ids(forms)) == 30
    sixty = [f"f{i:02d}" for i in range(60)]
    assert len(KIE.fresh_form_ids(sixty)) == 30


def test_holm_adjusts_the_four_secondary_p_values():
    got = KIE.holm_adjust({"H2": 0.01, "H3": 0.02, "H4": 0.03, "H5": 0.04})
    assert got == {"H2": 0.04, "H3": 0.06, "H4": 0.06, "H5": 0.06}
    assert KIE.holm_adjust({"a": 0.2, "b": 0.001}) == {"a": 0.2, "b": 0.002}


def _want():
    return [{"item_id": f"test/f{i}/0", "form_id": f"f{i}", "kind": "answered", "gold": "x", "label": "x"}
            for i in range(4)]


def test_study_refuses_unregistered_rows(tmp_path):
    want = _want()
    path = tmp_path / "rows.jsonl"
    rows = [{"index": i, "item_id": it["item_id"], "prediction": "x"} for i, it in enumerate(want[:2])]
    path.write_text("".join(json.dumps(r) + "\n" for r in rows))
    pred, done, info = KIE._strict_predictions(str(path), want, completion=False)
    assert len(pred) == len(done) == 2 and not info["complete"]

    path.write_text(json.dumps({"index": 0, "item_id": "test/zz/0", "prediction": "x"}) + "\n")
    with pytest.raises(SystemExit, match="not registered"):
        KIE._strict_predictions(str(path), want, completion=False)

    rows = [{"index": pos, "item_id": want[i]["item_id"], "prediction": "x"} for pos, i in enumerate((0, 2))]
    path.write_text("".join(json.dumps(r) + "\n" for r in rows))
    with pytest.raises(SystemExit, match="prefix"):
        KIE._strict_predictions(str(path), want, completion=False)


def test_registered_constants_match_the_decision_entry():
    text = " ".join((ROOT / "docs" / "DECISIONS.md").read_text().split())
    assert "F-KV 2.0 — protocol and predictions, written before the run" in text
    for value in (P2.DONUT_MODEL, P2.DONUT_REVISION, P2.LAYOUTLM_MODEL, P2.LAYOUTLM_REVISION,
                  P2.LAYOUTLM_IMAGE_PROCESSOR_MODEL, P2.LAYOUTLM_IMAGE_PROCESSOR_REVISION,
                  str(P2.N_FORMS_ALL), str(P2.FRESH_FROM), str(P2.PILOT_ORDER_SEED)):
        assert value in text, value


def test_committed_records_are_the_ones_the_study_hashed():
    study = ROOT / "results" / "funsd-kv2-study.json"
    if not study.exists():
        pytest.skip("prefreeze lane: no test-split study exists yet")
    r = json.loads(study.read_text())
    for row in r["records"].values():
        path = Path(row["file"])
        if not path.is_absolute():
            path = ROOT / "results" / row["file"]
        assert K.sha256_file(str(path)) == row["sha256"]


def test_records_postdate_the_protocol_tag():
    record = ROOT / "results" / "funsd-kv2" / "donut-docvqa-test.jsonl"
    if not record.exists():
        pytest.skip("prefreeze lane: no test-split record exists yet")
    tag = subprocess.run(["git", "rev-parse", "fkv2-protocol"], cwd=ROOT,
                         capture_output=True, text=True)
    if tag.returncode:
        pytest.skip("not a checkout with the fkv2-protocol tag")
    added = subprocess.run(["git", "rev-list", "-1", "HEAD", "--", str(record.relative_to(ROOT))],
                           cwd=ROOT, capture_output=True, text=True, check=True).stdout.strip()
    subprocess.run(["git", "merge-base", "--is-ancestor", "fkv2-protocol", added],
                   cwd=ROOT, check=True)


def test_recording_imports_are_lazy_and_scoring_is_torch_free():
    tree = (ROOT / "model" / "src" / "habeas_model" / "funsd_kie.py").read_text()
    head = tree.split("# --- model recorders ---", 1)[0]
    assert "import torch" not in head and "import transformers" not in head
    core = (ROOT / "model" / "src" / "habeas_model" / "funsd_kie_core.py").read_text()
    assert "import torch" not in core and "import transformers" not in core


def test_prediction_evaluator_reads_directions_controls_and_completeness():
    row = {"difference": 0.2, "ci95_by_form": [0.1, 0.3], "sign_flip_p": 0.01, "holm_p": 0.04}
    r = {"h1": dict(row), "secondary": {k: dict(row) for k in ("H2", "H3", "H4", "H5")},
         "controls": {m: {c: {"answered": {"anls": 0.0}} for c in ("wrong_image", "blank_image")}
                      for m in ("smolvlm500m", "donut_docvqa")},
         "records": {"a": {"complete": True}, "b": {"complete": True}}}
    verdicts = {p["n"]: p["verdict"] for p in P2.evaluate_predictions(r)}
    assert verdicts == {k: "met" for k in ("H1", "H2", "H3", "H4", "H5", "C1", "C2", "C3")}
    r["secondary"]["H2"] = dict(row, difference=-0.2, ci95_by_form=[-0.3, -0.1])
    r["controls"]["donut_docvqa"]["blank_image"]["answered"]["anls"] = 0.2
    r["records"]["b"]["complete"] = False
    verdicts = {p["n"]: p["verdict"] for p in P2.evaluate_predictions(r)}
    assert verdicts["H2"] == verdicts["C2"] == verdicts["C3"] == "missed"
    assert verdicts["H3"] == "met"


def test_h2h_is_explicitly_not_run_before_the_study_exists(tmp_path):
    got = KIE.compute_h2h(str(tmp_path))
    assert got["funsd_kv2"]["status"] == "not run"
    assert got["i9_image_2"] is None


def _ent(i, label, text, box, links=()):
    return {"id": i, "label": label, "text": text, "box": box,
            "linking": [list(x) for x in links], "words": []}


def _form(tag):
    return {"form": [
        _ent(0, "question", "Name:", [10, 10, 60, 20], [(0, 1)]),
        _ent(1, "answer", f"Ada {tag}", [70, 10, 140, 20], [(0, 1)]),
        _ent(2, "question", "Date", [10, 40, 50, 50], [(2, 3)]),
        _ent(3, "answer", "9/ 3/ 92", [10, 55, 80, 65], [(2, 3)]),
        _ent(4, "question", "Signature", [10, 80, 90, 90]),
    ]}


def _corpus(tmp_path, n_test=4):
    for split, names in (("training_data", ["t1"]), ("testing_data", [f"f{i}" for i in range(n_test)])):
        d = tmp_path / "dataset" / split / "annotations"
        d.mkdir(parents=True)
        for n in names:
            (d / f"{n}.json").write_text(json.dumps(_form(n)))
    return str(tmp_path)


def test_compute_fkv2_end_to_end_on_synthetic_records(tmp_path, monkeypatch):
    monkeypatch.setattr(P2, "N_FORMS_ALL", 4)
    monkeypatch.setattr(P2, "FRESH_FROM", 2)
    monkeypatch.setattr(P2, "N_CONTROL_FORMS", 2)
    monkeypatch.setattr(P2, "SIGN_FLIP_DRAWS", 100)
    root = _corpus(tmp_path / "funsd")
    res = tmp_path / "results"
    (res / "funsd-kv2").mkdir(parents=True)
    test, _ = K.build_items(root, "test")
    order = K.vlm_form_order(K.form_ids(root, "test"), P2.VLM_ORDER_SEED)
    want = K.vlm_items(test, order, 4)
    control_want = K.vlm_items(test, order, 2)

    def write(path, rows):
        rows = [dict(r, index=i) for i, r in enumerate(rows)]
        path.write_text("".join(json.dumps(r, sort_keys=True) + "\n" for r in rows))

    write(res / "funsd-kv-ocr-layout-test.jsonl",
          [{"item_id": it["item_id"], "prediction": ""} for it in test])
    write(res / "funsd-kv-ocr-goldbox-test.jsonl",
          [{"item_id": it["item_id"], "prediction": it["gold"]} for it in test if it["kind"] == "answered"])
    for arm in ("smolvlm500m", "donut_docvqa"):
        write(res / "funsd-kv2" / Path(P2.FILES[arm]).name,
              [{"item_id": it["item_id"], "completion": it["gold"]} for it in want])
    write(res / "funsd-kv2" / Path(P2.FILES["layoutlmv3_funsd_rule"]).name,
          [{"item_id": it["item_id"], "prediction": it["gold"]} for it in want])
    write(res / "funsd-kv-smolvlm500m-test-wrong-image.jsonl",
          [{"item_id": it["item_id"], "completion": ""} for it in control_want])
    write(res / "funsd-kv-smolvlm500m-test-blank-image.jsonl",
          [{"item_id": it["item_id"], "completion": ""} for it in control_want])
    write(res / "funsd-kv2" / Path(P2.FILES["donut_docvqa_wrong_image"]).name,
          [{"item_id": it["item_id"], "completion": ""} for it in control_want])
    write(res / "funsd-kv2" / Path(P2.FILES["donut_docvqa_blank_image"]).name,
          [{"item_id": it["item_id"], "completion": ""} for it in control_want])
    for rel in P2.FILES.values():
        rec = res / rel
        (rec.parent / (rec.name + ".meta.json")).write_text(json.dumps(
            {"protocol_commit": "15f1a4b440f0572f1e30601d7a65f97ef7e92af7"}))
    (res / "prior-benchmark-overlap.json").write_text(json.dumps(
        {"funsd": {"replicated_form_ids": {"exact": [], "near": [order[0]]}}}))

    r = KIE.compute_fkv2(root, str(res), B=20, seed=0)
    assert r["arms"]["smolvlm500m"]["answered"]["anls"] == 1.0
    assert r["h1"]["n_forms"] == 2 and r["h1"]["difference"] > 0
    assert set(r["secondary"]) == {"H2", "H3", "H4", "H5"}
    assert all(v["complete"] for v in r["records"].values())
    assert set(r["stratification"]["rows"]) == {"replicated", "not_replicated"}
    verdicts = {p["n"]: p["verdict"] for p in r["predictions"]}
    assert verdicts["C3"] == "met"

    bad = [{"item_id": want[1]["item_id"], "completion": "x"}, {"item_id": want[0]["item_id"], "completion": "x"}]
    write(res / "funsd-kv2" / Path(P2.FILES["smolvlm500m"]).name, bad)
    with pytest.raises(SystemExit, match="prefix"):
        KIE.compute_fkv2(root, str(res), B=20, seed=0)


def test_funsd_check_includes_the_fkv2_replay():
    makefile = (ROOT / "Makefile").read_text()
    target = makefile.split("funsd-check: funsd-fetch", 1)[1].split("\n\n", 1)[0]
    assert "$(MAKE) fkv2-check" in target


def test_h2h_replay_scope_is_correctly_recorded() -> None:
    text = " ".join((ROOT / "docs" / "DECISIONS.md").read_text().split())
    assert "compares the complete parsed JSON object" in text
    assert "does not compare raw file bytes" in text
    assert "evidence-matrix sha256 binding" in text
