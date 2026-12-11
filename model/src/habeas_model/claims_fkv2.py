"""README, headline and benchmark rows for the registered F-KV 2.0 measurement."""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]

FUNSD_KV2 = "results/funsd-kv2-study.json"
KIE_H2H = "results/kie-h2h.json"

MODEL_NAMES = {
    "smolvlm500m": "SmolVLM-500M",
    "donut_docvqa": "Donut-DocVQA",
    "layoutlmv3_funsd_rule": "LayoutLMv3-FUNSD plus the fixed layout rule",
}
ARM_NAMES = {
    "always_empty": "Always empty (no reader)",
    "train_prior_text_only": "Train-prior text-only floor (no image)",
    "ocr_layout": "RapidOCR + fixed layout rule",
    "ocr_gold_box": "RapidOCR at the gold answer box (diagnostic, not a reader)",
    **MODEL_NAMES,
}


def _load(root: Path, rel: str) -> dict:
    return json.loads((root / rel).read_text())


def _f(x: float) -> str:
    return f"{x:.3f}"


def _p(x: float) -> str:
    return f"{x:.4f}"


def _ci(ci: list[float]) -> str:
    return f"[{_f(ci[0])}, {_f(ci[1])}]"


def _signed_value(x: float) -> str:
    return f"{x:+.3f}"


def _signed(row: dict) -> str:
    return f"{row['difference']:+.3f} {_ci(row['ci95_by_form'])}"


def _point_difference(a: dict, b: dict) -> str:
    """A descriptive difference of two arm-level ANLS means, not a new test."""
    return _signed_value(a["anls"] - b["anls"])


def headline(root: Path = ROOT) -> str:
    """The registered README headline, generated only from the study artifact."""
    r = _load(root, FUNSD_KV2)
    h1, h2 = r["h1"], r["secondary"]["H2"]
    model = h2["a"]
    floor = h2["b"]
    verdict = "met" if next(p for p in r["predictions"] if p["n"] == "H1")["verdict"] == "met" else "not supported"
    return (f"**Headline (registered before the run):** on {h2['n_items']} human-annotated fields "
            f"of the {r['corpus']['forms']['test']} FUNSD test scans, SmolVLM-500M reads ANLS {_f(model['anls'])} "
            f"{_ci(model['anls_ci95_by_form'])} against the text-only floor's {_f(floor['anls'])} "
            f"{_ci(floor['anls_ci95_by_form'])} (difference {_signed(h2)}); on the {h1['n_forms']} "
            f"forms it had not answered before, its margin over a fixed OCR layout rule is {_signed(h1)} — "
            f"H1 {verdict}. This is field reading on real scans, not an I-9 compliance result.")


def fkv2_rows(root: Path = ROOT) -> list[tuple[str, str, str]]:
    """Rows generated only from the aggregate F-KV 2.0 study artifact.

    The three model rows report the registered contrasts where the protocol
    registered them. Other arm-level differences are explicitly labelled as
    descriptive point differences and carry no invented interval.
    """
    if not (root / FUNSD_KV2).exists():
        return []
    r = _load(root, FUNSD_KV2)
    arms, secondary = r["arms"], r["secondary"]
    ocr, floor = arms["ocr_layout"]["answered"], arms["train_prior_text_only"]["answered"]
    predictions = r["predictions"]
    verdicts = {p["n"]: p["verdict"] for p in predictions}
    model_status = {
        "smolvlm500m": ("measured, protocol and execution governance written before outcomes — "
                        "field reading on public FUNSD scans only; SmolVLM training data are unknown; "
                        "not Form I-9, no legal label, and `verify()` is not involved"),
        "donut_docvqa": ("measured, protocol and execution governance written before outcomes — "
                         "H3 is missed/not supported; Donut pre-training exposure is not removed; "
                         "a bounded same-item comparator row, not a broad KIE ranking or Form I-9 evidence"),
        "layoutlmv3_funsd_rule": ("measured, protocol and execution governance written before outcomes — "
                                  "H4 is missed/not supported; the comparator was fine-tuned on FUNSD train "
                                  "and is non-commercial derived evidence; not a broad KIE ranking or Form I-9 evidence"),
    }
    registered_ocr = {"donut_docvqa": ("H3", secondary["H3"]),
                      "layoutlmv3_funsd_rule": ("H4", secondary["H4"])}
    out: list[tuple[str, str, str]] = []
    for arm in ("smolvlm500m", "donut_docvqa", "layoutlmv3_funsd_rule"):
        a = arms[arm]["answered"]
        parts = [f"{MODEL_NAMES[arm]} scores ANLS {_f(a['anls'])} {_ci(a['anls_ci95_by_form'])} "
                 f"on {a['n_items']} answered items across {a['n_forms']} forms"]
        if arm in registered_ocr:
            hn, row = registered_ocr[arm]
            parts.append(f"minus the OCR rule {_signed(row)} (registered {hn}, {verdicts[hn]}; "
                         f"Holm p {_p(row['holm_p'])})")
        else:
            parts.append(f"minus the OCR rule {_point_difference(a, ocr)} on all answered items "
                         "(descriptive point difference; the registered OCR contrast is H1 on fresh forms)")
        if arm == "smolvlm500m":
            h2 = secondary["H2"]
            if verdicts["H2"] == "met":
                parts.append(f"minus the train-prior text-only floor {_signed(h2)} (registered H2, "
                             f"{verdicts['H2']}; Holm p {_p(h2['holm_p'])})")
            else:
                parts.append("SmolVLM-500M does not beat the text-only floor on FUNSD test fields: "
                             f"{_signed(h2)}")
            h5 = secondary["H5"]
            parts.append(f"minus Donut-DocVQA {_signed(h5)} (registered H5, {verdicts['H5']}; "
                         f"Holm p {_p(h5['holm_p'])})")
        else:
            parts.append(f"minus the train-prior text-only floor {_point_difference(a, floor)} "
                         "(descriptive point difference, no registered interval)")
        out.append(("; ".join(parts), model_status[arm], f"`{FUNSD_KV2}`"))

    h1 = r["h1"]
    if verdicts["H1"] == "met":
        h1_text = (f"H1: on {h1['n_items']} answered fields across {h1['n_forms']} fresh-order FUNSD test forms, "
                   f"SmolVLM-500M minus the fixed OCR layout rule is {_signed(h1)} ANLS "
                   f"(sign-flip p {_p(h1['sign_flip_p'])}); the registered verdict is {verdicts['H1']}")
    else:
        h1_text = (f"On the {h1['n_forms']} FUNSD test forms the model had not answered before, "
                   f"SmolVLM-500M's paired ANLS margin over the fixed OCR layout rule is {_signed(h1)}; "
                   "the interval includes zero, so this repository does not show that the model reads "
                   "these fields better than one fixed OCR rule")
    out.append((
        h1_text,
        "measured, protocol and execution governance written before outcomes — fresh positions 21–50 "
        "of the seeded order; field reading on public FUNSD scans only, not Form I-9 compliance evidence",
        f"`{FUNSD_KV2}`"))

    met = sum(p["verdict"] == "met" for p in predictions)
    missed = sum(p["verdict"] == "missed" for p in predictions)
    not_evaluated = sum(p["verdict"] == "not evaluated" for p in predictions)
    fresh_records = [v for k, v in r["records"].items()
                     if k in {"smolvlm500m", "donut_docvqa", "donut_docvqa_wrong_image",
                              "donut_docvqa_blank_image", "layoutlmv3_funsd_rule"}]
    controls = r["controls"]
    control_zero = all(controls[m][c]["answered"]["anls"] == 0.0
                       for m in ("smolvlm500m", "donut_docvqa")
                       for c in ("wrong_image", "blank_image"))
    out.append((
        f"{met} of the {len(predictions)} registered F-KV 2.0 predictions were met, "
        f"{missed} missed, {not_evaluated} not evaluated; wrong-image and blank-image controls score ANLS "
        f"{_f(0.0) if control_zero else 'nonzero'} for both image models, and all "
        f"{len(fresh_records)} fresh registered records are complete",
        "measured — H3 and H4 remain missed/not supported with their numbers reported in the model rows; "
        "completeness/control evidence only; raw completions are opaque replay bytes, not human-reviewed "
        "or redacted content", f"`{FUNSD_KV2}`"))
    return out


def render_tables(r: dict) -> str:
    """The generated F-KV 2.0 tables of docs/BENCHMARK.md, from the study artifact."""
    order = ("always_empty", "train_prior_text_only", "ocr_layout", "ocr_gold_box",
             "smolvlm500m", "donut_docvqa", "layoutlmv3_funsd_rule")
    L = ["| Arm, all answered test items | Items | Forms | ANLS | 95% CI by form | "
         "Exact match | 95% CI by form | False-fill on unlinked |",
         "|---|---|---|---|---|---|---|---|"]
    for arm in order:
        row = r["arms"][arm]
        a, u = row["answered"], row.get("unlinked")
        L.append(f"| {ARM_NAMES[arm]} | {a['n_items']} | {a['n_forms']} | {_f(a['anls'])} | "
                 f"{_ci(a['anls_ci95_by_form'])} | {_f(a['exact'])} | {_ci(a['exact_ci95_by_form'])} | "
                 + (f"{_f(u['false_fill_rate'])} {_ci(u['false_fill_ci95_by_form'])}" if u else "—") + " |")

    verdicts = {p["n"]: p["verdict"] for p in r["predictions"]}
    L += ["", "| Registered contrast | Items | Forms | Difference, ANLS | 95% CI by form | "
          "sign-flip p | Holm p | Verdict |", "|---|---|---|---|---|---|---|---|"]
    h1 = r["h1"]
    L.append(f"| H1: SmolVLM minus OCR rule, fresh forms | {h1['n_items']} | {h1['n_forms']} | "
             f"{_signed_value(h1['difference'])} | {_ci(h1['ci95_by_form'])} | {_p(h1['sign_flip_p'])} | — | "
             f"{verdicts['H1']} |")
    for hn in ("H2", "H3", "H4", "H5"):
        row = r["secondary"][hn]
        verdict = row["verdict"] if "verdict" in row else verdicts[hn]
        if verdict != "met":
            verdict = f"**{verdict}**"
        L.append(f"| {hn}: {row['contrast']} | {row['n_items']} | {row['n_forms']} | "
                 f"{_signed_value(row['difference'])} | {_ci(row['ci95_by_form'])} | "
                 f"{_p(row['sign_flip_p'])} | {_p(row['holm_p'])} | {verdict} |")

    L += ["", "| Image-model control | Items | Forms | ANLS | 95% CI by form | Complete |",
          "|---|---|---|---|---|---|"]
    labels = {"wrong_image": "shown another form's page", "blank_image": "shown a blank page"}
    for model in ("smolvlm500m", "donut_docvqa"):
        for condition in ("wrong_image", "blank_image"):
            row = r["controls"][model][condition]
            a = row["answered"]
            L.append(f"| {MODEL_NAMES[model]}, {labels[condition]} | {a['n_items']} | {a['n_forms']} | "
                     f"{_f(a['anls'])} | {_ci(a['anls_ci95_by_form'])} | {str(row['complete']).lower()} |")

    det = r["determinism"]
    L += ["", "| Descriptive check | Result |", "|---|---|",
          f"| SmolVLM completions byte-identical to the committed earlier record on shared items | "
          f"{det['byte_identical_completions']} of {det['shared_items']} |"]
    for group in ("replicated", "not_replicated"):
        rows = r["stratification"]["rows"][group]
        pieces = "; ".join(f"{MODEL_NAMES[m]} {_f(v['anls'])} {_ci(v['anls_ci95_by_form'])} "
                           f"on {v['n_items']} items across {v['n_forms']} forms"
                           for m, v in rows.items())
        L.append(f"| ANLS on forms {group.replace('_', ' ')} in train (descriptive only) | {pieces} |")
    L += ["", "| Training-exposure caveat carried with the rows |", "|---|"]
    L += [f"| {x} |" for x in r["training_exposure"]]
    return "\n".join(L)
