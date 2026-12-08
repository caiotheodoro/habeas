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
    ("hire", "March 17", "March 17"),
    ("work_until", " Until (mm/dd/yyyy)", "Until (mm/dd/yyyy)"),
    ("work_until", " Authorized to Work Until (mm/dd/yyyy)", ""),
    ("a_exp", " N/A", "N/A"),
    ("a_exp", " List B Expiration Date N/A", "N/A"),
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


def test_strict_completion_preserves_malformed_optional_date_evidence():
    for key in ("work_until", "s1_signed", "a_exp", "b_exp", "c_exp"):
        for junk in ("garbage-not-date", "01/05"):
            assert I.read_completion(key, junk, strict_evidence=False) == ""  # frozen legacy normalization
            assert I.read_completion(key, junk) == junk
            assert I.optional_date_evidence_status(key, junk) == "malformed"
    assert I.read_completion("b_exp", "N/A", strict_evidence=True) == "N/A"
    assert I.read_completion("b_exp", " List B Expiration Date N/A", strict_evidence=True) == "N/A"
    assert I.read_completion("work_until", " Authorized to Work Until (mm/dd/yyyy)", strict_evidence=True) == ""
    assert I.read_completion("work_until", " Until (mm/dd/yyyy)", strict_evidence=True) == "Until (mm/dd/yyyy)"
    assert I.optional_date_evidence_status("work_until", " Until (mm/dd/yyyy)") == "malformed"
    assert I.read_completion("b_exp", "date", strict_evidence=True) == "date"
    assert I.optional_date_evidence_status("b_exp", "date") == "malformed"
    assert I.read_completion("b_exp", "03/18/2027.", strict_evidence=True) == "03/18/2027"
    assert I.read_completion("b_exp", "99/99/2027", strict_evidence=True) == "99/99/2027"
    assert I.optional_date_evidence_status("b_exp", "99/99/2027") == "malformed"
    embedded = "03/18/2027 garbage"
    assert I.read_completion("b_exp", embedded, strict_evidence=True) == embedded
    assert I.read_completion("b_exp", embedded, strict_evidence=False) == "03/18/2027"
    assert I.optional_date_evidence_status("b_exp", embedded) == "malformed"


def _minimal_strict_fields():
    f = {k: "" for k in L.FIELD_KEYS}
    f.update({"edition": "08/01/23", "hire": "01/01/2026", "s2_signed": "01/02/2026",
              "s1_dob": "01/01/1990", "sb_dob": "01/01/1990", "inspection": "02/01/2026",
              "a_title": "U.S. Passport", "a_exp": "01/01/2027"})
    return f


def test_committed_b_exp_junk_reaches_strict_assembly_end_to_end():
    """The eight raw committed b_exp junk completions named by round-13
    corrective verification are preserved by strict reader normalization and
    fail closed in assembly; the frozen legacy reader still normalizes them empty."""
    path = RESULTS / "i9-image" / f"{I.tag_of(P.TEST_SEED, P.TEST_N)}.smolvlm500m.jsonl"
    comp = {}
    for r in I.load_jsonl(str(path)):
        comp.setdefault(r["task_id"], {})[r["field"]] = r["completion"]
    got = {tid: c["b_exp"] for tid, c in comp.items()
           if I.optional_date_evidence_status("b_exp", c.get("b_exp", "")) == "malformed"}
    want = {
        "i9-1009-584602982": " B96338101",
        "i9-1009-048977216": " B198466580",
        "i9-1009-362724397": " S686512147",
        "i9-1009-374697437": " S388785073",
        "i9-1009-149914093": " B495261695",
        "i9-1009-789787506": " S37997114",
        "i9-1009-897562157": " B147290322",
        "i9-1009-906111830": " B594114143.",
    }
    assert got == want
    for task_id, raw in want.items():
        strict_value = I.read_completion("b_exp", raw, strict_evidence=True)
        assert strict_value == raw.strip().rstrip(".")
        assert I.read_completion("b_exp", raw, strict_evidence=False) == ""
        f = _minimal_strict_fields()
        f.update({"b_title": "Driver's License", "b_exp": strict_value})
        with pytest.raises(ValueError):
            L.assemble(f, strict_malformed=True)
        # The full committed completion set is unparsed end-to-end as well.
        full = I.vlm_fields(comp[task_id], strict_evidence=True)
        with pytest.raises(ValueError):
            L.assemble(full, strict_malformed=True)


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


def _ocr_row_with_additional(task, boxes, squashed_overflow: str):
    row = _ocr_row(task, boxes)
    x0, y0, x1, y1 = boxes["additional"]

    def in_additional_value(t):
        cx, cy = (t["x0"] + t["x1"]) / 2, (t["y0"] + t["y1"]) / 2
        return x0 <= cx < x1 and y0 + P.LABEL_BAND <= cy < y1

    row["lines"] = [t for t in row["lines"] if not in_additional_value(t)]
    if squashed_overflow:
        row["lines"].append({"x0": x0 + 8, "y0": y0 + 28, "x1": x0 + 500, "y1": y0 + 52,
                             "text": squashed_overflow, "conf": 1.0})
    return row


def _ocr_row_with_box_text(task, boxes, key: str, text: str):
    row = _ocr_row(task, boxes)
    x0, y0, x1, y1 = boxes[key]

    def in_value(t):
        cx, cy = (t["x0"] + t["x1"]) / 2, (t["y0"] + t["y1"]) / 2
        return x0 <= cx < x1 and y0 + P.LABEL_BAND <= cy < y1

    row["lines"] = [t for t in row["lines"] if not in_value(t)]
    row["lines"].append({"x0": x0 + 8, "y0": y0 + 28, "x1": x0 + 300, "y1": y0 + 52,
                         "text": text, "conf": 1.0})
    return row


def test_ocr_optional_date_junk_reaches_strict_assembly(tasks):
    boxes = I.template_boxes()
    for key in ("work_until", "s1_signed", "a_exp", "b_exp", "c_exp"):
        for junk in ("garbage-not-date", "01/05"):
            row = _ocr_row_with_box_text(tasks[0], boxes, key, junk)
            strict = I.ocr_fields(row, boxes)
            legacy = I.ocr_fields(row, boxes, strict_evidence=False)
            assert strict[key] == junk and legacy[key] == ""
            with pytest.raises(ValueError):
                L.assemble(strict, strict_malformed=True)


def test_ocr_strict_overflow_malformed_entries_reach_assembly(tasks):
    boxes = I.template_boxes()
    malformed = (
        "secondlistbdocument:driver'slicense,expires-bad",
        "secondlistbdocument:driver'slicense,expires01/05",
        "secondlistbdocument:driver'slicense,expires",
        "secondlistbdocument:driver'slicense",
        "secondlistbdocument",
        "secondlistbdocumentdriver'slicense,expires01/05/2027",
    )
    for squashed in malformed:
        row = _ocr_row_with_additional(tasks[0], boxes, squashed)
        f = I.ocr_fields(row, boxes, strict_evidence=True)
        assert f["additional"], squashed
        with pytest.raises(ValueError):
            L.assemble(f, strict_malformed=True)
        # The frozen legacy canonicalizer drops these complete-entry failures;
        # strict-evidence replay no longer does.
        assert I._canon_overflow(squashed, strict_evidence=False) == ""


def test_ocr_strict_overflow_valid_entries_still_canonicalize(tasks):
    boxes = I.template_boxes()
    squashed = ("secondlistbdocument:driver'slicense,expires01/05/2027;"
                "secondlistcdocument:socialsecuritycard,expiresnone")
    row = _ocr_row_with_additional(tasks[0], boxes, squashed)
    f = I.ocr_fields(row, boxes, strict_evidence=True)
    assert f["additional"] == ("Second List B document: Driver's License, expires 01/05/2027; "
                               "Second List C document: Social Security Card, expires none")
    form = L.assemble(f, strict_malformed=True)
    assert any(d.doc_type == "driver_license" and d.list_type == "B" for d in form.documents)
    assert any(d.doc_type == "ssn_card" and d.list_type == "C" for d in form.documents)


def test_vlm_completion_overflow_marker_evidence_reaches_strict_assembly():
    malformed = (
        "Second List B document",
        "Second List B document Driver's License",
        "Second List B document: Driver's License",
        "Second List B document: Driver's License, expires",
        "Second List B document: Driver's License, expires 01/05",
    )
    for text in malformed:
        f = _minimal_strict_fields()
        f["additional"] = I.read_completion("additional", text, strict_evidence=True)
        assert f["additional"] == text
        with pytest.raises(ValueError):
            L.assemble(f, strict_malformed=True)
    valid = "Second List B document: Driver's License, expires 01/05/2027"
    f = _minimal_strict_fields()
    f["additional"] = I.read_completion("additional", valid, strict_evidence=True)
    assert any(d.doc_type == "driver_license" and d.list_type == "B"
               for d in L.assemble(f, strict_malformed=True).documents)


def test_raw_overflow_audit_status_is_end_to_end_from_uncanonicalized_evidence():
    from habeas_model import corrected_analysis as CA

    assert CA._raw_overflow_status("ocr_template", "no document prose") == "no_document_marker"
    assert CA._raw_overflow_status("ocr_template", "secondlistbdocument") == "malformed_unparsed"
    assert CA._raw_overflow_status(
        "ocr_template", "secondlistbdocumentdriver'slicense,expires01/05/2027") == "malformed_unparsed"
    assert CA._raw_overflow_status(
        "ocr_template", "secondlistbdocument:driver'slicense,expires01/05/2027") == "document_entry_parsed"
    assert CA._raw_overflow_status("vlm", "Second List B document") == "malformed_unparsed"
    assert CA._raw_overflow_status(
        "vlm", "Second List B document Driver's License") == "malformed_unparsed"
    assert CA._raw_overflow_status(
        "vlm", "Second List B document: Driver's License, expires 01/05/2027") == "document_entry_parsed"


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
    hard, legacy = I.frozen_divergence(got, want)
    assert hard == []
    # The frozen bytes stay untouched. Exactly six cells are the pre-2026-12-08
    # vacuous perfect-1.0 encoding of a zero-denominator citation ratio — the
    # three arms that never catch a single violation instance — and the
    # corrected scorer recomputes them as null. Any other divergence fails.
    assert sorted(legacy) == sorted([
        "arms/pass_always/strict/citation_exact_match",
        "arms/pass_always/contract/citation_exact_match",
        "arms/pass_always_vlm_pages/strict/citation_exact_match",
        "arms/pass_always_vlm_pages/contract/citation_exact_match",
        "arms/vlm_blank_page/strict/citation_exact_match",
        "arms/vlm_blank_page/contract/citation_exact_match",
    ])
    assert isinstance(want["predictions"], str)


def test_frozen_divergence_is_exact_about_what_it_tolerates():
    """The legacy tolerance is not a blanket ignore: a fabricated perfect 1.0
    anywhere but a vacuous ratio leaf, a wrong recall value, a dropped key or
    an extra key are all hard divergences."""
    want = {"arms": {"a": {"strict": {"citation_exact_match": 1.0,
                                      "severity_weighted_recall": 0.5}}}}
    base = {"arms": {"a": {"strict": {"citation_exact_match": None,
                                      "severity_weighted_recall": 0.5}}}}
    hard, legacy = I.frozen_divergence(base, want, keys=("arms",))
    assert hard == [] and legacy == ["arms/a/strict/citation_exact_match"]
    # a real numeric mismatch in the same leaf is hard, not legacy
    hard, legacy = I.frozen_divergence(
        {"arms": {"a": {"strict": {"citation_exact_match": 0.0,
                                   "severity_weighted_recall": 0.5}}}},
        want, keys=("arms",))
    assert hard == ["arms/a/strict/citation_exact_match"] and legacy == []
    # a wrong recall value is hard even though 1.0-vs-null would be legacy
    hard, legacy = I.frozen_divergence(
        {"arms": {"a": {"strict": {"citation_exact_match": None,
                                   "severity_weighted_recall": 0.4}}}},
        want, keys=("arms",))
    assert hard == ["arms/a/strict/severity_weighted_recall"]
    assert legacy == ["arms/a/strict/citation_exact_match"]
    # missing or extra keys are hard divergences
    hard, _ = I.frozen_divergence({"arms": {"a": {"strict": {}}}}, want, keys=("arms",))
    assert set(hard) == {"arms/a/strict/citation_exact_match",
                         "arms/a/strict/severity_weighted_recall"}
    hard, _ = I.frozen_divergence(
        {"arms": {"a": {"strict": {"citation_exact_match": None,
                                   "severity_weighted_recall": 0.5,
                                   "surprise": 1}}}},
        want, keys=("arms",))
    assert hard == ["arms/a/strict/surprise"]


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
