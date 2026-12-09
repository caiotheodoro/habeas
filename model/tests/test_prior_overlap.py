"""Tests for the FUNSD template-replication artifact."""

import json
import re
from collections import Counter
from pathlib import Path

import pytest

from habeas_model import prior_overlap

ROOT = Path(__file__).resolve().parents[2]
ARTIFACT = ROOT / "results" / "prior-benchmark-overlap.json"
FUNSD = ROOT / "forge" / "data" / "funsd"


def test_label_set_signature_ignores_order_and_case():
    a = frozenset({"Date", "TO", "company"})
    b = frozenset({"company", "date", "to"})
    assert prior_overlap.digest(a) == prior_overlap.digest(b)


def test_near_mode_threshold_is_inclusive():
    train = {"train1": frozenset({"a", "b", "c", "d"})}
    test = {"test1": frozenset({"a", "b", "c", "x"})}
    # intersection 3, union 5, Jaccard exactly 0.6; construct exact 0.8 below
    train = {"train1": frozenset({"a", "b", "c", "d"})}
    test = {"test1": frozenset({"a", "b", "c", "d", "x"})}
    assert len({"a", "b", "c", "d"}) / len({"a", "b", "c", "d", "x"}) == 0.8
    assert prior_overlap.replicated(train, test, "near") == ["test1"]


def test_shuffle_control_keeps_label_counts():
    sets = {
        "f1": frozenset({"a", "b", "c"}),
        "f2": frozenset({"a", "d"}),
        "f3": frozenset({"b", "e"}),
        "f4": frozenset({"c", "d", "e"}),
    }
    before = Counter(x for s in sets.values() for x in s)
    got = prior_overlap.shuffled(sets, 0)
    after = Counter(x for s in got.values() for x in s)
    assert before == after
    assert sorted(got) == sorted(sets)
    assert [len(got[f]) for f in got] == [len(sets[f]) for f in got]


def test_artifact_holds_no_corpus_text():
    data = json.loads(ARTIFACT.read_text())
    ids = re.compile(r"^\d+(_\d+)?$")
    digest = re.compile(r"^[0-9a-f]{64}$")

    def walk(x, path=""):
        if isinstance(x, dict):
            for k, v in x.items():
                walk(v, f"{path}.{k}" if path else k)
        elif isinstance(x, list):
            for v in x:
                walk(v, path)
        elif isinstance(x, str):
            allowed = (
                ids.fullmatch(x) or digest.fullmatch(x)
                or path.startswith(("sroie", "agreement", "shuffle_control", "provenance", "paper"))
                or x in {"exact", "near", "train", "test", "not opened", "agrees", "differs", "not run"}
                or x.startswith(("arXiv:", "http"))
            )
            assert allowed, (path, x)

    walk(data["funsd"])
    assert data["sroie"]["status"] == "not run"


def test_unopened_paper_arm_uses_exact_not_run_semantics():
    data = json.loads(ARTIFACT.read_text())
    paper = data["funsd"]["paper"]
    assert paper["status"] == "not run"
    assert paper["definition"] == "not opened"
    assert "not stated" not in json.dumps(paper)


def test_prior_overlap_provenance_is_portable_across_python_patch_releases():
    data = json.loads(ARTIFACT.read_text())
    assert data["provenance"]["python_requires"] == ">=3.11"
    assert "python" not in data["provenance"]


@pytest.mark.skipif(not (FUNSD / "dataset.zip").exists(), reason="FUNSD corpus absent")
def test_artifact_reproduces_when_funsd_present():
    got = prior_overlap.compute(str(FUNSD))
    want = json.loads(ARTIFACT.read_text())
    assert got == want
