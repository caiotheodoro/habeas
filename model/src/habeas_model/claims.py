"""The README claims table, generated from results/*.json.

Until 2026-12-02 the table was typed, and the test only asked that each of
its numbers occur somewhere under results/. Changing 0.828 to another value
that happened to occur in some file passed. Now every measured row is built
from a named key, the README block is compared byte for byte, and a
three-decimal figure anywhere else in the README must be one this table
prints (model/tests/test_claims.py). The byte gate covers marked blocks and
selected prose figures; it does not prove semantic correctness of unmarked
surrounding prose.

    python -m habeas_model.claims            # print the block
    python -m habeas_model.claims --check    # compare README.md with it
"""

from __future__ import annotations

import json
import re
from pathlib import Path

import click

ROOT = Path(__file__).resolve().parents[3]
RECALL = "severity_weighted_recall"
FLOORS = "results/floors-golden-seed777.json"
MANIFEST = "results/data-manifest.json"
CONTAM = "results/contamination-seed7-vs-777.json"
ROBUST = "results/robustness-study.json"
DOMAIN = "results/domain-image-study.json"
FUNSD_KV = "results/funsd-kv-study.json"

I9_IMG = "results/i9-image-study.json"
I9_CORRECTED = "results/i9-image-corrected-analysis.json"
R0_CORRECTED = "results/r0-instance-corrected-analysis.json"

# Re-exported for the claims tests; the row builder lives outside this module
# so this file can remain below the module-size cap as rows are added.
try:
    from .claims_related import PRIOR_OVERLAP
    from .claims_stakes import STAKES
except ImportError:  # pragma: no cover - only for partially applied branches
    PRIOR_OVERLAP = "results/prior-benchmark-overlap.json"
    STAKES = "results/stakes.json"

# Rows with no measurement behind them. They are text, and they say so.
UNMEASURED = (
    ("The fine-tuned model outperforms frontier models",
     "**not run** — no comparator row exists", "`docs/BENCHMARK.md`"),
    ("The fine-tuned model's published row",
     "**not reproducible** from this tree; below the lookup floor on recall; "
     "not comparable to any arm above", "`docs/BENCHMARK.md`"),
    ("A language or vision model reads a Form I-9 page and finds its violations",
     "**not tested** — the vision-language row above reads fields on FUNSD scans; "
     "no model has read an I-9 page, and the only image-channel I-9 arm is an OCR "
     "engine feeding the repo's own `verify()`", "—"),
    ("The oracle agrees with an employment lawyer, or with real Form I-9 packets",
     "**not tested** — every label is `verify()`; the second checker has the same "
     "author", "`CONTRACTS.md`"),
    ("RLVR improves on SFT", "**not run** — blocked", "`docs/HANDOFF.md`"),
)


def _load(root: Path, rel: str) -> dict:
    return json.loads((root / rel).read_text())


def _f(x: float) -> str:
    return f"{x:.3f}"


def rows(root: Path = ROOT) -> list[tuple[str, str, str]]:
    fl, man, con, rob = (_load(root, p) for p in (FLOORS, MANIFEST, CONTAM, ROBUST))
    files, sv = man["files"], con["structural_vs_train"]
    h = fl["leakage_harness"]
    hs, ha = h["sets"], h["arms"]

    def harness(arm, s):
        return ha[arm][s]["strict"][RECALL]

    regex = fl["arms"]["prompt_text_to_oracle"]["strict"]
    lookup = fl["arms"]["train_template_lookup"]["strict"]
    out = [
        (f"The golden set (seed 777) regenerates byte-for-byte: "
         f"{files['golden.jsonl']['n_tasks']} tasks, {files['golden.jsonl']['n_flag']} FLAG",
         "measured", f"`{MANIFEST}`"),
        (f"The seed-7 pool of {files['pilot-seed7-n2000.jsonl']['n_tasks']} splits into "
         f"{files['train.jsonl']['n_tasks']} train and {files['val.jsonl']['n_tasks']} "
         "val tasks", "measured", f"`{MANIFEST}`"),
        (f"Exact-signature overlap between train and golden is "
         f"{con['exact_signature_overlap']}", "measured", f"`{CONTAM}`"),
        (f"Golden has {sv['eval_distinct_templates']} distinct structural templates; "
         f"{sv['eval_tasks_sharing_template_with_train']} of its {sv['n_eval']} tasks "
         "share one with train", "measured — the benchmark is not template-disjoint",
         f"`{CONTAM}`"),
        (f"Parsing the prompt text and calling the repo's own `verify()` scores recall "
         f"{_f(regex[RECALL])}, verdict accuracy {_f(regex['verdict_accuracy'])}",
         "measured — the benchmark is solvable without a model or the image",
         f"`{FLOORS}`"),
        (f"A lookup table over train templates, with no rules and no model, scores "
         f"recall {_f(lookup[RECALL])}", "measured", f"`{FLOORS}`"),
        (f"On golden, its {hs['G_disjoint']['n_tasks']} template-disjoint tasks, and all "
         f"{hs['G_M5']['n_tasks']} tasks under a label-preserving mutation, the same "
         f"regex arm scores recall "
         f"{_f(min(harness('prompt_text_to_oracle', s) for s in ('G0', 'G_disjoint', 'G_M5')))}",
         "measured, post hoc — no learned arm can beat it on the text channel",
         f"`{FLOORS}`"),
        (f"The lookup scores "
         f"{_f(max(harness('train_template_lookup', s) for s in ('G_disjoint', 'G_M5')))} "
         "on the template-disjoint and on the mutated set", "measured, post hoc",
         f"`{FLOORS}`"),
        (f"A token decision tree ({h['learner']['n_nodes']} nodes, fitted on "
         f"{files['train.jsonl']['n_tasks']} train tasks) scores "
         f"{_f(min(harness('token_tree', 'G0'), harness('token_tree', 'G_disjoint')))} on "
         f"golden and on the template-disjoint set, and {_f(harness('token_tree', 'G_M5'))} "
         "on the mutated set",
         "measured, post hoc — it memorises the generator's literals; a "
         "template-disjoint split does not catch that", f"`{FLOORS}`"),
        (f"An arm that never emits a parseable answer scores recall "
         f"{_f(fl['arms']['never_parses']['strict'][RECALL])}",
         "measured — it scored 1.000 before the scorer fix recorded in "
         "`docs/DECISIONS.md`", f"`{FLOORS}`"),
    ]

    pairs = rob["seed_pairs"]
    acr = rob["across_seed_pairs"]
    n_new = len(pairs) - 1
    tm = acr["token_tree/G_M5"]
    out.append((
        f"Over {len(pairs)} pool/eval seed pairs ({n_new} of them generated without "
        f"rendering), the tree scores {_f(tm['min'])} to {_f(tm['max'])} on the mutated "
        f"set (mean {_f(tm['mean'])}, sd {_f(tm['sd'])}), the lookup "
        f"{_f(acr['train_template_lookup/G0']['min'])} to "
        f"{_f(acr['train_template_lookup/G0']['max'])} on the unmutated set, and the "
        f"regex arm {_f(acr['prompt_text_to_oracle/G_M5']['min'])} on every set",
        "measured, post hoc — six seed pairs of one generator, not six benchmarks",
        f"`{ROBUST}`"))
    seen = acr["token_tree_seen/G_M5"]
    out.append((
        f"The tree's fall depends on the mutation being unseen: fitted on mutated train "
        f"tasks it scores at least {_f(seen['min'])} on the mutated set on every pair",
        "measured, post hoc — the mutation is one hand-written rewrite, not a "
        "held-out distribution", f"`{ROBUST}`"))
    abl = pairs["7/777"]["mutation_ablation_token_tree"]
    pc = pairs["7/777"]["per_class"]["token_tree"]["G_M5"]
    kept = sum(1 for c in pc.values() if c["recall"] is not None and c["recall"] > 0)
    out.append((
        f"Changing only the generator's literal values leaves the tree at "
        f"{_f(abl['literals']['alone'][RECALL])}; changing only the document-type "
        f"synonyms leaves it at {_f(abl['synonyms']['alone'][RECALL])}; names and dates "
        f"alone leave it at {_f(min(abl['names']['alone'][RECALL], abl['dates']['alone'][RECALL]))}. "
        f"Under the full mutation it has non-zero recall on {kept} of {len(pc)} classes",
        "measured, post hoc", f"`{ROBUST}`"))
    c0 = acr["control/G0 (pairs x shuffle seeds)"]
    cmax = max(acr[k]["max"] for k in acr if k.startswith("control/"))
    out.append((
        f"The shuffled-label control, over {len(pairs['7/777']['control_shuffle_seeds_G0']['seeds'])} "
        f"shuffle seeds and {len(pairs)} seed pairs, scores at most {_f(c0['max'])} on "
        f"the unmutated set and at most {_f(cmax)} on any set",
        "measured, post hoc", f"`{ROBUST}`"))
    fs = rob["format_suite"]["arms"]
    names = [n for n in fs["prompt_text_to_oracle"] if n != "unchanged"]
    broken = [n for n in names if fs["prompt_text_to_oracle"][n][RECALL] == 0.0]
    out.append((
        f"The regex arm is tied to one prompt format: under {len(broken)} of "
        f"{len(names)} label-preserving prompt rewrites it parses nothing and scores "
        f"{_f(max(fs['prompt_text_to_oracle'][n][RECALL] for n in broken) if broken else 0.0)}; "
        f"a parser written after seeing the rewrites scores "
        f"{_f(min(fs['tolerant_parser'][n][RECALL] for n in names))} on all of them",
        "measured, post hoc — the ceiling is a property of the text channel plus a "
        "parser, not of that regex", f"`{ROBUST}`"))
    om = rob.get("open_model")
    if om:
        s = om["arms"]["open_model"]["strict"]
        lo, hi = om["arms"]["open_model"]["ci95_strict"]["by_template"][RECALL]
        lk = om["arms"]["train_template_lookup"]["strict"][RECALL]
        out.append((
            f"A zero-shot open model ({om['model']['model_file']}, text channel, "
            f"temperature 0) on the first {om['tasks']['n']} golden tasks scores recall "
            f"{_f(s[RECALL])} [{_f(lo)}, {_f(hi)}], verdict accuracy "
            f"{_f(s['verdict_accuracy'])}, parse rate {_f(s['parse_rate'])}; the lookup "
            f"scores {_f(lk)} on the same tasks",
            "measured, post hoc — one small quantised model, one decoding, "
            f"{om['tasks']['n']} tasks; not a frontier comparison and not the image "
            "channel", f"`{ROBUST}`"))
    else:
        out.append(("A zero-shot open model on the text channel",
                    "**not run** to completion — no row is reported",
                    "`docs/DECISIONS.md`"))
    from .claims_related import prior_overlap_rows
    from .claims_stakes import stakes_rows
    return (out + domain_rows(root) + funsd_rows(root) + i9_rows(root) +
            corrected_rows(root) + prior_overlap_rows(root) + stakes_rows(root) +
            unmeasured(root))


def corrected_rows(root: Path = ROOT) -> list[tuple[str, str, str]]:
    """Round-13 additive corrected analysis rows. Empty when the additive
    artifact has not been generated."""
    if not (root / I9_CORRECTED).exists():
        return []
    r = _load(root, I9_CORRECTED)
    dup = r["legacy_coarse_scoring_exposure"]
    miss = r["missing_expiration_correction"]
    a = r["corrected_arms"]
    def exact(arm):
        e = a[arm]["exact_instance_multiset"]
        return (f"{e['value']:.3f} [{e['exact_binomial_ci95'][0]:.3f}, "
                f"{e['exact_binomial_ci95'][1]:.3f}]")
    status = ("measured, post hoc additive correction — committed raw records unchanged; "
              "missing-expiration fail-closed is a conservative synthetic-benchmark convention, "
              "not validated legal correctness; synthetic tasks only, no practitioner or legal validation")
    rows = [
        (f"On the committed held-out I9-IMG tasks, {dup['n_tasks_with_duplicate_type_severity_instances']} "
         f"of {dup['n_tasks']} carry duplicate `(type,severity)` oracle instances; on each, reporting one "
         "of the two causes is exact under the legacy coarse set and not exact under the corrected "
         "instance multiset", status, f"`{I9_CORRECTED}`"),
        (f"Under fail-closed missing-expiration semantics, "
         f"{miss['n_tasks_with_valid_list_ab_document_missing_expiration']} of {dup['n_tasks']} committed "
         f"tasks have a valid List A/B document with no expiration; the correction changes "
         f"{miss['n_tasks_whose_verdict_changes']} of {dup['n_tasks']} verdicts, "
         f"{miss['n_tasks_whose_type_set_changes']} of {dup['n_tasks']} violation type sets, and "
         f"{miss['n_tasks_whose_instance_multiset_or_verdict_changes']} of {dup['n_tasks']} "
         f"instance-multiset oracle labels or verdicts; "
         f"the corrected SmolVLM exact instance-multiset rate is {exact('vlm')}, and the corrected "
         f"template-OCR rate is {exact('ocr_template')}", status, f"`{I9_CORRECTED}`"),
        (f"The committed I9-IMG contrast family is reported with Holm multiplicity correction over "
         f"{r['multiplicity']['n_tests']} contrast/metric tests, preserving task as the statistical unit",
         "measured, post hoc — the correction is additive and does not change the registered prediction outcomes",
         f"`{I9_CORRECTED}`"),
    ]
    scan = r.get("reader_strict_malformed_scan", {})
    if "corrective3_raw_evidence_delta" in r:
        raw_dates = scan["raw_optional_date_evidence"]
        deltas = r["corrective3_raw_evidence_delta"]["arms"]
        vd = deltas["vlm"]["strict"]
        wx = deltas["vlm_wrong_page"]["exact_instance_multiset"]
        rows.append((
            f"Raw committed I9-IMG reader evidence contains {raw_dates['n_malformed']} malformed "
            f"optional-date observations; strict-evidence replay makes "
            f"{scan['n_strict_unparsed_legacy_parsed']} reader field sets strict-unparsed/legacy-parsed, "
            f"moves SmolVLM parse rate from {vd['parse_rate']['before_corrective2_postsanitized_reader']:.3f} "
            f"to {vd['parse_rate']['after_corrective3_raw_evidence']:.3f} and severity-weighted recall from "
            f"{vd['severity_weighted_recall']['before_corrective2_postsanitized_reader']:.3f} to "
            f"{vd['severity_weighted_recall']['after_corrective3_raw_evidence']:.3f}, and moves wrong-page exact "
            f"instance-multiset from {wx['before_corrective2_postsanitized_reader']:.3f} to "
            f"{wx['after_corrective3_raw_evidence']:.3f}",
            "measured, post hoc additive correction — frozen raw reader records unchanged; lower corrected "
            "values are disclosed rather than treating malformed evidence as absence",
            f"`{I9_CORRECTED}`"))
    surface = r.get("underspecified_generic_row_surface", {"n_tasks": 0, "tasks": []})
    rows.append((
        f"Exactly {surface['n_tasks']} of {dup['n_tasks']} committed I9-IMG tasks are coverable entirely by "
        "generic no-cause remote-examination rows; those rows still count as coverage in recall but none is "
        "exact under cause-aware instance-multiset equality",
        "measured, post hoc — exactness now requires the exposed cause; coverage is explicitly lenient",
        f"`{I9_CORRECTED}`"))
    if (root / R0_CORRECTED).exists():
        z = _load(root, R0_CORRECTED)
        ze = z["legacy_coarse_scoring_exposure"]
        zt = z["text_channel_R0"]
        zi = z["image_only_R0_first400"]["ocr_parse_verify_legacy_oracle"]
        audit = z["duplicate_instance_audit_non_i9_files"]
        fixed_dup = sum(audit[k]["tasks_with_duplicate_type_severity_instances"]
                        for k in ("golden.jsonl", "train.jsonl", "val.jsonl"))
        rows.append((
            f"On randomized R0, {ze['n_tasks_with_duplicate_type_severity_instances']} of {ze['n_tasks']} "
            f"tasks carry duplicate `(type,severity)` oracle instances; changing only the scorer moves "
            f"flag-every-type recall from {zt['flag_every_type']['legacy_type_severity_coarse_recall']:.3f} "
            f"legacy coarse to {zt['flag_every_type']['strict_instance_multiset']['severity_weighted_recall']:.3f} "
            f"corrected, the randomized-tree row to {zt['token_tree_randomized_train']['strict_instance_multiset']['severity_weighted_recall']:.3f}, "
            f"and OCR on the first {z['image_only_R0_first400']['n_tasks']} pages to "
            f"{zi['strict_instance_multiset']['severity_weighted_recall']:.3f}; fixed-domain golden/train/val "
            f"have {fixed_dup} duplicate-exposed tasks",
            "measured, post hoc additive correction — same legacy oracle and deterministic arms, corrected scorer only; "
            "randomized-domain rows in the frozen study are legacy coarse",
            f"`{R0_CORRECTED}`"))
    return rows


I9_UNTESTED = "A language or vision model reads a Form I-9 page and finds its violations"


def unmeasured(root: Path = ROOT) -> list[tuple[str, str, str]]:
    """UNMEASURED, with the I-9 page row narrowed once I9-IMG has been run:
    what stays untested is the real form, not every page."""
    if not (root / I9_IMG).exists():
        return list(UNMEASURED)
    out = []
    for row in UNMEASURED:
        if row[0] == I9_UNTESTED:
            row = ("A language or vision model reads a real Form I-9 (the USCIS form, a "
                   "scan or a photograph of one) and finds its violations",
                   "**not tested** — the I-9-layout rows above are on a synthetic specimen "
                   "this repository drew, with its own labels; no real I-9 has been read "
                   "by anything here", "—")
        out.append(row)
    return out


def i9_rows(root: Path = ROOT) -> list[tuple[str, str, str]]:
    """Rows from I9-IMG: an I-9-layout page, no field dump, scored through
    `verify()` on the held-out seed (2026-12-04). Empty until it has run."""
    if not (root / I9_IMG).exists():
        return []
    r = _load(root, I9_IMG)
    pr, a, c = r["protocol"], r["arms"], r["contrasts"]
    model = pr["model"].split("/")[-1]

    def vc(m, nd=3):
        ci = m.get("exact_binomial_ci95", m["ci95"])
        return f"{m['value']:.{nd}f} [{ci[0]:.{nd}f}, {ci[1]:.{nd}f}]"

    def arm(k):
        x = a[k]
        return (f"legacy coarse exact type/severity set {vc(x['exact_set'])}, severity-weighted recall "
                f"{vc(x['severity_weighted_recall'])}, "
                f"{vc(x['false_positives_per_task'], 2)} false positives per page")

    d = c["vlm_minus_wrong_page"]
    filled, ex = d["field_match_filled"], d["exact_set"]
    o = c["ocr_minus_vlm"]["exact_set"]
    status = ("measured on held-out seed {seed}, generated once after the protocol was "
              "pushed — a synthetic I-9-layout specimen, not the USCIS form; labels are the committed "
              "pre-round-13 oracle output replayed as `verify_legacy_missing_expiration()`").format(seed=pr["seed"])
    out = [(
        f"On {pr['vlm_n']} I-9-layout pages (boxes and check boxes, no field dump), an open "
        f"vision-language model ({model}, CPU, greedy, zero-shot, one question per field) "
        f"whose answers are assembled into a form and handed to `verify()` scores {arm('vlm')}; "
        f"shown another task's page it scores {arm('vlm_wrong_page')}; shown a white page, "
        f"{arm('vlm_blank_page')}; PASS on every page scores legacy coarse exact type/severity set "
        f"{vc(a['pass_always_vlm_pages']['exact_set'])}. On filled boxes its field match is "
        f"{vc(a['vlm']['field_match_filled'])} with the task's page and "
        f"{vc(a['vlm_wrong_page']['field_match_filled'])} with another's (difference "
        f"{filled['diff']:+.3f} [{filled['ci95'][0]:+.3f}, {filled['ci95'][1]:+.3f}]); on empty "
        f"boxes {vc(a['vlm']['field_match_empty'])}; on check-box fields "
        f"{vc(a['vlm']['field_match_marks'])}. Legacy coarse exact-set difference, task's page minus "
        f"another's: {ex['diff']:+.3f} [{ex['ci95'][0]:+.3f}, {ex['ci95'][1]:+.3f}], sign-flip "
        f"p {ex['sign_flip_p']:.4f}",
        status + "; raw frozen-study rows use the legacy type/severity-set scorer; one small model, one prompt per field", f"`{I9_IMG}`"),
        (f"On all {pr['n']} pages of that seed an OCR engine placed by the page's own box "
         f"coordinates, with check boxes read by ink count, scores {arm('ocr_template')}; "
         f"on the model's {pr['vlm_n']} pages its legacy coarse exact-set rate exceeds the model's by "
         f"{o['diff']:+.3f} [{o['ci95'][0]:+.3f}, {o['ci95'][1]:+.3f}]. The printed field "
         f"values handed to the assembler with no reader score legacy coarse exact type/severity set "
         f"{a['truth_fields']['exact_set']['value']:.3f}",
         status + "; raw frozen-study rows use the legacy type/severity-set scorer; the OCR reader is told where every box is and the model is not, so "
         "the difference is not a like-for-like model comparison", f"`{I9_IMG}`")]
    p = r["predictions"]
    held = sum(x["held"] for x in p.values())
    out.append((f"{held} of the {len(p)} predictions written before seed {pr['seed']} was "
                f"generated held, {len(p) - held} did not",
                "measured — several predictions were of model failure, so this is not a "
                "positive model result; listed in `docs/BENCHMARK.md` §1f", f"`{I9_IMG}`"))
    return out


def domain_rows(root: Path = ROOT) -> list[tuple[str, str, str]]:
    """Rows from the 2026-12-03 study: labels, randomised domain, image only."""
    d = _load(root, DOMAIN)
    la, tc, im = d["label_audit"], d["text_channel"], d["image_only"]
    files = la["reverification_by_file"]
    before = la["before_this_change"]["golden.jsonl"]
    sc = la["second_checker"]
    a = tc["arms"]

    def rec(arm, s):
        return a[arm][s]["strict"][RECALL]

    out = [
        (f"After the reverification fix, {sum(f['on_non_authorized'] for f in files.values())} "
         f"of {sum(f['reverification_labels'] for f in files.values())} REVERIFICATION "
         f"labels in {len(files)} data files sit on a category other than `authorized`; "
         f"before it, {before['citizen']} of {sum(before.values())} golden labels sat on "
         "citizens", "measured — the earlier labels were wrong for the domain",
         f"`{DOMAIN}`"),
        (f"A second implementation of the rules disagrees with `verify()` on "
         f"{sc['generated']['n_forms_disagreeing']} of {sc['generated']['n_forms']} "
         f"generated forms and {sc['fuzz']['n_forms_disagreeing']} of "
         f"{sc['fuzz']['n_forms']} fuzzed forms",
         "measured — same author, same reading; a differential test, not an "
         "independent label source", f"`{DOMAIN}`"),
        (f"On the randomised value domain (R0, {tc['sets']['R0']['n_tasks']} tasks) "
         f"the lookup scores {_f(rec('train_template_lookup', 'R0'))}, a literal "
         f"substring heuristic that scores {_f(rec('literal_heuristic', 'golden'))} on "
         f"golden scores {_f(rec('literal_heuristic', 'R0'))}, a token tree fitted on "
         f"randomised train scores {_f(rec('token_tree_randomized_train', 'R0'))}, and "
         f"the regex arm still scores {_f(rec('prompt_text_to_oracle', 'R0'))}",
         "measured, post hoc, legacy coarse type/severity-set scorer and legacy oracle — "
         "randomising values removes the lookup and literal shortcuts; the prompt still "
         "prints the label, so no text-channel row is interpretable", f"`{DOMAIN}`"),
    ]
    if im:
        def ocr(s):
            x = im[s]["arms"]["ocr_parse_verify"]
            lo, hi = x["ci95_strict_by_template"][RECALL]
            return (f"{_f(x['strict'][RECALL])} [{_f(lo)}, {_f(hi)}] (parse "
                    f"{_f(x['strict']['parse_rate'])}, "
                    f"{x['strict']['false_positives_per_task']:.2f} false positives per task)")
        out.append((
            f"With no field in the prompt, an off-the-shelf OCR engine, a page parser and "
            f"`verify()` score recall {ocr('golden')} on the first "
            f"{im['golden']['n_tasks']} golden pages and {ocr('R0')} on the first "
            f"{im['R0']['n_tasks']} R0 pages",
            "measured, post hoc, legacy coarse type/severity-set scorer and legacy oracle — "
            "one OCR engine on clean synthetic renders; not a language or vision model, not real scans", f"`{DOMAIN}`"))
    met = sum(p["met"] for p in d["predictions"])
    out.append((
        f"{met} of the {len(d['predictions'])} predictions written before that study "
        "were met", "measured — the misses are listed in `docs/BENCHMARK.md` §1d",
        f"`{DOMAIN}`"))
    return out


def funsd_rows(root: Path = ROOT) -> list[tuple[str, str, str]]:
    """Rows from F-KV: real scans, annotators' gold, image only (2026-12-03)."""
    r = _load(root, FUNSD_KV)
    arms, vlm, t = r["arms"], r["vlm"], r["items"]["test"]
    forms = r["corpus"]["forms"]["test"]

    def a(x):
        lo, hi = x["anls_ci95_by_form"]
        return f"{_f(x['anls'])} [{_f(lo)}, {_f(hi)}]"

    prior, ocr = arms["train_prior_text_only"]["answered"], arms["ocr_layout"]["answered"]
    out = [(
        f"On {t['answered']} human-annotated fields of the {forms} FUNSD test scans, "
        f"given the page image and the field's label, an OCR engine with one fixed "
        f"layout rule scores ANLS {a(ocr)}; the most frequent training answer for the "
        f"label, with no image, scores {a(prior)}; OCR read at the annotators' answer "
        f"box scores {a(arms['ocr_gold_box']['answered'])}",
        "measured, protocol registered before the test split was read — real "
        "scanned forms and labels this repository did not write; not Form I-9, no "
        "legal label, `verify()` is not involved", f"`{FUNSD_KV}`")]
    img = vlm.get("image")
    if img and img["answered"]:
        n, nf = img["answered"]["n_items"], img["scored_forms"]
        model = r["protocol"]["vlm"]["model"].split("/")[-1]
        d = img["paired_anls_minus"]["ocr_layout"]
        text = (f"An open vision-language model ({model}, CPU, greedy, zero-shot) scores "
                f"ANLS {a(img['answered'])} on {n} of those fields ({nf} forms in a "
                f"seeded order); the OCR rule scores {a(img['same_items']['ocr_layout'])} "
                f"on the same fields, a difference of {d['difference']:+.3f} "
                f"[{_f(d['ci95_by_form'][0])}, {_f(d['ci95_by_form'][1])}]")
        ctl = []
        for c, label in (("wrong_image", "another form's page"),
                         ("blank_image", "a blank page")):
            v = vlm.get(c)
            if v and v["answered"]:
                ctl.append(f"{a(v['answered'])} shown {label} "
                           f"({v['answered']['n_items']} fields)")
        if ctl:
            text += "; the same model scores " + " and ".join(ctl)
        done = all(vlm.get(c) and vlm[c]["complete"] for c in vlm)
        out.append((
            text,
            "measured, protocol registered before the test split was read — one "
            "small model, one prompt, a subsample"
            + ("" if done else "; **a registered record is incomplete**")
            + "; whether the model saw these public scans in training is unknown",
            f"`{FUNSD_KV}`"))
    else:
        out.append(("An open vision-language model on the FUNSD fields",
                    "**not run** to a scored form — no row is reported", f"`{FUNSD_KV}`"))
    p = r["predictions"]
    met = sum(x["verdict"] == "met" for x in p)
    missed = sum(x["verdict"] == "missed" for x in p)
    out.append((
        f"{met} of the {len(p)} predictions written before that study were met, "
        f"{missed} missed, {len(p) - met - missed} not evaluated",
        "measured — listed in `docs/BENCHMARK.md` §1e", f"`{FUNSD_KV}`"))
    return out


def benchmark_blocks(root: Path = ROOT) -> dict[str, str]:
    """Every generated block of docs/BENCHMARK.md, by marker name."""
    from . import baselines, corrected_analysis, domain_study, funsd_kv, i9_image, robustness
    fl, rob, dom, kv = (_load(root, p) for p in (FLOORS, ROBUST, DOMAIN, FUNSD_KV))
    i9 = {}
    if (root / I9_IMG).exists():
        r = _load(root, I9_IMG)
        i9 = {"i9-image": i9_image.render_tables(r),
              "i9-image-predictions": i9_image.render_predictions(r)}
    if (root / I9_CORRECTED).exists():
        i9["corrected-analysis"] = corrected_analysis.render_tables(_load(root, I9_CORRECTED))
    if (root / R0_CORRECTED).exists():
        from . import r0_corrected_analysis
        i9["r0-corrected-analysis"] = r0_corrected_analysis.render_tables(_load(root, R0_CORRECTED))
    return {**i9, "floors": baselines.render_table(fl),
            "harness": baselines.render_harness_table(fl),
            "robustness": robustness.render_tables(rob),
            "robustness-predictions": robustness.render_predictions(rob),
            "domain-image": domain_study.render_tables(dom),
            "domain-image-predictions": domain_study.render_predictions(dom),
            "funsd-kv": funsd_kv.render_tables(kv),
            "funsd-kv-predictions": funsd_kv.render_predictions(kv)}


def _replace_block(text: str, name: str, block: str) -> str:
    """Replace the one marked generated block, and refuse ambiguous markup.

    The byte binding is only as strong as marker uniqueness: if a stale
    duplicate block were allowed after the first pair, replacing/comparing
    the first pair would never see it. This gate therefore requires exactly
    one begin marker and exactly one end marker, in order.
    """
    begin, end = f"<!-- {name}:begin -->\n", f"<!-- {name}:end -->"
    if text.count(begin) != 1 or text.count(end) != 1:
        raise SystemExit(f"docs/BENCHMARK.md must have exactly one {name} marker pair")
    head, rest = text.split(begin, 1)
    if end not in rest:
        raise SystemExit(f"docs/BENCHMARK.md has an unterminated {name} block")
    return head + begin + block + "\n" + end + rest.split(end, 1)[1]


def render(root: Path = ROOT) -> str:
    lines = ["| Claim | Status | Evidence |", "|---|---|---|"]
    lines += [f"| {a} | {b} | {c} |" for a, b, c in rows(root)]
    return "\n".join(lines)


_COUNT = re.compile(r"(?<![\w.])(\d[\d,]*) of (?:its |the |all )?(\d[\d,]*)(?![\w.]*\d)")


def prose_counts_absent(text: str, block: str) -> list[str]:
    """Every "N of M" count in README prose outside the generated block must
    be printed, as the same pair, inside the block, which is generated from
    results/. A count with no artifact behind it has to go in the table (and
    so in results/) or be reworded. This catches a changed count; it cannot
    catch a false sentence that carries no figure."""
    known = {m.groups() for m in _COUNT.finditer(block)}
    return [f"{m.group(1)} of {m.group(2)}" for m in _COUNT.finditer(text.replace(block, ""))
            if m.groups() not in known]


def readme_block(text: str) -> str:
    begin, end = "<!-- claims:begin -->", "<!-- claims:end -->"
    if text.count(begin) != 1 or text.count(end) != 1:
        raise SystemExit("README.md must have exactly one claims marker pair")
    m = re.search(r"<!-- claims:begin -->\n(.*?)\n<!-- claims:end -->", text, re.DOTALL)
    if not m:
        raise SystemExit("README.md has no claims block")
    return m.group(1)


@click.command()
@click.option("--check", is_flag=True)
@click.option("--write", is_flag=True, help="Replace the block in README.md.")
def cli(check, write):
    block = render()
    readme = ROOT / "README.md"
    text = readme.read_text()
    if write:
        readme.write_text(text.replace(readme_block(text), block))
        bench = ROOT / "docs" / "BENCHMARK.md"
        btext = bench.read_text()
        for name, b in benchmark_blocks().items():
            btext = _replace_block(btext, name, b)
        bench.write_text(btext)
        click.echo("wrote the claims block in README.md and the generated blocks in "
                   "docs/BENCHMARK.md")
    elif check:
        if readme_block(text) != block:
            raise SystemExit("README.md claims block differs from results/; "
                             "run `python -m habeas_model.claims --write`")
        stray = prose_counts_absent(text, block)
        if stray:
            raise SystemExit(f"README.md prose counts not in the generated claims block: {stray}")
        btext = (ROOT / "docs" / "BENCHMARK.md").read_text()
        for name, b in benchmark_blocks().items():
            if _replace_block(btext, name, b) != btext:
                raise SystemExit(f"docs/BENCHMARK.md block {name} differs from results/; "
                                 "run `python -m habeas_model.claims --write`")
        click.echo("ok: unique README.md claims block and unique marked docs/BENCHMARK.md "
                   "blocks are byte-identical to generated output from results/ "
                   "(unmarked surrounding prose is not byte-generated)")
    else:
        click.echo(block)


if __name__ == "__main__":
    cli()
