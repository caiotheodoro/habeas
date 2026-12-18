"""I9-IMG 2R study: field reading and derived audit on the same pages.

Offline replay of admitted reader records (`i9_protocol_2r.py`). Calls no
model. An arm whose records are absent is `not run`, never zero; an arm whose
records are present but incomplete refuses the whole study.
"""
from __future__ import annotations

import json
import os
import re
from collections.abc import Mapping, Sequence
from typing import Any

import click
from habeas_forge import i9_layout as L
from habeas_forge.schema import Task
from habeas_forge.score import score_contract, score_predictions
from habeas_forge.verify import verify

from . import i9_protocol_2 as P2
from . import i9_protocol_2r as R
from .i9_common import load_tasks, sha256_file, wrong_page_perm
from .i9_image_2 import audit_rows_by_arm, field_reader_rows, floor_rows
from .i9_image_2_paths import paths_v2
from .i9_read import EXP_KEYS, MARK_KEYS, TEXT_KEYS, ocr_fields, predict, template_boxes, vlm_fields
from .i9_score import arm_summary, contrast, task_row
from .i9img2_custody import seed_file_ancestry_errors
from .i9img2_records import (
    CAPTURE_EVENTS,
    RECORDING_CONTRACT,
    blank_input_sha256,
    is_sha256,
    load_jsonl_strict,
    require_model_inference,
    sha256_text,
    validate_audit_rows,
    validate_ocr_rows_and_meta,
    vlm_prompt_sha256,
)
from .i9img2_stats import exact_rate_summary, holm_adjust
from .schema import SYSTEM_PROMPT

ROW_KEYS = {"schema", "index", "task_id", "field", "condition", "page_sha256", "input_sha256",
            "completion", "prompt_tokens", "completion_tokens", "provenance"}
PROVENANCE_KEYS = {"recorded_by", "recorder_version", "recording_contract", "evidence_role", "model",
                   "revision", "prompt_sha256", "capture_event", "measurement_bundle_sha256",
                   "custody_sha256", "package_versions"}
STUDY = "results/i9-image-2r-study.json"


def validate_reader_rows(rows: Sequence[Mapping[str, Any]], tasks: Sequence[Task],
                         page_hashes: Mapping[str, str], arm: str, condition: str) -> dict[str, Any]:
    """One complete reader record in exact registered order, or a refusal."""
    pin = R.READERS[arm]
    perm = wrong_page_perm(len(tasks), P2.WRONG_PAGE_SEED)
    abstain = condition == R.ABSTAIN_CONDITION
    keys = R.abstain_keys() if abstain else list(L.FIELD_KEYS)
    if condition == "blank":
        grid = [("blank", k, blank_input_sha256()) for k in keys]
    else:
        n = R.CONTROL_N if condition == "wrong_page" else R.READER_N
        grid = []
        for i, t in enumerate(tasks[:n]):
            shown = tasks[perm[i]].task_id if condition == "wrong_page" else t.task_id
            grid += [(t.task_id, k, page_hashes[shown]) for k in keys]
    if len(rows) != len(grid):
        raise ValueError(f"{arm} {condition}: incomplete grid: {len(rows)} rows for {len(grid)} cells")
    first: tuple[Any, Any, str] | None = None
    for pos, (row, (task_id, field, sha)) in enumerate(zip(rows, grid, strict=True)):
        what = f"{arm} {condition} row {pos}"
        if set(row) != ROW_KEYS or row["schema"] != R.READER_ROW_SCHEMA:
            raise ValueError(f"{what}: wrong keys or schema")
        if (row["index"], row["task_id"], row["field"], row["condition"]) != (pos, task_id, field, condition):
            raise ValueError(f"{what}: missing, extra, reordered or duplicated")
        if not is_sha256(sha) or row["page_sha256"] != sha or row["input_sha256"] != sha:
            raise ValueError(f"{what}: not bound to the registered input")
        if not isinstance(row["completion"], str):
            raise ValueError(f"{what}: completion is not a string")
        for key in ("prompt_tokens", "completion_tokens"):
            if isinstance(row[key], bool) or not isinstance(row[key], int) or row[key] < 0:
                raise ValueError(f"{what}: {key} is not a nonnegative integer")
        prov = row["provenance"]
        if not isinstance(prov, Mapping) or set(prov) != PROVENANCE_KEYS:
            raise ValueError(f"{what}: provenance keys differ")
        if prov["model"] != pin["model"] or prov["revision"] != pin["revision"]:
            raise ValueError(f"{what}: model or revision is not the registered pin")
        if prov["recording_contract"] != RECORDING_CONTRACT or prov["evidence_role"] != "model_inference":
            raise ValueError(f"{what}: not model-inference evidence under the recording contract")
        if prov["capture_event"] not in CAPTURE_EVENTS[:2]:
            raise ValueError(f"{what}: row is not captured model output")
        if prov["capture_event"] == "empty_capture" and (row["completion"] or row["completion_tokens"]):
            raise ValueError(f"{what}: empty capture contradicts its bytes")
        if prov["prompt_sha256"] != (R.abstain_prompt_sha256(field) if abstain else vlm_prompt_sha256(field)):
            raise ValueError(f"{what}: prompt hash is not the registered question")
        if not is_sha256(prov["measurement_bundle_sha256"]) or not is_sha256(prov["custody_sha256"]):
            raise ValueError(f"{what}: bundle or custody digest is malformed")
        key = (prov["measurement_bundle_sha256"], prov["custody_sha256"],
               json.dumps(prov["package_versions"], sort_keys=True))
        first = first or key
        if key != first:
            raise ValueError(f"{what}: bundle, custody or environment differs within one record")
    return {"condition": condition, "required_rows": len(grid), "rows": len(rows), "complete": True}


_SAYS_EMPTY = re.compile(
    r"(?:this (?:field|box|line) is |it is |left |the (?:field|box) is )?"
    r"(?:blank|empty|not filled(?: in)?|nothing|none)")
_YES_NO = re.compile(r"\b(yes|no)\b")


def lenient_completion(key: str, text: str) -> str:
    """Registered sensitivity pre-normalisation, applied before the frozen
    reader. It removes wrapping brackets and quotes, turns a sentence that only
    says the box is empty into an empty answer, and reduces a sentence that
    names exactly one of yes/no to that word. It never looks at the truth."""
    t = text.strip().strip("\"'()[]").strip()
    low = t.rstrip(".").strip().lower()
    if key in ("everify", "copies", "alt_procedure"):
        found = set(_YES_NO.findall(low))
        return found.pop() if len(found) == 1 else t
    if key not in EXP_KEYS and _SAYS_EMPTY.fullmatch(low):
        return ""
    return t


def _alnum(s: str) -> str:
    return re.sub(r"[^0-9a-z]", "", s.lower())


def lenient_rows(tasks: Sequence[Task], completions: Mapping[str, Mapping[str, str]]) -> list[dict[str, Any]]:
    """Field route under the lenient reading: same frozen reader and oracle,
    lenient pre-normalisation, punctuation-insensitive field match."""
    rows = []
    for task in tasks:
        comp = completions[task.task_id]
        fields = vlm_fields({k: lenient_completion(k, comp[k]) for k in L.FIELD_KEYS}, strict_evidence=True)
        row = task_row(task, fields, predict(fields, verify),
                       strict_scorer=score_predictions, contract_scorer=score_contract)
        truth = L.fields(task.form)
        hits = {k: _alnum(fields[k]) == _alnum(truth[k]) for k in L.FIELD_KEYS}
        groups = {"all": L.FIELD_KEYS, "marks": MARK_KEYS,
                  "filled": [k for k in TEXT_KEYS if truth[k]], "empty": [k for k in TEXT_KEYS if not truth[k]]}
        for g, keys in groups.items():
            row[f"m_{g}"] = float(sum(hits[k] for k in keys))
        row["field_hits"] = hits
        rows.append(row)
    return rows


def _completions(rows: Sequence[Mapping[str, Any]]) -> dict[str, dict[str, str]]:
    out: dict[str, dict[str, str]] = {}
    for row in rows:
        out.setdefault(str(row["task_id"]), {})[str(row["field"])] = str(row["completion"])
    return out


def _rate(bits: Sequence[bool]) -> dict[str, Any]:
    return exact_rate_summary(list(bits)) if bits else {"n": 0, "value": None}


def page_link(rows: Sequence[Mapping[str, Any]]) -> dict[str, Any]:
    """Registered descriptive link between reading a page and auditing it."""
    all_ok = [r["m_all"] == r["n_all"] for r in rows]
    exact = [bool(r["exact_instance_multiset"]) for r in rows]
    n_fields = int(rows[0]["n_all"])
    field_rate = sum(r["m_all"] for r in rows) / sum(r["n_all"] for r in rows)
    return {"all_fields_correct": _rate(all_ok),
            "independence_expectation_all_fields": round(field_rate ** n_fields, 4),
            "audit_exact_given_all_fields_correct": _rate([e for e, a in zip(exact, all_ok, strict=True) if a]),
            "audit_exact_given_any_field_wrong": _rate([e for e, a in zip(exact, all_ok, strict=True) if not a]),
            "wrong_fields_per_page_mean": round(sum(r["n_all"] - r["m_all"] for r in rows) / len(rows), 4)}


def kendall_tau(xs: Sequence[float], ys: Sequence[float]) -> float | None:
    """Tau-a over systems; None when fewer than two or no comparable pair."""
    n = len(xs)
    if n < 2:
        return None
    s = 0
    for i in range(n):
        for j in range(i + 1, n):
            s += ((xs[i] > xs[j]) - (xs[i] < xs[j])) * ((ys[i] > ys[j]) - (ys[i] < ys[j]))
    return round(s / (n * (n - 1) / 2), 4)


def _verdict(row: Mapping[str, Any] | None, holm_p: float | None) -> dict[str, Any]:
    if row is None:
        return {"supported": None, "reason": "not evaluated", "observed": None}
    ci = row.get("ci95")
    ok = holm_p is not None and holm_p < P2.ALPHA and row["diff"] > 0 and ci is not None and ci[0] > 0
    return {"supported": ok, "holm_p": holm_p, "observed": dict(row)}


def compute_study(results_dir: str) -> dict[str, Any]:
    p = paths_v2(results_dir)
    for key in ("tasks", "pages", "ocr"):
        if not os.path.exists(p[key]):
            raise FileNotFoundError(f"I9-IMG 2R is not measured: required record absent: {p[key]}")
    errors = seed_file_ancestry_errors(results_dir)
    if errors:
        raise ValueError("seed-4409 freeze/custody proof fails: " + "; ".join(errors))
    tasks = load_tasks(p["tasks"])
    with open(p["pages"], encoding="utf-8") as f:
        manifest = json.load(f)
    hashes = manifest["pages"]
    if len(tasks) != P2.TEST_N or manifest.get("seed") != P2.TEST_SEED:
        raise ValueError("task file or manifest is not the registered seed grid")
    with open(p["ocr"] + ".meta.json", encoding="utf-8") as f:
        ocr_meta = json.load(f)
    ocr_raw = load_jsonl_strict(p["ocr"])
    validate_ocr_rows_and_meta(ocr_raw, ocr_meta, tasks, manifest)
    boxes = template_boxes()
    ocr_rows = []
    for task, raw in zip(tasks, ocr_raw, strict=True):
        fields = ocr_fields(raw, boxes, strict_evidence=True)
        ocr_rows.append(task_row(task, fields, predict(fields, verify),
                                 strict_scorer=score_predictions, contract_scorer=score_contract))
    floors = floor_rows(tasks)
    B, seed = P2.BOOTSTRAP_B, P2.BOOTSTRAP_SEED
    arms: dict[str, Any] = {"pass_always": arm_summary(floors["always_pass"], B, seed),
                            "flag_every_type": arm_summary(floors["flag_every_type"], B, seed),
                            "ocr_template": arm_summary(ocr_rows, B, seed)}
    link: dict[str, Any] = {"ocr_template": page_link(ocr_rows)}
    accounting: dict[str, Any] = {}
    records: dict[str, Any] = {}
    sensitivity: dict[str, Any] = {}
    descriptive: dict[str, Any] = {}
    raw_p: dict[str, float | None] = {h: None for h in R.HOLM_FAMILY}
    observed: dict[str, dict[str, Any] | None] = {h: None for h in R.HOLM_FAMILY}
    rt = tasks[:R.READER_N]
    ocr_r, pass_r = ocr_rows[:R.READER_N], floors["always_pass"][:R.READER_N]
    for arm in R.READER_ARMS:
        paths = R.reader_paths(arm, results_dir)
        present = [c for c in paths if os.path.exists(paths[c])]
        if not present:
            accounting[arm] = {"status": "not run", "reason": "no admitted record"}
            continue
        if set(present) != set(paths):
            raise ValueError(f"{arm}: partial record set {sorted(present)}; refusing a partial arm")
        loaded = {c: load_jsonl_strict(paths[c]) for c in paths}
        info = {c: validate_reader_rows(loaded[c], tasks, hashes, arm, c)
                for c in ("image", R.ABSTAIN_CONDITION, "wrong_page", "blank")}
        info["audit"] = validate_audit_rows(loaded["audit"], tasks[:R.AUDIT_N], manifest, [arm])
        require_model_inference(loaded["audit"], f"{arm} audit")
        pin = R.READERS[arm]
        for row in loaded["audit"]:
            prov = row["provenance"]
            if (prov["model"], prov["revision"]) != (pin["model"], pin["revision"]) or \
                    prov["system_prompt_sha256"] != sha256_text(SYSTEM_PROMPT) or \
                    prov["prompt_sha256"] != sha256_text(P2.AUDIT_PROMPT):
                raise ValueError(f"{arm} audit: pin or prompt hash is not the registration")
        f_rows = field_reader_rows(rt, _completions(loaded["image"]))
        l_rows = lenient_rows(rt, _completions(loaded["image"]))
        plain, said = _completions(loaded["image"]), _completions(loaded[R.ABSTAIN_CONDITION])
        merged = {t.task_id: {**plain[t.task_id], **said[t.task_id]} for t in rt}
        a_rows = field_reader_rows(rt, merged)
        al_rows = lenient_rows(rt, merged)
        w_rows = field_reader_rows(tasks[:R.CONTROL_N], _completions(loaded["wrong_page"]))
        blank = _completions(loaded["blank"])["blank"]
        b_rows = field_reader_rows(tasks[:R.CONTROL_N], {t.task_id: blank for t in tasks[:R.CONTROL_N]})
        audit = audit_rows_by_arm(loaded["audit"], tasks[:R.AUDIT_N], [arm])[arm]
        d_rows = audit["rows"]
        arms[f"{arm}:fields"] = arm_summary(f_rows, B, seed)
        arms[f"{arm}:wrong_page_first{R.CONTROL_N}"] = arm_summary(w_rows, B, seed)
        arms[f"{arm}:blank_first{R.CONTROL_N}"] = arm_summary(b_rows, B, seed)
        arms[f"{arm}:direct_audit"] = arm_summary(d_rows, B, seed)
        arms[f"{arm}:fields_lenient"] = arm_summary(l_rows, B, seed)
        arms[f"{arm}:fields_abstain"] = arm_summary(a_rows, B, seed)
        arms[f"{arm}:fields_abstain_lenient"] = arm_summary(al_rows, B, seed)
        link[f"{arm}:abstain"] = page_link(a_rows)
        link[arm] = page_link(f_rows)
        link[f"{arm}:lenient"] = page_link(l_rows)
        sensitivity[arm] = {
            "ocr_minus_fields_lenient": contrast(ocr_r, l_rows, B, seed)["exact_instance_multiset"],
            "pass_minus_fields_lenient": contrast(pass_r, l_rows, B, seed)["exact_instance_multiset"]}
        accounting[arm] = {"status": "measured", **{c: v for c, v in info.items()},
                           "direct_audit": audit["accounting"]}
        records[arm] = {c: {"file": os.path.relpath(paths[c], results_dir), "sha256": sha256_file(paths[c])}
                        for c in paths}
        ra = contrast(ocr_r, f_rows, B, seed)["exact_instance_multiset"]
        rb = contrast(pass_r, f_rows, B, seed)["exact_instance_multiset"]
        rc = contrast(f_rows[:R.CONTROL_N], w_rows, B, seed)["field_match_filled"]
        descriptive[arm] = {
            "fields_minus_direct_audit": contrast(f_rows[:R.AUDIT_N], d_rows, B, seed)["exact_instance_multiset"],
            "direct_audit_minus_pass": contrast(d_rows, pass_r[:R.AUDIT_N], B, seed)["exact_instance_multiset"],
            "fields_minus_blank_first40": contrast(f_rows[:R.CONTROL_N], b_rows, B, seed)["field_match_filled"]}
        re_ = contrast(ocr_r, a_rows, B, seed)["exact_instance_multiset"]
        descriptive[arm]["abstain_minus_plain_fields"] = contrast(a_rows, f_rows, B, seed)
        sensitivity[arm]["ocr_minus_fields_abstain_lenient"] = \
            contrast(ocr_r, al_rows, B, seed)["exact_instance_multiset"]
        rf = descriptive[arm]["abstain_minus_plain_fields"]["exact_instance_multiset"]
        for name, row in (("RA", ra), ("RB", rb), ("RC", rc), ("RE", re_), ("RF", rf)):
            observed[f"{name}:{arm}"] = row
            raw_p[f"{name}:{arm}"] = row["sign_flip_p"]
    holm = holm_adjust(raw_p, R.HOLM_FAMILY)
    hypotheses: dict[str, Any] = {h: _verdict(observed[h], holm[h]) for h in R.HOLM_FAMILY}
    measured = [a for a in R.READER_ARMS if accounting[a]["status"] == "measured"]
    t1 = [a for a in measured
          if arms[f"{a}:fields"]["field_match_filled"]["value"] >= R.FIELD_MATCH_BAR
          and hypotheses[f"RA:{a}"]["supported"]]
    hypotheses["T1"] = {"supported": bool(t1) if measured else None, "readers": t1}
    hypotheses["T2"] = {"supported": all(link[a]["all_fields_correct"]["value"] < 0.5 for a in measured)
                        if measured else None,
                        "all_fields_correct": {a: link[a]["all_fields_correct"]["value"] for a in measured}}
    systems = ["ocr_template"] + measured
    key = {s: ("ocr_template" if s == "ocr_template" else f"{s}:fields") for s in systems}
    fm = [arms[key[s]]["field_match_all"]["value"] for s in systems]
    ex = [arms[key[s]]["exact_instance_multiset"]["value"] for s in systems]
    return {"study": "I9-IMG 2R", "status": "measured replay" if measured else "not run",
            "protocol": {"status": R.PROTOCOL_STATUS, "entry": R.REGISTRATION_ENTRY, "seed": P2.TEST_SEED,
                         "n": P2.TEST_N, "control_n": R.CONTROL_N, "audit_n": R.AUDIT_N,
                         "readers": R.READERS, "max_new_tokens": R.MAX_NEW_TOKENS, "abstain_suffix": R.ABSTAIN_SUFFIX,
                         "audit_max_new_tokens": R.AUDIT_MAX_NEW_TOKENS, "predictions": R.PREDICTIONS,
                         "holm_family": R.HOLM_FAMILY, "freeze_tag": P2.FREEZE_TAG},
            "data": {"tasks_sha256": sha256_file(p["tasks"]), "pages_manifest_sha256": sha256_file(p["pages"])},
            "arms": arms, "page_link": link, "hypotheses": hypotheses,
            "lenient_sensitivity": sensitivity, "descriptive_contrasts": descriptive,
            "rank_agreement": {"systems": systems, "field_match_all": fm, "exact_instance_multiset": ex,
                               "kendall_tau_a": kendall_tau(fm, ex), "note": "descriptive; systems are few"},
            "row_accounting": accounting, "records": records}


@click.group()
def cli() -> None:
    """I9-IMG 2R offline replay. No command here calls a model."""


@cli.command()
@click.option("--results", "results_dir", default="../results")
@click.option("--out", default=None)
@click.option("--check", default=None)
def study(results_dir: str, out: str | None, check: str | None) -> None:
    if check and not os.path.exists(check):
        raise click.ClickException(f"{check} is absent: I9-IMG 2R is NOT_RUN; no outcome is fabricated")
    try:
        result = json.loads(json.dumps(compute_study(results_dir), allow_nan=False))
    except (OSError, ValueError, json.JSONDecodeError) as exc:
        raise click.ClickException(f"I9-IMG 2R study refuses incomplete or absent evidence: {exc}") from exc
    if check:
        with open(check, encoding="utf-8") as f:
            want = json.load(f)
        diff = [k for k in sorted(set(want) | set(result)) if want.get(k) != result.get(k)]
        if diff:
            raise click.ClickException(f"{check} differs on: {', '.join(diff)}")
        click.echo(f"ok: {check} matches the admitted records")
    elif out:
        with open(out, "w", encoding="utf-8") as f:
            json.dump(result, f, indent=2, sort_keys=True)
            f.write("\n")
        click.echo(f"wrote {out}")
    else:
        click.echo(json.dumps(result["hypotheses"], indent=2, sort_keys=True))


if __name__ == "__main__":
    cli()
