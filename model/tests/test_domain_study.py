"""The page parser, the literal heuristic and the committed domain/image
study (docs/DECISIONS.md, 2026-12-03)."""

import json
from pathlib import Path

import pytest

from habeas_forge.cli import make_tasks
from habeas_forge.schema import ViolationType
from habeas_forge.verify import types_of
from habeas_model import domain_study, page_ocr
from habeas_model.baselines import parse_prompt, prompt_text_to_oracle
from habeas_model.leakage import prompt_text

ROOT = Path(__file__).resolve().parents[2]
ARTIFACT = ROOT / "results" / "domain-image-study.json"
RECORDS = {"golden": ROOT / "results" / "ocr-rapidocr-golden400.jsonl",
           "R0": ROOT / "results" / "ocr-rapidocr-r0-400.jsonl"}


@pytest.fixture(scope="module")
def artifact():
    return json.loads(ARTIFACT.read_text())


_page_lines = page_ocr.page_text_lines


@pytest.mark.parametrize("domain", ["fixed", "randomized"])
def test_page_parser_recovers_every_label_from_a_perfectly_read_page(domain):
    for t in make_tasks(41, 400, render=False, domain=domain):
        got = page_ocr.page_to_oracle(_page_lines(t.form))
        assert got is not None and types_of(got) == types_of(t.expected), t.task_id
        assert domain_study._field_errors(t, _page_lines(t.form)) == []


def test_page_parser_tolerates_the_engine_s_spacing_and_label_misreads():
    t = make_tasks(41, 1, render=False, domain="randomized")[0]
    lines = [s.replace(" ", "").replace("DOB", "D0B").replace("Section1name", "SectionTname")
             for s in _page_lines(t.form)]
    assert types_of(page_ocr.page_to_oracle(lines)) == types_of(t.expected)


def test_an_unreadable_page_is_no_prediction_not_a_repaired_one():
    t = make_tasks(41, 1, render=False)[0]
    lines = _page_lines(t.form)
    assert page_ocr.page_to_oracle(lines[:3]) is None
    assert page_ocr.page_to_oracle([s.replace("Audit date: 2027", "Audit date: 2O27")
                                    for s in lines]) is None
    assert domain_study._field_errors(t, lines[:3]) is None


def test_image_only_user_turn_carries_no_field():
    assert not any(ch.isdigit() for ch in page_ocr.IMAGE_ONLY_USER_TURN)
    with pytest.raises(ValueError):
        parse_prompt(page_ocr.IMAGE_ONLY_USER_TURN)


def test_literal_heuristic_is_substring_tests_only_and_breaks_off_the_fixed_domain():
    fixed = make_tasks(43, 400, render=False)
    rand = make_tasks(43, 400, render=False, domain="randomized")
    assert all(types_of(domain_study.literal_heuristic_exact(t)) == types_of(t.expected)
               for t in fixed)
    wrong = sum(types_of(domain_study.literal_heuristic_exact(t)) != types_of(t.expected)
                for t in rand)
    assert wrong > 100
    # the leak is still there: the regex arm is exact on both
    assert all(types_of(prompt_text_to_oracle(t)) == types_of(t.expected) for t in fixed + rand)
    assert "Audit date: " in prompt_text(rand[0])


def test_committed_study_predictions_are_recomputed_from_its_own_numbers(artifact):
    assert artifact["predictions"] == domain_study._predictions(artifact)
    assert [p["n"] for p in artifact["predictions"]] == list(range(1, 17))


def test_committed_study_has_no_reverification_label_off_the_authorized_category(artifact):
    files = artifact["label_audit"]["reverification_by_file"]
    assert set(files) == {"golden.jsonl", "train.jsonl", "val.jsonl", "r0-seed2777.jsonl",
                          "r-train.jsonl", "r-val.jsonl"}
    assert all(f["on_non_authorized"] == 0 and f["reverification_labels"] > 0
               for f in files.values())
    before = artifact["label_audit"]["before_this_change"]["golden.jsonl"]
    assert before["citizen"] == 55 and sum(before.values()) == 93


def test_committed_image_rows_replay_from_the_committed_ocr_text(artifact):
    """Every OCR number in the artifact follows from the committed record and
    this tree's parser; the engine is not needed."""
    for name, path in RECORDS.items():
        cell = artifact["image_only"][name]
        assert cell["record"]["sha256"] == page_ocr._sha256_file(str(path))
        record = page_ocr.load_record(str(path))
        assert len(record) == cell["n_tasks"] == domain_study.OCR_N
        parsed = sum(page_ocr.page_to_oracle(page_ocr.lines_of(r)) is not None
                     for r in record.values())
        assert parsed == cell["arms"]["ocr_parse_verify"]["exact"]["parse_rate"]["k"]
        meta = json.loads(Path(str(path) + ".meta.json").read_text())
        assert meta["gpu"] == "none" and meta["external_cost_usd"] == 0
        assert meta["packages"]["rapidocr-onnxruntime"] == "1.4.4"


def test_committed_study_never_touches_seed_1009_and_calls_no_model(artifact):
    seeds = {s for f in artifact["inputs"].values() for s in f["generator_seeds"]}
    assert seeds == {7, 777, 2025, 2777}
    assert "No language or vision model" in artifact["what"]


def test_committed_tables_in_benchmark_md_are_generated(artifact):
    text = (ROOT / "docs" / "BENCHMARK.md").read_text()
    for name, render in (("domain-image", domain_study.render_tables),
                         ("domain-image-predictions", domain_study.render_predictions)):
        begin, end = f"<!-- {name}:begin -->\n", f"\n<!-- {name}:end -->"
        assert begin in text and end in text, name
        assert text.split(begin)[1].split(end)[0] == render(artifact), name


def test_page_text_lines_are_what_the_renderer_draws(monkeypatch):
    """`page_text_lines` restates the renderer's text; hold the two together."""
    from PIL import ImageDraw
    from habeas_forge.generate import render_form
    drawn = []
    real = ImageDraw.ImageDraw.text
    monkeypatch.setattr(ImageDraw.ImageDraw, "text",
                        lambda self, xy, text, *a, **k: (drawn.append(text), real(self, xy, text, *a, **k))[1])
    for t in make_tasks(47, 30, render=False, domain="randomized"):
        drawn.clear()
        render_form(t.form, 0.0)
        assert drawn == page_ocr.page_text_lines(t.form)


def test_word_recall_is_a_lenient_substring_count():
    assert page_ocr.word_recall(["Hire", "date:", "2026-08-03", "a"], ["Hiredate:2026-0803"]) == (3, 3)
    assert page_ocr.word_recall(["Section", "name"], ["SectionTnarne"]) == (1, 2)


def test_class_set_is_the_taxonomy():
    assert set(domain_study.LITERAL_RULES) == set(ViolationType)
