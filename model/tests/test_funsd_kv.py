"""F-KV (docs/DECISIONS.md, 2026-12-03, "Real scanned forms"): the item
rules, the metric, the layout rule and the study, on a made-up annotation
tree. No FUNSD file is needed or read here."""

import json
from pathlib import Path

import pytest

from habeas_model import funsd_kv as K
from habeas_model import funsd_protocol as P

ROOT = Path(__file__).resolve().parents[2]


def _ent(i, label, text, box, links=()):
    return {"id": i, "label": label, "text": text, "box": box,
            "linking": [list(x) for x in links], "words": []}


def _form(tag):
    return {"form": [
        _ent(0, "question", "Name:", [10, 10, 60, 20], [(0, 1)]),
        _ent(1, "answer", f"Ada {tag}", [70, 10, 140, 20], [(0, 1)]),
        _ent(2, "question", "Date", [10, 40, 50, 50], [(2, 3)]),
        _ent(3, "answer", "9/ 3/ 92", [10, 55, 80, 65], [(2, 3)]),
        _ent(4, "question", "Signature", [10, 80, 90, 90]),                   # unlinked
        _ent(5, "question", "No", [10, 100, 30, 110], [(5, 6)]),              # label too short
        _ent(6, "answer", "x", [40, 100, 50, 110], [(5, 6)]),
        _ent(7, "question", "Fax", [10, 120, 40, 130], [(7, 8)]),             # repeated label
        _ent(8, "answer", "111", [50, 120, 80, 130], [(7, 8)]),
        _ent(9, "question", "FAX:", [10, 140, 40, 150], [(9, 10)]),
        _ent(10, "answer", "222", [50, 140, 80, 150], [(9, 10)]),
        _ent(11, "question", "Brands", [10, 160, 60, 170], [(11, 12), (11, 13)]),  # two answers
        _ent(12, "answer", "A", [70, 160, 80, 170], [(11, 12)]),
        _ent(13, "answer", "B", [90, 160, 100, 170], [(11, 13)]),
        _ent(14, "question", "Notes", [10, 180, 60, 190], [(14, 15)]),        # gold too long
        _ent(15, "answer", "n" * 41, [70, 180, 400, 190], [(14, 15)]),
        _ent(16, "header", "FORM", [10, 0, 60, 8]),
        _ent(17, "question", "Section", [10, 200, 60, 210], [(16, 17)]),      # header link only
    ]}


@pytest.fixture()
def corpus(tmp_path):
    for split, names in (("training_data", ["t1", "t2", "t3"]),
                         ("testing_data", ["a", "b", "c", "d"])):
        d = tmp_path / "dataset" / split / "annotations"
        d.mkdir(parents=True)
        for n in names:
            (d / f"{n}.json").write_text(json.dumps(_form(n)))
    return str(tmp_path)


def test_item_rules_count_every_exclusion(corpus):
    items, counts = K.build_items(corpus, "test")
    assert counts == {"answered": 8, "excluded_gold_long_text": 4,
                      "excluded_label_repeated_on_page": 8, "excluded_label_too_short": 4,
                      "excluded_linked_to_non_answer_only": 4, "excluded_several_answers": 4,
                      "question_entities": 36, "unlinked": 4}
    a = [it for it in items if it["form_id"] == "a"]
    assert [(it["label"], it["kind"], it["gold"]) for it in a] == [
        ("Name:", "answered", "Ada a"), ("Date", "answered", "9/ 3/ 92"),
        ("Signature", "unlinked", "")]
    assert a[0]["item_id"] == "test/a/0"


def test_anls_and_exact():
    assert K.anls("9/3/92", "9/ 3/ 92") == 1.0          # spacing is not scored
    assert K.anls("ADA A", "Ada a") == 1.0              # nor is case
    assert K.anls("", "Ada") == 0.0
    assert K.anls("PNRM", "PMRM") == 0.75
    assert K.anls("zzzz", "PMRM") == 0.0                # at or past the threshold
    assert K.anls("PMzz", "PMRM") == 0.0                # exactly 0.5 is past it
    with pytest.raises(ValueError):
        K.anls("x", "")
    assert K.exact("9-3-92", "9/3/92") and not K.exact("9/3/93", "9/3/92")
    assert K.clean_completion(' "J. S. Wigand."\nmore') == "J. S. Wigand"
    assert K.clean_completion("") == ""


def test_bootstrap_resamples_forms_not_items():
    one_form = {"f": [1.0, 0.0, 1.0, 0.0]}
    assert K.cluster_bootstrap(one_form, 200, 0) == [0.5, 0.5]
    two = {"f": [1.0] * 10, "g": [0.0] * 10}
    lo, hi = K.cluster_bootstrap(two, 400, 0)
    assert (lo, hi) == (0.0, 1.0)
    assert K.paired_bootstrap(two, two, 100, 0) == [0.0, 0.0]


def _ln(text, x0, y0, x1, y1):
    return {"text": text, "x0": x0, "y0": y0, "x1": x1, "y1": y1, "conf": 1.0}


def test_layout_rule_same_box_right_then_below():
    lines = [_ln("Name: Ada Lovelace", 10, 10, 200, 20),
             _ln("Date", 10, 40, 50, 50), _ln("9/3/92", 60, 40, 110, 50),
             _ln("Signed by", 10, 80, 80, 90), _ln("C. Babbage", 10, 94, 90, 104),
             _ln("Phone", 10, 130, 50, 140), _ln("Fax:", 60, 130, 90, 140)]
    assert K.ocr_layout_answer(lines, "Name:") == "Ada Lovelace"
    assert K.ocr_layout_answer(lines, "DATE") == "9/3/92"
    assert K.ocr_layout_answer(lines, "Signed by") == "C. Babbage"
    assert K.ocr_layout_answer(lines, "Phone") == ""      # the neighbour is another label
    assert K.ocr_layout_answer(lines, "Absent label") == ""
    assert K.ocr_layout_answer(lines, "Nane") == "Ada Lovelace"   # one misread character


def test_gold_box_diagnostic_reads_only_inside_the_box():
    lines = [_ln("Name:", 10, 10, 60, 20), _ln("Ada", 70, 10, 140, 20)]
    assert K.ocr_goldbox_answer(lines, [[70, 10, 140, 20]]) == "Ada"
    assert K.ocr_goldbox_answer(lines, [[300, 300, 340, 320]]) == ""


def test_form_order_and_wrong_image_are_seeded_and_deranged():
    forms = [f"f{i}" for i in range(9)]
    order = K.vlm_form_order(forms, 5)
    assert sorted(order) == forms and order == K.vlm_form_order(list(reversed(forms)), 5)
    assert order != K.vlm_form_order(forms, 6)
    wrong = K.wrong_image_map(forms, 5)
    assert sorted(wrong.values()) == forms and all(k != v for k, v in wrong.items())


def test_train_prior_reads_no_test_gold(corpus):
    train, _ = K.build_items(corpus, "train")
    prior, fallback = K.train_prior(train)
    assert prior["date"] == "9/3/92" and fallback == "9/3/92"
    assert prior["name"] in {"adat1", "adat2", "adat3"}


def _write(path, rows):
    path.write_text("".join(json.dumps(r, sort_keys=True) + "\n" for r in rows))


def test_study_end_to_end_and_its_refusals(corpus, tmp_path, monkeypatch):
    monkeypatch.setattr(P, "VLM_N_FORMS", 3)
    monkeypatch.setattr(P, "VLM_N_CONTROL_FORMS", 2)
    res = tmp_path / "res"
    res.mkdir()
    test, _ = K.build_items(corpus, "test")
    _write(res / P.OCR_PRED_FILE, [{"item_id": it["item_id"], "prediction": it["gold"]}
                                   for it in test])
    _write(res / P.OCR_GOLDBOX_FILE, [{"item_id": it["item_id"], "prediction": it["gold"]}
                                      for it in test if it["kind"] == "answered"])
    order = K.vlm_form_order(K.form_ids(corpus, "test"), P.VLM_ORDER_SEED)
    want = K.vlm_items(test, order, 3)
    assert len(want) == 6 and all(it["kind"] == "answered" for it in want)
    # the image run stopped one row into its third form
    _write(res / P.VLM_FILES["image"], [{"item_id": it["item_id"], "completion": " " + it["gold"] + "."}
                                        for it in want[:5]])
    _write(res / P.VLM_FILES["blank_image"], [{"item_id": it["item_id"], "completion": ""}
                                              for it in K.vlm_items(test, order, 2)])
    r = K.compute(corpus, str(res), B=50, seed=0)
    assert r["arms"]["always_empty"]["answered"]["anls"] == 0.0
    assert r["arms"]["ocr_layout"]["answered"]["anls"] == 1.0
    assert r["arms"]["ocr_layout"]["unlinked"]["false_fill_rate"] == 0.0
    # the date is the same on every made-up form; the names differ by a tag
    assert r["arms"]["train_prior_text_only"]["answered"]["anls"] == 0.8
    img = r["vlm"]["image"]
    assert (img["registered_items"], img["recorded_items"], img["scored_items"],
            img["scored_forms"], img["complete"]) == (6, 5, 4, 2, False)
    assert img["answered"]["anls"] == 1.0
    assert img["paired_anls_minus"]["train_prior_text_only"]["difference"] == 0.2
    blank = r["vlm"]["blank_image"]
    assert blank["complete"] and blank["answered"]["anls"] == 0.0
    assert blank["paired_anls_image_minus_control"]["difference"] == 1.0
    assert r["vlm"]["wrong_image"] is None
    verdicts = {p["n"]: p["verdict"] for p in r["predictions"]}
    assert verdicts[9] == "not evaluated" and verdicts[12] == "not evaluated"
    assert verdicts[10] == "met" and verdicts[2] == "missed"       # 1.0 is outside the band
    assert len(verdicts) == len(P.PREDICTIONS) == 12

    # rows that are not a prefix of the registered order are refused
    _write(res / P.VLM_FILES["image"], [{"item_id": it["item_id"], "completion": "x"}
                                        for it in want[1:4]])
    with pytest.raises(SystemExit, match="prefix"):
        K.compute(corpus, str(res), B=50, seed=0)
    # so is a row for an item outside the registered sample
    _write(res / P.VLM_FILES["image"], [{"item_id": "test/zz/0", "completion": "x"}])
    with pytest.raises(SystemExit, match="not registered"):
        K.compute(corpus, str(res), B=50, seed=0)
    # and an OCR file that skips an item
    (res / P.VLM_FILES["image"]).unlink()
    _write(res / P.OCR_PRED_FILE, [{"item_id": it["item_id"], "prediction": ""}
                                   for it in test[1:]])
    with pytest.raises(SystemExit, match="no prediction"):
        K.compute(corpus, str(res), B=50, seed=0)


def test_registered_constants_are_the_ones_in_the_decision_entry():
    text = " ".join((ROOT / "docs" / "DECISIONS.md").read_text().split())
    for value in (P.VLM_MODEL, P.VLM_REVISION, str(P.VLM_ORDER_SEED), str(P.WRONG_IMAGE_SEED),
                  K.FUNSD_SHA256, K.VLM_PROMPT.replace("{label}", "<label>")):
        assert value in text, value


def test_no_funsd_page_or_annotation_is_tracked():
    import subprocess
    tracked = subprocess.run(["git", "ls-files"], cwd=ROOT, capture_output=True,
                             text=True, check=True).stdout.splitlines()
    assert not [p for p in tracked if "/funsd/" in p or p.endswith("dataset.zip")]


# ---- the committed artifact ---------------------------------------------------------------

ARTIFACT = ROOT / "results" / "funsd-kv-study.json"


def test_the_committed_verdicts_are_the_protocols_verdicts_on_the_committed_numbers():
    r = json.loads(ARTIFACT.read_text())
    assert r["predictions"] == P.evaluate_predictions(r)
    assert [(p["n"], p["what"], p["predicted"]) for p in r["predictions"]] == list(P.PREDICTIONS)
    assert r["protocol"]["vlm"]["model"] == P.VLM_MODEL
    assert r["protocol"]["vlm"]["revision"] == P.VLM_REVISION
    assert r["corpus"]["sha256"] == K.FUNSD_SHA256 and r["corpus"]["committed"] is False


def test_a_moved_number_moves_its_verdict():
    r = json.loads(ARTIFACT.read_text())
    r["arms"]["train_prior_text_only"]["answered"]["anls"] = 0.151
    r["arms"]["ocr_layout"]["answered"]["anls"] = 0.499
    got = {p["n"]: p["verdict"] for p in P.evaluate_predictions(r)}
    assert got[1] == "missed" and got[2] == "missed"


def test_the_committed_prediction_files_are_the_ones_the_artifact_hashed():
    r = json.loads(ARTIFACT.read_text())
    seen = 0
    for row in list(r["vlm"].values()) + [v["predictions_file"] for v in r["arms"].values()
                                          if isinstance(v.get("predictions_file"), dict)]:
        if row and "file" in row:
            path = ROOT / "results" / row["file"]
            assert path.exists(), path
            assert K.sha256_file(str(path)) == row["sha256"], row["file"]
            seen += 1
    assert seen >= 3
    for cond, v in r["vlm"].items():
        rows = K.load_jsonl(str(ROOT / "results" / v["file"]))
        assert len(rows) == v["recorded_items"] <= v["registered_items"]
        assert all(x["condition"] == cond for x in rows)
        assert v["complete"] == (v["recorded_items"] == v["registered_items"])


def test_the_artifact_is_reproduced_from_the_corpus_when_the_corpus_is_present():
    root = ROOT / "forge" / "data" / "funsd"
    if not (root / "dataset" / "testing_data" / "annotations").is_dir():
        pytest.skip("FUNSD not fetched (make funsd-fetch); make funsd-check runs this in CI")
    want = json.loads(ARTIFACT.read_text())
    got = json.loads(json.dumps(K.compute(str(root), str(ROOT / "results"))))
    for key in K.COMPARED_KEYS:
        assert got[key] == want[key], key
