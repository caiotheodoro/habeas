"""Template replication in public KIE sets, replicating Laatiri et al. 2023
(arXiv:2304.14936). Counts and digests only; no corpus text is written.

The FUNSD input is the sha256-pinned authors' archive already used by F-KV.
SROIE is optional and is reported as ``not run`` unless a lawful local copy is
explicitly supplied. This module never downloads either corpus.
"""
from __future__ import annotations

import hashlib
import json
import random
import re
from pathlib import Path

import click
from habeas_forge.score import exact_binomial_ci

from .funsd_kv import FUNSD_SHA256, form_ids, load_form, norm_label

NEAR_JACCARD = 0.8          # fixed before any count is computed
SHUFFLE_SEED = 0
PUBLISHED = {
    "funsd_test": 0.16,
    "sroie_test": 0.75,
    "source": "arXiv:2304.14936 (abstract page, opened 2026-12-09)",
}
SROIE_SHA256 = None         # set once, before the first SROIE count
# Self-referential provenance cannot be byte-reproduced: a committed artifact
# cannot contain the hash of the commit that contains it.  This is the input
# baseline for the wave-1 implementation, not a claim about later checkouts.
GIT_BASE_COMMIT = "f1eb379b42b0ae3dc3b473e478b6ad575db14e42"
_FORM_ID = re.compile(r"^\d+(_\d+)?$")


def funsd_label_sets(root: str, split: str) -> dict[str, frozenset[str]]:
    """All printed question labels of each form, as a normalised set."""
    return {
        fid: frozenset(
            norm_label(e["text"])
            for e in load_form(root, split, fid)
            if e["label"] == "question" and norm_label(e["text"])
        )
        for fid in form_ids(root, split)
    }


def digest(labels: frozenset[str] | set[str] | tuple[str, ...] | list[str]) -> str:
    """Digest a signature in canonical order.  The digest is not invertible."""
    return hashlib.sha256("\n".join(sorted({norm_label(x) for x in labels})).encode()).hexdigest()


def replicated(train: dict[str, frozenset[str]], test: dict[str, frozenset[str]], mode: str) -> list[str]:
    if mode == "exact":
        seen = {digest(s) for s in train.values()}
        return sorted(f for f, s in test.items() if digest(s) in seen)
    if mode != "near":
        raise ValueError(f"unknown replication mode: {mode}")

    def jac(a: frozenset[str], b: frozenset[str]) -> float:
        return len(a & b) / len(a | b) if a | b else 0.0

    return sorted(
        f for f, s in test.items()
        if any(jac(s, t) >= NEAR_JACCARD for t in train.values())
    )


def shuffled(sets: dict[str, frozenset[str]], seed: int) -> dict[str, frozenset[str]]:
    """Permute label instances across forms while preserving their multiset.

    A form signature is a set, so the control must not place two copies of the
    same label in one form: collapsing those copies would silently reduce the
    label multiset.  Labels are assigned in decreasing frequency to forms with
    the largest remaining capacity; ``seed`` breaks capacity ties.  This is a
    permutation of label instances, not a model of natural reoccurrence.
    """
    from collections import Counter, defaultdict

    rng = random.Random(seed)
    counts = Counter(lab for s in sets.values() for lab in s)
    remaining = {form: len(labels) for form, labels in sets.items()}
    assigned: dict[str, list[str]] = defaultdict(list)
    for label, count in sorted(counts.items(), key=lambda z: (-z[1], z[0])):
        for _ in range(count):
            candidates = [
                form for form in remaining
                if remaining[form] > 0 and label not in assigned[form]
            ]
            if not candidates:
                raise ValueError("could not preserve the shuffle-control label multiset")
            most = max(remaining[form] for form in candidates)
            top = sorted(form for form in candidates if remaining[form] == most)
            form = rng.choice(top)
            assigned[form].append(label)
            remaining[form] -= 1
    if any(remaining.values()):
        raise ValueError("shuffle control did not assign every label instance")
    return {form: frozenset(assigned[form]) for form in sorted(sets)}


def rate(ids: list[str], n: int) -> dict:
    lo, hi = exact_binomial_ci(len(ids), n)
    return {
        "k": len(ids),
        "n": n,
        "value": round(len(ids) / n, 4),
        "exact_binomial_ci95": [round(lo, 4), round(hi, 4)],
    }


def _rates(train: dict[str, frozenset[str]], test: dict[str, frozenset[str]]) -> tuple[dict, dict]:
    exact_ids = replicated(train, test, "exact")
    near_ids = replicated(train, test, "near")
    rates = {"exact": rate(exact_ids, len(test)), "near": rate(near_ids, len(test))}
    ids = {"exact": exact_ids, "near": near_ids}
    return rates, ids


def _sroie_not_run(reason: str) -> dict:
    return {"status": "not run", "reason": reason}


def compute(funsd_root: str, sroie_root: str | None = None) -> dict:
    train = funsd_label_sets(funsd_root, "train")
    test = funsd_label_sets(funsd_root, "test")
    rates, ids = _rates(train, test)
    shuffled_train = shuffled(train, SHUFFLE_SEED)
    shuffled_test = shuffled(test, SHUFFLE_SEED)
    shuffle_rates, shuffle_ids = _rates(shuffled_train, shuffled_test)

    exact_lo, exact_hi = rates["exact"]["exact_binomial_ci95"]
    pub = PUBLISHED["funsd_test"]
    funsd_agrees = exact_lo <= pub <= exact_hi
    out = {
        "funsd": {
            **rates,
            "paper": {
                "status": "not run",
                "definition": "not opened",
                "reason": "the full paper was not opened in this campaign lane; only the owner-supplied abstract rates are inputs",
            },
            "shuffle_control": shuffle_rates,
            "replicated_form_ids": ids,
            "shuffle_replicated_form_ids": shuffle_ids,
            "signature_digests": {
                "train": {f: digest(s) for f, s in sorted(train.items())},
                "test": {f: digest(s) for f, s in sorted(test.items())},
            },
            "n_train": len(train),
            "n_test": len(test),
        },
        "sroie": _sroie_not_run(
            "no lawful local SROIE corpus was supplied; the campaign forbids new corpus acquisition"
        ),
        "published": PUBLISHED,
        "agreement": {
            "funsd": "agrees" if funsd_agrees else "differs",
            "sroie": "not run",
            "rule": "published rate inside the exact arm's Clopper-Pearson interval; paper arm unavailable",
        },
        "shuffle_control": {
            "seed": SHUFFLE_SEED,
            "construction": "label instances permuted across forms within each split, preserving the label multiset and forbidding duplicate labels within a form signature",
        },
        "provenance": {
            "funsd_sha256": FUNSD_SHA256,
            "sroie_sha256": SROIE_SHA256,
            "git": {"base_commit": GIT_BASE_COMMIT},
            # The exact runtime patch version is environment metadata, not
            # measurement content.  Recording it here would make the artifact
            # impossible to reproduce byte-for-byte across supported CPython
            # patch releases even when every scientific value is identical.
            "python_requires": ">=3.11",
            "near_jaccard": NEAR_JACCARD,
        },
    }
    if sroie_root:
        # The schema-correct fallback is deliberate.  A supplied directory is
        # evidence that the owner made the terms decision, but no loader is
        # implemented before that local corpus and its release structure exist.
        out["sroie"] = _sroie_not_run(
            "local directory supplied, but no frozen SROIE loader/signature exists in wave 1"
        )
    return json.loads(json.dumps(out))


def _write(path: str, obj: dict) -> None:
    with open(path, "w") as f:
        json.dump(obj, f, indent=2, sort_keys=True)
        f.write("\n")


@click.group()
def cli() -> None:
    pass


@cli.command()
@click.option("--funsd", "funsd_root", required=True)
@click.option("--sroie", "sroie_root", default=None)
@click.option("--out", default=None)
@click.option("--check", default=None)
def study(funsd_root: str, sroie_root: str | None, out: str | None, check: str | None) -> None:
    result = compute(funsd_root, sroie_root)
    if check:
        want = Path(check).read_text()
        got = json.dumps(result, indent=2, sort_keys=True) + "\n"
        if got != want:
            raise SystemExit(f"{check} differs from regenerated prior-overlap artifact")
        click.echo(f"ok: {check} is byte-identical")
        return
    if out:
        _write(out, result)
        click.echo(f"wrote {out}")
    else:
        click.echo(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    cli()
