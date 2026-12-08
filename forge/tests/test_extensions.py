"""Tests for habeas_forge.ext: the extension points must work without
editing core code, and must not change the core oracle's output."""

import sys
from importlib import metadata

import pytest

from habeas_forge import ext
from habeas_forge.ext import (clear_registry, load_entry_points, register_backend,
                              register_dataset, register_reader, register_rule,
                              verify_extended)
from habeas_forge.schema import (FormI9, PresentedDoc, Severity, Violation,
                                 ViolationType)
from habeas_forge.verify import verify


@pytest.fixture(autouse=True)
def _isolate_registry():
    clear_registry()
    yield
    clear_registry()


def clean_form() -> FormI9:
    return FormI9(
        edition="2023-08-01", hire_date="2026-01-05", section2_date="2026-01-07",
        section1_complete=True, habeasation_category="citizen",
        documents=[PresentedDoc(doc_type="passport", list_type="A",
                                number="P1", expiration="2030-01-01")],
        reverified=False, work_auth_expiration=None,
        name_section1="A B", name_section2="A B",
        dob_section1="1990-01-01", dob_section2="1990-01-01",
        remote_examination=False, audit_date="2026-02-01",
    )


def toy_rule(form: FormI9) -> list[Violation]:
    """A toy extension rule: conservative extra check, not part of the
    frozen taxonomy, reusing an existing type because the violation
    taxonomy is a contract (CONTRACTS.md)."""
    if form.remote_examination and not form.everify_enrolled:
        return []
    if form.remote_examination:
        return [Violation(type=ViolationType.REMOTE_EXAM_INVALID, severity=Severity.HIGH,
                          field="SECTION2.REMOTE", observed="toy rule fired",
                          expected="toy rule not fired", cfr="toy",
                          correction="toy")]
    return []


def test_core_oracle_unchanged_by_registration():
    form = clean_form()
    before = verify(form)
    register_rule("toy", toy_rule)
    after = verify(form)
    assert before == after  # registration never touches the frozen oracle


def test_rule_extension_flags_through_verify_extended_only():
    form = clean_form()
    form = form.model_copy(update={"remote_examination": True,
                                   "everify_enrolled": True,
                                   "remote_copies_retained": True})
    assert verify(form).verdict == "PASS"
    assert verify_extended(form).verdict == "PASS"  # nothing registered yet
    register_rule("toy", toy_rule)
    out = verify_extended(form)
    assert out.verdict == "FLAG"
    assert out.violations[-1].observed == "toy rule fired"
    # core violations (none here) would come first, unchanged:
    base = verify(form)
    assert out.violations[:len(base.violations)] == list(base.violations)


def test_rule_returning_non_violation_is_rejected():
    register_rule("bad", lambda form: [{"not": "a violation"}])
    with pytest.raises(TypeError):
        verify_extended(clean_form())


def test_rule_returning_non_contract_severity_is_rejected():
    def bad_severity_rule(form):
        return [Violation(type=ViolationType.REMOTE_EXAM_INVALID, severity=Severity.LOW,
                          field="SECTION2.REMOTE", observed="x", expected="y",
                          cfr="toy", correction="toy")]

    register_rule("bad-severity", bad_severity_rule)
    with pytest.raises(ValueError, match="contract fixes it as HIGH"):
        verify_extended(clean_form())


def test_reader_and_dataset_registry_roundtrip():
    register_reader("constant-empty", lambda task: {})
    register_dataset("one-clean-form", lambda: [])
    assert ext.READERS["constant-empty"](None) == {}
    assert ext.DATASETS["one-clean-form"]() == []


def test_noncallable_rule_reader_and_dataset_are_rejected_at_registration():
    with pytest.raises(TypeError, match="rule extension must be callable"):
        register_rule("bad-rule", 42)
    with pytest.raises(TypeError, match="reader extension must be callable"):
        register_reader("bad-reader", 42)
    with pytest.raises(TypeError, match="dataset extension must be callable"):
        register_dataset("bad-dataset", 42)
    assert "bad-rule" not in ext.RULES
    assert "bad-reader" not in ext.READERS
    assert "bad-dataset" not in ext.DATASETS


def test_backend_registration_requires_complete():
    class NoComplete:
        pass

    with pytest.raises(TypeError):
        register_backend("bad", NoComplete())

    class Toy:
        def complete(self, system, user, image_b64):
            return "{}"

    register_backend("toy", Toy())
    assert ext.BACKENDS["toy"].complete("s", "u", "") == "{}"


def test_entry_point_discovery(monkeypatch):
    class FakeEP:
        name = "ep-toy"

        def load(self):
            return toy_rule

    monkeypatch.setattr(metadata, "entry_points",
                        lambda group: [FakeEP()] if group == "habeas.rules" else [])
    loaded = load_entry_points()
    assert loaded["habeas.rules"] == ["ep-toy"]
    assert "ep-toy" in ext.RULES


def test_entry_point_failure_is_a_warning_not_an_exception(monkeypatch):
    class BrokenEP:
        name = "broken"

        def load(self):
            raise ImportError("plugin broken")

    monkeypatch.setattr(metadata, "entry_points",
                        lambda group: [BrokenEP()] if group == "habeas.rules" else [])
    with pytest.warns(UserWarning):
        loaded = load_entry_points()
    assert loaded["habeas.rules"] == []
    assert "broken" not in ext.RULES


def test_real_dist_info_plugin_with_noncallable_objects_warns_and_registers_nothing(
        tmp_path, monkeypatch):
    """Load malformed objects through importlib.metadata's real dist-info
    discovery path (not a monkeypatched entry_points result)."""
    (tmp_path / "malformed_habeas_plugin.py").write_text(
        "bad_rule = 42\n"
        "bad_reader = 42\n"
        "bad_backend = 42\n"
        "bad_dataset = 42\n",
        encoding="utf-8")
    dist_info = tmp_path / "malformed-habeas-plugin-0.1.dist-info"
    dist_info.mkdir()
    (dist_info / "METADATA").write_text(
        "Metadata-Version: 2.1\nName: malformed-habeas-plugin\nVersion: 0.1\n",
        encoding="utf-8")
    (dist_info / "entry_points.txt").write_text(
        "[habeas.rules]\nbad-rule = malformed_habeas_plugin:bad_rule\n"
        "[habeas.readers]\nbad-reader = malformed_habeas_plugin:bad_reader\n"
        "[habeas.backends]\nbad-backend = malformed_habeas_plugin:bad_backend\n"
        "[habeas.datasets]\nbad-dataset = malformed_habeas_plugin:bad_dataset\n",
        encoding="utf-8")
    monkeypatch.syspath_prepend(str(tmp_path))

    with pytest.warns(UserWarning) as caught:
        loaded = load_entry_points()

    assert all(loaded[group] == [] for group in (
        "habeas.rules", "habeas.readers", "habeas.backends", "habeas.datasets"))
    assert "bad-rule" not in ext.RULES
    assert "bad-reader" not in ext.READERS
    assert "bad-backend" not in ext.BACKENDS
    assert "bad-dataset" not in ext.DATASETS
    messages = [str(w.message) for w in caught]
    for group in ("habeas.rules", "habeas.readers", "habeas.backends", "habeas.datasets"):
        assert any(group in message and "failed to load" in message for message in messages)
