"""The robustness study: mutation parts, per-class counts, the prompt-format
suite, and the committed artifact (docs/DECISIONS.md, 2026-12-02)."""

import json
from pathlib import Path

import pytest
from habeas_forge.cli import make_tasks, split_tasks
from habeas_forge.generate import NOT_RENDERED
from habeas_forge.schema import FormI9, PresentedDoc, Verdict, ViolationType
from habeas_forge.verify import TYPE_CFR, verify
from pydantic import ValidationError

from habeas_model import leakage, robustness
from habeas_model.baselines import _verdict_of_types, parse_prompt
from habeas_model.open_model import MODEL_SHA256, sha256_text
from habeas_model.schema import SYSTEM_PROMPT

ROOT = Path(__file__).resolve().parents[2]
ARTIFACT = ROOT / "results" / "robustness-study.json"
COMPLETIONS = ROOT / "results" / "open-model-qwen2.5-1.5b-q4km-golden60.jsonl"


@pytest.fixture(scope="module")
def tasks():
    return make_tasks(31, 300, render=False)


def test_unrendered_tasks_are_marked_and_still_oracle_labelled(tasks):
    assert all(t.image_form_sha256 == NOT_RENDERED for t in tasks)
    assert all(t.expected == verify(t.form) for t in tasks)
    train, val = split_tasks(tasks)
    assert len(train) + len(val) == len(tasks)
    assert not {t.task_id for t in train} & {t.task_id for t in val}


def test_attestation_citation_is_the_attestation_clause():
    assert TYPE_CFR[ViolationType.CATEGORY_MISMATCH] == "8 CFR 274a.2(a)(3)"
    assert "274a.2(b)(3)" not in SYSTEM_PROMPT


@pytest.mark.parametrize("bad", ["08/11/2026", "2026-8-11", "20260811", "2026-02-30", ""])
def test_a_non_iso_date_is_rejected_when_the_form_is_built(tasks, bad):
    form = tasks[0].form.model_dump()
    with pytest.raises(ValidationError):
        FormI9(**{**form, "section2_date": bad})
    with pytest.raises(ValidationError):
        PresentedDoc(doc_type="passport", list_type="A", number="P1", expiration=bad)


@pytest.mark.parametrize("part", leakage.PART_NAMES)
def test_each_mutation_part_alone_and_its_complement_preserve_every_label(tasks, part):
    for parts in (frozenset({part}), leakage.ALL_PARTS - {part}):
        out = leakage.mutate_label_preserving(tasks, parts=parts)
        assert [leakage._label(t.expected) for t in out] == \
            [leakage._label(t.expected) for t in tasks]
        assert any(a.form != b.form for a, b in zip(tasks, out, strict=False))


def test_all_parts_is_the_default_mutation_and_bad_parts_are_refused(tasks):
    assert leakage.mutate_label_preserving(tasks) == \
        leakage.mutate_label_preserving(tasks, parts=leakage.ALL_PARTS)
    with pytest.raises(ValueError):
        leakage.mutate_label_preserving(tasks, parts=frozenset())
    with pytest.raises(ValueError):
        leakage.mutate_label_preserving(tasks, parts=frozenset({"typo"}))


def test_per_class_counts_and_nulls(tasks):
    sub = tasks[:120]
    templates = [str(i % 30) for i in range(len(sub))]
    perfect = robustness.per_class(sub, [t.expected for t in sub], templates, B=200)
    for _name, entry in perfect.items():
        if entry["n_expected"]:
            assert entry["recall"] == entry["precision"] == 1.0
            assert entry["recall_ci_bonferroni"] == [1.0, 1.0]
        else:
            assert entry["recall"] is None and entry["precision"] is None
    silent = robustness.per_class(sub, [None] * len(sub), templates, B=200)
    assert all(e["precision"] is None and e["n_predicted"] == 0 for e in silent.values())
    assert all(e["recall"] in (0.0, None) for e in silent.values())
    one = robustness.per_class(
        sub, [_verdict_of_types([ViolationType.TIMELINESS])] * len(sub), templates, B=200)
    n = one["TIMELINESS"]["n_expected"]
    assert one["TIMELINESS"]["recall"] == 1.0
    assert one["TIMELINESS"]["precision"] == round(n / len(sub), 6)
    lo, hi = one["TIMELINESS"]["precision_ci95"]
    blo, bhi = one["TIMELINESS"]["precision_ci_bonferroni"]
    assert blo <= lo <= one["TIMELINESS"]["precision"] <= hi <= bhi


def test_rewrites_change_the_prompt_and_the_tolerant_parser_recovers_the_form(tasks):
    for task in tasks[:150]:
        text = leakage.prompt_text(task)
        want = parse_prompt(text + "\n")
        for name, rewrite in robustness.REWRITES.items():
            new = rewrite(text)
            assert new != text, name
            got = parse_prompt(robustness.canonicalise(new) + "\n")
            assert verify(got) == verify(want), name
            if name != "lower_case":
                assert got == want, name


def test_an_arm_that_raises_is_scored_as_unparsed(tasks):
    arm = robustness._text_arm(lambda text: verify(parse_prompt(text)),
                               robustness.REWRITES["us_dates"])
    assert arm(tasks[0]) is None
    point = robustness._point(arm, tasks[:50])
    assert point["parse_rate"] == 0.0 and point["severity_weighted_recall"] == 0.0
    assert robustness._point(arm, []) is None


# ---- the committed artifact ---------------------------------------------------

@pytest.fixture(scope="module")
def artifact():
    return json.loads(ARTIFACT.read_text())


def test_committed_predictions_are_recomputed_from_the_committed_measurements(artifact):
    assert artifact["predictions"] == robustness._predictions(artifact)
    assert len(artifact["predictions"]) >= 19
    assert all(isinstance(p["met"], bool) for p in artifact["predictions"])


def test_committed_study_has_six_pairs_and_never_touches_seed_1009(artifact):
    assert list(robustness._ordered(artifact["seed_pairs"])) == \
        ["7/777"] + [f"{a}/{b}" for a, b in robustness.NEW_PAIRS]
    assert "1009" not in json.dumps(artifact["inputs"])
    assert all(1009 not in pair for pair in robustness.NEW_PAIRS)
    for pair in artifact["seed_pairs"].values():
        assert len(pair["control_shuffle_seeds_G0"]["recall"]) == 20


def test_committed_tables_in_benchmark_md_are_generated(artifact):
    text = (ROOT / "docs" / "BENCHMARK.md").read_text()
    for name, render in (("robustness", robustness.render_tables),
                         ("robustness-predictions", robustness.render_predictions)):
        begin, end = f"<!-- {name}:begin -->\n", f"\n<!-- {name}:end -->"
        assert begin in text and end in text, name
        assert text.split(begin)[1].split(end)[0] == render(artifact), name


def test_no_open_model_row_without_committed_completions(artifact):
    """The protocol: no completions file under results/, no model number."""
    assert COMPLETIONS.exists() == (artifact.get("open_model") is not None)
    readme = (ROOT / "README.md").read_text()
    if not COMPLETIONS.exists():
        assert "| A zero-shot open model on the text channel | **not run**" in readme


def test_open_model_completions_are_the_ones_the_artifact_scored(artifact):
    if not COMPLETIONS.exists():
        pytest.skip("no open-model completions are committed (docs/DECISIONS.md)")
    om = artifact["open_model"]
    rows = [json.loads(line) for line in COMPLETIONS.read_text().splitlines()]
    assert len(rows) == om["completions"]["n"] == robustness.OPEN_MODEL_N
    assert om["model"]["gguf_sha256"] == MODEL_SHA256
    assert om["model"]["decoding"]["temperature"] == 0.0
    assert {r["system_sha256"] for r in rows} == {sha256_text(SYSTEM_PROMPT)}
    import hashlib
    assert hashlib.sha256(COMPLETIONS.read_bytes()).hexdigest() == om["completions"]["sha256"]
    parsed = sum(robustness.to_forge_verdict_with_diagnostics(r["raw"])[0] is not None
                 for r in rows)
    assert round(parsed / len(rows), 6) == om["arms"]["open_model"]["strict"]["parse_rate"]


def test_open_model_row_is_refused_for_a_completion_of_another_prompt(tmp_path, tasks):
    train, _ = split_tasks(tasks)
    golden = make_tasks(32, robustness.OPEN_MODEL_N, render=False)
    rows = [{"task_id": t.task_id, "system_sha256": sha256_text(SYSTEM_PROMPT),
             "user_sha256": sha256_text(leakage.prompt_text(t)),
             "raw": Verdict(verdict="PASS").model_dump_json(), "wall_s": 1.0, "cpu_s": 1.0,
             "usage": {}} for t in golden]
    meta = {"model_repo": "x", "model_file": "x.gguf", "gguf_sha256": "0", "runtime": "x",
            "decoding": {}, "threads": 1, "cpu_count": 1, "platform": "x",
            "peak_rss_kb": 0, "gpu": "none", "external_cost_usd": 0, "resumed_rows": 0}
    path = tmp_path / "c.jsonl"
    (tmp_path / "c.jsonl.meta.json").write_text(json.dumps(meta))
    path.write_text("\n".join(json.dumps(r) for r in rows) + "\n")
    row = robustness.open_model_row(str(path), golden, train, B=50, seed=0)
    assert row["arms"]["open_model"]["strict"]["parse_rate"] == 1.0
    assert row["arms"]["open_model"]["strict"]["severity_weighted_recall"] == 0.0
    rows[3]["user_sha256"] = "0" * 64
    path.write_text("\n".join(json.dumps(r) for r in rows) + "\n")
    with pytest.raises(SystemExit):
        robustness.open_model_row(str(path), golden, train, B=50, seed=0)
