"""Floors, output hygiene, and the committed-artifact checks.

`test_benchmark_is_solvable_from_prompt_text` is a KNOWN LIMITATION written as
a test. It passes because the user turn prints every form field, so a regex
plus the repo's own oracle answers every task without the image and without
a model. It should start failing on the day the field dump leaves the prompt;
that failure is the fix, not a regression.
"""

import json
import random
from pathlib import Path

import pytest

from habeas_forge import generate
from habeas_forge.contamination import structural_signature
from habeas_forge.score import score_contract, score_predictions, summarize

from habeas_model import baselines
from habeas_model.benchmark_eval import run_eval
from habeas_model.dataset_builder import _user_content
from habeas_model.schema import to_forge_verdict, to_forge_verdict_with_diagnostics

ROOT = Path(__file__).resolve().parents[2]
FLOORS = ROOT / "results" / "floors-golden-seed777.json"
CONTAM = ROOT / "results" / "contamination-seed7-vs-777.json"
MANIFEST = ROOT / "results" / "data-manifest.json"
GOLDEN_FIRST_ID = "i9-777-997742588"


def _stub_render(form, ocr_noise_level=0.0, rng=None):
    # Same RNG draws as render_form (licensed by
    # forge/tests/test_scorers_and_contamination.py), no pixels.
    if ocr_noise_level > 0:
        level = max(0.0, min(1.0, ocr_noise_level))
        rng.randint(0, 2**31 - 1)
        if level > 0.5:
            rng.uniform(-1.5, 1.5)
    return b"stub"


def _pilot(seed, n):
    rng = random.Random(seed)
    return [generate.task(rng, seed, n_violations=rng.choice([0, 1, 1, 2]),
                          difficulty=round(rng.random(), 2)) for _ in range(n)]


@pytest.fixture(scope="module")
def sample():
    mp = pytest.MonkeyPatch()
    mp.setattr(generate, "render_form", _stub_render)
    try:
        golden, train = _pilot(777, 200), _pilot(7, 400)
    finally:
        mp.undo()
    assert golden[0].task_id == GOLDEN_FIRST_ID
    return golden, train


def _score(arm, tasks, scorer=score_predictions):
    return summarize([scorer(t.expected, arm(t)) for t in tasks])


# ---- the floors -------------------------------------------------------------

def test_benchmark_is_solvable_from_prompt_text(sample):
    golden, _ = sample
    s = _score(baselines.prompt_text_to_oracle, golden)
    assert s["severity_weighted_recall"] == 1.0
    assert s["verdict_accuracy"] == 1.0
    assert s["false_positives_per_task"] == 0.0
    assert s["citation_exact_match"] == 1.0


def test_prompt_text_round_trips_every_form_field(sample):
    golden, _ = sample
    for t in golden:
        assert baselines.parse_prompt(_user_content(t, "")) == t.form


def test_parse_prompt_fails_loudly_once_the_field_dump_is_gone():
    with pytest.raises(ValueError):
        baselines.parse_prompt("[document page image, base64 PNG, 0 chars omitted]")


def test_trivial_arms_behave_as_constructed(sample):
    golden, train = sample
    arms = baselines.make_arms(train)
    n_flag = sum(t.expected.verdict == "FLAG" for t in golden) / len(golden)
    assert _score(arms["always_pass"], golden)["verdict_accuracy"] == pytest.approx(1 - n_flag)
    assert _score(arms["always_flag"], golden)["verdict_accuracy"] == pytest.approx(n_flag)
    every = _score(arms["flag_every_type"], golden)
    assert every["severity_weighted_recall"] == 1.0
    assert every["false_positives_per_task"] > 8.0
    assert _score(arms["oracle"], golden)["severity_weighted_recall"] == 1.0


def test_lookup_floor_uses_only_train_and_is_exact_on_seen_templates(sample):
    golden, train = sample
    arms = baselines.make_arms(train)
    seen = {structural_signature(t.form) for t in train}
    hit = [t for t in golden if structural_signature(t.form) in seen]
    assert len(hit) > len(golden) // 2
    assert _score(arms["train_template_lookup"], hit)["severity_weighted_recall"] == 1.0
    # With no training data the arm degrades to always-FLAG.
    empty = baselines.make_arms([])
    assert _score(empty["train_template_lookup"], golden)["severity_weighted_recall"] == 0.0


def test_floors_are_identical_under_both_scorers(sample):
    golden, train = sample
    for name, arm in baselines.make_arms(train).items():
        assert _score(arm, golden) == _score(arm, golden, score_contract), name


def test_scorer_probe_separates_the_two_scorers(sample):
    golden, _ = sample
    strict = _score(baselines._severity_inverted, golden)
    contract = _score(baselines._severity_inverted, golden, score_contract)
    assert strict["severity_weighted_recall"] < 0.9 and strict["false_positives_per_task"] > 0.1
    assert contract["severity_weighted_recall"] == 1.0
    assert contract["false_positives_per_task"] == 0.0


# ---- malformed output is counted, not hidden --------------------------------

def _banana(task):
    v = task.expected.violations[0]
    good = {"type": v.type.value, "severity": v.severity.value, "cfr": v.cfr}
    return json.dumps({"verdict": "banana",
                       "violations": [{"type": "MADE_UP", "severity": "HIGH"}] + [good] * 3})


def test_malformed_completion_is_counted(sample):
    golden, _ = sample
    one = next(t for t in golden if len(t.expected.violations) == 1)
    raw = _banana(one)
    verdict, diag = to_forge_verdict_with_diagnostics(raw)
    assert diag == {"coerced_verdict": 1, "dropped_violations": 1, "duplicate_violations": 2}
    # The scoreable verdict is unchanged: it still scores as a perfect answer,
    # which is exactly why the counters have to exist.
    assert verdict == to_forge_verdict(raw)
    assert score_predictions(one.expected, verdict)["verdict_correct"] == 1.0
    assert score_predictions(one.expected, verdict)["fp"] == 0


def test_clean_and_unparseable_completions_have_zero_counters():
    clean = json.dumps({"verdict": "PASS", "violations": []})
    assert to_forge_verdict_with_diagnostics(clean)[1] == {
        "coerced_verdict": 0, "dropped_violations": 0, "duplicate_violations": 0}
    verdict, diag = to_forge_verdict_with_diagnostics("not json")
    assert verdict is None and not any(diag.values())


def test_run_eval_reports_both_scorers_and_output_hygiene(sample, tmp_path):
    golden, _ = sample
    tasks = [t for t in golden if len(t.expected.violations) == 1][:4]
    path = tmp_path / "tasks.jsonl"
    path.write_text("".join(t.model_dump_json() + "\n" for t in tasks))
    by_id_prefix = {_user_content(t, "").rsplit("\n", 1)[0]: _banana(t) for t in tasks}

    class Banana:
        def complete(self, system, user, image_b64):
            return by_id_prefix[user.rsplit("\n", 1)[0]]

    out = tmp_path / "pred.jsonl"
    summary = run_eval(str(path), Banana(), str(out), max_workers=2)
    assert summary["scorer"] == "strict" and summary["contract"]["scorer"] == "contract"
    assert summary["severity_weighted_recall"] == 1.0
    assert summary["output_hygiene"] == {
        "coerced_verdict": 4, "dropped_violations": 4, "duplicate_violations": 8,
        "tasks_with_repaired_output": 4, "tasks_without_diagnostics": 0}
    # A checkpoint written before diagnostics existed is reported as such.
    legacy = tmp_path / "legacy.jsonl"
    legacy.write_text("".join(
        json.dumps({k: v for k, v in json.loads(line).items() if k != "diagnostics"}) + "\n"
        for line in out.read_text().splitlines()))
    again = run_eval(str(path), Banana(), str(legacy))
    assert again["output_hygiene"]["tasks_without_diagnostics"] == 4


# ---- committed artifacts ----------------------------------------------------

@pytest.fixture(scope="module")
def floors():
    return json.loads(FLOORS.read_text())


def test_committed_floors_match_the_acceptance_table(floors):
    expected = {  # recall, verdict accuracy, FP/task — refinement plan, item 1
        "always_pass": (0.000, 0.272, 0.00),
        "always_flag": (0.000, 0.728, 0.00),
        "flag_every_type": (1.000, 0.728, 9.07),
        "train_template_lookup": (0.828, 1.000, 0.00),
        "prompt_text_to_oracle": (1.000, 1.000, 0.00),
        "oracle": (1.000, 1.000, 0.00),
    }
    assert set(floors["arms"]) == set(expected) == set(baselines.ARM_INFO)
    for name, (recall, acc, fp) in expected.items():
        for scorer in ("strict", "contract"):
            s = floors["arms"][name][scorer]
            assert round(s["severity_weighted_recall"], 3) == recall, (name, scorer)
            assert round(s["verdict_accuracy"], 3) == acc, (name, scorer)
            assert round(s["false_positives_per_task"], 2) == fp, (name, scorer)


def test_committed_template_interval_is_at_least_as_wide_as_task_interval(floors):
    ci = floors["arms"]["train_template_lookup"]["ci95_strict"]
    (tl, th), (gl, gh) = (ci[k]["severity_weighted_recall"] for k in ("by_task", "by_template"))
    assert ci["by_task"]["n_units"] == 1000 and ci["by_template"]["n_units"] == 273
    assert gh - gl >= th - tl
    assert gl <= tl and gh >= th


def test_committed_scorer_probe(floors):
    probe = floors["scorer_probe"]["severity_inverted"]
    assert round(probe["strict"]["severity_weighted_recall"], 3) == 0.784
    assert round(probe["strict"]["false_positives_per_task"], 3) == 0.295
    assert probe["contract"]["severity_weighted_recall"] == 1.0
    assert probe["contract"]["false_positives_per_task"] == 0.0


def test_committed_artifacts_describe_the_same_files(floors):
    manifest = json.loads(MANIFEST.read_text())["files"]
    contam = json.loads(CONTAM.read_text())
    assert floors["inputs"]["eval"]["sha256"] == manifest["golden.jsonl"]["sha256"]
    assert floors["inputs"]["train"]["sha256"] == manifest["train.jsonl"]["sha256"]
    assert floors["inputs"]["val"]["sha256"] == manifest["val.jsonl"]["sha256"]
    assert contam["inputs"]["eval"]["sha256"] == manifest["golden.jsonl"]["sha256"]
    assert contam["inputs"]["train"]["sha256"] == manifest["train.jsonl"]["sha256"]
    assert contam["inputs"]["pool"]["sha256"] == manifest["pilot-seed7-n2000.jsonl"]["sha256"]
    assert manifest["golden.jsonl"]["generator_seeds"] == [777]
    assert manifest["train.jsonl"]["generator_seeds"] == [7]
    assert floors["bootstrap"]["units"]["by_template"] == \
        contam["structural_vs_train"]["eval_distinct_templates"]


def test_committed_contamination_report_states_the_structural_overlap():
    contam = json.loads(CONTAM.read_text())
    assert contam["exact_signature_overlap"] == 0
    vs_train, vs_pool = contam["structural_vs_train"], contam["structural_vs_pool"]
    assert vs_train["eval_distinct_templates"] == 273
    assert vs_train["eval_tasks_sharing_template_with_train"] == 916
    assert vs_pool["eval_tasks_sharing_template_with_train"] == 932
    # Why the probe is report-only: a template-disjoint golden has no PASS case.
    assert vs_train["eval_template_disjoint_tasks"] == 84
    assert vs_train["eval_template_disjoint_pass"] == 0
