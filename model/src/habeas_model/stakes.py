"""Stakes for the employer's I-9 reviewer, per 100 forms (docs/STAKES.md).

The dollar inputs are owner-supplied constants copied from the issue text,
with their stated sources and access dates.  Reviewer minutes and false-flag
action probabilities are assumptions, not measurements.  Golden and seed-1009
results are descriptive because both sets are already development/spent data.
They are descriptive post hoc arithmetic over existing committed artifacts,
not a strongest-ordering pre-registered measurement.
"""
from __future__ import annotations

import hashlib
import json
import random
import re
from collections import defaultdict
from pathlib import Path

import click
from habeas_forge.contamination import structural_signature
from habeas_forge.schema import Severity
from habeas_forge.verify import _SEV, verify

from . import baselines, corrected_analysis

ROOT = Path(__file__).resolve().parents[3]

SOURCES = {
    "paperwork": {"lo": 288, "hi": 2861, "unit": "per individual",
                  "law": "8 U.S.C. 1324a(e)(5)", "table": "28 CFR 85.5",
                  "url": "https://www.law.cornell.edu/cfr/text/28/85.5",
                  "applies": "assessed after 2025-07-03", "accessed": "2026-12-09"},
    "documentary": {"lo": 236, "hi": 2364, "unit": "per individual",
                    "law": "8 U.S.C. 1324b(g)(2)(B)(iv)", "table": "28 CFR 85.5",
                    "url": "https://www.law.cornell.edu/cfr/text/28/85.5",
                    "applies": "assessed after 2025-07-03", "accessed": "2026-12-09"},
    "wage": {"usd_per_hour": 36.51, "what": "median, human resources specialists, May 2025",
             "url": "https://www.bls.gov/ooh/business-and-financial/human-resources-specialists.htm",
             "accessed": "2026-12-09"},
}
ASSUMED = {
    "minutes_per_reviewed_form": [5, 15, 30],
    "p_act_on_false_flag": [0.1, 0.5, 1.0],
    "p_inspection": 1.0,
    "human_catches_all_on_read_forms": True,
    "high_severity_types_only": "assumed until independent practitioner classification exists",
}
BOOTSTRAP = 2000
BOOTSTRAP_SEED = 0


def outcomes(rows: list[dict]) -> dict[str, int]:
    """Outcome counts for strict ``score_predictions`` rows."""
    out = dict(missed_forms=0, partly_missed_forms=0, false_flag_forms=0,
               flagged_forms=0, unparsed_forms=0)
    for r in rows:
        flag_task = r["total"] > 0
        if not r["parsed"]:
            out["unparsed_forms"] += 1
            out["missed_forms"] += int(flag_task)
            continue
        right = r["verdict_correct"] == 1
        if flag_task and not right:
            out["missed_forms"] += 1
        elif flag_task and r["caught"] < r["total"]:
            out["partly_missed_forms"] += 1
        if not flag_task and not right:
            out["false_flag_forms"] += 1
        out["flagged_forms"] += int((flag_task and right) or (not flag_task and not right))
    return out


def cost_per_100(o: dict, n: int, m: float, q: float, reviewer: str) -> dict:
    """Cost components per 100 forms under one sweep setting."""
    w, p = SOURCES["wage"]["usd_per_hour"], SOURCES["paperwork"]
    missed = o["missed_forms"] + (o["partly_missed_forms"] if reviewer == "R1" else 0)
    k = 100 / n
    review = o["flagged_forms"] * m / 60 * w * k
    documentary = o["false_flag_forms"] * q
    return {
        "review_usd": round(review, 2),
        "reviewer_hours": round(o["flagged_forms"] * m / 60 * k, 2),
        "penalty_usd": [round(missed * p["lo"] * k, 2), round(missed * p["hi"] * k, 2)],
        "documentary_usd": [round(documentary * SOURCES["documentary"]["lo"] * k, 2),
                            round(documentary * SOURCES["documentary"]["hi"] * k, 2)],
        "total_low_usd": round(review + missed * p["lo"] * k
                               + documentary * SOURCES["documentary"]["lo"] * k, 2),
        "total_high_usd": round(review + missed * p["hi"] * k
                                + documentary * SOURCES["documentary"]["hi"] * k, 2),
    }


def floor_cost_per_100(n: int, m: float) -> dict:
    """The review-every-form floor, computed directly as the protocol requires."""
    w = SOURCES["wage"]["usd_per_hour"]
    return {
        "review_usd": round(100 * m / 60 * w, 2),
        "reviewer_hours": round(100 * m / 60, 2),
        "penalty_usd": [0.0, 0.0],
        "documentary_usd": [0.0, 0.0],
        "total_low_usd": round(100 * m / 60 * w, 2),
        "total_high_usd": round(100 * m / 60 * w, 2),
    }


def _delta(arm_cost: dict, floor_cost: dict) -> dict:
    return {
        "low_usd": round(arm_cost["total_low_usd"] - floor_cost["total_low_usd"], 2),
        "high_usd": round(arm_cost["total_high_usd"] - floor_cost["total_high_usd"], 2),
    }


def _high_flags(rows: list[dict], tasks) -> list[int]:
    """Conservative high-severity form indicator aligned with strict rows."""
    flags = []
    for _row, task in zip(rows, tasks, strict=False):
        flags.append(int(any(v.severity == Severity.HIGH for v in task.expected.violations)))
    return flags


HIGH_TYPE_NAMES = sorted(t.value for t, sev in _SEV.items() if sev == Severity.HIGH)


def high_outcomes(rows: list[dict], tasks: list, high_types: set[str] | None = None) -> dict[str, int]:
    """Upper-bound high-severity paperwork exposure counts.

    The verifier's fixed type-to-severity map supplies the assumed substantive
    subset. A high-type form left unopened is a miss. Under R1, a partial row
    on such a form is conservatively counted as high exposure whenever any
    violation was missed, because scorer rows do not allocate partial weight
    across instances; this can only overstate high-severity exposure.
    """
    high_types = high_types or set(HIGH_TYPE_NAMES)
    out = dict(missed_forms=0, partly_missed_forms=0, exposed_high_type_forms=0)
    for row, task in zip(rows, tasks, strict=False):
        expected_high = {v.type.value for v in task.expected.violations if v.type.value in high_types}
        if not expected_high:
            continue
        out["exposed_high_type_forms"] += 1
        if not row["parsed"] or (row["total"] > 0 and row["verdict_correct"] == 0):
            out["missed_forms"] += 1
            continue
        predicted = set(row.get("pred_types") or row.get("predicted") or [])
        if row["total"] > 0 and (row["caught"] < row["total"] or expected_high - predicted):
            out["partly_missed_forms"] += 1
    return out


def _paperwork_exposure(counts: dict, n_rows: int) -> dict:
    k = 100 / n_rows
    p = SOURCES["paperwork"]
    return {
        reviewer: [round((counts["missed_forms"] + (counts["partly_missed_forms"] if reviewer == "R1" else 0)) * p["lo"] * k, 2),
                   round((counts["missed_forms"] + (counts["partly_missed_forms"] if reviewer == "R1" else 0)) * p["hi"] * k, 2)]
        for reviewer in ("R1", "R2")
    }


def _units(rows: list[dict], unit_keys: list[str]) -> dict[str, list[dict]]:
    grouped: dict[str, list[dict]] = defaultdict(list)
    for row, unit in zip(rows, unit_keys, strict=False):
        grouped[unit].append(row)
    return dict(sorted(grouped.items()))


def _sample_counts(groups: list[list[dict]], rng: random.Random) -> tuple[dict, int]:
    """Resample whole units and return outcome counts plus the sampled form count.

    The denominator is deliberately part of the replicate: cluster sizes are
    not uniform, so a bootstrap resample of templates generally contains a
    different number of forms from the original corpus.
    """
    merged = []
    for group in (groups[rng.randrange(len(groups))] for _ in range(len(groups))):
        merged.extend(group)
    return outcomes(merged), len(merged)


def _percentile(xs: list[float], p: float) -> float:
    xs = sorted(xs)
    if not xs:
        raise ValueError("empty bootstrap distribution")
    i = min(len(xs) - 1, max(0, int(round((p / 100) * (len(xs) - 1)))))
    return xs[i]


def _bootstrap_deltas(groups: list[list[dict]], B: int = BOOTSTRAP) -> dict:
    """Percentile bootstrap of arm-minus-floor low-cost differences.

    The distribution is indexed by reviewer model and minutes; q does not
    affect the low end when false-positive counts are zero, but is included in
    the stored point estimates. Resampling is by the supplied groups, and every
    per-100-form replicate denominator is recomputed from the rows in that
    resample rather than fixed at the original corpus size.
    """
    rng = random.Random(BOOTSTRAP_SEED)
    w = SOURCES["wage"]["usd_per_hour"]
    plo = SOURCES["paperwork"]["lo"]
    out = {r: {str(m): [] for m in ASSUMED["minutes_per_reviewed_form"]} for r in ("R1", "R2")}
    for _ in range(B):
        o, n_sampled = _sample_counts(groups, rng)
        k = 100 / n_sampled
        for m in ASSUMED["minutes_per_reviewed_form"]:
            floor = 100 * m / 60 * w
            flagged = o["flagged_forms"] * m / 60 * w * k
            for reviewer in ("R1", "R2"):
                missed = o["missed_forms"] + (o["partly_missed_forms"] if reviewer == "R1" else 0)
                # Low-cost case includes the lowest documentary exposure at q=0.1.
                doc = o["false_flag_forms"] * min(ASSUMED["p_act_on_false_flag"]) * SOURCES["documentary"]["lo"] * k
                out[reviewer][str(m)].append(flagged + missed * plo * k + doc - floor)
    return {
        reviewer: {
            str(m): [round(_percentile(vals, 2.5), 2), round(_percentile(vals, 97.5), 2)]
            for m, vals in settings.items()
        }
        for reviewer, settings in out.items()
    }


def _arm_block(rows: list[dict], unit_keys: list[str], tasks: list, n_rows: int, B: int) -> dict:
    counts = outcomes(rows)
    high_counts = high_outcomes(rows, tasks)
    groups = list(_units(rows, unit_keys).values())
    costs = {}
    deltas = {}
    for reviewer in ("R1", "R2"):
        costs[reviewer] = {}
        deltas[reviewer] = {}
        for m in ASSUMED["minutes_per_reviewed_form"]:
            fc = floor_cost_per_100(n_rows, m)
            costs[reviewer][str(m)] = {}
            deltas[reviewer][str(m)] = {}
            for q in ASSUMED["p_act_on_false_flag"]:
                c = cost_per_100(counts, n_rows, m, q, reviewer)
                costs[reviewer][str(m)][str(q)] = c
                deltas[reviewer][str(m)][str(q)] = _delta(c, fc)
    boot = _bootstrap_deltas(groups, B) if B else {}
    return {
        "n_forms": n_rows,
        "counts": counts,
        "costs_per_100": costs,
        "minus_always_flag_per_100": deltas,
        "minus_always_flag_low_bootstrap_ci95": boot,
        "paperwork_exposure": {
            "all_types_substantive": {
                "label": "upper-bound paperwork exposure; technical failures may be curable",
                "counts": counts,
                "penalty_usd_per_100": _paperwork_exposure(counts, n_rows),
            },
            "high_severity_types_only": {
                "label": "assumed substantive subset, conservative for partial misses",
                "classification": {t: "HIGH" for t in HIGH_TYPE_NAMES},
                "counts": high_counts,
                "penalty_usd_per_100": _paperwork_exposure(high_counts, n_rows),
                "assumption": ASSUMED["high_severity_types_only"],
            },
        },
    }


def _floor_block(n_rows: int) -> dict:
    costs = {}
    for m in ASSUMED["minutes_per_reviewed_form"]:
        costs[str(m)] = floor_cost_per_100(n_rows, m)
    return {
        "n_forms": n_rows,
        "counts": {"missed_forms": 0, "partly_missed_forms": 0, "false_flag_forms": 0,
                   "flagged_forms": n_rows, "unparsed_forms": 0},
        "costs_per_100": costs,
        "assumption": "a human reviewer catches every violation on every form read; this flatters the floor",
    }


def _golden_rows(root: Path) -> tuple[dict, dict, list]:
    golden_path = root / "forge" / "data" / "golden.jsonl"
    train_path = root / "forge" / "data" / "train.jsonl"
    golden0 = baselines._load(str(golden_path))
    golden = [t.model_copy(update={"expected": verify(t.form)}) for t in golden0]
    train = baselines._load(str(train_path))
    rows_by_arm = {}
    units_by_arm = {}
    templates = [structural_signature(t.form) for t in golden]
    for name, arm in baselines.make_arms(train).items():
        keep = {}
        baselines.evaluate_arm(arm, golden, keep=keep)
        preds = [arm(t) for t in golden]
        rows = [dict(r, pred_types=None if p is None else sorted(v.type.value for v in p.violations))
                for r, p in zip(keep["strict"], preds, strict=False)]
        rows_by_arm[name] = rows
        units_by_arm[name] = templates
    return rows_by_arm, units_by_arm, golden


def _i9_rows() -> tuple[dict, dict, dict]:
    raw_tasks = corrected_analysis._load_tasks()
    tasks = [corrected_analysis._corrected_task(t) for t in raw_tasks]
    rows, _, _ = corrected_analysis._readers(raw_tasks)
    rows_by_arm = {}
    units_by_arm = {}
    for arm, arm_rows in rows.items():
        strict_rows = [dict(r["strict"], predicted=r.get("predicted"), task_id=r.get("task_id")) for r in arm_rows]
        rows_by_arm[arm] = strict_rows
        units_by_arm[arm] = [r["task_id"] for r in arm_rows]
    tasks_by_arm = {arm: tasks[:len(arm_rows)] for arm, arm_rows in rows_by_arm.items()}
    return rows_by_arm, units_by_arm, tasks_by_arm


def _sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def _file_provenance(root: Path, rel: str) -> dict:
    path = root / rel
    return {"path": rel, "sha256": _sha256(path), "bytes": path.stat().st_size}


def input_provenance(root: Path = ROOT) -> dict:
    """Hash-bind every task/reader input replayed by the stakes computation.

    The golden and train files are generated, gitignored development inputs;
    their committed manifest hashes are the external binding and the actual
    hashes are recomputed here.  The I9-IMG task and reader records are
    committed frozen inputs.  No outcome bytes are embedded in this mapping.
    """
    from . import i9_image as I
    from . import i9_protocol as P

    manifest = json.loads((root / "results" / "data-manifest.json").read_text())
    tag = I.tag_of(P.TEST_SEED, P.TEST_N)
    rels = {
        "golden_tasks": "forge/data/golden.jsonl",
        "train_tasks": "forge/data/train.jsonl",
        "i9_tasks": f"results/i9-image/{tag}.tasks.jsonl",
        "i9_ocr_template_records": f"results/i9-image/{tag}.ocr-template.jsonl",
        "i9_vlm_records": f"results/i9-image/{tag}.smolvlm500m.jsonl",
        "i9_blank_vlm_record": "results/i9-image/blank.smolvlm500m.jsonl",
        "i9_page_manifest": f"results/i9-image/{tag}.pages.json",
        "i9_corrected_arm_roster": "results/i9-image-corrected-analysis.json",
    }
    files = {name: _file_provenance(root, rel) for name, rel in sorted(rels.items())}
    files["golden_tasks"]["manifest_sha256"] = manifest["files"]["golden.jsonl"]["sha256"]
    files["train_tasks"]["manifest_sha256"] = manifest["files"]["train.jsonl"]["sha256"]
    files["golden_tasks"]["manifest_match"] = files["golden_tasks"]["sha256"] == files["golden_tasks"]["manifest_sha256"]
    files["train_tasks"]["manifest_match"] = files["train_tasks"]["sha256"] == files["train_tasks"]["manifest_sha256"]
    return files


def compute(root: Path = ROOT, B: int = BOOTSTRAP) -> dict:
    golden_rows, golden_units, golden_tasks = _golden_rows(root)
    i9_rows, i9_units, i9_tasks = _i9_rows()
    roster = json.loads((root / "results" / "i9-image-corrected-analysis.json").read_text())
    if set(i9_rows) != set(roster["corrected_arms"]):
        raise ValueError("stakes arms differ from the corrected-analysis arm roster")
    golden = {}
    for arm, rows in sorted(golden_rows.items()):
        golden[arm] = _arm_block(rows, golden_units[arm], golden_tasks, len(rows), B)
    # The floor is defined directly.  Passing the sentinel FLAG-without-items
    # prediction through outcome counting would falsely price it as missing
    # every violation and false-flagging every pass form.
    n_golden = len(golden_rows["always_flag"])
    golden["always_flag"] = {
        **_floor_block(n_golden),
        "minus_always_flag_per_100": {
            reviewer: {str(m): {str(q): {"low_usd": 0.0, "high_usd": 0.0}
                                for q in ASSUMED["p_act_on_false_flag"]}
                       for m in ASSUMED["minutes_per_reviewed_form"]}
            for reviewer in ("R1", "R2")
        },
        "minus_always_flag_low_bootstrap_ci95": {
            reviewer: {str(m): [0.0, 0.0] for m in ASSUMED["minutes_per_reviewed_form"]}
            for reviewer in ("R1", "R2")
        },
    }
    i9 = {}
    for arm, rows in sorted(i9_rows.items()):
        i9[arm] = _arm_block(rows, i9_units[arm], i9_tasks[arm], len(rows), B)
    i9["pass_always_vlm_pages"]["note"] = "constant PASS on the 40 pages the model read; not the review-every-form floor"

    wage = SOURCES["wage"]["usd_per_hour"]
    plo = SOURCES["paperwork"]["lo"]
    breakeven = {str(m): round(plo / (m / 60 * wage), 2)
                 for m in ASSUMED["minutes_per_reviewed_form"]}

    def bd(block, arm, reviewer, m=15):
        return block[arm]["minus_always_flag_low_bootstrap_ci95"][reviewer][str(m)]

    hypotheses = {
        "S1": {
            "statement": "ocr_template costs less than always_flag on I9-IMG under R2 at m=15",
            "arm": "ocr_template", "set": "i9_image_seed1009", "reviewer": "R2",
            "difference_ci95_low_usd_per_100": bd(i9, "ocr_template", "R2"),
            "decision": "supported" if bd(i9, "ocr_template", "R2")[1] < 0 else "not supported",
        },
        "S2": {
            "statement": "vlm costs more than always_flag on I9-IMG under R2 at m=15",
            "arm": "vlm", "set": "i9_image_seed1009", "reviewer": "R2",
            "difference_ci95_low_usd_per_100": bd(i9, "vlm", "R2"),
            "decision": "supported" if bd(i9, "vlm", "R2")[0] > 0 else "not supported",
        },
        "S3": {
            "statement": "train_template_lookup costs more than always_flag on golden under R1 at m=15",
            "arm": "train_template_lookup", "set": "golden", "reviewer": "R1",
            "difference_ci95_low_usd_per_100": bd(golden, "train_template_lookup", "R1"),
            "decision": "supported" if bd(golden, "train_template_lookup", "R1")[0] > 0 else "not supported",
        },
    }
    return json.loads(json.dumps({
        "sources": SOURCES,
        "assumed": ASSUMED,
        "golden": golden,
        "i9_image_seed1009": i9,
        "break_even_unreviewed_forms_per_missed_form": breakeven,
        "hypotheses": hypotheses,
        "scope": {
            "golden": "descriptive development-set stakes, not held out",
            "i9_image_seed1009": "descriptive spent-seed stakes, not held out",
            "unit": "one form is one individual; penalties are never counted per violation",
            "ordering_limitation": "descriptive post hoc arithmetic over existing committed artifacts; the original implementation and outcome bytes arrived together, and later original-branch commits changed outcome-affecting details after outcome bytes existed, so this is not a strongest-ordering pre-registered measurement",
        },
        "provenance": {
            # The exact runtime patch version is environment metadata, not
            # measurement content.  Recording it here would make the artifact
            # impossible to reproduce byte-for-byte across supported CPython
            # patch releases even when every scientific value is identical.
            "python_requires": ">=3.11",
            "bootstrap": {"B": B, "seed": BOOTSTRAP_SEED,
                          "unit": {"golden": "structural template", "i9_image_seed1009": "task"},
                          "denominator": "recomputed from the forms in each resampled replicate"},
            "inputs": "owner-supplied source constants from issue #14; no legal lane reopened",
            "input_files": input_provenance(root),
        },
    }))


def stakes_summary(r: dict) -> str:
    be = r["break_even_unreviewed_forms_per_missed_form"]["15"]
    p, d = r["sources"]["paperwork"], r["sources"]["documentary"]
    hs = r["hypotheses"]
    lines = [
        "- User: the employer's I-9 reviewer, who accepts, corrects or escalates each flag before sign-off.",
        "- Assumed review time is 15 minutes per form in the central sweep row; it is not measured.",
        f"- A missed form carries an upper-bound paperwork exposure of ${p['lo']:,} to ${p['hi']:,} per individual; a false flag acted on carries ${d['lo']:,} to ${d['hi']:,} per individual.",
        f"- Break-even at 15 minutes is {be:.2f} unreviewed forms per missed form at the lowest paperwork penalty.",
        f"- S1: {hs['S1']['decision']}; S2: {hs['S2']['decision']}; S3: {hs['S3']['decision']} (descriptive, not held out).",
        "- Ordering limitation: descriptive post hoc arithmetic over existing committed artifacts, not a strongest-ordering pre-registered measurement.",
        "- Issue #14 remains open: Part B practitioner review and legal validation are absent.",
    ]
    if no_arm_beats_reviewing_every_form(r):
        lines.append("- At the assumed review time of 15 minutes per form, no arm in this repository costs the reviewer less per 100 forms than reading every form, once a missed form is priced at the lowest paperwork penalty.")
    return "\n".join(lines)


def no_arm_beats_reviewing_every_form(r: dict) -> bool:
    """Negative README decision rule for this descriptive post hoc surface.

    The round91 lane restated the rule before regenerating outcome bytes in
    that lane, but the inherited repository history does not support a
    strongest-ordering pre-registration claim.  The sentence is emitted only
    when every measured non-ceiling arm has a
    nonnegative low-end point cost difference under reviewer model R2 at the
    central assumed sweep point (m = 15, q = 0.5).  `always_flag` is the
    comparator, while `oracle` and `truth_fields` are ceilings, so none can
    satisfy the sentence.
    """
    differences = []
    for set_name in ("golden", "i9_image_seed1009"):
        for arm, block in r[set_name].items():
            if arm in {"always_flag", "oracle", "truth_fields"}:
                continue
            differences.append(block["minus_always_flag_per_100"]["R2"]["15"]["0.5"]["low_usd"])
    return bool(differences) and all(x >= 0 for x in differences)


def _replace_block(text: str, name: str, block: str) -> str:
    begin, end = f"<!-- {name}:begin -->", f"<!-- {name}:end -->"
    if text.count(begin) != 1 or text.count(end) != 1:
        raise ValueError(f"need exactly one {name} marker pair")
    return re.sub(re.escape(begin) + r".*?" + re.escape(end),
                  begin + "\n" + block + "\n" + end, text, flags=re.DOTALL)


def marked_block(text: str, name: str) -> str:
    """Extract one generated block, refusing missing or ambiguous markers."""
    begin, end = f"<!-- {name}:begin -->", f"<!-- {name}:end -->"
    if text.count(begin) != 1 or text.count(end) != 1:
        raise ValueError(f"need exactly one {name} marker pair")
    m = re.search(re.escape(begin) + r"\n(.*?)\n" + re.escape(end), text, flags=re.DOTALL)
    if not m:
        raise ValueError(f"{name} block is not in canonical generated form")
    return m.group(1)


def generated_stakes_block_errors(result: dict, root: Path = ROOT) -> list[str]:
    """Return every desynchronized generated stakes block.

    This is a generated-context binding, not membership in the artifact: the
    exact block emitted by :func:`stakes_summary` must appear in both public
    generated surfaces.  A true value copied into the wrong context, or a
    decision word contradictory to the artifact, therefore fails validation.
    """
    expected = stakes_summary(result)
    errors = []
    for rel in ("README.md", "docs/STAKES.md"):
        path = root / rel
        try:
            actual = marked_block(path.read_text(), "stakes")
        except ValueError as exc:
            errors.append(f"{rel}: {exc}")
            continue
        if actual != expected:
            errors.append(f"{rel}: stakes block differs from regenerated generated context")
    return errors


def write_docs(result: dict, root: Path = ROOT) -> None:
    readme = root / "README.md"
    text = readme.read_text()
    readme.write_text(_replace_block(text, "stakes", stakes_summary(result)))
    stakes_doc = root / "docs" / "STAKES.md"
    if stakes_doc.exists():
        s = stakes_doc.read_text()
        stakes_doc.write_text(_replace_block(s, "stakes", stakes_summary(result)))


def _write(path: str, obj: dict) -> None:
    with open(path, "w") as f:
        json.dump(obj, f, indent=2, sort_keys=True)
        f.write("\n")


@click.group()
def cli() -> None:
    pass


@cli.command()
@click.option("--out", default=None)
@click.option("--check", default=None)
@click.option("--write-readme", is_flag=True)
@click.option("--bootstrap", "B", default=BOOTSTRAP)
def run(out: str | None, check: str | None, write_readme: bool, B: int) -> None:
    result = compute(ROOT, B)
    if check:
        want = Path(check).read_text()
        got = json.dumps(result, indent=2, sort_keys=True) + "\n"
        if got != want:
            raise SystemExit(f"{check} differs from regenerated stakes artifact")
        errors = generated_stakes_block_errors(result, ROOT)
        if errors:
            raise SystemExit("generated stakes blocks differ from regenerated output: " + "; ".join(errors))
        click.echo(f"ok: {check} and generated stakes blocks are byte-identical")
        return
    if write_readme:
        write_docs(result, ROOT)
    if out:
        _write(out, result)
        click.echo(f"wrote {out}")
    else:
        click.echo(json.dumps(result["hypotheses"], indent=2, sort_keys=True))


if __name__ == "__main__":
    cli()
