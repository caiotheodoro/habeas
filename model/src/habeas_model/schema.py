"""Model-output contract + parser for Habeas (camelCase)."""

from __future__ import annotations

import hashlib
import json

from pydantic import BaseModel, ConfigDict, field_validator

from habeas_forge.schema import Severity, Verdict, Violation, ViolationType
from habeas_forge.verify import DOC_LIST, TYPE_CFR, VALID_CATEGORIES, VALID_EDITIONS, _SEV

# Closed output vocabulary for the explicit instance discriminator. Causes
# are machine-readable identity tokens, not fragments inferred from prose.
# `document:*` covers the document-specific DOC_INVALID/DOC_EXPIRED causes;
# `missing-expiration:*` is limited to document types that can appear in
# List A/B; the two remote-examination branches and Section 1 completeness
# are fixed tokens. Empty remains the underspecified/no-cause value.
_DOCUMENT_CAUSES = {f"document:{d}" for d in DOC_LIST}
_MISSING_EXPIRATION_CAUSES = {
    f"missing-expiration:{d}" for d, lst in DOC_LIST.items() if lst in ("A", "B")
}
VALID_CAUSES = frozenset(
    {"remote:enrollment", "remote:copies", "section1"}
    | _DOCUMENT_CAUSES | _MISSING_EXPIRATION_CAUSES
)


class ViolationOut(BaseModel):
    model_config = ConfigDict(extra="forbid")

    type: str
    severity: str
    field: str
    observed: str
    expected: str
    cfr: str
    correction: str
    # Optional explicit oracle-visible discriminator (for example
    # remote:enrollment or remote:copies). Omitted means underspecified:
    # it may cover one instance for recall but cannot be exact when the
    # oracle exposes a cause.
    cause: str = ""

    @field_validator("type", "severity", "field", "observed", "expected", "cfr", "correction")
    @classmethod
    def _required_text_is_non_empty(cls, value: str) -> str:
        if not isinstance(value, str) or not value.strip():
            raise ValueError("required violation text field is empty or not a string")
        return value

    @field_validator("cause")
    @classmethod
    def _cause_is_in_closed_vocabulary(cls, value: str) -> str:
        if value and value not in VALID_CAUSES:
            raise ValueError(f"cause outside the closed vocabulary: {value!r}")
        return value


class VerdictOut(BaseModel):
    model_config = ConfigDict(extra="forbid")

    verdict: str
    violations: list[ViolationOut]


# SFT training targets and RLVR expected_verdict are always built from
# habeas_forge's own ViolationType/Severity enum values (see
# dataset_builder.build_record), so the trained model implicitly learns
# this closed vocabulary from its own training data even without it being
# spelled out here. An external teacher model (no exposure to that
# training data — e.g. dataset_builder's target_source="teacher" path via
# vertex_provider.VertexProvider) has no such implicit signal: a live test
# against Gemini 2.5 Flash returned invented labels ("Data Error"/"High"
# instead of "EDITION_WRONG"/"MEDIUM") without this enumeration, which the
# pre-round-82 converter silently discarded row-by-row (the current converter
# fails closed), making the verifier-filter reject nearly every teacher trace. Built from
# the enums directly (not a hand-copied list) so it can't drift out of
# sync with habeas_forge.schema.
_TYPE_LIST = "|".join(t.value for t in ViolationType)
_SEVERITY_LIST = "|".join(s.value for s in Severity)
_DOCUMENT_LIST = "|".join(sorted(DOC_LIST))
_AB_DOCUMENT_LIST = "|".join(sorted(d for d, lst in DOC_LIST.items() if lst in ("A", "B")))
_CAUSE_VOCABULARY = (
    "cause must be empty when no instance discriminator applies; otherwise it must be exactly "
    "remote:enrollment, remote:copies, section1, document:<doc_type>, or "
    "missing-expiration:<doc_type>. Use remote:enrollment for missing E-Verify enrollment; "
    "remote:copies for missing retained copies; section1 for incomplete Section 1; "
    "document:<doc_type> for DOC_INVALID/DOC_EXPIRED; and missing-expiration:<doc_type> "
    "for a missing List A/B expiration. document:<doc_type> uses one of "
    f"{_DOCUMENT_LIST}; missing-expiration:<doc_type> uses one of {_AB_DOCUMENT_LIST}. "
    "Do not treat cause-like prose in field/observed/expected/correction as a substitute."
)

# Fixed rules reference: several of forge's oracle rules (verify.py) are
# static lookup tables, not context-dependent judgment calls — severity
# per violation type, the CFR/M-274 citation per type, valid edition
# dates, valid attestation categories, and the document->List mapping. A
# real eval on the trained SFT model found it substitutes its own
# "common sense" severity for exactly the types where the oracle's fixed
# severity is counterintuitive (CATEGORY_MISMATCH/FIELD_INCOMPLETE
# oracle=MEDIUM, model always guessed HIGH; DATA_INCONSISTENT oracle=LOW,
# model always guessed MEDIUM — 100% consistent across 189 instances, not
# noise) and misses EDITION_WRONG entirely on forms with an out-of-range
# edition (99 misses despite normal training representation) — both are
# exactly the failure mode 2026 fine-tuning literature describes for
# fixed-fact lookup tables: fine-tuning learns patterns well but doesn't
# reliably memorize precise constants, and explicit rule-injection into
# the prompt is the documented cheap fix, tried here before any retrain
# (see docs/DECISIONS.md's "severity-weighted-recall gap" entry). The
# citation table was added second, after severity alone got type+severity
# matching right on more instances but pulled citation_exact_match down
# on that newly-caught population (citations were still un-stated) — same
# underlying bug, same fix. Built directly from verify.py's own constants
# so none of this can drift out of sync with the oracle it's describing.
_SEV_TABLE = "; ".join(f"{t.value}={s.value}" for t, s in _SEV.items())
_CFR_TABLE = "; ".join(f"{t.value}={cfr}" for t, cfr in TYPE_CFR.items())
_VALID_EDITIONS_LIST = " or ".join(sorted(VALID_EDITIONS))
_VALID_CATEGORIES_LIST = "|".join(sorted(VALID_CATEGORIES))
_DOC_LIST_TABLE = "; ".join(f"{doc}=List {lst}" for doc, lst in DOC_LIST.items())
_RULES_REFERENCE = (
    "Fixed rules reference (use exactly, do not infer your own severity "
    "or citation): "
    f"severity per violation type: {_SEV_TABLE}. "
    f"citation per violation type: {_CFR_TABLE}. "
    f"valid I-9 editions: {_VALID_EDITIONS_LIST}. "
    # Legacy prompt-instrument term retained: the published severity/citation
    # measurements were scored with this exact prompt text (see the comment
    # above). Legal term: "attestation" (habeas_forge.schema).
    f"valid habeasation categories: {_VALID_CATEGORIES_LIST}. "
    f"document -> List: {_DOC_LIST_TABLE}."
)

# A plain-language "decision logic" block (stating the actual rule for
# computed/conditional types like TIMELINESS's business-day arithmetic
# and REMOTE_EXAM_INVALID's two-flag conditional) was tried and reverted
# — a live eval found it did not move either target metric (TIMELINESS/
# REMOTE_EXAM_INVALID misses were unchanged) and *regressed* a
# previously-fully-fixed category (CATEGORY_MISMATCH: 0 misses -> 13).
# Stating the rule doesn't help if the model can't reliably execute
# multi-step arithmetic/conditional logic without any reasoning space
# (this pipeline runs non-thinking per CONTRACTS.md), and the longer,
# denser prompt diluted reliability elsewhere. Left as an open problem
# for RLVR (once unblocked) rather than more prompt engineering — see
# docs/DECISIONS.md's "severity-weighted-recall gap" entry for the full
# numbers.
SYSTEM_PROMPT = (
    "You are an I-9 compliance auditor. Given the Form I-9 and presented "
    "documents, emit JSON {\"verdict\": \"PASS\"|\"FLAG\", \"violations\": "
    "[{type, severity, field, observed, expected, cfr, correction, cause}]} per "
    "M-274 Handbook and 8 CFR 274a.2. "
    f"type must be exactly one of: {_TYPE_LIST}. "
    f"severity must be exactly one of: {_SEVERITY_LIST}. "
    "Every violation object must include non-empty string field, observed, "
    "expected, cfr, and correction values; no other row keys are allowed except "
    "optional cause, and malformed output receives no partial credit. "
    f"{_CAUSE_VOCABULARY} "
    f"{_RULES_REFERENCE} "
    "Emit only one complete JSON object with exactly the top-level keys verdict "
    "and violations; no markdown, prose, array wrapper, trailing value, or extra keys."
)

# Every field shown in the CONTRACTS.md violation object is required evidence.
# `cause` is the sole optional row field: omitted or empty means underspecified,
# while a present non-empty value must be in the closed vocabulary. The other
# fields must be present non-empty strings; a key whose value is empty is a
# missing field in substance, not a valid description.
_REQUIRED_ROW_FIELDS = ("type", "severity", "field", "observed", "expected",
                        "cfr", "correction")
_REQUIRED_TOP_LEVEL_FIELDS = frozenset(("verdict", "violations"))
_ALLOWED_ROW_FIELDS = frozenset(_REQUIRED_ROW_FIELDS + ("cause",))

# Checkpoint writers must identify the exact output-envelope semantics under
# which a row was produced. The version is the human-meaningful contract
# identifier; the digest below is a behavioural fingerprint, so accepting or
# rejecting any probe differently also invalidates previously written rows.
# Bump the version for every intentional strict-parsing semantics change.
STRICT_OUTPUT_CONTRACT_NAME = "habeas.strict-output-envelope"
STRICT_OUTPUT_CONTRACT_VERSION = "strict-envelope-v1"


def empty_output_diagnostics() -> dict[str, int]:
    """Zeroed output-contract diagnostics carried by every eval checkpoint row."""
    return {"coerced_verdict": 0, "dropped_violations": 0,
            "duplicate_violations": 0, "malformed_violations": 0,
            "malformed_output": 0}


def _object_without_duplicate_keys(pairs: list[tuple[str, object]]) -> dict:
    """Build one JSON object, rejecting duplicate member names.

    Python's default ``json.loads`` silently keeps the last duplicate key,
    which would let two different raw byte strings collapse to the same
    prediction. The strict scorer must not perform that repair.
    """
    out = {}
    for key, value in pairs:
        if key in out:
            raise ValueError(f"duplicate JSON object key: {key!r}")
        out[key] = value
    return out


def _reject_non_json_constant(value: str) -> None:
    """Reject Python's nonstandard NaN/Infinity JSON extensions."""
    raise ValueError(f"non-JSON constant: {value}")


def _json_object(raw: str) -> dict | None:
    """Parse the complete raw completion as exactly one top-level object.

    There is deliberately no brace extraction. ``json.loads`` accepts only
    the JSON grammar's optional surrounding whitespace; markdown fences,
    prose, a top-level array, trailing values, truncation, duplicate object
    keys, nonstandard constants, and non-string input all fail closed as malformed output.
    """
    if not isinstance(raw, str) or not raw.strip():
        return None
    try:
        obj = json.loads(raw, object_pairs_hook=_object_without_duplicate_keys,
                         parse_constant=_reject_non_json_constant)
    except (TypeError, json.JSONDecodeError, ValueError):
        return None
    return obj if isinstance(obj, dict) else None


def parse(raw: str) -> VerdictOut | None:
    """Strict camelCase envelope parse: None unless the output contract is
    exactly satisfied. Scoring uses `to_forge_verdict_with_diagnostics`; this
    shape is a convenience for callers that need the pre-conversion model."""
    obj = _json_object(raw)
    if obj is None:
        return None
    try:
        out = VerdictOut.model_validate(obj)
    except Exception:
        return None
    return out if to_forge_verdict(raw) is not None else None


def to_forge_verdict_with_diagnostics(raw: str) -> tuple[Verdict | None, dict[str, int]]:
    """Raw model text -> forge Verdict under the strict output contract.

    The conversion fails closed: if the complete raw completion is not
    exactly one top-level JSON object, the object has any missing/extra key,
    the verdict is outside PASS|FLAG, any violation row has an unknown
    type/severity, any required row field is missing, empty, or of the wrong
    type, any undeclared row key is present, `cause` is outside its closed
    vocabulary, the top-level `violations` field is missing or not a list, or
    the completion is unparseable, the whole prediction is None. A correct
    violation smuggled inside malformed output receives no partial credit.

    Diagnostics preserve what the pre-round-82 conversion would have hidden:

    - ``coerced_verdict``: 1 when the verdict string was neither "PASS" nor
      "FLAG" (previously replaced by "FLAG").
    - ``dropped_violations``: rows with an unrecognized type or severity
      (previously discarded individually).
    - ``malformed_violations``: rows missing required fields, carrying
      malformed required values/cause, or carrying undeclared keys.
    - ``malformed_output``: unparseable/non-single-object JSON, wrong top-level
      type, or malformed top-level structure (including undeclared keys).
    - ``duplicate_violations``: surviving violations that repeat an earlier
      (type, severity) pair. Repeats are valid output, are retained, and can
      score as instance-level false positives; they do not fail closed.
    """
    diag = empty_output_diagnostics()
    obj = _json_object(raw)
    if obj is None:
        diag["malformed_output"] = 1
        return None, diag

    invalid = False
    if set(obj) != _REQUIRED_TOP_LEVEL_FIELDS:
        # The strict envelope is a closed shape: exactly the declared keys.
        # Extra top-level keys are not harmless metadata; accepting them
        # would let format drift or smuggled content score as valid output.
        diag["malformed_output"] = 1
        invalid = True
    verdict = obj.get("verdict")
    if verdict not in ("PASS", "FLAG"):
        diag["coerced_verdict"] = 1
        invalid = True

    rows = obj.get("violations")
    if not isinstance(rows, list):
        diag["malformed_output"] = 1
        rows = []
        invalid = True

    violations: list[Violation] = []
    seen: set[tuple[ViolationType, Severity]] = set()
    for row in rows:
        if not isinstance(row, dict):
            diag["malformed_violations"] += 1
            invalid = True
            continue
        missing = [k for k in _REQUIRED_ROW_FIELDS if k not in row]
        extra = [k for k in row if k not in _ALLOWED_ROW_FIELDS]
        malformed = bool(missing or extra)
        if not malformed:
            for key in _REQUIRED_ROW_FIELDS:
                value = row[key]
                if not isinstance(value, str) or not value.strip():
                    malformed = True
                    break
        unknown_type_severity = False
        vtype = vsev = None
        if isinstance(row.get("type"), str) and isinstance(row.get("severity"), str):
            try:
                vtype, vsev = ViolationType(row["type"]), Severity(row["severity"])
            except ValueError:
                unknown_type_severity = True
        if unknown_type_severity:
            diag["dropped_violations"] += 1
        if malformed:
            diag["malformed_violations"] += 1
        if malformed or unknown_type_severity:
            invalid = True
            continue
        cause = row.get("cause", "")
        if not isinstance(cause, str) or (cause and cause not in VALID_CAUSES):
            diag["malformed_violations"] += 1
            invalid = True
            continue
        violation = Violation(
            type=vtype, severity=vsev, field=row["field"], observed=row["observed"],
            expected=row["expected"], cfr=row["cfr"], correction=row["correction"],
            cause=cause)
        key = (violation.type, violation.severity)
        if key in seen:
            diag["duplicate_violations"] += 1
        seen.add(key)
        violations.append(violation)

    if invalid:
        return None, diag
    return Verdict(verdict=verdict, violations=violations), diag


def strict_output_contract_digest() -> str:
    """Fingerprint the behaviour of the strict output-envelope parser.

    This is not a hash of source bytes (comments and formatting would needlessly
    invalidate checkpoints) and not a hand-copied constant (which could forget to
    change). It canonicalises the closed shapes/vocabularies plus the parser's
    verdict and diagnostics on fixed adversarial probes. Any change to complete-
    string parsing, wrappers, trailing values, duplicate keys, nonstandard
    constants, closed shapes, required fields, causes, or duplicate-row handling
    changes the digest and therefore makes old checkpoint rows incompatible.
    """
    row = {"type": "DOC_EXPIRED", "severity": "HIGH", "field": "SECTION2.passport",
           "observed": "passport expired", "expected": "unexpired passport",
           "cfr": "8 CFR 274a.2(b)(1)(v)", "correction": "obtain an unexpired passport"}
    obj = {"verdict": "FLAG", "violations": [row]}
    valid = json.dumps(obj, separators=(",", ":"))

    def with_row(mutated_row: dict) -> str:
        return json.dumps({"verdict": "FLAG", "violations": [mutated_row]},
                          separators=(",", ":"))

    def with_obj(mutated_obj: dict) -> str:
        return json.dumps(mutated_obj, separators=(",", ":"))

    missing_observed = dict(row)
    del missing_observed["observed"]
    probes = {
        "bare-valid": valid,
        "json-grammar-whitespace": "  \n" + valid + "\n\t ",
        "markdown-fence": "```json\n" + valid + "\n```",
        "prose-prefix": "Here is the audit result: " + valid,
        "prose-suffix": valid + "\nEnd of report.",
        "top-level-array": "[" + valid + "]",
        "top-level-array-empty-then-object": "[]," + valid,
        "two-concatenated-objects": valid + valid,
        "trailing-second-json-value": valid + " {}",
        "trailing-garbage": valid + " garbage",
        "truncated": valid[:-8],
        "malformed-missing-comma": '{"verdict":"FLAG" "violations":[]}',
        "single-quoted-pythonish": "{'verdict':'FLAG','violations':[]}",
        "extra-top-level-key": with_obj({**obj, "confidence": 0.99}),
        "missing-top-level-verdict": with_obj({"violations": []}),
        "missing-top-level-violations": with_obj({"verdict": "PASS"}),
        "violations-object-not-list": with_obj({"verdict": "PASS", "violations": {}}),
        "extra-row-key": with_row({**row, "extra_note": "unexpected field"}),
        "missing-required-row-field": with_row(missing_observed),
        "empty-required-row-field": with_row({**row, "cfr": "  "}),
        "numeric-required-row-field": with_row({**row, "cfr": 8}),
        "violation-row-not-object": with_obj({"verdict": "FLAG", "violations": ["not a row"]}),
        "valid-explicit-cause": with_row({**row, "cause": "document:passport"}),
        "invalid-nonempty-cause": with_row({**row, "cause": "totally-wrong-cause"}),
        "nonstring-cause": with_row({**row, "cause": 0}),
        "invalid-verdict": with_obj({"verdict": "banana", "violations": [row]}),
        "invented-type": with_row({**row, "type": "MADE_UP"}),
        "invented-severity": with_row({**row, "severity": "MADE_UP"}),
        "mixed-valid-and-invented-rows": json.dumps(
            {"verdict": "FLAG", "violations": [row, {**row, "type": "MADE_UP"}]},
            separators=(",", ":")),
        "duplicate-valid-rows": json.dumps({"verdict": "FLAG", "violations": [row, row]},
                                           separators=(",", ":")),
        "duplicate-top-level-key": '{"verdict":"PASS","verdict":"FLAG","violations":[]}',
        "duplicate-row-key": '{"verdict":"FLAG","violations":[{"type":"DOC_EXPIRED","type":"DOC_EXPIRED","severity":"HIGH","field":"x","observed":"o","expected":"e","cfr":"c","correction":"r"}]}',
        "nan-row-value": '{"verdict":"FLAG","violations":[{"type":"DOC_EXPIRED","severity":"HIGH","field":"x","observed":"o","expected":"e","cfr":NaN,"correction":"r"}]}',
        "infinity-row-value": '{"verdict":"FLAG","violations":[{"type":"DOC_EXPIRED","severity":"HIGH","field":"x","observed":"o","expected":"e","cfr":Infinity,"correction":"r"}]}',
        "top-level-string": '"just a string"',
        "top-level-null": "null",
        "top-level-number": "1",
        "empty": "",
        "whitespace-only": " \n\t",
        "non-json-whitespace-vertical-tab": "\v" + valid + "\v",
        "nonstring-none": None,
        "nonstring-bytes": valid.encode("utf-8"),
    }
    observations = []
    for name in sorted(probes):
        parsed, diag = to_forge_verdict_with_diagnostics(probes[name])
        observations.append({"name": name, "parsed": parsed is not None,
                             "diagnostics": diag})
    payload = {
        "name": STRICT_OUTPUT_CONTRACT_NAME,
        "version": STRICT_OUTPUT_CONTRACT_VERSION,
        "required_top_level_fields": sorted(_REQUIRED_TOP_LEVEL_FIELDS),
        "required_row_fields": list(_REQUIRED_ROW_FIELDS),
        "allowed_row_fields": sorted(_ALLOWED_ROW_FIELDS),
        "valid_causes": sorted(VALID_CAUSES),
        "violation_types": sorted(t.value for t in ViolationType),
        "severities": sorted(s.value for s in Severity),
        "probe_results": observations,
    }
    canonical = json.dumps(payload, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(canonical.encode("utf-8")).hexdigest()


def output_contract_metadata() -> dict[str, str]:
    """The exact contract identity written into each benchmark checkpoint row."""
    return {"name": STRICT_OUTPUT_CONTRACT_NAME,
            "version": STRICT_OUTPUT_CONTRACT_VERSION,
            "digest": strict_output_contract_digest()}


def to_forge_verdict(raw: str) -> Verdict | None:
    """Raw model text -> a forge Verdict, or None when the output contract is
    not exactly satisfied. This is the canonical converter shared by scoring,
    teacher filtering, and RLVR; malformed output receives no partial credit.
    Use `to_forge_verdict_with_diagnostics` for the failure counters.
    """
    return to_forge_verdict_with_diagnostics(raw)[0]
