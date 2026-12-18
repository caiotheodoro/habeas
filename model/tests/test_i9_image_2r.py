"""I9-IMG 2R: registration constants, reader-row admission and the lenient reading."""
import copy

import pytest
from habeas_forge import i9_layout as L
from habeas_forge.cli import make_tasks

from habeas_model import i9_image_2r as S
from habeas_model import i9_protocol_2 as P2
from habeas_model import i9_protocol_2r as R
from habeas_model import i9img2_recorder as REC
from habeas_model.i9_common import render, wrong_page_perm
from habeas_model.i9img2_records import blank_input_sha256, validate_audit_rows

SHA = "a" * 64


@pytest.fixture(scope="module")
def dev():
    import hashlib
    tasks = make_tasks(3103, 3, False, P2.DOMAIN, verify_fn=None)
    hashes = {t.task_id: hashlib.sha256(render(t)).hexdigest() for t in tasks}
    return tasks, hashes


def _raw(tasks, hashes, arm, condition, keys, n, truth=True):
    perm = wrong_page_perm(len(tasks), P2.WRONG_PAGE_SEED)
    out = {}
    cells = [("blank", None)] if condition == "blank" else [(t.task_id, i) for i, t in enumerate(tasks[:n])]
    for task_id, i in cells:
        if i is None:
            sha, fields = blank_input_sha256(), dict.fromkeys(L.FIELD_KEYS, "")
        else:
            shown = tasks[perm[i]] if condition == "wrong_page" else tasks[i]
            sha, fields = hashes[shown.task_id], L.fields(shown.form)
        for k in keys:
            out[(task_id, k)] = {"shown_sha256": sha, "completion": fields[k] if truth else "x",
                                 "prompt_tokens": 9, "completion_tokens": 2}
    return out


def test_registration_is_frozen_shape():
    assert R.PROTOCOL_STATUS == "registered"
    assert set(R.READERS) == {"smolvlm500m", "smolvlm2_2b", "qwen25vl7b", "qwen3vl8b", "internvl35_8b"}
    assert all(len(p["revision"]) == 40 for p in R.READERS.values())
    assert R.READERS[R.SMOLVLM_ARM]["revision"] == P2.VLM_REVISION
    assert len(R.HOLM_FAMILY) == 25 and len(set(R.HOLM_FAMILY)) == 25
    assert {p[0] for p in R.PREDICTIONS} == {"RA", "RB", "RC", "RE", "RF", "T1", "T2", "RD", "S"}
    assert set(R.abstain_keys()) == set(L.LABELS) and "category" not in R.abstain_keys()
    assert all(q.endswith(R.ABSTAIN_SUFFIX) for q in R.abstain_questions().values())


def test_record_plan_keeps_addendum_files_away_from_the_i9img2_audit_glob(tmp_path):
    tag = "v2-seed4409-n240"
    for arm in R.READER_ARMS:
        plan = R.record_plan(arm, str(tmp_path))
        names = [s["path"].rsplit("/", 1)[1] for s in plan]
        assert not any(n.startswith(f"{tag}.audit-") for n in names)
        assert len(set(names)) == len(names)
    assert R.record_plan(R.SMOLVLM_ARM, str(tmp_path))[0]["kind"] == "p2_vlm"
    assert [s["kind"] for s in R.record_plan(R.DONUT_ARM, str(tmp_path))] == ["p2_donut"] * 3
    with pytest.raises(ValueError):
        R.record_plan("gpt", str(tmp_path))


def test_job_bundle_holds_no_label(dev):
    tasks, hashes = dev
    job = REC.build_job(tasks, hashes)
    text = str(job)
    assert "expected" not in job and "violations" not in text.replace(job["audit"]["system"], "")
    assert [p["task_id"] for p in job["pages"]] == [t.task_id for t in tasks]
    assert set(job["readers"]) == {R.DONUT_ARM, *R.READER_ARMS}


@pytest.mark.parametrize("condition", ["image", "image_abstain", "wrong_page", "blank"])
def test_reader_rows_round_trip_and_refusals(dev, monkeypatch, condition):
    tasks, hashes = dev
    monkeypatch.setattr(R, "READER_N", 3)
    monkeypatch.setattr(R, "CONTROL_N", 2)
    arm = "qwen25vl7b"
    keys = R.abstain_keys() if condition == "image_abstain" else list(L.FIELD_KEYS)
    n = 2 if condition == "wrong_page" else 3
    raw = _raw(tasks, hashes, arm, condition, keys, n)
    rows = REC.reader_rows(raw, tasks, hashes, arm, condition, n, SHA, SHA, {"torch": "1"})
    assert S.validate_reader_rows(rows, tasks, hashes, arm, condition)["complete"]
    with pytest.raises(ValueError):
        S.validate_reader_rows(rows[:-1], tasks, hashes, arm, condition)
    for mutate in (lambda r: r.__setitem__("input_sha256", "b" * 64),
                   lambda r: r["provenance"].__setitem__("revision", "0" * 40),
                   lambda r: r["provenance"].__setitem__("prompt_sha256", SHA),
                   lambda r: r["provenance"].__setitem__("evidence_role", "fixture"),
                   lambda r: r.__setitem__("extra", 1)):
        bad = copy.deepcopy(rows)
        mutate(bad[1])
        with pytest.raises(ValueError):
            S.validate_reader_rows(bad, tasks, hashes, arm, condition)
    missing = dict(raw)
    missing.pop(next(iter(missing)))
    with pytest.raises(ValueError):
        REC.reader_rows(missing, tasks, hashes, arm, condition, n, SHA, SHA, {"torch": "1"})


def test_truthful_reader_scores_exact_and_abstain_merge_is_field_complete(dev):
    tasks, hashes = dev
    plain = S._completions([{"task_id": t, "field": k, "completion": c["completion"]}
                            for (t, k), c in _raw(tasks, hashes, "x", "image", L.FIELD_KEYS, 3).items()])
    rows = S.lenient_rows(tasks, plain)
    assert all(r["exact_instance_multiset"] == 1.0 and r["m_all"] == r["n_all"] for r in rows)
    link = S.page_link(rows)
    assert link["all_fields_correct"]["value"] == 1.0 and link["wrong_fields_per_page_mean"] == 0.0


def test_audit_rows_use_the_registered_audit_shape(dev, monkeypatch):
    tasks, hashes = dev
    monkeypatch.setattr(R, "AUDIT_N", 3)
    raw = {(t.task_id, "audit"): {"shown_sha256": hashes[t.task_id], "completion": c}
           for t, c in zip(tasks, ['{"verdict": "PASS", "violations": []}', "", "not json"], strict=True)}
    rows = R.audit_rows(raw, tasks, hashes, "qwen3vl8b", SHA, SHA, "t")
    assert validate_audit_rows(rows, tasks, {"pages": hashes}, ["qwen3vl8b"])["rows"] == 3
    assert [r["capture_event"] for r in rows] == ["completed", "empty_capture", "completed"]


@pytest.mark.parametrize(("key", "text", "want"), [
    ("rev_title", "(Blank)", ""), ("s1_signed", "This field is blank.", ""),
    ("additional", "N/A", "N/A"), ("c_exp", "none", "none"),
    ("everify", 'The box marked with an X is the "Yes" box', "yes"),
    ("copies", "Yes or No", "Yes or No"), ("a_title", "(State ID Card)", "State ID Card"),
    ("s1_last", "Fontaine Sr.", "Fontaine Sr."),
])
def test_lenient_completion_cases(key, text, want):
    assert S.lenient_completion(key, text) == want


def test_kendall_tau_and_empty_study_refusal(tmp_path):
    assert S.kendall_tau([1, 2, 3], [1, 2, 3]) == 1.0
    assert S.kendall_tau([1, 2, 3], [3, 2, 1]) == -1.0
    assert S.kendall_tau([1], [1]) is None
    with pytest.raises(FileNotFoundError):
        S.compute_study(str(tmp_path))
