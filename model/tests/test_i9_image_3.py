"""I9-IMG 3: layout B, scan-like pages, tolerant reading, protocol grid, page scoring."""
from __future__ import annotations

import hashlib

import pytest
from habeas_forge import i9_layout as L
from habeas_forge.cli import make_tasks
from habeas_forge.i9_layout_b import draw_b, render_b, scan_like

from habeas_model import i9_protocol_2 as P2
from habeas_model import i9_protocol_3 as P
from habeas_model.i9_image_3 import page_row, paired, summary
from habeas_model.i9_read import MARK_BOXES, TEXT_KEYS
from habeas_model.i9_tolerant import tolerant_completion, tolerant_fields
from habeas_model.i9img3_recorder import build_job, job_cells


@pytest.fixture(scope="module")
def tasks():
    return make_tasks(P.DEV_SEED, 6, False, P.DOMAIN, verify_fn=None)


def test_layout_b_has_every_box_elsewhere_and_is_deterministic(tasks):
    _img, boxes_b = draw_b(tasks[0].form)
    _img, boxes_a = L.draw(tasks[0].form)
    assert set(boxes_b) == set(TEXT_KEYS) | set(MARK_BOXES) == set(boxes_a)
    assert all(boxes_a[k] != boxes_b[k] for k in boxes_a)
    assert render_b(tasks[1].form) == render_b(tasks[1].form)
    assert draw_b(tasks[0].form)[1] == draw_b(tasks[3].form)[1], "box coordinates must not depend on the form"


def test_scan_like_is_seeded_and_changes_the_page(tasks):
    clean = render_b(tasks[0].form)
    a, b = scan_like(clean, P.SCAN_SEED), scan_like(clean, P.SCAN_SEED)
    assert a == b and a != clean
    assert hashlib.sha256(scan_like(clean, P.SCAN_SEED + 1)).digest() != hashlib.sha256(a).digest()


def test_wording_zero_is_the_i9img_question_and_empty_adds_only_the_registered_text():
    assert P.questions(0, "plain") == dict(P2.QUESTIONS)
    for v in P.VARIANTS:
        plain, empty = P.questions(v, "plain"), P.questions(v, "empty")
        assert set(plain) == set(empty) == set(L.FIELD_KEYS)
        for k in L.LABELS:
            assert empty[k] == plain[k] + P.EMPTY_SUFFIXES[v]
        assert empty["category"] == plain["category"] + P.CATEGORY_NONE_SUFFIX
        assert all(empty[k] == plain[k] for k in ("alt_procedure", "everify", "copies"))
    assert len({P.FIELD_PROMPTS[v] for v in P.VARIANTS}) == 3


def test_family_and_grid_are_the_registration():
    assert len(P.HOLM_FAMILY) == len(set(P.HOLM_FAMILY)) == 24
    assert {h.split(":")[0] for h in P.HOLM_FAMILY} == set(P.PREDICTIONS)
    assert job_cells() == [("A", 0, 120), ("B", 0, 120), ("B", 1, 60), ("B", 2, 60), ("BS", 0, 120)]
    assert P.grid(P.LARGE) == [("B", 0, 120), ("A", 0, 60)]


@pytest.mark.parametrize(("key", "text", "want"), [
    ("rev_title", "(Blank)", ""), ("additional", "N/A", ""), ("b_title", "The field is empty.", ""),
    ("s1_last", "EMPTY", ""), ("a_exp", "N/A", "N/A"), ("a_exp", "(blank)", ""),
    ("b_title", "State ID Card", "State ID Card"), ("everify", "No box", ""), ("copies", "Neither.", ""),
    ("everify", 'The box marked with an X on the line is the "Yes" box.', "yes"),
    ("copies", "No", "no"), ("category", "None of the boxes are marked", "none"), ("category", "Box 3", "3"),
    ("alt_procedure", "The box is not marked.", "no"), ("alt_procedure", "Yes.", "yes"),
    ("a_exp", 'The field "List A Expiration Date" is blank.', ""), ("c_exp", "List C Expiration Date is blank.", ""),
    ("additional", 'No value is filled in for "Additional Information".', ""), ("b_title", "Not filled in", ""),
    ("s1_last", "Blank", ""), ("s1_last", "Nothing", ""), ("b_issuer", "Blank Street Clinic", "Blank Street Clinic"),
    ("additional", "No entry required", "No entry required"),
])
def test_tolerant_reading_examples(key, text, want):
    assert tolerant_fields({key: text}, (key,))[key] == want


def test_tolerant_reading_never_invents_content():
    for key in L.FIELD_KEYS:
        assert tolerant_completion(key, "") in ("", "none", "no", "neither")


def test_truth_as_answer_scores_perfectly_and_replays_bound_the_audit(tasks):
    rows = [page_row(t, tolerant_fields(dict(L.fields(t.form)), L.FIELD_KEYS)) for t in tasks]
    s = summary(rows)
    assert s["audit_exact"]["k"] == len(tasks) and s["text_field_f1"] == 1.0 and s["empty_boxes_matched"] == 1.0
    truth = L.fields(tasks[0].form)
    wrong = {**truth, **{k: "State ID Card" for k in TEXT_KEYS if not truth[k]}}
    row = page_row(tasks[0], wrong)
    assert row["exact_absent_corrected"] and row["fp"] == sum(1 for k in TEXT_KEYS if not truth[k])
    assert row["m_filled"] == row["n_filled"] and row["m_empty"] == 0


def test_paired_difference_and_job_bundle_hold_no_label(tasks):
    d = paired([1.0, 1.0, 0.0, 1.0], [0.0, 1.0, 0.0, 0.0])
    assert d["diff"] == 0.5 and d["ci95"][0] <= 0.5 <= d["ci95"][1] and 0 < d["sign_flip_p"] <= 1
    job = build_job(tasks, {t.task_id: "0" * 64 for t in tasks}, 1, 4)
    text = repr(job)
    assert len(job["pages"]) == 4 and job["questions"] == P.questions(1, "plain")
    assert all(t.form.name_section1 not in text for t in tasks)
    assert set(job["readers"]) == set(P.READERS)
