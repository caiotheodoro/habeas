"""Text-only prior and positional OCR answer rules for F-KV."""
from __future__ import annotations

from collections import Counter, defaultdict
from collections.abc import Callable

from .funsd_items import alnum, norm_answer, norm_label
from .funsd_metrics import levenshtein


def train_prior(train_items: list[dict]) -> tuple[dict[str, str], str]:
    """Text channel only: the most frequent train answer for each label text,
    and the most frequent train answer overall as the fallback."""
    by_label: defaultdict[str, Counter[str]] = defaultdict(Counter)
    overall: Counter[str] = Counter()
    for it in train_items:
        if it["kind"] == "answered":
            by_label[norm_label(it["label"])][norm_answer(it["gold"])] += 1
            overall[norm_answer(it["gold"])] += 1

    def top(c: Counter) -> str:
        return sorted(c.items(), key=lambda kv: (-kv[1], kv[0]))[0][0]

    return {k: top(c) for k, c in by_label.items()}, top(overall)


def _vov(a: dict, b: dict) -> float:
    """Vertical overlap as a fraction of the shorter box."""
    ov = min(a["y1"], b["y1"]) - max(a["y0"], b["y0"])
    return ov / max(1, min(a["y1"] - a["y0"], b["y1"] - b["y0"]))


def _hov(a: dict, b: dict) -> float:
    ov = min(a["x1"], b["x1"]) - max(a["x0"], b["x0"])
    return ov / max(1, min(a["x1"] - a["x0"], b["x1"] - b["x0"]))


def _strip_value(s: str) -> str:
    return s.strip().lstrip(":.;-_ ").strip()


def _looks_like_label(s: str) -> bool:
    return s.rstrip().endswith(":")


def ocr_layout_answer(lines: list[dict], label: str,
                      candidate: Callable[[dict], bool] | None = None) -> str:
    """The value an OCR page gives for a printed label, by position alone.

    1. Find the engine box whose text best contains the label.
    2. If that box continues past the label, the continuation is the value.
    3. Otherwise the nearest box to the right on the same row is the value,
       unless it looks like another label.
    4. Otherwise the nearest box directly below is the value, under the same
       condition.
    A label that is not found, or has nothing beside or below it, yields "".
    """
    want = alnum(label)
    if not want:
        return ""
    best = None
    best_key: tuple[int, int] | None = None
    for ln in lines:
        have = alnum(ln["text"])
        pos = have.find(want)
        if pos < 0:
            continue
        key = (pos, len(have) - len(want))   # label at the start, least extra text
        if best_key is None or key < best_key:
            best, best_key = ln, key
    if best is None:
        # the engine misread a character: accept one box within edit distance
        # of a fifth of the label, compared against the box's leading text
        tol = max(1, len(want) // 5)
        best_dist: int | None = None
        for ln in lines:
            have = alnum(ln["text"])[: len(want)]
            d = levenshtein(have, want)
            if d <= tol and (best_dist is None or d < best_dist):
                best, best_dist = ln, d
        if best is None:
            return ""
        need = len(want)
    else:
        assert isinstance(best_key, tuple)
        need = best_key[0] + len(want)
    # cut the box text after the label, counting only letters and digits
    seen, cut, text = 0, len(best["text"]), best["text"]
    for i, ch in enumerate(text):
        if ch.isalnum():
            seen += 1
            if seen == need:
                cut = i + 1
                break
    rest = _strip_value(text[cut:])
    if alnum(rest):
        return rest
    right = [ln for ln in lines if ln is not best and ln["x0"] >= best["x1"] - 5
             and _vov(best, ln) >= 0.5 and (candidate is None or candidate(ln))]
    if right:
        cand = min(right, key=lambda ln: ln["x0"])
        height = best["y1"] - best["y0"]
        if cand["x0"] - best["x1"] <= 12 * height and not _looks_like_label(cand["text"]):
            return _strip_value(cand["text"])
    below = [ln for ln in lines if ln is not best and ln["y0"] >= best["y1"] - 3
             and ln["y0"] - best["y1"] <= 2.0 * (best["y1"] - best["y0"])
             and _hov(best, ln) >= 0.3 and (candidate is None or candidate(ln))]
    if below:
        cand = min(below, key=lambda ln: (ln["y0"], abs(ln["x0"] - best["x0"])))
        if not _looks_like_label(cand["text"]):
            return _strip_value(cand["text"])
    return ""


def ocr_goldbox_answer(lines: list[dict], gold_boxes: list[list[int]], pad: int = 4) -> str:
    """Diagnostic, not an arm: the engine's text inside the annotators' answer
    boxes. It is told where the value is, so it isolates character reading
    from finding the field."""
    out = []
    for ln in lines:
        cx, cy = (ln["x0"] + ln["x1"]) / 2, (ln["y0"] + ln["y1"]) / 2
        if any(b[0] - pad <= cx <= b[2] + pad and b[1] - pad <= cy <= b[3] + pad
               for b in gold_boxes):
            out.append(ln)
    out.sort(key=lambda ln: (ln["y0"], ln["x0"]))
    return " ".join(ln["text"] for ln in out)
