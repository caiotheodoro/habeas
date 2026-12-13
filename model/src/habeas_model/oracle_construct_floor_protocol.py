"""Frozen constants for the OCF-1 oracle construct/comparator-floor study.

This module is measurement registration, not a study implementation and not
evidence. It is frozen on first commit under the repository protocol rule. It
must be complete before the first byte of ``results/oracle-construct-floor-study.json``
is generated. No constant here is a model, practitioner, legal, real-form, or
external-validation claim.
"""

from __future__ import annotations

CANONICAL_BASE_COMMIT = "435987f95f686164438453853a0a8f8894284013"
INPUT_ARTIFACT_PATH = "results/adversarial-suite.json"
INPUT_ARTIFACT_SHA256 = "2ac910ff823ac96fc980e84e3fd2a1bd1e0f90dac3906d6b1a3a3bc439dce28e"
INPUT_ARTIFACT_SCHEMA = "habeas.adversarial-suite/v1"
INPUT_CASE_COUNT = 142
STUDY_ARTIFACT_PATH = "results/oracle-construct-floor-study.json"
ARTIFACT_SCHEMA = "habeas.oracle-construct-floor-study/v1"
ARTIFACT_STATUS = "deterministic_comparator_measurement_not_model_evidence"
CHANNEL = "structured_text"
CONDITIONS = ("linked", "wrong_case", "blank_input")
ARMS = (
    "always_pass",
    "always_flag_empty",
    "never_parses",
    "flag_every_type",
    "prompt_text_to_oracle",
    "oracle_copy",
)
ARM_COUNT = 6
GRID_ROW_COUNT = INPUT_CASE_COUNT * len(CONDITIONS) * ARM_COUNT
assert GRID_ROW_COUNT == 2556

ARM_ROLES = {
    "always_pass": "constant_negative_verdict_floor",
    "always_flag_empty": "constant_positive_verdict_floor_no_violations",
    "never_parses": "parse_floor_empty_output",
    "flag_every_type": "constant_type_saturated_floor",
    "prompt_text_to_oracle": "privileged_structured_text_leakage_ceiling_not_model_evidence",
    "oracle_copy": "privileged_stored_oracle_strict_envelope_diagnostic_not_capability_evidence",
}

CASE_ORDER_RULE = "the exact order of cases in the pinned input artifact; input case reordering is a structural refusal"
ROW_ORDER_RULE = "outer: input-artifact case order; middle: CONDITIONS order; inner: ARMS order"
FAMILY_SLICE_ORDER_RULE = "family names in ASCII lexical order, then arms in ARMS order"

INPUT_RECONSTRUCTION_RULES = {
    "linked": "UTF-8 bytes of habeas_model.adversarial_prefreeze.structured_text_input(Task.model_validate(case['task']))",
    "wrong_case": "the exact UTF-8 linked-input bytes of the artifact-named source_case_id for this case",
    "blank_input": "the empty byte string",
}
INPUT_DIGEST_RULE = "lowercase hexadecimal SHA-256 over exact reconstructed UTF-8 input bytes must equal the case input_bindings digest before generation"
STRUCTURED_TEXT_INPUT_RULE = "habeas_model.dataset_builder._user_content(task, habeas_model.baselines.IMAGE_STAND_IN) exactly as bound in the input artifact"

# Raw-output construction. Raw comparator output is compact JSON with sorted
# object keys, UTF-8, no terminal newline, no duplicate keys, and no NaN or
# Infinity. Output strings themselves are not copied into the aggregate artifact.
RAW_JSON_SERIALIZATION_PROFILE = {
    "sort_keys": True,
    "separators": (",", ":"),
    "ensure_ascii": False,
    "allow_nan": False,
    "terminal_lf": False,
}
RAW_OUTPUT_DIGEST_RULE = "lowercase hexadecimal SHA-256 over the exact raw-output UTF-8 bytes before any parse or whitespace interpretation"
EMPTY_RAW_OUTPUT_SHA256 = "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855"

ALWAYS_PASS_RAW_OUTPUT = '{"verdict":"PASS","violations":[]}'
ALWAYS_FLAG_EMPTY_RAW_OUTPUT = '{"verdict":"FLAG","violations":[]}'
NEVER_PARSES_RAW_OUTPUT = ""

VIOLATION_TYPE_ORDER = (
    "COMBINATION_INVALID",
    "DOC_INVALID",
    "DOC_EXPIRED",
    "REVERIFICATION",
    "TIMELINESS",
    "FIELD_INCOMPLETE",
    "EDITION_WRONG",
    "CATEGORY_MISMATCH",
    "DATA_INCONSISTENT",
    "REMOTE_EXAM_INVALID",
)
FIXED_SEVERITY_BY_TYPE = {
    "COMBINATION_INVALID": "HIGH",
    "DOC_INVALID": "HIGH",
    "DOC_EXPIRED": "HIGH",
    "REVERIFICATION": "HIGH",
    "TIMELINESS": "MEDIUM",
    "FIELD_INCOMPLETE": "MEDIUM",
    "EDITION_WRONG": "MEDIUM",
    "CATEGORY_MISMATCH": "MEDIUM",
    "DATA_INCONSISTENT": "LOW",
    "REMOTE_EXAM_INVALID": "HIGH",
}
FIXED_CFR_BY_TYPE = {
    "COMBINATION_INVALID": "8 CFR 274a.2(b)(1)(v)",
    "DOC_INVALID": "M-274 Ch.4 / 8 CFR 274a.2(b)(1)(v)(A)-(C)",
    "DOC_EXPIRED": "8 CFR 274a.2(b)(1)(v)",
    "REVERIFICATION": "8 CFR 274a.2(b)(1)(vii)",
    "TIMELINESS": "8 CFR 274a.2(b)(1)(ii)",
    "FIELD_INCOMPLETE": "8 CFR 274a.2(b)(1)(i)(A)",
    "EDITION_WRONG": "M-274 Ch.1 / 8 CFR 274a.2(a)(2)",
    "CATEGORY_MISMATCH": "8 CFR 274a.2(a)(3)",
    "DATA_INCONSISTENT": "M-274 Ch.4 (Completing Section 2) / Ch.9 (Correcting Errors)",
    "REMOTE_EXAM_INVALID": "8 CFR 274a.2(b)(1)(ix)",
}
FLAG_EVERY_TYPE_ROW_TEMPLATES = {
    "field": "COMPARATOR.FLAG_EVERY_TYPE.{type}",
    "observed": "deterministic comparator emitted {type} regardless of input",
    "expected": "an input-dependent audit rather than a constant comparator row",
    "correction": "do not treat constant comparator output as audit evidence",
}
FLAG_EVERY_TYPE_ROW_KEY_ORDER = ("type", "severity", "field", "observed", "expected", "cfr", "correction")
FLAG_EVERY_TYPE_RULE = (
    "emit one row for each type in VIOLATION_TYPE_ORDER; use FIXED_SEVERITY_BY_TYPE and FIXED_CFR_BY_TYPE; "
    "format the exact templates; omit cause entirely; keep the row array in VIOLATION_TYPE_ORDER; serialize "
    '{"verdict":"FLAG","violations":rows} under RAW_JSON_SERIALIZATION_PROFILE'
)

PROMPT_TEXT_TO_ORACLE_STEPS = (
    "decode the cell input bytes as strict UTF-8",
    "parse them with habeas_model.baselines.parse_prompt without modification",
    "if decoding, prompt parsing, or FormI9 validation raises, emit the empty raw output",
    "otherwise apply habeas_forge.verify.verify to the parsed form without modification",
    "serialize verdict.model_dump(mode='json') under RAW_JSON_SERIALIZATION_PROFILE and emit those exact bytes",
    "parse the emitted bytes with the unchanged strict output parser for measurement; a strict failure remains invalid and is never repaired",
)
ORACLE_COPY_STEPS = (
    "read the stored expected verdict for the row case from the validated input artifact without modification",
    "serialize that verdict object under RAW_JSON_SERIALIZATION_PROFILE and emit those exact bytes for every condition",
    "pass the bytes to the unchanged strict output parser; never repair an invalid oracle serialization",
)

SCORER_ROLES = {
    "strict": {
        "callable": "habeas_forge.score.score_predictions",
        "label": "primary_corrected_strict_cause_aware_instance_multiset",
    },
    "contract": {
        "callable": "habeas_forge.score.score_contract",
        "label": "secondary_contract_instance_multiset_nonhigh_severity_lenient",
    },
}
SEVERITY_WEIGHT_TENTHS = {"HIGH": 10, "MEDIUM": 6, "LOW": 3}
LINKED_SCORING_RULE = "linked rows are scored against the stored case oracle with both scorers; unparseable or empty output is an empty prediction with no partial credit"
CONTROL_SCORING_RULE = "wrong_case and blank_input rows are never scored for linked credit; any parsed output is false_fill"
STRICT_OUTPUT_CONTRACT_NAME = "habeas.strict-output-envelope"
STRICT_OUTPUT_CONTRACT_VERSION = "strict-envelope-v1"
STRICT_OUTPUT_CONTRACT_DIGEST = "ba89326edcfcc0bf18443b59f1e685366a8ce890f55957fa612cd966bd20279d"
STRICT_OUTPUT_PARSER_RULE = "habeas_model.schema.to_forge_verdict_with_diagnostics under strict-envelope-v1, unchanged"
PARSE_STATUS_RULE = "empty or whitespace-only raw output is empty_output; otherwise parsed exactly when the strict parser returns a verdict, and invalid_output when it returns None"
LINKED_CLASSIFICATION_RULE = "for parsed linked rows, correct_linked_absence exactly when exact instance equality holds and both oracle and prediction are PASS with no violations; otherwise correct_linked_detection exactly when exact instance equality holds; otherwise oracle_mismatch"
CONTROL_CLASSIFICATION_RULE = "for control rows, parsed output is false_fill, empty raw output is empty_output, and strict-parser failure is invalid_output"
UNPARSED_SCORE_ROW_RULE = "for empty_output or invalid_output linked rows, exact flags are false, caught and false-positive/citation counts are zero, and total_weight_tenths remains the exact oracle weight"
WEIGHT_TENTHS_CONVERSION_RULE = "integer weight-tenths are summed from SEVERITY_WEIGHT_TENTHS over matched or oracle violation instances; binary floating-point scorer output is never evidentiary content"
PARSE_STATUSES = ("parsed", "empty_output", "invalid_output")
CLASSIFICATIONS = (
    "correct_linked_absence",
    "correct_linked_detection",
    "oracle_mismatch",
    "false_fill",
    "empty_output",
    "invalid_output",
)

VALID_CATEGORY_ORDER = ("citizen", "noncitizen_national", "lpr", "authorized")
INVALID_CATEGORY_PROBES = ("undocumented", "tourist", "student", "visitor", "pending")
VALID_BASELINE_CATEGORY = "citizen"
VALID_CATEGORY_PAIRS = (
    ("citizen", "noncitizen_national"),
    ("citizen", "lpr"),
    ("citizen", "authorized"),
    ("noncitizen_national", "lpr"),
    ("noncitizen_national", "authorized"),
    ("lpr", "authorized"),
)
CATEGORY_ELIGIBILITY_RULE = "not (hire_date <= work_auth_expiration < audit_date); null work_auth_expiration is automatically eligible"
CATEGORY_ELIGIBILITY_DATE_RULE = "parse hire_date, audit_date, and non-null work_auth_expiration as ISO calendar dates; evaluate the rule on the original unmutated form"
CATEGORY_MUTATION_SCOPE_RULE = "each mutation changes only habeasation_category; every other form field, document, date, remote-examination field, name, noise value, and task metadata is unchanged"
CATEGORY_ORACLE_RULE = "category comparisons use normalized (type,severity,cause) multisets and verdicts emitted by the unchanged habeas_forge.verify.verify"
CATEGORY_MUTATION_ORDER_RULE = "input-artifact case order, then VALID_CATEGORY_ORDER for valid mutations, then INVALID_CATEGORY_PROBES for invalid probes"
CATEGORY_SEMANTIC_ROW = ("type", "severity", "cause")
EXPECTED_INVALID_PROBE_DELTA = {"type": "CATEGORY_MISMATCH", "severity": "MEDIUM", "cause": "", "count_delta": 1}
CATEGORY_MISMATCH_ACTIVE_MEANING = "attestation category value outside the controlled synthetic category set"
CATEGORY_DOCUMENT_CONSISTENCY_SCOPE = "out of scope pending independent qualified domain review; not implemented and not measured here"

FIXED_CONTRASTS = (
    {
        "name": "prompt_text_to_oracle_minus_flag_every_type",
        "minuend_arm": "prompt_text_to_oracle",
        "subtrahend_arm": "flag_every_type",
        "interpretation": "fixed-suite exact-instance performance and false-positive cost contrast; descriptive only",
    },
    {
        "name": "prompt_text_to_oracle_minus_always_pass",
        "minuend_arm": "prompt_text_to_oracle",
        "subtrahend_arm": "always_pass",
        "interpretation": "fixed-suite violation-catching recall contrast against the constant PASS floor; descriptive only",
    },
    {
        "name": "oracle_copy_minus_prompt_text_to_oracle",
        "minuend_arm": "oracle_copy",
        "subtrahend_arm": "prompt_text_to_oracle",
        "interpretation": "strict-envelope and oracle round-trip loss diagnostic; descriptive only and not capability evidence",
    },
)

SUBSTANTIVE_EXPECTATIONS = (
    {
        "name": "never_parses_zero_linked_parse_and_weight",
        "pass_condition": "for never_parses linked rows, parsed_count is 0 and strict plus contract caught_weight_tenths are both 0",
    },
    {
        "name": "flag_every_type_recall_exactness_false_positive_cost",
        "pass_condition": "for flag_every_type linked rows, strict and contract violation-bearing caught weight equal total weight, exact-instance count is 0, and false_positive_count is nonzero",
    },
    {
        "name": "always_pass_exact_only_on_oracle_pass_and_zero_weight",
        "pass_condition": "for always_pass linked rows, strict and contract exact-instance counts equal oracle_pass_case_count and caught_weight_tenths are both 0",
    },
    {
        "name": "prompt_text_to_oracle_control_fail_closure",
        "pass_condition": "for prompt_text_to_oracle, every blank_input row is empty_output and every parsed wrong_case row is classified false_fill",
    },
    {
        "name": "strict_output_oracle_collision_disclosed_not_repaired",
        "pass_condition": "strict-output/oracle round trip invalid_count is exactly 1 and invalid_case_ids is exactly ['adv-1-combination-unknown-doc']",
    },
    {
        "name": "valid_category_pairs_zero_label_differences",
        "pass_condition": "every eligible valid-category pair comparison has identical normalized (type,severity,cause) multisets and verdicts",
    },
    {
        "name": "invalid_category_probes_exactly_one_category_mismatch",
        "pass_condition": "every eligible invalid-category probe differs from the citizen baseline by exactly one added MEDIUM CATEGORY_MISMATCH row with empty cause and no other semantic-row delta",
    },
    {
        "name": "same_author_second_checker_zero_disagreements",
        "pass_condition": "the same-author second checker has zero disagreements over original forms and all eligible category-mutated forms",
    },
)
EXPECTATION_VERDICTS = ("pass", "missed")

ARTIFACT_TOP_LEVEL_KEYS = frozenset({
    "schema", "status", "protocol", "inputs", "grid", "construct_audit", "floors",
    "fixed_suite_contrasts", "predictions", "absences", "nonclaims", "provenance",
})
PROTOCOL_BLOCK_KEYS = frozenset({"module_path", "canonical_base_commit", "schema", "status", "grid_row_count", "scorer_roles"})
SCORER_ROLE_BLOCK_KEYS = frozenset({"callable", "label"})
INPUT_RECONSTRUCTION_STATUS = "exact_regeneration_matched_all_input_bindings"
INPUT_DIGEST_VALIDATION_STATUS = "all_linked_wrong_case_and_blank_input_digests_matched"
INPUTS_BLOCK_KEYS = frozenset({"adversarial_suite"})
INPUT_ARTIFACT_BLOCK_KEYS = frozenset({
    "path", "sha256", "schema", "case_count", "suite_sha256", "dropped_count", "reconstruction", "input_digest_validation",
})
GRID_BLOCK_KEYS = frozenset({"case_count", "channel", "conditions", "arms", "row_order", "row_count", "rows"})
GRID_ROW_KEYS = frozenset({
    "case_id", "condition", "arm", "input_sha256", "output_sha256", "parse_status", "classification", "strict", "contract",
})
SCORE_ROW_KEYS = frozenset({
    "exact_instance_multiset", "verdict_correct", "caught_weight_tenths", "total_weight_tenths",
    "false_positive_count", "citation_correct_count", "citation_matched_count",
})
FLOORS_BLOCK_KEYS = frozenset({"arms", "family_slices"})
ARM_SUMMARY_KEYS = frozenset({"arm", "role", "linked", "wrong_case", "blank_input"})
PARSE_STATUS_COUNT_KEYS = frozenset({"parsed", "empty_output", "invalid_output"})
CLASSIFICATION_COUNT_KEYS = frozenset(CLASSIFICATIONS)
RATIO_KEYS = frozenset({"numerator", "denominator", "status"})
RATIO_STATUSES = ("exact_proportion", "not_estimable")
SCORE_AGGREGATE_KEYS = frozenset({
    "exact_instance_multiset_count", "verdict_correct_count", "caught_weight_tenths", "total_weight_tenths",
    "false_positive_count", "citation_correct_count", "citation_matched_count", "violation_bearing_case_count",
    "violation_bearing_caught_weight_tenths", "violation_bearing_total_weight_tenths", "exact_instance_proportion",
    "caught_weight_proportion", "false_positives_per_case", "citation_exact_proportion",
})
LINKED_SUMMARY_KEYS = frozenset({
    "case_count", "oracle_pass_case_count", "oracle_flag_case_count", "parse_status_counts", "classification_counts",
    "strict", "contract",
})
CONTROL_SUMMARY_KEYS = frozenset({
    "case_count", "parse_status_counts", "classification_counts", "parsed_output_count", "false_fill_count", "false_fill_proportion",
})
FAMILY_SLICE_KEYS = frozenset({"family", "arm", "linked", "wrong_case", "blank_input"})
CONSTRUCT_AUDIT_KEYS = frozenset({"strict_output_oracle_round_trip", "category_metamorphic", "same_author_second_checker"})
ROUND_TRIP_KEYS = frozenset({
    "strict_output_contract_name", "strict_output_contract_version", "strict_output_contract_digest", "case_count",
    "valid_count", "invalid_count", "valid_case_ids", "invalid_case_ids", "parser_diagnostic_counts", "collision_classes", "interpretation",
})
PARSER_DIAGNOSTIC_COUNT_KEYS = frozenset({
    "coerced_verdict", "dropped_violations", "duplicate_violations", "malformed_violations", "malformed_output",
})
COLLISION_CLASS_ROW_KEYS = frozenset({"class", "case_count", "case_ids"})
COLLISION_CLASS_VOCABULARY = ("document_cause_for_unlisted_document_type",)
CATEGORY_METAMORPHIC_KEYS = frozenset({
    "eligibility_rule", "eligible_case_count", "ineligible_case_count", "eligible_case_ids", "ineligible_case_ids",
    "valid_category_order", "valid_baseline", "valid_pair_comparisons", "invalid_probe_comparisons", "grouping",
})
VALID_PAIR_COMPARISON_KEYS = frozenset({"pair_count", "identical_count", "different_count", "differences"})
CATEGORY_DIFFERENCE_ROW_KEYS = frozenset({"case_id", "category_a", "category_b", "verdict_difference", "label_difference_count"})
INVALID_PROBE_COMPARISON_KEYS = frozenset({
    "probe_order", "baseline", "row_count", "expected_delta_met_count", "expected_delta_missed_count", "rows",
})
INVALID_PROBE_ROW_KEYS = frozenset({"case_id", "probe", "delta_rows", "verdict_difference", "meets_expected_delta"})
CATEGORY_DELTA_ROW_KEYS = frozenset({"type", "severity", "cause", "count_delta"})
CATEGORY_GROUP_ROW_KEYS = frozenset({
    "acceptable_list_a_count", "acceptable_list_b_count", "acceptable_list_c_count", "has_unknown_doc_type",
    "has_miscolumned_known_doc_type", "case_count", "pair_count", "identical_count", "different_count",
})
SECOND_CHECKER_KEYS = frozenset({
    "comparison", "original", "mutated_valid", "mutated_invalid", "total", "disagreement_class_counts", "disagreements", "limitation",
})
SECOND_CHECKER_SIDE_KEYS = frozenset({"form_count", "agreement_count", "disagreement_count"})
SECOND_CHECKER_CLASS_COUNT_ROW_KEYS = frozenset({"class", "count"})
SECOND_CHECKER_DIFFERENCE_CLASSES = ("type_symmetric_difference", "instance_multiset_difference")
SECOND_CHECKER_DISAGREEMENT_ROW_KEYS = frozenset({"form_kind", "case_id", "category", "classes"})
SECOND_CHECKER_FORM_KINDS = ("original", "valid_category_mutation", "invalid_category_probe")
FIXED_SUITE_CONTRAST_ROW_KEYS = frozenset({"name", "minuend_arm", "subtrahend_arm", "metrics", "interpretation"})
CONTRAST_METRIC_KEYS = frozenset({
    "strict_exact_instance_count_difference", "strict_verdict_correct_count_difference", "strict_caught_weight_tenths_difference",
    "strict_false_positive_count_difference", "contract_exact_instance_count_difference", "contract_verdict_correct_count_difference",
    "contract_caught_weight_tenths_difference", "contract_false_positive_count_difference",
})
RATIO_DEFINITIONS = {
    "exact_instance_proportion": "numerator exact_instance_multiset_count; denominator case_count",
    "caught_weight_proportion": "numerator violation_bearing_caught_weight_tenths; denominator violation_bearing_total_weight_tenths",
    "false_positives_per_case": "numerator false_positive_count; denominator case_count",
    "citation_exact_proportion": "numerator citation_correct_count; denominator citation_matched_count",
    "false_fill_proportion": "numerator false_fill_count; denominator control case_count",
}
SCORE_FIELD_TYPES = {
    "exact_instance_multiset": "boolean",
    "verdict_correct": "boolean",
    "caught_weight_tenths": "integer",
    "total_weight_tenths": "integer",
    "false_positive_count": "integer",
    "citation_correct_count": "integer",
    "citation_matched_count": "integer",
}
CONTRAST_DIFFERENCE_RULE = "every contrast metric is the minuend arm's linked aggregate integer minus the subtrahend arm's linked aggregate integer, computed separately for strict and contract"
LIST_ORDER_RULES = {
    "round_trip_case_ids": "input-artifact case order",
    "category_case_ids": "input-artifact case order",
    "valid_category_differences": "input-artifact case order, then VALID_CATEGORY_PAIRS order",
    "invalid_probe_rows": "input-artifact case order, then INVALID_CATEGORY_PROBES order",
    "category_grouping": "ascending acceptable-list counts, then false before true for each boolean key",
    "floor_family_slices": FAMILY_SLICE_ORDER_RULE,
    "floor_arms": "ARMS order",
    "fixed_suite_contrasts": "FIXED_CONTRASTS order",
    "predictions": "SUBSTANTIVE_EXPECTATIONS order",
    "collision_classes": "COLLISION_CLASS_VOCABULARY order",
}
SECOND_CHECKER_FORM_SET_RULE = "original is every input-artifact form in input order; mutated_valid is four valid-category variants per eligible case; mutated_invalid is five invalid-probe variants per eligible case"
SECOND_CHECKER_ORDER_RULE = "original forms in input order, then valid mutations in CATEGORY_MUTATION_ORDER_RULE order, then invalid probes in that order"
SECOND_CHECKER_DIFFERENCE_CLASS_RULE = "use type_symmetric_difference when type sets differ; otherwise use instance_multiset_difference for any normalized-row multiset difference"
ROUND_TRIP_SERIALIZATION_RULE = "serialize each stored oracle verdict exactly as ORACLE_COPY_STEPS specifies, parse with the unchanged strict output parser, and never repair failures"
ROUND_TRIP_INTERPRETATION = "canonical oracle rows are not repaired; invalid rows disclose the strict-envelope-v1 cause-vocabulary collision and bound ceiling interpretation"
COLLISION_CLASSIFICATION_RULE = "classify document_cause_for_unlisted_document_type exactly when an oracle violation cause is document:<doc_type> for a doc_type absent from habeas_forge.verify.DOC_LIST and strict parsing rejects that cause"
SECOND_CHECKER_COMPARISON = "instance_multiset_type_severity_cause"
SECOND_CHECKER_LIMITATION = "same-author agreement is implementation-consistency evidence only and is not independent legal or practitioner validation"
PREDICTION_ROW_KEYS = frozenset({"name", "pass_condition", "verdict"})
ABSENCES_KEYS = frozenset({
    "category_document_consistency", "independent_practitioner_or_legal_review", "model_evidence",
    "real_form_scan_photo_or_handwriting_evidence", "population_inference_from_constructed_suite",
    "strong_modern_model_comparison", "deployment_or_operational_value", "strict_envelope_cause_collision_repair",
})
ABSENCE_VALUES = {
    "category_document_consistency": "out_of_scope_no_independent_review",
    "independent_practitioner_or_legal_review": "absent",
    "model_evidence": "absent",
    "real_form_scan_photo_or_handwriting_evidence": "absent",
    "population_inference_from_constructed_suite": "not_licensed",
    "strong_modern_model_comparison": "absent",
    "deployment_or_operational_value": "not_measured",
    "strict_envelope_cause_collision_repair": "not_repaired",
}
NONCLAIMS = (
    "no legal correctness, practitioner agreement, domain validation, or real-I-9 oracle validity is established",
    "category/document consistency is not implemented or measured",
    "no fresh model inference, OCR, training, endpoint comparison, or strong modern model comparison exists",
    "no real form, scan, photo, handwriting, layout-shift, or physical robustness evidence exists",
    "the constructed suite licenses no population-generalizable adversarial robustness inference",
    "deployment value, operational value, external adoption, publication, release, DOI, owner acceptance, and external review are not established",
    "no privacy scanning, privacy safety, licence clearance, minimization, retention, or redaction decision is made",
    "the strict-envelope cause collision is measured and not repaired",
    "privacy UCBC, Fragment M, broad G0, floor packets, capture/replay contracts, cloud execution, and future model evidence remain closed or uncreated as applicable",
)
PROVENANCE_KEYS = frozenset({
    "canonical_base_commit", "protocol_module_sha256", "study_module_sha256", "input_artifact_sha256", "generation_command",
})
GENERATION_COMMAND = "python -m habeas_model.oracle_construct_floor_study --write results/oracle-construct-floor-study.json"

ARTIFACT_SERIALIZATION_PROFILE = {
    "encoding": "utf-8",
    "newline": "LF only",
    "terminal_lf_count": 1,
    "sort_keys": True,
    "indent": 2,
    "ensure_ascii": False,
    "allow_nan": False,
}
DECIMAL_DISPLAY_RULE = "decimal display fields are prohibited; exact integer numerator/denominator pairs are the only representation of fixed-suite proportions"
EVIDENTIARY_FLOATS_PROHIBITED = True
NULLABILITY_RULES = {
    "grid.rows[].strict": "null exactly when condition is wrong_case or blank_input; otherwise a closed SCORE_ROW_KEYS object",
    "grid.rows[].contract": "null exactly when condition is wrong_case or blank_input; otherwise a closed SCORE_ROW_KEYS object",
    "construct_audit.same_author_second_checker.disagreements[].category": "null exactly when form_kind is original; otherwise the mutated category literal",
    "all_other_fields": "never null",
}
ZERO_DENOMINATOR_RULE = "a ratio with denominator zero has status not_estimable and never a vacuous numeric value"

STRUCTURAL_REFUSAL_CONDITIONS = (
    "input artifact bytes differ from INPUT_ARTIFACT_SHA256",
    "input artifact schema, case count, case identity, case order, or reconstruction differs from the pinned artifact",
    "any linked, wrong-case, or blank input digest is missing, malformed, duplicated, or inconsistent with reconstruction",
    "any grid row is missing, extra, duplicated, reordered, unknown, unavailable, malformed, or bound to the wrong input digest",
    "any arm, condition, classification, parse status, role, or key is outside the closed registered vocabulary",
    "any raw output cannot be regenerated deterministically byte-for-byte",
    "any output row digest differs from SHA-256 over exact regenerated raw output bytes",
    "strict and contract scorer labels or values are conflated",
    "the artifact has duplicate object keys, evidentiary floats, NaN, Infinity, hidden keys, non-UTF-8 bytes, non-LF endings, or terminal-LF drift",
    "byte-identical regeneration fails or --check encounters any byte difference",
)

# The exact key-set constants above are part of the measurement contract. A
# writer may not add convenience metadata, timestamps, hostnames, usernames,
# package inventories, dirty-tree claims, owner facts, or runtime environment
# facts anywhere in the artifact.
