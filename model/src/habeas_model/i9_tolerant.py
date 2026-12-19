"""The tolerant reading: what a completion says, not how it is formatted.

Registered with I9-IMG 3 (`i9_protocol_3.py`) as that study's primary reading,
because the strict reader of I9-IMG 2 scores a model that answers "(Blank)" or
"N/A" for an empty box as having put content in it, and scores a yes/no given
inside a sentence as wrong. This module rewrites such completions before the
frozen reader sees them. It never looks at the truth.

Applied to the seed-4409 records it is a post-hoc sensitivity reading only.
"""
from __future__ import annotations

import re

from .i9_read import EXP_KEYS, read_completion

_WRAP = "\"'()[]*` "
# A whole answer that only says the box holds nothing.
EMPTY_ANSWERS = frozenset({
    "", "empty", "blank", "none", "nothing", "null", "nil", "n/a", "na", "n.a", "n.a.", "not applicable",
    "not provided", "not filled", "not filled in", "not specified", "not available", "no entry", "no value",
    "no answer", "no text", "left blank", "unfilled", "-", "--", "—", "–", "_", "__", "___"})
# A whole sentence that says the box holds nothing: "<short subject> is blank." or "No value is filled in for ...".
_EMPTY_SENTENCE = re.compile(
    r".{0,90}\b(is|was|has been|appears( to be)?|remains|is left|was left) "
    r"(empty|blank|unfilled|not filled( in| out)?|not completed)"
    r"|(there is |it has |it contains )?(no (entry|value|text)|nothing)( is| has been| was)?"
    r"( written| filled in| entered| provided| present)?( (in|for|on) .{0,90})?")
# On an expiration box "N/A" is a printed value, so only words for a bare box map to empty there.
_EXP_EMPTY = frozenset({"", "empty", "blank", "nothing", "no entry", "left blank", "unfilled", "none"})
_NEITHER = re.compile(r"\b(neither|none|no box|not marked|unmarked|not checked|unchecked|no x|blank|empty)\b")
_YES_NO = re.compile(r"\b(yes|no)\b")
_DIGIT = re.compile(r"(?<!\d)[1-4](?!\d)")


def tolerant_completion(key: str, text: str) -> str:
    """Rewrite one completion into the form the frozen reader expects."""
    t = text.strip().strip(_WRAP).strip()
    low = t.rstrip(".").strip().strip(_WRAP).lower()
    if key in ("everify", "copies"):
        if _NEITHER.search(low):
            return "neither"
        found = set(_YES_NO.findall(low))
        return found.pop() if len(found) == 1 else t
    if key == "alt_procedure":
        if re.search(r"\b(not marked|unmarked|not checked|unchecked|no x|is not|isn't|blank|empty)\b", low):
            return "no"
        found = set(_YES_NO.findall(low))
        return found.pop() if len(found) == 1 else t
    if key == "category":
        return "none" if not _DIGIT.search(low) and _NEITHER.search(low) else t
    if key in EXP_KEYS:
        return "" if low in _EXP_EMPTY or _EMPTY_SENTENCE.fullmatch(low) else t
    return "" if low in EMPTY_ANSWERS or _EMPTY_SENTENCE.fullmatch(low) else t


def tolerant_fields(completions: dict[str, str], keys: tuple[str, ...]) -> dict[str, str]:
    """Field values under the tolerant reading, in the vocabulary of `i9_layout.fields`."""
    return {k: read_completion(k, tolerant_completion(k, completions.get(k, "")), strict_evidence=True) for k in keys}
