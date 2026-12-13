"""Deterministic OCF-1 comparator-floor writer/checker; deterministic oracle evidence only, no model evidence."""
from __future__ import annotations

import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

import click
from habeas_forge.schema import FormI9, Task, Verdict
from habeas_forge.score import oracle_cause, score_contract, score_predictions
from habeas_forge.second_checker import check_rows
from habeas_forge.verify import DOC_LIST, verify

from . import oracle_construct_floor_protocol as P
from .adversarial_prefreeze import structured_text_input, validate_artifact
from .baselines import parse_prompt
from .schema import to_forge_verdict_with_diagnostics

ROOT = Path(__file__).resolve().parents[3]
MODULE_PATH = Path(__file__).resolve()
PROTOCOL_MODULE_PATH = ROOT / 'model' / 'src' / 'habeas_model' / 'oracle_construct_floor_protocol.py'

def sha256_bytes(raw: bytes) -> str:
    return hashlib.sha256(raw).hexdigest()

def sha256_text(text: str) -> str:
    return sha256_bytes(text.encode('utf-8'))

def canonical_json_bytes(obj: Any) -> bytes:
    """The registered artifact serialization profile: sorted keys, two spaces, one LF."""
    text = json.dumps(obj, indent=2, sort_keys=True, ensure_ascii=False, allow_nan=False)
    return (text + '\n').encode('utf-8')

def raw_json_bytes(obj: Any) -> bytes:
    return json.dumps(obj, sort_keys=True, separators=(',', ':'), ensure_ascii=False, allow_nan=False).encode('utf-8')

def _reject_duplicate_keys(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    out: dict[str, Any] = {}
    for (key, value) in pairs:
        if key in out:
            raise ValueError(f'duplicate object key {key!r}')
        out[key] = value
    return out

def _reject_constant(value: str) -> None:
    raise ValueError(f'non-JSON constant {value}')

def strict_json_loads(raw: bytes) -> Any:
    try:
        text = raw.decode('utf-8', errors='strict')
    except UnicodeDecodeError as exc:
        raise ValueError('artifact is not strict UTF-8') from exc
    if '\r' in text:
        raise ValueError('artifact contains a non-LF line ending')
    if not text.endswith('\n') or text.endswith('\n\n'):
        raise ValueError('artifact does not have exactly one terminal LF')
    try:
        return json.loads(text, object_pairs_hook=_reject_duplicate_keys, parse_constant=_reject_constant)
    except (json.JSONDecodeError, ValueError) as exc:
        raise ValueError(f'artifact is not strict duplicate-free JSON: {exc}') from exc

def _no_evidentiary_floats(obj: Any, path: str='$') -> None:
    if isinstance(obj, bool) or obj is None or isinstance(obj, (str, int)):
        return
    if isinstance(obj, float):
        raise ValueError(f'evidentiary float at {path}')
    if isinstance(obj, list):
        for (i, value) in enumerate(obj):
            _no_evidentiary_floats(value, f'{path}[{i}]')
        return
    if isinstance(obj, dict):
        for (key, value) in obj.items():
            if not isinstance(key, str):
                raise ValueError(f'non-string object key at {path}')
            _no_evidentiary_floats(value, f'{path}.{key}')
        return
    raise ValueError(f'unsupported JSON value at {path}')

def _nulls_only_where_registered(obj: Any, path: str='$') -> None:
    if obj is None:
        allowed = path.endswith('.strict') or path.endswith('.contract') or path.endswith('.category')
        if not allowed:
            raise ValueError(f'unregistered null at {path}')
        return
    if isinstance(obj, list):
        for (i, value) in enumerate(obj):
            _nulls_only_where_registered(value, f'{path}[{i}]')
    elif isinstance(obj, dict):
        for (key, value) in obj.items():
            _nulls_only_where_registered(value, f'{path}.{key}')

def _keys(obj: dict[str, Any], wanted: frozenset[str], label: str) -> None:
    if set(obj) != set(wanted):
        raise ValueError(f'{label} keys differ: extra={sorted(set(obj) - set(wanted))} missing={sorted(set(wanted) - set(obj))}')

def _ratio(numerator: int, denominator: int) -> dict[str, Any]:
    return {'numerator': numerator, 'denominator': denominator, 'status': 'exact_proportion' if denominator else 'not_estimable'}

def _zero_counts(keys: tuple[str, ...] | list[str]) -> dict[str, int]:
    return {key: 0 for key in keys}

def _score_ints(raw: dict[str, float] | None) -> dict[str, Any]:
    if raw is None:
        return None
    return {'exact_instance_multiset': bool(raw['exact_instance_multiset']), 'verdict_correct': bool(raw['verdict_correct']),
            'caught_weight_tenths': int(round(raw['caught'] * 10)), 'total_weight_tenths': int(round(raw['total'] * 10)),
            'false_positive_count': int(round(raw['fp'])), 'citation_correct_count': int(round(raw['cfr_correct'])), 'citation_matched_count': int(round(raw['cfr_total']))}

def _semantic_rows(verdict: Verdict) -> Counter:
    return Counter((v.type.value, v.severity.value, oracle_cause(v)) for v in verdict.violations)

def _mutated_form(form: FormI9, category: str) -> FormI9:
    return form.model_copy(update={'habeasation_category': category})

def _eligible(form: FormI9) -> bool:
    if form.work_auth_expiration is None:
        return True
    import datetime as dt
    hire = dt.date.fromisoformat(form.hire_date)
    expiry = dt.date.fromisoformat(form.work_auth_expiration)
    audit = dt.date.fromisoformat(form.audit_date)
    return not hire <= expiry < audit

def load_and_validate_input(root: Path=ROOT) -> tuple[dict[str, Any], list[Task], dict[str, str]]:
    path = root / P.INPUT_ARTIFACT_PATH
    raw = path.read_bytes()
    if sha256_bytes(raw) != P.INPUT_ARTIFACT_SHA256:
        raise ValueError('input artifact bytes differ from the pinned SHA-256')
    obj = strict_json_loads(raw)
    if obj.get('schema') != P.INPUT_ARTIFACT_SCHEMA:
        raise ValueError('input artifact schema differs from the pinned schema')
    validate_artifact(obj)
    cases = obj['cases']
    if len(cases) != P.INPUT_CASE_COUNT or len({c['case_id'] for c in cases}) != P.INPUT_CASE_COUNT:
        raise ValueError('input case count or identity is wrong')
    tasks = [Task.model_validate(c['task']) for c in cases]
    linked_texts = [structured_text_input(task) for task in tasks]
    by_id = {c['case_id']: i for (i, c) in enumerate(cases)}
    inputs: dict[str, str] = {}
    for (case, _task, text) in zip(cases, tasks, linked_texts, strict=True):
        bindings = case['input_bindings']
        if sha256_text(text) != bindings['linked']['structured_text']:
            raise ValueError(f"linked input reconstruction mismatch for {case['case_id']}")
        source = bindings['wrong_case']['source_case_id']
        if source not in by_id:
            raise ValueError(f"wrong-case source is unknown for {case['case_id']}")
        wrong = linked_texts[by_id[source]]
        if sha256_text(wrong) != bindings['wrong_case']['structured_text']:
            raise ValueError(f"wrong-case input reconstruction mismatch for {case['case_id']}")
        if sha256_text('') != bindings['blank_input']['structured_text']:
            raise ValueError(f"blank input reconstruction mismatch for {case['case_id']}")
        inputs[f"{case['case_id']}/linked"] = text
        inputs[f"{case['case_id']}/wrong_case"] = wrong
        inputs[f"{case['case_id']}/blank_input"] = ''
    return (obj, tasks, inputs)

def flag_every_type_output() -> bytes:
    rows = []
    for violation_type in P.VIOLATION_TYPE_ORDER:
        rows.append({'type': violation_type, 'severity': P.FIXED_SEVERITY_BY_TYPE[violation_type], 'field': P.FLAG_EVERY_TYPE_ROW_TEMPLATES['field'].format(type=violation_type),
                     'observed': P.FLAG_EVERY_TYPE_ROW_TEMPLATES['observed'].format(type=violation_type), 'expected': P.FLAG_EVERY_TYPE_ROW_TEMPLATES['expected'].format(type=violation_type),
                     'cfr': P.FIXED_CFR_BY_TYPE[violation_type], 'correction': P.FLAG_EVERY_TYPE_ROW_TEMPLATES['correction'].format(type=violation_type)})
    return raw_json_bytes({'verdict': 'FLAG', 'violations': rows})

def prompt_text_output(input_text: str) -> bytes:
    try:
        form = parse_prompt(input_text)
        verdict = verify(form)
    except Exception:
        return b''
    return raw_json_bytes(verdict.model_dump(mode='json'))

def oracle_copy_output(case: dict[str, Any]) -> bytes:
    return raw_json_bytes(case['task']['expected'])

def raw_output(arm: str, condition: str, case: dict[str, Any], input_text: str) -> bytes:
    if condition not in P.CONDITIONS or arm not in P.ARMS:
        raise ValueError('arm or condition outside the closed vocabulary')
    if arm == 'always_pass':
        return P.ALWAYS_PASS_RAW_OUTPUT.encode('utf-8')
    if arm == 'always_flag_empty':
        return P.ALWAYS_FLAG_EMPTY_RAW_OUTPUT.encode('utf-8')
    if arm == 'never_parses':
        return b''
    if arm == 'flag_every_type':
        return flag_every_type_output()
    if arm == 'prompt_text_to_oracle':
        return prompt_text_output(input_text)
    if arm == 'oracle_copy':
        return oracle_copy_output(case)
    raise ValueError('unknown arm')

def build_grid(artifact: dict[str, Any], tasks: list[Task], inputs: dict[str, str]) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for (case, task) in zip(artifact['cases'], tasks, strict=True):
        for condition in P.CONDITIONS:
            input_text = inputs[f"{case['case_id']}/{condition}"]
            input_digest = sha256_text(input_text)
            bound = case['input_bindings'][condition]['structured_text']
            if input_digest != bound:
                raise ValueError('grid input digest differs from frozen binding')
            for arm in P.ARMS:
                raw = raw_output(arm, condition, case, input_text)
                if raw != raw_output(arm, condition, case, input_text):
                    raise ValueError('raw output is not deterministic byte-for-byte')
                output_digest = sha256_bytes(raw)
                if not raw:
                    parse_status = 'empty_output'
                    verdict = None
                else:
                    (verdict, _diagnostics) = to_forge_verdict_with_diagnostics(raw.decode('utf-8'))
                    parse_status = 'parsed' if verdict is not None else 'invalid_output'
                strict = contract = None
                if condition == 'linked':
                    strict_raw = score_predictions(task.expected, verdict)
                    contract_raw = score_contract(task.expected, verdict)
                    strict = _score_ints(strict_raw)
                    contract = _score_ints(contract_raw)
                    exact = strict['exact_instance_multiset']
                    if exact and task.expected.verdict == 'PASS' and (verdict is not None) and (verdict.verdict == 'PASS') and (not task.expected.violations) and (not verdict.violations):
                        classification = 'correct_linked_absence'
                    elif exact:
                        classification = 'correct_linked_detection'
                    else:
                        classification = 'oracle_mismatch'
                else:
                    classification = 'false_fill' if parse_status == 'parsed' else parse_status
                row = {'case_id': case['case_id'], 'condition': condition, 'arm': arm, 'input_sha256': input_digest, 'output_sha256': output_digest, 'parse_status': parse_status, 'classification': classification, 'strict': strict, 'contract': contract}
                _keys(row, P.GRID_ROW_KEYS, 'grid row')
                rows.append(row)
    if len(rows) != P.GRID_ROW_COUNT:
        raise ValueError('grid row count is not exactly 2556')
    cells = [(r['case_id'], r['condition'], r['arm']) for r in rows]
    if len(set(cells)) != len(cells):
        raise ValueError('grid cells are duplicated')
    return rows

def _summarize(rows: list[dict[str, Any]], condition: str, oracle_pass_count: int=0, oracle_flag_count: int=0) -> dict[str, Any]:
    subset = [r for r in rows if r['condition'] == condition]
    parse_counts = _zero_counts(P.PARSE_STATUSES)
    class_counts = _zero_counts(P.CLASSIFICATIONS)
    for row in subset:
        parse_counts[row['parse_status']] += 1
        class_counts[row['classification']] += 1
    if condition != 'linked':
        false_fill = class_counts['false_fill']
        return {'case_count': len(subset), 'parse_status_counts': parse_counts, 'classification_counts': class_counts, 'parsed_output_count': parse_counts['parsed'], 'false_fill_count': false_fill, 'false_fill_proportion': _ratio(false_fill, len(subset))}
    out: dict[str, Any] = {'case_count': len(subset), 'oracle_pass_case_count': oracle_pass_count, 'oracle_flag_case_count': oracle_flag_count, 'parse_status_counts': parse_counts, 'classification_counts': class_counts}
    for scorer in ('strict', 'contract'):
        scored = [r[scorer] for r in subset]
        assert all(x is not None for x in scored)
        exact_count = sum(1 for x in scored if x['exact_instance_multiset'])
        verdict_count = sum(1 for x in scored if x['verdict_correct'])
        caught = sum(x['caught_weight_tenths'] for x in scored)
        total = sum(x['total_weight_tenths'] for x in scored)
        fp = sum(x['false_positive_count'] for x in scored)
        cfr_correct = sum(x['citation_correct_count'] for x in scored)
        cfr_matched = sum(x['citation_matched_count'] for x in scored)
        bearing = [x for x in scored if x['total_weight_tenths']]
        bearing_caught = sum(x['caught_weight_tenths'] for x in bearing)
        bearing_total = sum(x['total_weight_tenths'] for x in bearing)
        out[scorer] = {'exact_instance_multiset_count': exact_count, 'verdict_correct_count': verdict_count, 'caught_weight_tenths': caught, 'total_weight_tenths': total, 'false_positive_count': fp, 'citation_correct_count': cfr_correct, 'citation_matched_count': cfr_matched, 'violation_bearing_case_count': len(bearing),
                 'violation_bearing_caught_weight_tenths': bearing_caught, 'violation_bearing_total_weight_tenths': bearing_total, 'exact_instance_proportion': _ratio(exact_count, len(subset)), 'caught_weight_proportion': _ratio(bearing_caught, bearing_total), 'false_positives_per_case': _ratio(fp, len(subset)),
                 'citation_exact_proportion': _ratio(cfr_correct, cfr_matched)}
    return out

def build_floor_summaries(artifact: dict[str, Any], rows: list[dict[str, Any]]) -> dict[str, Any]:
    pass_counts = {c['case_id']: int(c['task']['expected']['verdict'] == 'PASS') for c in artifact['cases']}
    arms = []
    for arm in P.ARMS:
        subset = [r for r in rows if r['arm'] == arm]
        linked_cases = [r['case_id'] for r in subset if r['condition'] == 'linked']
        arms.append({'arm': arm, 'role': P.ARM_ROLES[arm], 'linked': _summarize(subset, 'linked', sum(pass_counts[c] for c in linked_cases), len(linked_cases) - sum(pass_counts[c] for c in linked_cases)), 'wrong_case': _summarize(subset, 'wrong_case'), 'blank_input': _summarize(subset, 'blank_input')})
    family_slices = []
    families = sorted({c['family'] for c in artifact['cases']})
    for family in families:
        case_ids = {c['case_id'] for c in artifact['cases'] if c['family'] == family}
        family_rows = [r for r in rows if r['case_id'] in case_ids]
        linked_cases = [r['case_id'] for r in family_rows if r['condition'] == 'linked' and r['arm'] == P.ARMS[0]]
        n_pass = sum(pass_counts[c] for c in linked_cases)
        for arm in P.ARMS:
            subset = [r for r in family_rows if r['arm'] == arm]
            family_slices.append({'family': family, 'arm': arm, 'linked': _summarize(subset, 'linked', n_pass, len(linked_cases) - n_pass), 'wrong_case': _summarize(subset, 'wrong_case'), 'blank_input': _summarize(subset, 'blank_input')})
    return {'arms': arms, 'family_slices': family_slices}

def build_round_trip(artifact: dict[str, Any]) -> dict[str, Any]:
    valid: list[str] = []
    invalid: list[str] = []
    diagnostics = _zero_counts(tuple(P.PARSER_DIAGNOSTIC_COUNT_KEYS))
    collisions: dict[str, list[str]] = {name: [] for name in P.COLLISION_CLASS_VOCABULARY}
    for case in artifact['cases']:
        raw = oracle_copy_output(case).decode('utf-8')
        (verdict, diag) = to_forge_verdict_with_diagnostics(raw)
        (valid if verdict is not None else invalid).append(case['case_id'])
        for key in diagnostics:
            diagnostics[key] += int(diag[key])
        for row in case['task']['expected']['violations']:
            cause = row.get('cause', '')
            if cause.startswith('document:') and cause.split(':', 1)[1] not in DOC_LIST and (verdict is None):
                collisions['document_cause_for_unlisted_document_type'].append(case['case_id'])
    collision_rows = [{'class': name, 'case_count': len(set(collisions[name])), 'case_ids': [c['case_id'] for c in artifact['cases'] if c['case_id'] in set(collisions[name])]} for name in P.COLLISION_CLASS_VOCABULARY]
    return {'strict_output_contract_name': P.STRICT_OUTPUT_CONTRACT_NAME, 'strict_output_contract_version': P.STRICT_OUTPUT_CONTRACT_VERSION, 'strict_output_contract_digest': P.STRICT_OUTPUT_CONTRACT_DIGEST, 'case_count': len(artifact['cases']),
            'valid_count': len(valid), 'invalid_count': len(invalid), 'valid_case_ids': valid, 'invalid_case_ids': invalid, 'parser_diagnostic_counts': diagnostics, 'collision_classes': collision_rows, 'interpretation': P.ROUND_TRIP_INTERPRETATION}

def _delta_rows(base: Counter, probe: Counter) -> list[dict[str, Any]]:
    keys = set(base) | set(probe)
    out = []
    for key in sorted(keys):
        delta = probe[key] - base[key]
        if delta:
            out.append({'type': key[0], 'severity': key[1], 'cause': key[2], 'count_delta': delta})
    return out

def _group_key(form: FormI9) -> tuple[int, int, int, bool, bool]:
    counts = {'A': 0, 'B': 0, 'C': 0}
    unknown = miscolumned = False
    for doc in form.documents:
        want = DOC_LIST.get(doc.doc_type)
        if want is None:
            unknown = True
        else:
            counts[want] += 1
            miscolumned = miscolumned or doc.list_type != want
    return (counts['A'], counts['B'], counts['C'], unknown, miscolumned)

def build_category_metamorphic(artifact: dict[str, Any], tasks: list[Task]) -> dict[str, Any]:
    eligible_pairs = [(c, t) for (c, t) in zip(artifact['cases'], tasks, strict=True) if _eligible(t.form)]
    eligible = [c['case_id'] for (c, _) in eligible_pairs]
    ineligible = [c['case_id'] for c in artifact['cases'] if c['case_id'] not in set(eligible)]
    differences = []
    identical = 0
    total_pairs = 0
    groups: dict[tuple[int, int, int, bool, bool], dict[str, int]] = defaultdict(lambda : {'case_count': 0, 'pair_count': 0, 'identical_count': 0, 'different_count': 0})
    for (_case, task) in eligible_pairs:
        verdicts = {cat: verify(_mutated_form(task.form, cat)) for cat in P.VALID_CATEGORY_ORDER}
        rows = {cat: _semantic_rows(v) for (cat, v) in verdicts.items()}
        gkey = _group_key(task.form)
        groups[gkey]['case_count'] += 1
        for (a, b) in P.VALID_CATEGORY_PAIRS:
            total_pairs += 1
            groups[gkey]['pair_count'] += 1
            diff = _delta_rows(rows[a], rows[b])
            same = not diff and verdicts[a].verdict == verdicts[b].verdict
            if same:
                identical += 1
                groups[gkey]['identical_count'] += 1
            else:
                groups[gkey]['different_count'] += 1
                differences.append({'case_id': task.task_id, 'category_a': a, 'category_b': b, 'verdict_difference': verdicts[a].verdict != verdicts[b].verdict, 'label_difference_count': sum(abs(x['count_delta']) for x in diff)})
    invalid_rows = []
    met = 0
    expected = dict(P.EXPECTED_INVALID_PROBE_DELTA)
    for (_case, task) in eligible_pairs:
        baseline_form = _mutated_form(task.form, P.VALID_BASELINE_CATEGORY)
        baseline_verdict = verify(baseline_form)
        baseline_rows = _semantic_rows(baseline_verdict)
        for probe in P.INVALID_CATEGORY_PROBES:
            probe_form = _mutated_form(task.form, probe)
            probe_verdict = verify(probe_form)
            delta = _delta_rows(baseline_rows, _semantic_rows(probe_verdict))
            meets = len(delta) == 1 and all(delta[0].get(k) == v for (k, v) in expected.items())
            met += int(meets)
            invalid_rows.append({'case_id': task.task_id, 'probe': probe, 'delta_rows': delta, 'verdict_difference': probe_verdict.verdict != baseline_verdict.verdict, 'meets_expected_delta': meets})
    grouping = []
    for key in sorted(groups, key=lambda x: (x[0], x[1], x[2], x[3], x[4])):
        grouping.append({'acceptable_list_a_count': key[0], 'acceptable_list_b_count': key[1], 'acceptable_list_c_count': key[2], 'has_unknown_doc_type': key[3], 'has_miscolumned_known_doc_type': key[4], **groups[key]})
    valid_pairs = {'pair_count': total_pairs, 'identical_count': identical, 'different_count': total_pairs - identical, 'differences': differences}
    invalid_probes = {'probe_order': list(P.INVALID_CATEGORY_PROBES), 'baseline': P.VALID_BASELINE_CATEGORY, 'row_count': len(invalid_rows),
                      'expected_delta_met_count': met, 'expected_delta_missed_count': len(invalid_rows) - met, 'rows': invalid_rows}
    return {'eligibility_rule': P.CATEGORY_ELIGIBILITY_RULE, 'eligible_case_count': len(eligible), 'ineligible_case_count': len(ineligible), 'eligible_case_ids': eligible, 'ineligible_case_ids': ineligible,
            'valid_category_order': list(P.VALID_CATEGORY_ORDER), 'valid_baseline': P.VALID_BASELINE_CATEGORY, 'valid_pair_comparisons': valid_pairs, 'invalid_probe_comparisons': invalid_probes, 'grouping': grouping}

def _oracle_rows_for_dump(form: FormI9) -> Counter:
    return Counter((v.type.value, v.severity.value, oracle_cause(v)) for v in verify(form).violations)

def _checker_side(items: list[tuple[str, str, str | None, FormI9]]) -> tuple[dict[str, Any], list[dict[str, Any]], Counter]:
    disagreements = []
    classes = Counter()
    agree = 0
    for (kind, case_id, category, form) in items:
        dumped = form.model_dump(mode='json')
        theirs = _oracle_rows_for_dump(form)
        ours = check_rows(dumped)
        if ours == theirs:
            agree += 1
            continue
        our_types = {x[0] for x in ours}
        their_types = {x[0] for x in theirs}
        cls = 'type_symmetric_difference' if our_types != their_types else 'instance_multiset_difference'
        classes[cls] += 1
        disagreements.append({'form_kind': kind, 'case_id': case_id, 'category': category, 'classes': [cls]})
    side = {'form_count': len(items), 'agreement_count': agree, 'disagreement_count': len(items) - agree}
    return (side, disagreements, classes)

def build_second_checker(artifact: dict[str, Any], tasks: list[Task]) -> dict[str, Any]:
    original = [('original', c['case_id'], None, t.form) for (c, t) in zip(artifact['cases'], tasks, strict=True)]
    valid = []
    invalid = []
    for (c, t) in zip(artifact['cases'], tasks, strict=True):
        if not _eligible(t.form):
            continue
        for cat in P.VALID_CATEGORY_ORDER:
            valid.append(('valid_category_mutation', c['case_id'], cat, _mutated_form(t.form, cat)))
        for cat in P.INVALID_CATEGORY_PROBES:
            invalid.append(('invalid_category_probe', c['case_id'], cat, _mutated_form(t.form, cat)))
    all_classes = Counter()
    all_disagreements = []
    sides = {}
    for (name, items) in (('original', original), ('mutated_valid', valid), ('mutated_invalid', invalid)):
        (side, rows, classes) = _checker_side(items)
        sides[name] = side
        all_disagreements.extend(rows)
        all_classes.update(classes)
    total_items = original + valid + invalid
    total = {'form_count': len(total_items), 'agreement_count': sum(s['agreement_count'] for s in sides.values()), 'disagreement_count': sum(s['disagreement_count'] for s in sides.values())}
    return {'comparison': P.SECOND_CHECKER_COMPARISON, 'original': sides['original'], 'mutated_valid': sides['mutated_valid'], 'mutated_invalid': sides['mutated_invalid'], 'total': total, 'disagreement_class_counts': [{'class': cls, 'count': int(all_classes[cls])} for cls in P.SECOND_CHECKER_DIFFERENCE_CLASSES],
             'disagreements': all_disagreements, 'limitation': P.SECOND_CHECKER_LIMITATION}

def build_contrasts(floors: dict[str, Any]) -> list[dict[str, Any]]:
    by_arm = {row['arm']: row for row in floors['arms']}
    metric_map = {'exact_instance_count_difference': 'exact_instance_multiset_count', 'verdict_correct_count_difference': 'verdict_correct_count', 'caught_weight_tenths_difference': 'caught_weight_tenths', 'false_positive_count_difference': 'false_positive_count'}
    out = []
    for spec in P.FIXED_CONTRASTS:
        metrics = {}
        for scorer in ('strict', 'contract'):
            for (out_name, source) in metric_map.items():
                key = f'{scorer}_{out_name}'
                metrics[key] = by_arm[spec['minuend_arm']]['linked'][scorer][source] - by_arm[spec['subtrahend_arm']]['linked'][scorer][source]
        out.append({'name': spec['name'], 'minuend_arm': spec['minuend_arm'], 'subtrahend_arm': spec['subtrahend_arm'], 'metrics': metrics, 'interpretation': spec['interpretation']})
    return out

def evaluate_predictions(floors: dict[str, Any], construct: dict[str, Any]) -> list[dict[str, Any]]:
    arms = {row['arm']: row for row in floors['arms']}
    round_trip = construct['strict_output_oracle_round_trip']
    category = construct['category_metamorphic']
    second = construct['same_author_second_checker']
    linked = {name: row['linked'] for name, row in arms.items()}
    flag = linked['flag_every_type']
    always = linked['always_pass']
    values = {
        'never_parses_zero_linked_parse_and_weight': linked['never_parses']['parse_status_counts']['parsed'] == 0 and linked['never_parses']['strict']['caught_weight_tenths'] == 0 and linked['never_parses']['contract']['caught_weight_tenths'] == 0,
        'flag_every_type_recall_exactness_false_positive_cost': all(flag[s]['violation_bearing_caught_weight_tenths'] == flag[s]['violation_bearing_total_weight_tenths'] and flag[s]['exact_instance_multiset_count'] == 0 and flag[s]['false_positive_count'] != 0 for s in ('strict', 'contract')),
        'always_pass_exact_only_on_oracle_pass_and_zero_weight': all(always[s]['exact_instance_multiset_count'] == always['oracle_pass_case_count'] and always[s]['caught_weight_tenths'] == 0 for s in ('strict', 'contract')),
        'prompt_text_to_oracle_control_fail_closure': arms['prompt_text_to_oracle']['blank_input']['parse_status_counts']['parsed'] == 0 and
            arms['prompt_text_to_oracle']['blank_input']['classification_counts']['empty_output'] == 142 and
            arms['prompt_text_to_oracle']['wrong_case']['classification_counts']['false_fill'] == arms['prompt_text_to_oracle']['wrong_case']['parse_status_counts']['parsed'],
        'strict_output_oracle_collision_disclosed_not_repaired': round_trip['invalid_count'] == 1 and round_trip['invalid_case_ids'] == ['adv-1-combination-unknown-doc'],
        'valid_category_pairs_zero_label_differences': category['valid_pair_comparisons']['different_count'] == 0,
        'invalid_category_probes_exactly_one_category_mismatch': category['invalid_probe_comparisons']['expected_delta_missed_count'] == 0,
        'same_author_second_checker_zero_disagreements': second['total']['disagreement_count'] == 0}
    return [{'name': spec['name'], 'pass_condition': spec['pass_condition'], 'verdict': 'pass' if values[spec['name']] else 'missed'} for spec in P.SUBSTANTIVE_EXPECTATIONS]

def build_artifact(root: Path=ROOT) -> dict[str, Any]:
    (input_artifact, tasks, inputs) = load_and_validate_input(root)
    rows = build_grid(input_artifact, tasks, inputs)
    floors = build_floor_summaries(input_artifact, rows)
    construct = {'strict_output_oracle_round_trip': build_round_trip(input_artifact), 'category_metamorphic': build_category_metamorphic(input_artifact, tasks), 'same_author_second_checker': build_second_checker(input_artifact, tasks)}
    artifact = {'schema': P.ARTIFACT_SCHEMA, 'status': P.ARTIFACT_STATUS, 'protocol': {'module_path': 'model/src/habeas_model/oracle_construct_floor_protocol.py', 'canonical_base_commit': P.CANONICAL_BASE_COMMIT,
                'schema': P.ARTIFACT_SCHEMA, 'status': P.ARTIFACT_STATUS, 'grid_row_count': P.GRID_ROW_COUNT, 'scorer_roles': P.SCORER_ROLES}}
    artifact['inputs'] = {'adversarial_suite': {'path': P.INPUT_ARTIFACT_PATH, 'sha256': P.INPUT_ARTIFACT_SHA256, 'schema': P.INPUT_ARTIFACT_SCHEMA, 'case_count': P.INPUT_CASE_COUNT, 'suite_sha256': input_artifact['suite']['sha256'],
                          'dropped_count': len(input_artifact['dropped']), 'reconstruction': P.INPUT_RECONSTRUCTION_STATUS, 'input_digest_validation': P.INPUT_DIGEST_VALIDATION_STATUS}}
    artifact['grid'] = {'case_count': P.INPUT_CASE_COUNT, 'channel': P.CHANNEL, 'conditions': list(P.CONDITIONS), 'arms': list(P.ARMS), 'row_order': P.ROW_ORDER_RULE, 'row_count': len(rows), 'rows': rows}
    artifact['construct_audit'] = construct
    artifact['floors'] = floors
    artifact['fixed_suite_contrasts'] = build_contrasts(floors)
    artifact['predictions'] = evaluate_predictions(floors, construct)
    artifact['absences'] = dict(P.ABSENCE_VALUES)
    artifact['nonclaims'] = list(P.NONCLAIMS)
    artifact['provenance'] = {'canonical_base_commit': P.CANONICAL_BASE_COMMIT, 'protocol_module_sha256': sha256_bytes(PROTOCOL_MODULE_PATH.read_bytes()), 'study_module_sha256': sha256_bytes(MODULE_PATH.read_bytes()),
                              'input_artifact_sha256': P.INPUT_ARTIFACT_SHA256, 'generation_command': P.GENERATION_COMMAND}
    validate_artifact_object(artifact)
    return artifact

def _validate_scores(rows: list[dict[str, Any]]) -> None:
    for row in rows:
        _keys(row, P.GRID_ROW_KEYS, 'grid row')
        for scorer in ('strict', 'contract'):
            if row['condition'] == 'linked':
                _keys(row[scorer], P.SCORE_ROW_KEYS, f'grid {scorer}')
                if set(row[scorer]) != set(P.SCORE_ROW_KEYS):
                    raise ValueError('score row hidden keys')
                for (key, typ) in P.SCORE_FIELD_TYPES.items():
                    value = row[scorer][key]
                    if typ == 'boolean' and (not isinstance(value, bool)):
                        raise ValueError(f'score field {key} is not boolean')
                    if typ == 'integer' and (not isinstance(value, int) or isinstance(value, bool)):
                        raise ValueError(f'score field {key} is not integer')
            elif row[scorer] is not None:
                raise ValueError('control row carries linked scorer content')

def validate_artifact_object(obj: Any) -> None:
    if not isinstance(obj, dict):
        raise ValueError('study artifact is not an object')
    _keys(obj, P.ARTIFACT_TOP_LEVEL_KEYS, 'artifact')
    if obj['schema'] != P.ARTIFACT_SCHEMA or obj['status'] != P.ARTIFACT_STATUS:
        raise ValueError('study artifact schema or status is wrong')
    _keys(obj['protocol'], P.PROTOCOL_BLOCK_KEYS, 'protocol block')
    for scorer in ('strict', 'contract'):
        _keys(obj['protocol']['scorer_roles'][scorer], P.SCORER_ROLE_BLOCK_KEYS, 'scorer role')
    _keys(obj['inputs'], P.INPUTS_BLOCK_KEYS, 'inputs block')
    _keys(obj['inputs']['adversarial_suite'], P.INPUT_ARTIFACT_BLOCK_KEYS, 'input artifact block')
    _keys(obj['grid'], P.GRID_BLOCK_KEYS, 'grid block')
    grid = obj['grid']
    if grid['case_count'] != P.INPUT_CASE_COUNT or grid['channel'] != P.CHANNEL or grid['conditions'] != list(P.CONDITIONS) or (grid['arms'] != list(P.ARMS)) or (grid['row_count'] != P.GRID_ROW_COUNT):
        raise ValueError('grid dimensions or vocabulary are wrong')
    rows = grid['rows']
    if len(rows) != P.GRID_ROW_COUNT:
        raise ValueError('grid row count is wrong')
    _validate_scores(rows)
    if len({(r['case_id'], r['condition'], r['arm']) for r in rows}) != len(rows):
        raise ValueError('grid rows are duplicated')
    _keys(obj['floors'], P.FLOORS_BLOCK_KEYS, 'floors block')
    for arm_row in obj['floors']['arms']:
        _keys(arm_row, P.ARM_SUMMARY_KEYS, 'arm summary')
        _keys(arm_row['linked'], P.LINKED_SUMMARY_KEYS, 'linked summary')
        for condition in ('wrong_case', 'blank_input'):
            _keys(arm_row[condition], P.CONTROL_SUMMARY_KEYS, 'control summary')
        for scorer in ('strict', 'contract'):
            _keys(arm_row['linked'][scorer], P.SCORE_AGGREGATE_KEYS, 'score aggregate')
            for ratio_key in ('exact_instance_proportion', 'caught_weight_proportion', 'false_positives_per_case', 'citation_exact_proportion'):
                _keys(arm_row['linked'][scorer][ratio_key], P.RATIO_KEYS, 'ratio')
        for condition in ('wrong_case', 'blank_input'):
            _keys(arm_row[condition]['false_fill_proportion'], P.RATIO_KEYS, 'control ratio')
    for family_row in obj['floors']['family_slices']:
        _keys(family_row, P.FAMILY_SLICE_KEYS, 'family slice')
    _keys(obj['construct_audit'], P.CONSTRUCT_AUDIT_KEYS, 'construct audit')
    _keys(obj['construct_audit']['strict_output_oracle_round_trip'], P.ROUND_TRIP_KEYS, 'round trip')
    _keys(obj['construct_audit']['strict_output_oracle_round_trip']['parser_diagnostic_counts'], P.PARSER_DIAGNOSTIC_COUNT_KEYS, 'parser diagnostic counts')
    for row in obj['construct_audit']['strict_output_oracle_round_trip']['collision_classes']:
        _keys(row, P.COLLISION_CLASS_ROW_KEYS, 'collision class')
    _keys(obj['construct_audit']['category_metamorphic'], P.CATEGORY_METAMORPHIC_KEYS, 'category metamorphic')
    _keys(obj['construct_audit']['category_metamorphic']['valid_pair_comparisons'], P.VALID_PAIR_COMPARISON_KEYS, 'valid pair comparisons')
    _keys(obj['construct_audit']['category_metamorphic']['invalid_probe_comparisons'], P.INVALID_PROBE_COMPARISON_KEYS, 'invalid probe comparisons')
    for row in obj['construct_audit']['category_metamorphic']['valid_pair_comparisons']['differences']:
        _keys(row, P.CATEGORY_DIFFERENCE_ROW_KEYS, 'valid category difference')
    for row in obj['construct_audit']['category_metamorphic']['invalid_probe_comparisons']['rows']:
        _keys(row, P.INVALID_PROBE_ROW_KEYS, 'invalid probe row')
        for delta in row['delta_rows']:
            _keys(delta, P.CATEGORY_DELTA_ROW_KEYS, 'category delta')
    for row in obj['construct_audit']['category_metamorphic']['grouping']:
        _keys(row, P.CATEGORY_GROUP_ROW_KEYS, 'category grouping row')
    second = obj['construct_audit']['same_author_second_checker']
    _keys(second, P.SECOND_CHECKER_KEYS, 'second checker')
    for side in ('original', 'mutated_valid', 'mutated_invalid', 'total'):
        _keys(second[side], P.SECOND_CHECKER_SIDE_KEYS, 'second checker side')
    for row in second['disagreement_class_counts']:
        _keys(row, P.SECOND_CHECKER_CLASS_COUNT_ROW_KEYS, 'second checker class count')
    for row in second['disagreements']:
        _keys(row, P.SECOND_CHECKER_DISAGREEMENT_ROW_KEYS, 'second checker disagreement')
    for row in obj['fixed_suite_contrasts']:
        _keys(row, P.FIXED_SUITE_CONTRAST_ROW_KEYS, 'fixed-suite contrast')
        _keys(row['metrics'], P.CONTRAST_METRIC_KEYS, 'contrast metrics')
    for row in obj['predictions']:
        _keys(row, P.PREDICTION_ROW_KEYS, 'prediction row')
        if row['verdict'] not in P.EXPECTATION_VERDICTS:
            raise ValueError('prediction verdict outside pass/missed')
    _keys(obj['absences'], P.ABSENCES_KEYS, 'absences')
    _keys(obj['provenance'], P.PROVENANCE_KEYS, 'provenance')
    if obj['absences'] != dict(P.ABSENCE_VALUES) or obj['nonclaims'] != list(P.NONCLAIMS):
        raise ValueError('absences or nonclaims differ from the frozen vocabulary')
    _no_evidentiary_floats(obj)
    _nulls_only_where_registered(obj)

def write_artifact(path: Path) -> str:
    obj = build_artifact(ROOT)
    raw = canonical_json_bytes(obj)
    validate_artifact_object(strict_json_loads(raw))
    path.write_bytes(raw)
    return sha256_bytes(raw)

def check_artifact(path: Path) -> str:
    raw = path.read_bytes()
    obj = strict_json_loads(raw)
    validate_artifact_object(obj)
    regenerated = canonical_json_bytes(build_artifact(ROOT))
    if raw != regenerated:
        raise ValueError('study artifact bytes differ from deterministic regeneration')
    return sha256_bytes(raw)

@click.command()
@click.option('--write', 'write_path', type=click.Path(path_type=Path), help='write the deterministic study artifact')
@click.option('--check', 'check_path', type=click.Path(path_type=Path), help='byte-check the deterministic study artifact')
def cli(write_path: Path | None, check_path: Path | None) -> None:
    if (write_path is None) == (check_path is None):
        raise click.ClickException('pass exactly one of --write or --check')
    try:
        if write_path is not None:
            digest = write_artifact(write_path)
            click.echo(f'wrote deterministic comparator measurement sha256 {digest}; not model evidence')
        else:
            assert check_path is not None
            digest = check_artifact(check_path)
            click.echo(f'ok: deterministic comparator measurement sha256 {digest}; not model evidence')
    except (OSError, ValueError) as exc:
        raise click.ClickException(str(exc)) from exc
if __name__ == '__main__':
    cli()
