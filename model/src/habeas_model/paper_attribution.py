"""Generated blocks for the post-hoc attribution and scorer-sensitivity analysis (`i9_attribution.py`)."""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any

ARTIFACT = "results/i9-attribution.json"
NAMES = {"qwen25vl7b": "Qwen2.5-VL-7B", "qwen3vl8b": "Qwen3-VL-8B", "internvl35_8b": "InternVL3.5-8B",
         "qwen3vl32b": "Qwen3-VL-32B"}
CELLS = (("seed_4409", "frozen_question", "4409, A"), ("seed_5521_layout_B", "plain", "5521, B"))
CONTROL_TESTS = {"first": ("RA", "RC"), "second": ("G4", "G8")}


def _rows(d: dict[str, Any]) -> list[tuple[str, dict[str, Any]]]:
    return [(f"{NAMES[arm]} ({label})", d[seed][arm][cond])
            for seed, cond, label in CELLS for arm in NAMES if arm in d[seed]]


def table_attribution(d: dict[str, Any]) -> str:
    out = ["Post-hoc. Audit exact, in pages, when the absent values of one group of fields are replaced by the "
           "truth and every other answer is left as recorded. No sentence about empty boxes, tolerant reading; "
           "seed and layout in brackets (240 and 120 pages).", "",
           "| Reader | As recorded | Document titles | Citizenship category | Employee signature date | "
           "Re-verification title | Expiration dates | Work-until, additional information | E-Verify and copies | "
           "The four deciding groups together | Everything but those four |",
           "|---|---|---|---|---|---|---|---|---|---|---|"]
    for name, c in _rows(d):
        a, g = c["audit_exact_pages"], c["audit_exact_pages_one_group_corrected"]
        rest = sorted({g["work_until"], g["additional_information"]})
        out.append(f"| {name} | {a['as_recorded']} | {g['document_titles']} | {g['citizenship_category']} | "
                   f"{g['employee_signature_date']} | {g['reverification_title']} | {g['expiration_dates']} | "
                   f"{', '.join(map(str, rest))} | {g['everify_and_copies']} | {a['deciding_groups_corrected']} | "
                   f"{a['all_absent_except_deciding_groups_corrected']} |")
    u = d["unmarked_everify_lines"]
    out += ["", "The E-Verify and copies lines have no box marked on "
            f"{u['seed_4409']['pages']} and {u['seed_5521']['pages']} pages of the two seeds, and on every one of "
            "them the alternative-procedure box is unchecked, where the rules do not read those two lines."]
    return "\n".join(out)


def table_sensitivity(d: dict[str, Any]) -> str:
    out = ["Post-hoc. Two scorer conventions and what rests on them, same cells as the table above. A label echo "
           "is an answer that repeats a printed field label, on any text box including an expiration box; the registered "
           "reader counts it as an empty box. An "
           "expiration abstention is \"N/A\" or similar on an empty expiration box; both readers count it as "
           "content, because the generator prints \"N/A\" as a value.", "",
           "| Reader | Empty boxes | Matched as scored | Of which label echoes | Matched if an echo were content | "
           "Matched if expiration abstentions were empty | Audit exact as scored | Audit exact if an echo were "
           "content | Audit exact if expiration abstentions were empty |",
           "|---|---|---|---|---|---|---|---|---|"]
    for name, c in _rows(d):
        e, a = c["empty_boxes"], c["audit_exact_pages"]
        out.append(f"| {name} | {e['n']} | {e['matched_as_scored']} | {e['of_which_label_echo']} | "
                   f"{e['matched_without_label_echo_rule']} | {e['matched_with_expiration_abstentions_as_empty']} | "
                   f"{a['as_recorded']} | {a['label_echo_kept_as_content']} | "
                   f"{a['expiration_abstentions_read_as_empty']} |")
    return "\n".join(out)


def marks_split(d: dict[str, Any]) -> str:
    parts = []
    for name, c in _rows(d):
        m = c["marks_matched"]
        parts.append(f"{name}: {m['decision_marks']['matched']} of {m['decision_marks']['n']} and "
                     f"{m['everify_and_copies']['matched']} of {m['everify_and_copies']['n']}")
    return ("Marks matched, split into the two marks the rules read on every page (citizenship category, "
            "alternative procedure) and the two they read only under the alternative procedure (E-Verify, copies). "
            + "; ".join(parts) + ".")


def mcnemar(d: dict[str, Any], study: dict[str, Any]) -> str:
    m = d["seed_5521_mcnemar"]
    same = sum(v["met"] == study["hypotheses"][k]["met"] for k, v in m.items())
    return (f"Post-hoc check: an exact McNemar test with Holm over the {len(m)} binary tests of the family gives "
            f"the same met or missed verdict as the registered sign-flip test on {same} of {len(m)}.")


def tally(hyp: dict[str, Any], family: list[str], which: str, key: str) -> str:
    """Predictions met, with the control tests counted apart."""
    control = [h for h in family if h.split(":")[0] in CONTROL_TESTS[which]]
    other = [h for h in family if h not in control]

    def met(hs: list[str]) -> int:
        return sum(bool(hyp[h][key]) for h in hs)
    return (f"{met(family)} of {len(family)} registered predictions were met; {len(control)} of those tests are "
            f"controls that could hardly fail ({' and '.join(CONTROL_TESTS[which])}), and of the other {len(other)}, "
            f"{met(other)} were met")


def blocks_attr(root: Path) -> dict[str, str]:
    d = json.loads((root / ARTIFACT).read_text())
    s3 = json.loads((root / "results/i9-image-3-study.json").read_text())
    return {"attribution": table_attribution(d), "sensitivity": table_sensitivity(d),
            "markssplit": marks_split(d), "mcnemar": mcnemar(d, s3)}
