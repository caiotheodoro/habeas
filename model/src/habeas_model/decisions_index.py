"""Generate the index block at the top of docs/DECISIONS.md.

Entry text is never touched; only the marked block is rewritten.  The
DECIDED mapping is explicit on purpose: adding a dated entry without writing
its one-line decision here fails the currency test.
"""
from __future__ import annotations

import re
from pathlib import Path

import click

ROOT = Path(__file__).resolve().parents[3]
DECISIONS = ROOT / "docs" / "DECISIONS.md"
HEAD = re.compile(r"(?m)^## (\d{4}-\d{2}-\d{2}) — (.+)$")
BEGIN = "<!-- decisions-index:begin -->"
END = "<!-- decisions-index:end -->"

# Entry title -> what it superseded. Most entries are additive or corrective;
# blank means no supersession is asserted by the index.
SUPERSEDES = {
    "Open-model row completed by the verification lane; prediction missed": "Robustness study — addendum to the result entry",
    "round-76 packaging amendment: installable research surfaces, console scripts, additive extension registries": "Audit — Floors, two scorers, structural contamination, dev-set declaration",
    "round-82 strict-envelope amendment: exact raw completion parsing, closed object shapes": "round-82 contract correction: fail-closed model output, exact combinations, distinct injection",
    "round-82 checkpoint-contract amendment: versioned resume trust, exact raw rescore, fail-closed incompatibility": "round-82 strict-envelope amendment: exact raw completion parsing, closed object shapes",
}

# Entry title -> the decision it made, compressed to one line.  Every title in
# the log must appear here; the test intentionally fails on a missing new entry.
DECIDED = {
    'P0 — Base model + cloud': 'Qwen3.8-27B (Apache-2.0, VL) QLoRA 4-bit on Modal L4 (primary) with GCP your-gcp-project spot fallback',
    'P0 — Oracle: M-274 / 8 CFR 274a.2 rules engine': 'oracle implements edition, combination, document-validity, expiry, timeliness (3 business days), reverification, category, and…',
    'P0 — Synthetic-only data': 'no real PII or real forms, ever; packets are procedurally generated with placeholder identities; rendering uses no real document imagery',
    'P4 — Modal SFT/RLVR wiring + shared train_cli': "`cloud/modal_train.py`'s `train()` previously ignored its own `data: bytes` param and trained on a hardcoded empty dataset. Fixed by…",
    'P4 — dataset_builder teacher-trace source + RLVR prompts': '`build_record(task, target_source="oracle"|"teacher", teacher= None)` — default `"oracle"` unchanged; `"teacher"` calls a `Provider`…',
    'P4 — real full run: batch_size=1 wasted A100 headroom': "watching the real full run's first 2 steps live (GPU memory ~23.8GB/40GB, GPU utilization 36%), noticed `per_device_train_batch_size=1`…",
    'P4 — gcp_spot.sh MODE replaces SMOKE/VALIDATE (bit twice)': 'replaced the `SMOKE`/`VALIDATE` boolean pair with a single required `MODE=smoke|validate|real` (`${MODE:?...}` — hard failure with a…',
    'P4 — Checkpoint-resume before the real full run': 'before launching a real full SFT run, added resume-from-checkpoint support: `train_cli.run_sft` now sets `save_strategy="steps",…',
    'P4 — REAL CONFIG VALIDATED ON A100 ✓': 'after fixing the boot-disk-size bug (previous entry), reran `VALIDATE=true GPU_TYPE=nvidia-tesla-a100 PREEMPTIBLE=true` (only…',
    'P4 — A100 VALIDATE attempt: 100GB boot disk was the real culprit': 'launched an A100 40GB (`a2-highgpu-1g`) `VALIDATE=true` run to re-check GPU-memory fit after the L4 OOM (see the entry below). The model…',
    'P4 — VALIDATE run: real config does NOT reliably fit an L4': 'ran `VALIDATE=true` (50 tasks, real `max_length=4096`, full-resolution images, `--max-steps 5`) on a fresh on-demand L4…',
    'P4 — gcp_spot.sh VALIDATE mode + a SMOKE/VALIDATE footgun': 'added a `VALIDATE=true` mode to `gcp_spot.sh` — real config (`max_length=4096`, full-resolution images) on a small task count…',
    'P4 Stage 0 — SMOKE-LORA GATE CLEARED ✓': 'after 7 live iterations on GCP (each catching and fixing one real bug — see the entries below, all from this same session/date),…',
    'P4 Stage 0 — L4 VRAM fit: liger-kernel fused loss': 'after fixing the driver/torchaudio/jinja2 issues, the smoke run reached the actual training step and hit `torch.OutOfMemoryError: CUDA…',
    'P4 Stage 0 — gcp_spot.sh had no GPU driver at all': 'after the torchvision/max_length fixes, the smoke run got much further (loading model weights) before failing with `ValueError: Your…',
    'P4 Stage 0 — Smoke-LoRA gate: torchvision + SFTConfig API bugs': 'fixed two more real bugs found by re-running the smoke test after the quantization_config fix, each one progressing further before…',
    'P4 Stage 0 — Smoke-LoRA gate: quantization API bug found + fixed': "fixed `train_cli.run_sft` and `modal_rlvr.rlvr`'s model loading — both passed a bare `load_in_4bit=True` kwarg to…",
    'P4 Stage 0 — Modal local-client instability -> GCP pivot': 'after ~2 hours of Modal `modal run --detach` attempts consistently crashing 2-4 minutes into the image build (an asyncio/h2/ grpclib…',
    'P4 Stage 2 — Verdict-consistency scoring fix + RLVR reward()': "`score_predictions` (CONTRACTS.md §2's scorer) previously only compared violation-instance sets (`caught`/`total`/`fp`) and never…",
    'P4 Stage 1 — Scale up training corpus (seed 7, n=2000)': 'regenerated `data/pilot.jsonl` at `n=2000` (was 400), re-split (train=1597, val=403, overlap=0), re-leakprobed (clean 0/403, leaked…',
    'P3 — Dataset builder + benchmark_eval provider adapter': '`habeas_model.dataset_builder` reads forge `Task` JSONL and emits chat-format SFT records (system = `SYSTEM_PROMPT`, user = form/doc…',
    'P2 — Golden benchmark (seed 777) + generator entropy fix': 'generated the golden benchmark via `habeas_forge.cli pilot --seed 777 --n 1000 --out data/golden.jsonl` (1000 tasks, 728 FLAG). Fixed a…',
    'P1 — Citation verification: 8 CFR 274a.2 / M-274': 'verified all 9 pre-existing `verify.py` citation strings against authoritative source text; corrected 4. Final citations: EDITION_WRONG…',
    'P1 — Remote-examination (E-Verify) branch': 'model `FormI9.remote_examination` / `everify_enrolled` / `remote_copies_retained`; add `ViolationType.REMOTE_EXAM_INVALID` (HIGH, weight…',
    'P1 — OCR-noise augmentation': '`render_form()` applies gaussian sensor noise, blur, slight rotation, and JPEG re-quantization scaled by `ocr_noise_level` (derived from…',
    'P4 — Real SFT run COMPLETE ✓': 'full real SFT run (`GPU_TYPE=nvidia-tesla-a100 PREEMPTIBLE=true BATCH_SIZE=2 GRAD_ACCUM=4`, 400 steps, full corpus/epochs) launched…',
    'P4 — Eval pipeline (2 live bugs) + first SFT eval numbers': 'Recorded: Built `model/src/habeas_model/local_provider.py` (`LocalHFProvider`,',
    'P4 — RLVR research pass + 2 live bugs on first smoke run': 'Recorded: Before any RLVR GPU spend, researched 2026 SOTA (user request: "reach',
    'P4 — Teacher distillation attempted: negative result': 'pause RLVR (blocked, see above), pursue teacher distillation as the next lever instead — SFT was trained on raw oracle targets, not…',
    'P4 — Citation exact-match metric + definitive full-golden eval': 'Recorded: Added `citation_exact_match` to `score_predictions`/`summarize`',
    'P4 — Root-cause analysis + rules-reference prompt fix (Phase 0/0b)': "proceed to Phase 1** — rebuild the SFT training corpus with this prompt baked into every training example's system turn (not just used…",
    'Audit — Floors, two scorers, structural contamination, dev-set declaration': 'on golden (seed 777, n=1000) parsing the user turn with regexes and calling `verify()` scores recall 1.000, verdict accuracy 1.000, 0…',
    'Leakage harness — protocol and predictions, written before the run': 'Recorded: This entry is committed before any of the code it describes exists and',
    'Leakage harness — result': 'every paired recall difference against the regex arm is ≤ 0 with an upper interval bound ≤ 0. `docs/BENCHMARK.md` §2 is narrowed to two…',
    'Robustness study and first open-model row — protocol and predictions, written before the run': 'false`); no seed, part, rewrite or task count is changed after a value is seen. - The BENCHMARK.md sentence "at most 0.028" is replaced…',
    'Robustness study and first open-model row — result': 'Recorded: Run after the protocol entry above was committed (`71d3a9e`). Post hoc with',
    'Robustness study — addendum to the result entry': 'Recorded: Written after the result entry above was committed; that entry is left as',
    'Open-model row completed by the verification lane; prediction missed': 'Recorded: Written after the round-2 independent verifier completed the row the',
    'Reverification rule, value domains and the image channel — protocol and predictions, written before the run': 'Recorded: Post hoc with respect to the generator and to seed 777 (a development set).',
    'Reverification rule, value domains and the image channel — result': 'Recorded: Protocol and predictions: the entry above (commit `630eecd`). Numbers are',
    'Open-model row not re-recorded; the row is absent': 'Recorded: The protocol entry of this date said the Qwen2.5-1.5B row would be',
    'Real scanned forms — protocol and predictions, written before the run': 'Recorded: The round-4 score report (`644`) names one deficit above the others: every',
    'Real scanned forms — result': 'Recorded: Protocol and predictions: the entry above (commit `b573c18`). Numbers are',
    'I-9-layout image study — protocol and predictions, written before the run': 'Recorded: The round-6 score report names one deficit above the others: no model has',
    'I9-IMG outcome: the page is readable; the 500M model did not audit it': 'Recorded: This entry records the outcome of the protocol frozen on 2026-12-04. It',
    'round-13 correctness amendment: instance scoring, fail-closed expiration, render diagnostics, interval/multiplicity communication': 'correct four implementation/statistical defects without editing the committed raw measurement records. 1.…',
    'round-13 corrective amendment: exact cause, order-independent matching, R0 multiplicity audit': 'correct the round-13 implementation semantics without editing committed raw measurement records. 1. Violation rows now carry an optional…',
    'round-13 corrective-2 amendment: explicit prediction cause, cause-aware distillation, total overflow parsing': 'correct three internal contract defects without editing frozen raw measurement records. 1. Oracle-row canonicalization and…',
    'round-13 corrective-3 amendment: raw reader evidence reaches strict assembly': 'correct the end-to-end malformed-evidence path without editing frozen raw measurement records and without changing the registered/frozen…',
    'round-75 corrective amendment: provider-failure diagnostic rows, zero-denominator ratios undefined': 'correct two implementation/statistical defects without editing any committed raw measurement record, frozen artifact, or result byte. 1.…',
    'round-76 packaging amendment: installable research surfaces, console scripts, additive extension registries': 'reverse the 2026-12-01 Decision 7 packaging prohibition as a packaging-only change. That older entry remains accurate history: at the…',
    'round-82 contract correction: fail-closed model output, exact combinations, distinct injection': 'correct three contract/implementation mismatches and synchronize the written contract, without editing any committed raw measurement…',
    'round-82 strict-envelope amendment: exact raw completion parsing, closed object shapes': 'tighten the round-82 model-output correction without editing any committed raw measurement record, frozen artifact, or result byte. 1.…',
    'round-82 checkpoint-contract amendment: versioned resume trust, exact raw rescore, fail-closed incompatibility': 'close the cross-version checkpoint hole without editing any committed raw measurement record, frozen artifact, or result byte. 1. Every…',
}


def _cell(s: str) -> str:
    return s.replace("|", "/")


def block(text: str) -> str:
    """Build the index table for all dated entries in *text*."""
    rows = ["| Date | Entry | Decision | Supersedes |", "|---|---|---|---|"]
    missing = []
    for day, title in HEAD.findall(text):
        if title not in DECIDED:
            missing.append(title)
            decision = "MISSING FROM DECIDED"
        else:
            decision = DECIDED[title]
        rows.append(
            f"| {day} | {_cell(title)} | {_cell(decision)} | {_cell(SUPERSEDES.get(title, ''))} |"
        )
    if missing:
        raise ValueError("decisions missing from DECIDED: " + "; ".join(missing))
    return "\n".join(rows)


def replace_index(text: str) -> str:
    """Replace only the marked block, preserving all entry bytes."""
    pattern = re.compile(re.escape(BEGIN) + r".*?" + re.escape(END), re.DOTALL)
    replacement = BEGIN + "\n" + block(text) + "\n" + END
    out, n = pattern.subn(replacement, text)
    if n != 1:
        raise ValueError("docs/DECISIONS.md must contain exactly one decisions-index marker pair")
    return out


@click.command()
@click.option("--write", is_flag=True, help="rewrite the marked block in docs/DECISIONS.md")
@click.option("--check", is_flag=True, help="fail unless the marked block is current")
def cli(write: bool, check: bool) -> None:
    text = DECISIONS.read_text()
    expected = replace_index(text)
    if write:
        DECISIONS.write_text(expected)
        click.echo("decisions index written")
    elif check:
        if expected != text:
            raise click.ClickException("decisions index is stale")
        click.echo("decisions index current")
    else:
        click.echo(block(text))


if __name__ == "__main__":
    cli()
