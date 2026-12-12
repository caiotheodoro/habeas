# Adversarial structured-text input-byte mechanical review

Scope: this sheet concerns mechanical byte/hash consistency only.

The harness checks only these mechanical relationships:

- the canonical input-label artifact path is `results/adversarial-suite.json`;
- the canonical input-label artifact SHA-256 is `2ac910ff823ac96fc980e84e3fd2a1bd1e0f90dac3906d6b1a3a3bc439dce28e`;
- the structured-text input-byte supplement SHA-256 is `be7a41045193ebb3cd902526db0a977453c9544adf87c9d0393136ec9201a623`;
- the supplement is UTF-8 JSON emitted as `json.dumps(obj, indent=2, sort_keys=True, ensure_ascii=False, allow_nan=False) + "\n"`, with exactly one terminal LF;
- byte-identical regeneration reproduces the supplement exactly;
- exactly 142 cases occur in pinned input-artifact order, with no missing, duplicate, or extra case IDs;
- every input is strict padded RFC 4648 base64, decodes as strict UTF-8, and hashes to its recorded SHA-256 and the pinned canonical binding;
- every wrong-case byte string is exactly the linked bytes of the artifact-named source case;
- every blank input is exactly `b""` and hashes to the empty-SHA-256 constant;
- no semantic-label digest is used as an input-byte digest;
- the harness has only its closed standard-library import whitelist, no repository package/scorer/parser/oracle import, no file-writing mode, and stdout-only output.

If every mechanical check passes, that establishes only mechanical byte/hash consistency. It does not establish semantic correctness, artifact acceptance by the owner, owner approval, measurement, evidence, an outcome, model behavior, practitioner validation, legal validation, or external truth.

Questions reserved for owner/maintainer decision and not answered here:

1. Is a small exact structured-text input-byte supplement worth reviewing as a distinct non-outcome artifact?
2. Is any committed deterministic-floor comparator artifact needed before a future model measurement, or should future measurements construct/report comparators under their own registrations?
3. If a comparator is ever needed, is `deterministic_floor` an acceptable evidence role distinct from fixture and model inference?
4. Does `prompt-text-to-oracle` remain in scope despite the strict-envelope cause collision and parser/oracle dependency?
5. What exact strict-envelope completion literals, including required non-empty evidence fields, define `flag-every-type`?
6. Is exact integer-tenths/count-ratio output required, or is the existing scorer/display representation sufficient?
7. If comparator bytes are needed, must they be finite materialized data, or is executable recomputation a hard requirement?
8. If executable recomputation is mandatory, is the owner willing to accept the trusted-bootstrap, dependency-closure, scientific-refactor, and review burden that comes with it?
