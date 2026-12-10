"""Prefreeze scaffold for the model-evaluation protocol.

This module is not a registration and is not evidence that the
``model-eval-protocol`` tag exists. The real protocol cannot be frozen until
the owner recovers or replaces the adapter archives and an exact base-model
revision is known. Every consumer must therefore call
:func:`require_frozen_protocol`, which fails closed while any of those values
is absent. Empty adapter mappings mean "no adapter hash registered", never
"adapter lost" and never "adapter verified".
"""

from __future__ import annotations

PROTOCOL_STATUS = "prefreeze_scaffold_not_registered"
FREEZE_TAG = "model-eval-protocol"
DECISION_ENTRY = None

BASE_MODEL = "Qwen/Qwen3.8-27B"
BASE_REVISION = None

# Exact hashes of the historical prompt exports under results/model/prompts/.
# They are provenance values, not a freeze of the evaluation protocol.
PROMPTS = {
    "current": None,
    "train": "8beb13beac8ec11471aa732a6319c9a3659f9e2ec8885264cd4750fc54b26289",
    "published": "eda702162f8b3fe16f358798e3d51d4598ca02be1fbfa13fdcbbd30963f79f5b",
}

SETS = {
    "golden": {"seed": 777, "source": "forge/data/golden.jsonl"},
    "g_disjoint": {"seed": 777, "source": "derived from golden by train-template disjointness"},
    "g_m5": {"seed": 6, "source": "label-preserving mutation of golden"},
    "r0": {"seed": 2777, "source": "forge/data/r0-seed2777.jsonl"},
}

ADAPTERS: dict[str, str] = {}

MAX_NEW_TOKENS = 512
TORCH_SEED = 0
BOOTSTRAP_B = 2000
BOOTSTRAP_SEED = 0
DETERMINISM_N = 20

PREDICTIONS = (
    ("H1", "RLVR minus its SFT base, golden, severity-weighted recall", "CI lower bound > 0"),
    ("H2a", "same on G-M5", "Holm p < 0.05, same sign"),
    ("H2b", "same on R0", "Holm p < 0.05, same sign"),
)

_SHA256_HEX = frozenset("0123456789abcdef")


def is_sha256(value: object) -> bool:
    return isinstance(value, str) and len(value) == 64 and set(value) <= _SHA256_HEX


def is_hex_digest(value: object, length: int) -> bool:
    return isinstance(value, str) and len(value) == length and set(value) <= _SHA256_HEX


def missing_registration_fields() -> list[str]:
    """Exact fields that still make measurement-like consumers fail closed."""
    missing = []
    if PROTOCOL_STATUS != "registered":
        missing.append("protocol_status")
    if DECISION_ENTRY is None:
        missing.append("decision_entry")
    if not is_hex_digest(BASE_REVISION, 40):
        missing.append("base_revision")
    if not is_sha256(PROMPTS.get("current")):
        missing.append("prompts.current")
    for name in ("train", "published"):
        if not is_sha256(PROMPTS.get(name)):
            missing.append(f"prompts.{name}")
    if not ADAPTERS:
        missing.append("adapters")
    else:
        for name, digest in sorted(ADAPTERS.items()):
            if not is_sha256(digest):
                missing.append(f"adapters.{name}")
    return missing


def require_frozen_protocol() -> None:
    """Raise unless every registration input needed for honest replay exists."""
    missing = missing_registration_fields()
    if missing:
        raise RuntimeError(
            "model evaluation protocol is a prefreeze scaffold; missing "
            + ", ".join(missing)
        )
