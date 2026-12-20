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


def test_claims_row_without_an_artifact_says_not_run_and_carries_no_number(tmp_path):
    from habeas_model.claims_i9img3 import i9img3_rows
    rows = i9img3_rows(tmp_path)
    assert len(rows) == 1 and "not run" in rows[0][1]
    assert not any(ch.isdigit() for ch in rows[0][1].replace("2026-12-19", ""))


def test_prompt_appendix_prints_every_registered_prompt():
    from habeas_model.paper_i9img3 import prompts
    text = prompts()
    for p in (*P.FIELD_PROMPTS, *(s.strip() for s in P.EMPTY_SUFFIXES), P.CATEGORY_NONE_SUFFIX.strip(),
              *(P2.QUESTIONS[k] for k in L.MARKS)):
        assert p in text


def test_study_tables_render_from_a_minimal_artifact():
    from habeas_model import paper_i9img3 as G
    e = {"n": 4, "k": 3, "value": 0.75, "clopper_pearson_ci95": [0.19, 0.99]}
    s = {"n_pages": 4, "audit_exact": e, "audit_exact_absent_corrected": e, "audit_exact_present_corrected": e,
         "all_fields_right": e, "filled_boxes_matched": 1.0, "empty_boxes_matched": 0.5, "marks_matched": 0.75,
         "text_field_precision": 0.8, "text_field_recall": 1.0, "text_field_f1": 0.889}
    t = {"n_pages": 4, "a": 1.0, "b": 0.5, "diff": 0.5, "ci95": [0.0, 1.0], "sign_flip_p": 0.0001, "holm_p": 0.0024,
         "met": True, "predicted": "x"}
    d = {"protocol": {"n": 4, "holm_family": list(P.HOLM_FAMILY), "p_value_floor": 0.0001, "alpha": 0.05},
         "floors": {"pass_always": {"audit_exact": e}}, "ocr": {a: s for a, _ps, _t in P.OCR_ARMS},
         "readers": {a: {f"{ps}.w{v}.{c}": {"tolerant": s, "strict": s} for ps, v, _n in P.grid(a) for c in P.CONDITIONS}
                     for a in P.READERS},
         "hypotheses": {h: ({"status": "not run"} if h.startswith("G3") else t) for h in P.HOLM_FAMILY},
         "descriptive": {a: {f"wording_audit_exact_{c}": {"by_wording": [0.5, 0.6, 0.7], "range": 0.2}
                             for c in P.CONDITIONS} for a in P.SMALL}}
    for fn in (G.table_audit, G.table_fields, G.table_wording, G.table_tests, G.table_replay, G.summary3):
        text = fn(d)
        assert "Qwen3-VL-8B" in text or fn is G.summary3
    assert "≤ 0.0001" in G.table_tests(d) and "not run" in G.table_tests(d)
    assert "21 of 21" in G.table_tests(d)


def test_attribution_blocks_render_from_the_committed_artifact():
    from pathlib import Path

    from habeas_model import paper_attribution as A
    b = A.blocks_attr(Path(__file__).resolve().parents[2])
    assert set(b) == {"attribution", "sensitivity", "markssplit", "mcnemar"}
    assert "Qwen3-VL-32B (5521, B)" in b["attribution"] and "label echo" in b["sensitivity"]


def test_prediction_tally_counts_controls_apart():
    from habeas_model.paper_attribution import tally
    hyp = {"RA:x": {"s": True}, "RC:x": {"s": True}, "RB:x": {"s": False}, "RF:x": {"s": True}}
    out = tally(hyp, list(hyp), "first", "s")
    assert out.startswith("3 of 4 registered predictions were met; 2 of those tests are controls")
    assert out.endswith("of the other 2, 1 were met")


def test_attribution_groups_are_disjoint_field_keys():
    from habeas_forge import i9_layout as L

    from habeas_model.i9_attribution import DECIDING, GROUPS
    keys = [k for ks in GROUPS.values() for k in ks]
    assert len(keys) == len(set(keys)) and set(keys) <= set(L.FIELD_KEYS) and set(DECIDING) <= set(GROUPS)
