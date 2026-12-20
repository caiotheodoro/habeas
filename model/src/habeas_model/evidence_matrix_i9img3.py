"""Evidence-matrix rows for the I9-IMG 3 seed-5521 records and study."""
from __future__ import annotations

from collections.abc import Callable
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[3]


def i9img3_rows(_ref: Callable[[str, str], Any]) -> list[dict[str, Any]]:
    d = ROOT / "results" / "i9-image-3"
    if not d.is_dir():
        return []
    kinds = {".tasks.jsonl": "seeded_task_record", ".pages.json": "page_hash_manifest",
             ".meta.json": "recorded_input_metadata"}
    refs = [_ref(f"results/i9-image-3/{p.name}", next((v for k, v in kinds.items() if p.name.endswith(k)),
                                                        "recorded_input")) for p in sorted(d.iterdir())]
    rows: list[dict[str, Any]] = [{
        "id": "i9img3-recorded-reader-inputs",
        "title": "I9-IMG 3 seed-5521 tasks, page hashes, OCR lines and open-reader records",
        "evidence_class": "recorded_inference_replay_only",
        "verification_target": "i9-image-3-replay",
        "byte_identity_scope": "committed task, page-hash and reader-record bytes are hashed and rescored; the single-use seed is not regenerated and no inference is repeated",
        "references": refs,
        "offline_ceiling": "the records can be custody-checked and rescored through both readings and the oracle; the remote GPU inference behind them is recorded output whose metadata the checks cannot verify",
        "not_evidence_for": "fresh model capability, another prompt or runtime, scanned paper, real forms, or practitioner/legal validation",
    }]
    if (ROOT / "results" / "i9-image-3-study.json").exists():
        rows.append({
            "id": "i9img3-registered-study",
            "title": "Registered I9-IMG 3 study artifact",
            "evidence_class": "deterministic_algorithmic_replay",
            "verification_target": "i9-image-3-replay",
            "byte_identity_scope": "full_artifact_bytes, recomputed from the admitted records",
            "references": [_ref("results/i9-image-3-study.json", "study_artifact")],
            "offline_ceiling": "the study artifact is recomputed byte-for-byte by the registered analysis code",
            "not_evidence_for": "independent replication, another generator, scanned paper, real forms, or practitioner/legal validation",
        })
    if (ROOT / "results" / "i9-attribution.json").exists():
        rows.append({
            "id": "i9img-posthoc-attribution",
            "title": "Post-hoc attribution and scorer-sensitivity analysis of both image studies",
            "evidence_class": "deterministic_algorithmic_replay",
            "verification_target": "i9-image-3-replay",
            "byte_identity_scope": "full_artifact_bytes, recomputed from the admitted records",
            "references": [_ref("results/i9-attribution.json", "posthoc_analysis_artifact")],
            "offline_ceiling": "counterfactual arithmetic on admitted answers, recomputed byte-for-byte; not registered and tests nothing",
            "not_evidence_for": "a registered finding, what a reader would do if it read those fields correctly, scanned paper, real forms, or practitioner/legal validation",
        })
    return rows
