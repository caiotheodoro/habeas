"""Docs may only state numbers that a committed results file contains.

- The floors table in docs/BENCHMARK.md must equal, byte for byte, what
  `baselines.render_table` produces from results/floors-golden-seed777.json.
- The README claims table must equal, byte for byte, what `claims.render`
  builds from named keys of results/*.json; a three-decimal figure elsewhere
  in the README must be one that table prints.
- Claims withdrawn on 2026-12-01 and 2026-12-02 must not come back, in any
  tracked document except the dated log.
"""

import json
import re
from pathlib import Path

from habeas_model import baselines, claims

ROOT = Path(__file__).resolve().parents[2]
RESULTS = ROOT / "results"


def _block(path: Path, name: str) -> str:
    text = path.read_text()
    m = re.search(rf"<!-- {name}:begin -->\n(.*?)\n<!-- {name}:end -->", text, re.DOTALL)
    assert m, f"{path.name} has no {name} block"
    return m.group(1)


def _numbers_in_results() -> set[str]:
    """Every number in results/*.json, as the strings a doc may print:
    integers as-is, floats at 2 and 3 decimals."""
    out: set[str] = set()

    def walk(x):
        if isinstance(x, bool):
            return
        if isinstance(x, int):
            out.add(str(x))
        elif isinstance(x, float):
            out.update({f"{x:.3f}", f"{x:.2f}"})
            if x == int(x):
                out.add(str(int(x)))
        elif isinstance(x, dict):
            for v in x.values():
                walk(v)
        elif isinstance(x, list):
            for v in x:
                walk(v)

    for path in sorted(RESULTS.glob("*.json")):
        walk(json.loads(path.read_text()))
    return out


def test_benchmark_floors_table_is_generated_from_the_results_file():
    result = json.loads((RESULTS / "floors-golden-seed777.json").read_text())
    assert _block(ROOT / "docs" / "BENCHMARK.md", "floors") == baselines.render_table(result)


def test_benchmark_harness_table_is_generated_from_the_results_file():
    result = json.loads((RESULTS / "floors-golden-seed777.json").read_text())
    assert _block(ROOT / "docs" / "BENCHMARK.md", "harness") == \
        baselines.render_harness_table(result)


def test_the_readme_claims_table_is_generated_from_named_results_keys():
    assert _block(ROOT / "README.md", "claims") == claims.render()
    rows = claims.rows()
    assert len(rows) >= 19
    assert sum(1 for _, status, _, _ in rows if status.startswith("measured")) >= 15


def test_no_claims_row_is_over_60_words():
    """The README table is the short surface; detail lives in generated qualifiers."""
    rows = [r for r in _block(ROOT / "README.md", "claims").splitlines()[2:]]
    assert len(rows) == len(claims.rows())
    for row in rows:
        cells = [c.strip() for c in row.strip("|").split("|")]
        assert len(cells) == 3, row
        assert len(" ".join(cells).split()) <= 60, row


def test_claims_qualifiers_are_generated_in_final_row_order():
    block = _block(ROOT / "docs" / "BENCHMARK.md", "claims-qualifiers")
    assert block == claims.qualifiers_block()
    expected = [f"{i}. {q}" for i, (_, _, _, q) in enumerate(claims.rows(), 1) if q]
    assert block.splitlines() == expected
    assert len(expected) >= 30
    assert any("not Form I-9" in line for line in expected)
    assert any("no practitioner or legal validation" in line for line in expected)
    for kept in ("0.682 [0.614, 0.747]", "shown another form's page", "+0.189",
                 "false positives per page", "exact type/severity set 1.000",
                 "11 binary_task_proportion"):
        assert kept in block, kept


def test_a_changed_results_value_changes_the_generated_claims_table(tmp_path):
    """The binding is to a key, not to 'some number somewhere in results/'."""
    for rel in (claims.FLOORS, claims.MANIFEST, claims.CONTAM, claims.ROBUST, claims.DOMAIN,
                claims.FUNSD_KV, claims.FUNSD_KV2, claims.KIE_H2H, claims.I9_IMG, claims.I9_CORRECTED, claims.R0_CORRECTED,
                claims.I9_BOUNDARY, claims.FUNSD_PRIVACY, claims.PRIOR_OVERLAP, claims.STAKES, claims.ADVERSARIAL_SUITE,
                "results/i9-image-2-study.json", "results/i9-image-2r-study.json",
                "results/i9-image-3-study.json"):
        (tmp_path / rel).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / rel).write_text((ROOT / rel).read_text())
    assert claims.render(tmp_path) == claims.render()
    floors = json.loads((tmp_path / claims.FLOORS).read_text())
    floors["arms"]["train_template_lookup"]["strict"]["severity_weighted_recall"] = 0.871
    (tmp_path / claims.FLOORS).write_text(json.dumps(floors))
    changed = claims.render(tmp_path)
    assert "recall 0.871" in changed and changed != claims.render()


def test_the_funsd_rows_follow_the_study_file_and_never_call_it_an_i9_result(tmp_path):
    for rel in (claims.FLOORS, claims.MANIFEST, claims.CONTAM, claims.ROBUST, claims.DOMAIN,
                claims.FUNSD_KV):
        (tmp_path / rel).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / rel).write_text((ROOT / rel).read_text())
    kv = json.loads((tmp_path / claims.FUNSD_KV).read_text())
    rows = claims.funsd_rows(tmp_path)
    assert "not Form I-9" in rows[0][3] and "`verify()` is not involved" in rows[0][3]
    assert f"{kv['arms']['ocr_layout']['answered']['anls']:.3f}" in rows[0][0]
    # a record that stops early is said to be incomplete, in the status cell
    scored = bool(kv["vlm"]["image"]["answered"])
    kv["vlm"]["image"]["complete"] = False
    kv["arms"]["ocr_layout"]["answered"]["anls"] = 0.123
    (tmp_path / claims.FUNSD_KV).write_text(json.dumps(kv))
    changed = claims.funsd_rows(tmp_path)
    assert "ANLS 0.123" in changed[0][0]
    assert ("incomplete" if scored else "not run") in (changed[1][3] if scored else changed[1][1])
    # the row for an I-9 page read by a model stays unmeasured
    assert any("Form I-9 page" in a and "not tested" in b for a, b, _, _ in claims.UNMEASURED)


def test_the_headline_block_is_generated_and_names_floor_and_interval():
    block = _block(ROOT / "README.md", "headline")
    assert block == claims.headline()
    assert "text-only floor" in block
    assert re.search(r"\[\d\.\d{3}, \d\.\d{3}\]", block)
    assert "not an I-9 compliance result" in block
    assert "registered before the run" in block


def test_a_changed_h1_value_changes_the_headline(tmp_path):
    target = tmp_path / claims.FUNSD_KV2
    target.parent.mkdir(parents=True)
    target.write_text((ROOT / claims.FUNSD_KV2).read_text())
    assert claims.headline(tmp_path) == claims.headline()
    study = json.loads(target.read_text())
    study["h1"]["difference"] += 0.1
    target.write_text(json.dumps(study))
    changed = claims.headline(tmp_path)
    assert changed != claims.headline()
    assert f"{study['h1']['difference']:+.3f}" in changed


def test_benchmark_fkv2_block_is_generated_from_the_study_file():
    from habeas_model import claims_fkv2
    result = json.loads((RESULTS / "funsd-kv2-study.json").read_text())
    assert _block(ROOT / "docs" / "BENCHMARK.md", "funsd-kv2") == claims_fkv2.render_tables(result)


def test_fkv2_rows_are_model_rows_plus_h1_and_prediction_count():
    from habeas_model.claims_fkv2 import fkv2_rows
    rows = fkv2_rows()
    assert len(rows) == 5
    assert rows[0][0].startswith("SmolVLM-500M scores ANLS")
    assert rows[1][0].startswith("Donut-DocVQA scores ANLS")
    assert rows[2][0].startswith("LayoutLMv3-FUNSD plus the fixed layout rule scores ANLS")
    joined = "\n".join(a + " | " + b + " | " + q for a, b, _, q in rows)
    assert "minus the train-prior text-only floor" in joined
    assert "minus the OCR rule" in joined
    assert "registered H3, missed" in joined
    assert "registered H4, missed" in joined
    assert "H3 and H4 remain missed/not supported" in joined
    assert "not a broad KIE ranking" in joined


def test_the_overlap_row_follows_the_artifact(tmp_path):
    for rel in (claims.FLOORS, claims.MANIFEST, claims.CONTAM, claims.ROBUST, claims.DOMAIN,
                claims.FUNSD_KV, claims.FUNSD_KV2, claims.KIE_H2H, claims.I9_IMG, claims.I9_CORRECTED, claims.R0_CORRECTED,
                claims.I9_BOUNDARY, claims.FUNSD_PRIVACY, claims.PRIOR_OVERLAP, claims.STAKES, claims.ADVERSARIAL_SUITE,
                "results/i9-image-2-study.json", "results/i9-image-2r-study.json",
                "results/i9-image-3-study.json"):
        (tmp_path / rel).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / rel).write_text((ROOT / rel).read_text())
    before = claims.render(tmp_path)
    assert "Laatiri et al. 2023" in before
    overlap = json.loads((tmp_path / claims.PRIOR_OVERLAP).read_text())
    overlap["funsd"]["exact"]["k"] += 1
    overlap["funsd"]["exact"]["value"] = 0.123
    (tmp_path / claims.PRIOR_OVERLAP).write_text(json.dumps(overlap))
    changed = claims.render(tmp_path)
    assert changed != before and "0.123" in changed and "Laatiri et al. 2023" in changed


def test_every_claim_row_names_its_evidence_or_says_it_has_none():
    rows = [r for r in _block(ROOT / "README.md", "claims").splitlines()[2:]]
    assert len(rows) >= 8
    for row in rows:
        cells = [c.strip() for c in row.strip("|").split("|")]
        assert len(cells) == 3, row
        evidence = cells[2]
        if evidence == "—":
            assert "not tested" in cells[1], row
            continue
        path = ROOT / evidence.strip("`")
        assert path.exists(), f"claims table cites a missing file: {evidence}"


def test_benchmark_prose_numbers_about_floors_are_in_results():
    """The 'how to read it' and caveat paragraphs quote the floors file too."""
    text = (ROOT / "docs" / "BENCHMARK.md").read_text()
    known = _numbers_in_results()
    for quoted in ("0.862", "0.788", "0.29", "932", "256", "68",
                   "0.340", "0.88", "0.171", "0.009", "371", "242", "38", "1598"):
        assert quoted in text and quoted in known, quoted
    intervals = re.findall(r"\[(\d\.\d{3}), (\d\.\d{3})\]", text.split("<!-- floors:end -->")[1])
    assert intervals, "no interval quoted in prose"
    for lo, hi in intervals:
        assert lo in known and hi in known, (lo, hi)


def test_documented_sft_row_is_below_the_lookup_floor_as_the_doc_says():
    text = (ROOT / "docs" / "BENCHMARK.md").read_text()
    m = re.search(r"SFT-only[^|]*\*\* \| (\d\.\d+) \|", text)
    assert m, "SFT-only row not found"
    result = json.loads((RESULTS / "floors-golden-seed777.json").read_text())
    lookup = result["arms"]["train_template_lookup"]
    lower = lookup["ci95_strict"]["by_template"]["severity_weighted_recall"][0]
    assert float(m.group(1)) < lower < lookup["strict"]["severity_weighted_recall"]


# docs/DECISIONS.md is the dated log: it records what was once claimed and is
# never rewritten, so it is the one tracked document these checks skip.
WITHDRAWN = ("beats frontier", "beat a frontier", "outperforms frontier",
             "state-of-the-art", "state of the art", "sota", "zero contamination",
             "vision-native", "p0 scaffold (current)", "current best artifact",
             "research-verified", "audit-ready", "zero drift")


def _tracked_docs() -> list[Path]:
    docs = [ROOT / "README.md", ROOT / "CONTRACTS.md", ROOT / "eval" / "README.md"]
    docs += sorted(p for p in (ROOT / "docs").glob("*.md") if p.name != "DECISIONS.md")
    return docs


def withdrawn_phrases_in(text: str) -> list[str]:
    """Withdrawn phrases present in `text`, across line breaks. A line that
    quotes a phrase in order to deny it must say `not run`, `withdrawn` or
    `not established`; such lines are dropped before the search."""
    kept = [line for line in text.lower().splitlines()
            if not any(k in line for k in ("not run", "withdrawn", "not established"))]
    flat = " ".join(" ".join(kept).split())
    return [p for p in WITHDRAWN if p in flat]


def test_withdrawn_claims_stay_withdrawn_in_every_tracked_document():
    assert len(_tracked_docs()) >= 6
    for path in _tracked_docs():
        assert not withdrawn_phrases_in(path.read_text()), \
            (path.name, withdrawn_phrases_in(path.read_text()))
    readme = (ROOT / "README.md").read_text().lower()
    assert "not legal advice" in readme
    assert "1324b" in readme


def test_the_withdrawn_phrase_check_catches_an_inflated_title():
    assert withdrawn_phrases_in("# Habeas: outperforms frontier models; state-of-the-art")
    assert withdrawn_phrases_in("remains the current best\n   artifact; upload deferred")
    assert not withdrawn_phrases_in(
        "| The fine-tuned model outperforms frontier models | **not run** |")


def readme_measurements_absent_from_results(text: str, known: set[str]) -> list[str]:
    """Every three-decimal figure anywhere in the README (not only the claims
    table) must be a value in results/*.json."""
    return [n for n in re.findall(r"(?<![\w.])\d\.\d{3}(?![\w.]*\d)", text)
            if n not in known]


def test_every_three_decimal_figure_in_the_readme_is_in_results():
    text = (ROOT / "README.md").read_text()
    # Not "any number under results/": only figures the generated table prints.
    known = set(re.findall(r"\d\.\d{3}", claims.render()))
    assert len(re.findall(r"(?<![\w.])\d\.\d{3}(?![\w.]*\d)", text)) >= 10
    assert not readme_measurements_absent_from_results(text, known)
    # the edit an auditor made on 2026-12-02, which the old test let through
    outside = text.replace(_block(ROOT / "README.md", "claims"), "")
    assert "0.340" in outside
    assert readme_measurements_absent_from_results(outside.replace("0.340", "0.343"), known)


def test_contract_taxonomy_table_lists_every_violation_type():
    from habeas_forge.schema import VIOLATION_WEIGHTS, ViolationType
    from habeas_forge.verify import _SEV
    contracts = (ROOT / "CONTRACTS.md").read_text()
    for t in ViolationType:
        row = re.search(rf"\| `{t.value}` \| (\w+) \| ([\d.]+) \|", contracts)
        assert row, f"CONTRACTS.md §2 has no row for {t.value}"
        assert row.group(1) == _SEV[t].value
        assert float(row.group(2)) == VIOLATION_WEIGHTS[t]


def test_a_changed_count_in_readme_prose_fails_the_gate():
    """The round-6 audit changed "932 of 1000" to "132 of 1000" outside the
    generated block and `claims --check` still passed."""
    text = (ROOT / "README.md").read_text()
    block = claims.render()
    assert "932 of 1000" in text.replace(block, "")
    assert claims.prose_counts_absent(text, block) == []
    outside = text.replace(block, "@@")
    assert outside.count("932 of 1000") == 1
    edited = outside.replace("932 of 1000", "132 of 1000").replace("@@", block)
    assert claims.prose_counts_absent(edited, block) == ["132 of 1000"]


def test_generated_block_writer_fills_an_empty_marker_pair():
    """The interrupted I9-IMG evidence chain exposed this: two empty markers
    could not receive their first generated table."""
    text = "pre\n<!-- x:begin -->\n<!-- x:end -->\npost\n"
    assert claims._replace_block(text, "x", "abc") == \
        "pre\n<!-- x:begin -->\nabc\n<!-- x:end -->\npost\n"
    nonempty = "pre\n<!-- x:begin -->\nabc\n<!-- x:end -->\npost\n"
    assert claims._replace_block(nonempty, "x", "abc") == nonempty


def test_i9_image_claim_rows_report_the_negative_model_outcome():
    rows = claims.i9_rows()
    assert rows, "results/i9-image-study.json is not committed"
    joined = "\n".join(a + " | " + b + " | " + q for a, b, _, q in rows)
    assert "legacy coarse exact type/severity set 0.000" in joined
    assert "PASS on every page scores legacy coarse exact type/severity set 0.250" in joined
    assert "exceeds the model's by +0.925" in joined
    assert "not the USCIS form" in joined
    assert any(a == "6 of the 6 predictions written before seed 1009 was generated held, 0 did not"
               for a, _, _, _ in rows)


def test_adversarial_claim_row_is_unscored_instrument_not_model_evidence():
    rows = claims.adversarial_rows()
    assert len(rows) == 1
    claim, status, evidence, qualifier = rows[0]
    assert "142 synthetic cases" in claim
    assert "not run" in status and "no model outcome exists" in status
    assert evidence == f"`{claims.ADVERSARIAL_SUITE}`"
    assert "strict-envelope-v1 cause collision" in qualifier
    assert "no practitioner" in qualifier and "model evidence" in qualifier


def test_round85_additive_surfaces_have_generated_claim_rows():
    boundary = claims.boundary_rows()
    privacy = claims.funsd_privacy_rows()
    assert len(boundary) == len(privacy) == 1
    bobj = json.loads((RESULTS / "i9-image-boundary-analysis.json").read_text())
    pobj = json.loads((RESULTS / "funsd-derived-privacy.json").read_text())
    assert str(bobj["summary"]["n_corrected_degenerate_boundary_cells"]) in boundary[0][0]
    assert "no exact Bernoulli interval is assigned" in boundary[0][3]
    assert "not proof of zero error" in boundary[0][3]
    assert str(pobj["summary"]["jsonl_row_count"]) in privacy[0][0]
    assert str(pobj["summary"]["class_match_counts"]["phone_or_fax_like"]) in privacy[0][0]
    assert "not proof of absence" in privacy[0][3]


def test_corrected_analysis_artifact_is_byte_bound_to_generated_blocks_and_claims():
    from habeas_model import corrected_analysis
    obj = json.loads((RESULTS / "i9-image-corrected-analysis.json").read_text())
    assert obj["legacy_coarse_scoring_exposure"]["n_tasks_with_duplicate_type_severity_instances"] == 6
    assert obj["missing_expiration_correction"]["n_tasks_whose_oracle_label_changes"] == 8
    assert obj["missing_expiration_correction"]["n_tasks_whose_verdict_changes"] == 4
    assert obj["missing_expiration_correction"]["n_tasks_whose_type_set_changes"] == 7
    assert obj["missing_expiration_correction"]["n_tasks_whose_instance_multiset_or_verdict_changes"] == 8
    assert obj["reader_strict_malformed_scan"]["n_field_sets"] == 161
    assert obj["reader_strict_malformed_scan"]["n_strict_legacy_differences"] == 14
    assert obj["reader_strict_malformed_scan"]["n_strict_unparsed_legacy_parsed"] == 14
    raw = obj["reader_strict_malformed_scan"]["raw_optional_date_evidence"]
    assert raw["n_observations"] == 805 and raw["n_malformed"] == 22
    b_bad = {x["task_id"] for x in raw["malformed"] if x["reader"] == "vlm" and x["field"] == "b_exp"}
    assert b_bad == {
        "i9-1009-584602982", "i9-1009-048977216", "i9-1009-362724397",
        "i9-1009-374697437", "i9-1009-149914093", "i9-1009-789787506",
        "i9-1009-897562157", "i9-1009-906111830"}
    assert obj["reader_strict_malformed_scan"]["raw_overflow_evidence"]["status_counts"] == {
        "no_document_marker": 161}
    delta = obj["corrective3_raw_evidence_delta"]["arms"]
    assert delta["vlm"]["strict"]["parse_rate"]["before_corrective2_postsanitized_reader"] == 1.0
    assert delta["vlm"]["strict"]["parse_rate"]["after_corrective3_raw_evidence"] == 0.65
    assert delta["vlm"]["strict"]["parse_rate"]["delta"] == -0.35
    assert delta["vlm_wrong_page"]["exact_instance_multiset"]["before_k"] == 1
    assert delta["vlm_wrong_page"]["exact_instance_multiset"]["after_k"] == 0
    dev = obj["i9_dev_rehearsal_duplicate_audit"]
    assert dev["n_tasks_with_duplicate_type_severity_instances"] == 3
    assert dev["scope"].startswith("dev rehearsal only")
    assert all(x["full_task_single_cause_effect"]["legacy_exact_type_severity_coarse"] == 1.0
               and x["full_task_single_cause_effect"]["corrected_exact_instance_multiset"] == 0.0
               for x in obj["legacy_coarse_scoring_exposure"]["tasks"])
    assert obj["statistical_unit"] == "task"
    assert obj["multiplicity"]["n_tests"] == len(obj["multiplicity"]["tests"]) == 36
    assert all("holm_p" in x and "source" in x and x["statistical_unit"] == "task"
               for x in obj["multiplicity"]["tests"])
    assert _block(ROOT / "docs" / "BENCHMARK.md", "corrected-analysis") == \
        corrected_analysis.render_tables(obj)
    readme = _block(ROOT / "README.md", "claims")
    qualifiers = _block(ROOT / "docs" / "BENCHMARK.md", "claims-qualifiers")
    assert "legacy coarse set" in readme and "Holm multiplicity correction" in readme
    assert "no practitioner or legal validation" in qualifiers


def test_i9_exact_boundary_intervals_do_not_render_zero_width():
    text = _block(ROOT / "docs" / "BENCHMARK.md", "i9-image")
    assert "SmolVLM-500M, the task's page | 40 | 0.000 [0.000, 0.088]" in text
    assert "SmolVLM-500M, the task's page | 40 | 0.000 [0.000, 0.000]" not in text


def test_generic_no_cause_surface_is_exactly_seven_and_not_exact():
    obj = json.loads((RESULTS / "i9-image-corrected-analysis.json").read_text())
    surface = obj["underspecified_generic_row_surface"]
    assert surface["n_tasks"] == 7
    assert len(surface["tasks"]) == 7
    assert {x["task_id"] for x in surface["tasks"]} == {
        "i9-1009-929378335", "i9-1009-407999075", "i9-1009-029157851",
        "i9-1009-918434858", "i9-1009-874258396", "i9-1009-991483560",
        "i9-1009-240919191"}
    assert all(x["exact_instance_multiset"] == 0.0 for x in surface["tasks"])
    assert all(x["covered_weight"] == x["total_weight"] for x in surface["tasks"])
    corrected_block = _block(ROOT / "docs" / "BENCHMARK.md", "corrected-analysis")
    assert "7 of 120" in corrected_block
    assert "4 of 120" in corrected_block and "8 of 120" in corrected_block
    assert "14 of 161" in corrected_block and "22 of 805" in corrected_block and "3 of 60" in corrected_block


def test_r0_corrected_analysis_is_additive_exact_and_labelled():
    from habeas_model import r0_corrected_analysis
    obj = json.loads((RESULTS / "r0-instance-corrected-analysis.json").read_text())
    assert obj["legacy_coarse_scoring_exposure"]["n_tasks_with_duplicate_type_severity_instances"] == 30
    assert obj["duplicate_instance_audit_non_i9_files"]["golden.jsonl"]["tasks_with_duplicate_type_severity_instances"] == 0
    t = obj["text_channel_R0"]
    assert t["flag_every_type"]["legacy_type_severity_coarse_recall"] == 1.0
    assert t["flag_every_type"]["strict_instance_multiset"]["severity_weighted_recall"] == 0.960748
    assert t["token_tree_randomized_train"]["strict_instance_multiset"]["severity_weighted_recall"] == 0.565616
    im = obj["image_only_R0_first400"]["ocr_parse_verify_legacy_oracle"]
    assert im["strict_instance_multiset"]["severity_weighted_recall"] == 0.983361
    block = _block(ROOT / "docs" / "BENCHMARK.md", "r0-corrected-analysis")
    assert block == r0_corrected_analysis.render_tables(obj)
    assert "legacy oracle unchanged" in block and "30 of 1000" in block
    assert "0 duplicate-exposed tasks" in _block(ROOT / "README.md", "claims")


def test_generated_block_writer_rejects_duplicate_marker_pairs():
    text = ("<!-- x:begin -->\nnew\n<!-- x:end -->\n"
            "<!-- x:begin -->\nstale\n<!-- x:end -->\n")
    try:
        claims._replace_block(text, "x", "new")
        raise AssertionError("duplicate generated marker pair accepted")
    except SystemExit as e:
        assert "exactly one" in str(e)


def test_readme_claims_block_rejects_duplicate_marker_pairs():
    text = ("<!-- claims:begin -->\nnew\n<!-- claims:end -->\n"
            "<!-- claims:begin -->\nstale\n<!-- claims:end -->\n")
    try:
        claims.readme_block(text)
        raise AssertionError("duplicate README claims marker pair accepted")
    except SystemExit as e:
        assert "exactly one" in str(e)


# --- terminology gate (round 72) ---------------------------------------------
#
# "habeasation" is a corruption of the legal term "attestation": Form I-9
# Section 1 is the employee attestation under penalty of perjury (8 CFR
# 274a.2(a)(3)). Prose in tracked documents must say "attestation". The
# serialized schema field `habeasation_category` and the frozen wire-format
# strings built on it are genuine identifiers of the immutable evidence chain
# (page sha256s, oracle rows, committed artifacts that `make results-check`
# byte-compares); they are retained verbatim and annotated in
# forge/src/habeas_forge/schema.py, and this gate never scans source code.
# `\bhabeasation\b` does not match inside `habeasation_category` because `_`
# is a word character.

HABEASATION = re.compile(r"\bhabeasation\b", re.IGNORECASE)


def terminology_violations_in(text: str) -> list[str]:
    """Lines carrying the standalone corruption, except lines that quote it in
    order to annotate it (they must say so)."""
    out = []
    for line in text.splitlines():
        if HABEASATION.search(line) and "attestation" not in line.lower():
            out.append(line.strip())
    return out


def test_no_standalone_habeasation_in_any_tracked_document():
    docs = _tracked_docs() + [ROOT / "docs" / "DECISIONS.md"]
    for path in docs:
        assert not terminology_violations_in(path.read_text()), \
            (path.name, terminology_violations_in(path.read_text()))


def test_the_terminology_gate_catches_the_corruption_and_spares_the_identifier():
    assert terminology_violations_in("check expiry/habeasation consistency")
    assert terminology_violations_in("Habeasation category inconsistent with documents")
    assert not terminology_violations_in("check expiry/attestation consistency")
    assert not terminology_violations_in("field `habeasation_category` is serialized")
    assert not terminology_violations_in(
        "`habeasation_category` is the legacy name; the legal term is attestation")
