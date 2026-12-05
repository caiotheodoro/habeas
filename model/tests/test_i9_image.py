"""I9-IMG: completion parsing, the OCR template reader, the controls and the
seed guard (docs/DECISIONS.md, 2026-12-04). Dev seeds only; no model runs."""

import json
from pathlib import Path

import pytest
from click.testing import CliRunner

from habeas_forge import i9_layout as L
from habeas_forge.cli import make_tasks
from habeas_forge.schema import Verdict
from habeas_forge.verify import verify
from habeas_model import i9_image as I
from habeas_model import i9_protocol as P

ROOT = Path(__file__).resolve().parents[2]
RESULTS = ROOT / "results"


@pytest.fixture(scope="module")
def tasks():
    return make_tasks(3103, 120, False, "v2")


@pytest.mark.parametrize("key,text,want", [
    ("hire", " 03/17/2025.", "03/17/2025"),
    ("hire", "3/7/2025", "03/07/2025"),
    ("hire", "March 17", ""),
    ("work_until", " Until (mm/dd/yyyy)", ""),
    ("a_exp", " N/A", "N/A"),
    ("a_exp", " List B Expiration Date N/A", ""),
    ("c_exp", " List C Expiration Date: 03/18/2025.", "03/18/2025"),
    ("edition", " 08/01/23", "08/01/23"),
    ("edition", " 08/01/2023", ""),
    ("a_title", " U.S. Passport.", "U.S. Passport"),
    ("c_title", " List C Document Title", ""),
    ("rev_title", " Reverification Document Title.", ""),
    ("s1_last", " EMPTY", ""),
    ("s1_last", " Vargas.", "Vargas"),
    ("category", " 3.", "3"),
    ("category", " Answer 4.", "4"),
    ("category", "none", "none"),
    ("category", "12", "none"),
    ("alt_procedure", " Yes.", "yes"),
    ("alt_procedure", " X.", "no"),
    ("everify", " No.", "no"),
    ("everify", " neither", ""),
    ("copies", "Yes", "yes"),
])
def test_read_completion(key, text, want):
    assert I.read_completion(key, text) == want


def test_questions_cover_every_field_and_name_no_value():
    assert set(P.QUESTIONS) == set(L.FIELD_KEYS)
    assert len(L.FIELD_KEYS) == 24
    for k, label in L.LABELS.items():
        assert label in P.QUESTIONS[k]


def test_wrong_page_perm_is_a_seeded_derangement():
    perm = I.wrong_page_perm(P.VLM_N, P.WRONG_PAGE_SEED)
    assert sorted(perm) == list(range(P.VLM_N))
    assert all(i != p for i, p in enumerate(perm))
    assert perm == I.wrong_page_perm(P.VLM_N, P.WRONG_PAGE_SEED)


def _ocr_row(task, boxes):
    """What a perfect engine that drops spaces would record."""
    f = L.fields(task.form)
    lines = []
    for k in I.TEXT_KEYS:
        x0, y0, x1, y1 = boxes[k]
        lines.append({"x0": x0 + 5, "y0": y0 + 3, "x1": x0 + 200, "y1": y0 + 20,
                      "text": L.LABELS[k].replace(" ", ""), "conf": 1.0})
        if f[k]:
            lines.append({"x0": x0 + 8, "y0": y0 + 28, "x1": x0 + 300, "y1": y0 + 52,
                          "text": f[k].replace(" ", ""), "conf": 1.0})
    on = {f"category_{c}": f["category"] == c for c in "1234"}
    on["alt_procedure"] = f["alt_procedure"] == "yes"
    for k in ("everify", "copies"):
        on[f"{k}_yes"], on[f"{k}_no"] = f[k] == "yes", f[k] == "no"
    return {"lines": lines, "ink": {b: 300 if v else 150 for b, v in on.items()}}


def test_ocr_template_reader_on_a_perfect_engine(tasks):
    boxes = I.template_boxes()
    for t in tasks:
        f = I.ocr_fields(_ocr_row(t, boxes), boxes)
        truth = L.fields(t.form)
        assert all(I.field_match(f[k], truth[k]) for k in L.FIELD_KEYS), t.task_id
        row = I.task_row(t, f, I.predict(f))
        assert row["exact_instance_multiset"] == 1.0 and row["m_all"] == 24.0


def test_ocr_template_reader_does_not_guess_a_mark(tasks):
    boxes = I.template_boxes()
    row = _ocr_row(tasks[0], boxes)
    row["ink"] = {b: 300 for b in row["ink"]}   # every box inked: no single answer
    f = I.ocr_fields(row, boxes)
    assert f["category"] == "none" and f["everify"] == "" and f["copies"] == ""


def test_unparsed_page_is_a_miss_not_a_repair(tasks):
    t = next(t for t in tasks if t.expected.verdict == "FLAG")
    f = {**L.fields(t.form), "hire": ""}
    assert I.predict(f) is None
    row = I.task_row(t, f, None)
    assert row["parsed"] == 0.0 and row["exact_instance_multiset"] == 0.0 and row["caught"] == 0.0
    assert row["total"] > 0


def test_exact_instance_multiset_charges_a_reader_that_flags_everything(tasks):
    clean = next(t for t in tasks if t.expected.verdict == "PASS")
    flagged = next(t for t in tasks if len(t.expected.violations) >= 2)
    everything = Verdict(verdict="FLAG", violations=clean.expected.violations
                         + flagged.expected.violations)
    row = I.task_row(clean, L.fields(clean.form), everything)
    assert row["exact_instance_multiset"] == 0.0 and row["fp"] >= 2
    assert I.task_row(clean, None, Verdict(verdict="PASS", violations=[]))["exact_instance_multiset"] == 1.0


def test_truth_fields_arm_is_lossless(tasks):
    rows = [I.task_row(t, L.fields(t.form), I.predict(L.fields(t.form))) for t in tasks]
    s = I.arm_summary(rows, 50, 0)
    assert s["exact_instance_multiset"]["value"] == 1.0 and s["field_match_all"]["value"] == 1.0
    assert s["false_positives_per_task"]["value"] == 0.0


def test_contrast_is_paired_and_sign_flip_is_two_sided(tasks):
    a = [I.task_row(t, L.fields(t.form), verify(t.form)) for t in tasks[:40]]
    b = [I.task_row(t, None, Verdict(verdict="PASS", violations=[])) for t in tasks[:40]]
    c = I.contrast(a, b, 200, 0)
    assert c["exact_instance_multiset"]["diff"] > 0 and c["exact_instance_multiset"]["ci95"][0] > 0
    assert c["exact_instance_multiset"]["sign_flip_p"] < 0.01
    assert I.contrast(a, a, 50, 0)["exact_instance_multiset"]["sign_flip_p"] == 1.0
    assert I.sign_flip_p([1, -1, 1, -1], 500, 0) == 1.0


def test_test_seed_needs_the_flag_and_is_spent_once(tmp_path):
    run = CliRunner().invoke
    args = ["pages", "--seed", str(P.TEST_SEED), "--n", str(P.TEST_N),
            "--results", str(tmp_path), "--dir", str(tmp_path / "png")]
    r = run(I.cli, args)
    assert r.exit_code != 0 and "--spend-test-seed" in r.output
    assert not (tmp_path / "i9-image").exists()
    r = run(I.cli, ["pages", "--seed", str(P.TEST_SEED), "--n", "5", "--spend-test-seed",
                    "--results", str(tmp_path), "--dir", str(tmp_path / "png")])
    assert r.exit_code != 0 and f"n={P.TEST_N}" in r.output
    spent = tmp_path / "i9-image" / f"{I.tag_of(P.TEST_SEED, P.TEST_N)}.tasks.jsonl"
    spent.parent.mkdir()
    spent.write_text("")
    r = run(I.cli, args + ["--spend-test-seed"])
    assert r.exit_code != 0 and "already spent" in r.output
    assert spent.read_text() == ""


def test_protocol_names_the_reserved_seed():
    assert P.TEST_SEED == 1009 and P.TEST_SEED not in P.DEV_SEEDS
    assert P.DOMAIN == "v2" and P.PRIMARY == "exact_set"
    assert set(P.PREDICTIONS) == {"P1", "P2", "P3", "P4", "P5", "P6"}


def test_dev_rehearsal_replays():
    """The dev-seed rehearsal committed with the protocol: same code path as
    the test seed, and its numbers are not a held-out result."""
    want = json.loads((RESULTS / "i9-image" / "dev-study.json").read_text())
    pr = want["protocol"]
    assert pr["seed"] in P.DEV_SEEDS and pr["is_test_seed"] is False
    got = I.compute(str(RESULTS), pr["seed"], pr["n"], pr["vlm_n"])
    for k in I.COMPARED_KEYS:
        assert got[k] == want[k], k
    assert isinstance(want["predictions"], str)


def test_heldout_result_files_are_complete_and_negative_outcome_is_not_softened():
    """The deterministic `make i9-image-check` compares the full recompute.
    This cheap test catches a partial or quietly positive committed artifact."""
    r = json.loads((RESULTS / "i9-image-study.json").read_text())
    assert r["protocol"]["seed"] == P.TEST_SEED and r["protocol"]["is_test_seed"] is True
    assert r["data"]["n_tasks"] == P.TEST_N and r["protocol"]["vlm_n"] == P.VLM_N
    assert r["arms"]["vlm"]["exact_set"]["value"] == 0.0
    assert r["arms"]["pass_always_vlm_pages"]["exact_set"]["value"] == 0.25
    assert r["contrasts"]["vlm_minus_pass_always"]["exact_set"]["diff"] == -0.25
    assert all(v["held"] for v in r["predictions"].values())
    for name in ("ocr", "vlm", "blank"):
        rows = I.load_jsonl(str(RESULTS / r["records"][name]["file"]))
        assert I.sha256_file(str(RESULTS / r["records"][name]["file"])) == \
            r["records"][name]["sha256"]
        assert len(rows) == {"ocr": 120, "vlm": 960, "blank": 24}[name]
