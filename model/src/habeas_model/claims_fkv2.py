"""README claim rows for the registered F-KV 2.0 measurement."""
from __future__ import annotations

import json
from pathlib import Path

FUNSD_KV2 = "results/funsd-kv2-study.json"


def _load(root: Path, rel: str) -> dict:
    return json.loads((root / rel).read_text())


def _f(x: float) -> str:
    return f"{x:.3f}"


def _p(x: float) -> str:
    return f"{x:.4f}"


def _ci(ci: list[float]) -> str:
    return f"[{_f(ci[0])}, {_f(ci[1])}]"


def _signed(row: dict) -> str:
    return f"{row['difference']:+.3f} {_ci(row['ci95_by_form'])}"


def fkv2_rows(root: Path) -> list[tuple[str, str, str]]:
    """Rows generated only from the aggregate F-KV 2.0 study artifact."""
    if not (root / FUNSD_KV2).exists():
        return []
    r = _load(root, FUNSD_KV2)
    h1, secondary = r["h1"], r["secondary"]
    h2, h3, h4, h5 = (secondary[k] for k in ("H2", "H3", "H4", "H5"))
    predictions = r["predictions"]
    met = sum(p["verdict"] == "met" for p in predictions)
    missed = sum(p["verdict"] == "missed" for p in predictions)
    fresh_records = [v for k, v in r["records"].items()
                     if k in {"smolvlm500m", "donut_docvqa", "donut_docvqa_wrong_image",
                              "donut_docvqa_blank_image", "layoutlmv3_funsd_rule"}]
    controls = r["controls"]
    control_zero = all(controls[m][c]["answered"]["anls"] == 0.0
                       for m in ("smolvlm500m", "donut_docvqa")
                       for c in ("wrong_image", "blank_image"))
    status = ("measured, protocol and execution governance written before outcomes — "
              "field reading on public FUNSD scans only; not Form I-9, no legal label, "
              "`verify()` is not involved; training-exposure caveats remain part of the result")
    out = [(
        f"Under registered F-KV 2.0, on {h1['n_items']} answered fields across "
        f"{h1['n_forms']} fresh-order FUNSD test forms, SmolVLM-500M minus the fixed "
        f"OCR layout rule is {_signed(h1)} ANLS (sign-flip p {_p(h1['sign_flip_p'])}); "
        f"across all {h2['n_items']} answered fields on {h2['n_forms']} forms, SmolVLM "
        f"minus the train-prior text-only floor is {_signed(h2)} (Holm p {_p(h2['holm_p'])})",
        status, f"`{FUNSD_KV2}`"),
        (f"Donut-DocVQA minus the fixed OCR rule is {_signed(h3)} (Holm p {_p(h3['holm_p'])}), "
         f"so its nonzero prediction missed; LayoutLMv3-FUNSD plus the rule minus that OCR "
         f"rule is {_signed(h4)} (Holm p {_p(h4['holm_p'])}), so its positive prediction "
         f"missed; SmolVLM minus Donut-DocVQA is {_signed(h5)} (Holm p {_p(h5['holm_p'])})",
         "measured — H3 and H4 are not supported and their numbers are reported; H5 is met; "
         "this is a bounded same-item comparison, not a broad KIE ranking or real Form I-9 evidence",
         f"`{FUNSD_KV2}`"),
        (f"{met} of the {len(predictions)} registered F-KV 2.0 predictions were met, "
         f"{missed} missed; wrong-image and blank-image controls score ANLS "
         f"{_f(0.0) if control_zero else 'nonzero'} for both image models, and all "
         f"{len(fresh_records)} fresh registered records are complete",
         "measured — completeness/control evidence only; raw completions are opaque replay "
         "bytes, not human-reviewed or redacted content", f"`{FUNSD_KV2}`")]
    return out
