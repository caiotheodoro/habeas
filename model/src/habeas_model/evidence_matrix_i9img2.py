"""Evidence-matrix rows for the I9-IMG 2 and I9-IMG 2R seed-4409 records and studies.

Kept apart from evidence_matrix.py for size; `ref` is that module's reference builder.
"""
from __future__ import annotations

from collections.abc import Callable
from typing import Any


def i9img2_rows(_ref: Callable[[str, str], Any]) -> list[dict[str, Any]]:
    return [
    {
        "id": "i9img2-recorded-reader-inputs",
        "title": "I9-IMG 2 and 2R seed-4409 pages, OCR, Donut and open-reader records",
        "evidence_class": "recorded_inference_replay_only",
        "verification_target": "i9-image-2-replay",
        "byte_identity_scope": "committed task, page-hash and reader-record bytes are hashed and rescored; the single-use seed is not regenerated and no inference is repeated",
        "references": [
            _ref("results/i9-image/v2-seed4409-n240.donut-docvqa-blank.jsonl", "recorded_input"),
            _ref("results/i9-image/v2-seed4409-n240.donut-docvqa-wrong-page.jsonl", "recorded_input"),
            _ref("results/i9-image/v2-seed4409-n240.donut-docvqa.jsonl", "recorded_input"),
            _ref("results/i9-image/v2-seed4409-n240.ocr-template.jsonl", "recorded_input"),
            _ref("results/i9-image/v2-seed4409-n240.ocr-template.jsonl.meta.json", "recorded_input_metadata"),
            _ref("results/i9-image/v2-seed4409-n240.pages.json", "page_hash_manifest"),
            _ref("results/i9-image/v2-seed4409-n240.reader-donut_docvqa.meta.json", "recorded_input_metadata"),
            _ref("results/i9-image/v2-seed4409-n240.reader-internvl35_8b.audit.jsonl", "recorded_input"),
            _ref("results/i9-image/v2-seed4409-n240.reader-internvl35_8b.blank.jsonl", "recorded_input"),
            _ref("results/i9-image/v2-seed4409-n240.reader-internvl35_8b.image.jsonl", "recorded_input"),
            _ref("results/i9-image/v2-seed4409-n240.reader-internvl35_8b.image_abstain.jsonl", "recorded_input"),
            _ref("results/i9-image/v2-seed4409-n240.reader-internvl35_8b.meta.json", "recorded_input_metadata"),
            _ref("results/i9-image/v2-seed4409-n240.reader-internvl35_8b.wrong_page.jsonl", "recorded_input"),
            _ref("results/i9-image/v2-seed4409-n240.reader-qwen25vl7b.audit.jsonl", "recorded_input"),
            _ref("results/i9-image/v2-seed4409-n240.reader-qwen25vl7b.blank.jsonl", "recorded_input"),
            _ref("results/i9-image/v2-seed4409-n240.reader-qwen25vl7b.image.jsonl", "recorded_input"),
            _ref("results/i9-image/v2-seed4409-n240.reader-qwen25vl7b.image_abstain.jsonl", "recorded_input"),
            _ref("results/i9-image/v2-seed4409-n240.reader-qwen25vl7b.meta.json", "recorded_input_metadata"),
            _ref("results/i9-image/v2-seed4409-n240.reader-qwen25vl7b.wrong_page.jsonl", "recorded_input"),
            _ref("results/i9-image/v2-seed4409-n240.reader-qwen3vl8b.audit.jsonl", "recorded_input"),
            _ref("results/i9-image/v2-seed4409-n240.reader-qwen3vl8b.blank.jsonl", "recorded_input"),
            _ref("results/i9-image/v2-seed4409-n240.reader-qwen3vl8b.image.jsonl", "recorded_input"),
            _ref("results/i9-image/v2-seed4409-n240.reader-qwen3vl8b.image_abstain.jsonl", "recorded_input"),
            _ref("results/i9-image/v2-seed4409-n240.reader-qwen3vl8b.meta.json", "recorded_input_metadata"),
            _ref("results/i9-image/v2-seed4409-n240.reader-qwen3vl8b.wrong_page.jsonl", "recorded_input"),
            _ref("results/i9-image/v2-seed4409-n240.reader-smolvlm2_2b.audit.jsonl", "recorded_input"),
            _ref("results/i9-image/v2-seed4409-n240.reader-smolvlm2_2b.blank.jsonl", "recorded_input"),
            _ref("results/i9-image/v2-seed4409-n240.reader-smolvlm2_2b.image.jsonl", "recorded_input"),
            _ref("results/i9-image/v2-seed4409-n240.reader-smolvlm2_2b.image_abstain.jsonl", "recorded_input"),
            _ref("results/i9-image/v2-seed4409-n240.reader-smolvlm2_2b.meta.json", "recorded_input_metadata"),
            _ref("results/i9-image/v2-seed4409-n240.reader-smolvlm2_2b.wrong_page.jsonl", "recorded_input"),
            _ref("results/i9-image/v2-seed4409-n240.reader-smolvlm500m.audit.jsonl", "recorded_input"),
            _ref("results/i9-image/v2-seed4409-n240.reader-smolvlm500m.blank.jsonl", "recorded_input"),
            _ref("results/i9-image/v2-seed4409-n240.reader-smolvlm500m.image.jsonl", "recorded_input"),
            _ref("results/i9-image/v2-seed4409-n240.reader-smolvlm500m.image_abstain.jsonl", "recorded_input"),
            _ref("results/i9-image/v2-seed4409-n240.reader-smolvlm500m.meta.json", "recorded_input_metadata"),
            _ref("results/i9-image/v2-seed4409-n240.reader-smolvlm500m.wrong_page.jsonl", "recorded_input"),
            _ref("results/i9-image/v2-seed4409-n240.smolvlm500m.jsonl", "recorded_input"),
            _ref("results/i9-image/v2-seed4409-n240.tasks.jsonl", "seeded_task_record"),
        ],
        "offline_ceiling": "the records can be schema-checked, custody-checked and rescored through the readers and the oracle; the remote GPU inference behind them is recorded output whose metadata the checks cannot verify",
        "not_evidence_for": "fresh model capability, another prompt or runtime, real forms, or practitioner/legal validation",
    },
    {
        "id": "i9img2-registered-studies",
        "title": "Registered I9-IMG 2 and I9-IMG 2R study artifacts and the post-hoc field-route breakdown",
        "evidence_class": "deterministic_algorithmic_replay",
        "verification_target": "i9-image-2-replay",
        "byte_identity_scope": "full_artifact_bytes for both study files and the breakdown, recomputed from the admitted records",
        "references": [
            _ref("results/i9-image-2-study.json", "study_artifact"),
            _ref("results/i9-image-2r-study.json", "study_artifact"),
            _ref("results/i9-image-2r-breakdown.json", "exploratory_post_hoc_analysis"),
        ],
        "offline_ceiling": "the two study artifacts are recomputed byte-for-byte by the registered analysis code; the breakdown is recomputed by code written after the results were read and is exploratory",
        "not_evidence_for": "independent replication, a second seed or generator, real forms, or practitioner/legal validation",
    },
    ]
