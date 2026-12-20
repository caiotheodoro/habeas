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
DECIDED = {'P0 — Base model + cloud': 'Choose Qwen3.8-27B with QLoRA 4-bit, primarily on Modal L4 with a GCP spot fallback.',
 'P0 — Oracle: M-274 / 8 CFR 274a.2 rules engine': 'Implement the deterministic M-274 and 8 CFR oracle and require '
                                                   'generated packets to pass an oracle self-check.',
 'P0 — Synthetic-only data': 'Use only procedurally generated synthetic packets and never real PII, real forms, or '
                             'real document imagery.',
 'P4 — Modal SFT/RLVR wiring + shared train_cli': 'Extract training into a shared train_cli path so Modal and GCP '
                                                  'cannot silently train different data.',
 'P4 — dataset_builder teacher-trace source + RLVR prompts': 'Add verifier-filtered teacher traces as an optional '
                                                             'SFT target and emit structurally distinct RLVR '
                                                             'prompts.',
 'P4 — real full run: batch_size=1 wasted A100 headroom': 'Expose batch-size and accumulation settings and use the '
                                                          'A100 headroom with a larger effective batch.',
 'P4 — gcp_spot.sh MODE replaces SMOKE/VALIDATE (bit twice)': 'Replace the error-prone smoke/validate booleans with '
                                                              'one required smoke, validate, or real mode.',
 'P4 — Checkpoint-resume before the real full run': 'Add periodic checkpoints and idempotent resume before spending '
                                                    'the real training run.',
 'P4 — REAL CONFIG VALIDATED ON A100 ✓': 'Accept the full training configuration as fitting an A100 after the '
                                         'successful validation run.',
 'P4 — A100 VALIDATE attempt: 100GB boot disk was the real culprit': 'Treat the A100 validation failure as '
                                                                     'insufficient boot-disk space rather than a '
                                                                     'network or memory failure.',
 'P4 — VALIDATE run: real config does NOT reliably fit an L4': 'Reject the L4 as unreliable for the full training '
                                                               'configuration after the validation OOM.',
 'P4 — gcp_spot.sh VALIDATE mode + a SMOKE/VALIDATE footgun': 'Add a validation mode that exercises the real '
                                                              'configuration before the real run.',
 'P4 Stage 0 — SMOKE-LORA GATE CLEARED ✓': 'Allow progression beyond the smoke gate after the live GCP smoke LoRA '
                                           'run succeeds.',
 'P4 Stage 0 — L4 VRAM fit: liger-kernel fused loss': 'Use the fused-loss kernel to make the smoke training step fit '
                                                      'the L4 memory envelope.',
 'P4 Stage 0 — gcp_spot.sh had no GPU driver at all': 'Install the GPU driver in the GCP startup path before '
                                                      'attempting training.',
 'P4 Stage 0 — Smoke-LoRA gate: torchvision + SFTConfig API bugs': 'Fix the torchvision and SFTConfig integration '
                                                                   'defects found by the smoke gate.',
 'P4 Stage 0 — Smoke-LoRA gate: quantization API bug found + fixed': 'Fix four-bit quantization construction in the '
                                                                     'shared training path.',
 'P4 Stage 0 — Modal local-client instability -> GCP pivot': 'Pivot the working training path to GCP after repeated '
                                                             'Modal client build instability.',
 'P4 Stage 2 — Verdict-consistency scoring fix + RLVR reward()': 'Score verdict correctness in addition to violation '
                                                                 'matching and use that signal in the RLVR reward.',
 'P4 Stage 1 — Scale up training corpus (seed 7, n=2000)': 'Regenerate and split the seed-7 corpus at two thousand '
                                                           'tasks for training.',
 'P3 — Dataset builder + benchmark_eval provider adapter': 'Build chat-format SFT records and a resumable provider '
                                                           'evaluation adapter around forge tasks.',
 'P2 — Golden benchmark (seed 777) + generator entropy fix': 'Freeze the seed-777 golden benchmark and randomize the '
                                                             'zero-entropy fallback that caused cross-seed overlap.',
 'P1 — Citation verification: 8 CFR 274a.2 / M-274': 'Verify oracle citations against the sources and correct the '
                                                     'wrong or imprecise citations.',
 'P1 — Remote-examination (E-Verify) branch': 'Model remote examination and flag its use without E-Verify enrollment '
                                              'or retained copies.',
 'P1 — OCR-noise augmentation': 'Apply rendering-only OCR noise after the oracle gate so ground truth remains '
                                'untouched.',
 'P4 — Real SFT run COMPLETE ✓': 'Record the completed A100 SFT run and preserve its adapter outside git as an '
                                 'uncommitted checkpoint.',
 'P4 — Eval pipeline (2 live bugs) + first SFT eval numbers': 'Build the local evaluation pipeline, fix its live '
                                                              'defects, and record the first SFT evaluation numbers.',
 'P4 — RLVR research pass + 2 live bugs on first smoke run': 'Research the RLVR path and record the smoke-run '
                                                             'defects before further GPU spend.',
 'P4 — Teacher distillation attempted: negative result': 'Pause RLVR, try teacher distillation, and record the '
                                                         'attempt as a negative result.',
 'P4 — Citation exact-match metric + definitive full-golden eval': 'Add citation exactness to scoring and run the '
                                                                   'definitive full-golden evaluation.',
 'P4 — Root-cause analysis + rules-reference prompt fix (Phase 0/0b)': 'Move the rules reference into the training '
                                                                       'prompt and rebuild the corpus for the next '
                                                                       'phase.',
 'Audit — Floors, two scorers, structural contamination, dev-set declaration': 'Declare golden a development set and '
                                                                               'publish the regex, lookup, scorer, '
                                                                               'and contamination floors.',
 'Leakage harness — protocol and predictions, written before the run': 'Freeze the leakage-harness protocol and '
                                                                       'predictions before implementing or running '
                                                                       'it.',
 'Leakage harness — result': 'Record that no learned arm beats the regex arm and narrow the benchmark claims '
                             'accordingly.',
 'Robustness study and first open-model row — protocol and predictions, written before the run': 'Freeze the '
                                                                                                 'robustness study '
                                                                                                 'and first '
                                                                                                 'open-model '
                                                                                                 'protocol and '
                                                                                                 'predictions before '
                                                                                                 'the run.',
 'Robustness study and first open-model row — result': 'Record the robustness and first open-model measurements '
                                                       'under the frozen protocol.',
 'Robustness study — addendum to the result entry': 'Qualify the robustness result without rewriting the original '
                                                    'result entry.',
 'Open-model row completed by the verification lane; prediction missed': 'Complete the open-model row through the '
                                                                         'verification lane and record that its '
                                                                         'prediction missed.',
 'Reverification rule, value domains and the image channel — protocol and predictions, written before the run': 'Freeze '
                                                                                                                'the '
                                                                                                                'reverification, '
                                                                                                                'randomized-domain, '
                                                                                                                'and '
                                                                                                                'image-channel '
                                                                                                                'protocol '
                                                                                                                'and '
                                                                                                                'predictions.',
 'Reverification rule, value domains and the image channel — result': 'Record the reverification, randomized-domain, '
                                                                      'and image-channel measurements under that '
                                                                      'protocol.',
 'Open-model row not re-recorded; the row is absent': 'Leave the open-model row absent rather than re-recording it '
                                                      'outside the frozen protocol.',
 'Real scanned forms — protocol and predictions, written before the run': 'Freeze the FUNSD scanned-forms protocol '
                                                                          'and predictions before running it.',
 'Real scanned forms — result': 'Record the FUNSD scanned-forms result under the frozen protocol.',
 'I-9-layout image study — protocol and predictions, written before the run': 'Freeze the I9-IMG protocol, '
                                                                              'registered arms, and predictions '
                                                                              'before spending its seed.',
 'I9-IMG outcome: the page is readable; the 500M model did not audit it': 'Record that OCR can read the synthetic '
                                                                          'page while the 500M model does not audit '
                                                                          'it successfully.',
 'round-13 correctness amendment: instance scoring, fail-closed expiration, render diagnostics, interval/multiplicity communication': 'Correct '
                                                                                                                                      'instance '
                                                                                                                                      'scoring, '
                                                                                                                                      'missing-expiration '
                                                                                                                                      'handling, '
                                                                                                                                      'diagnostics, '
                                                                                                                                      'and '
                                                                                                                                      'zero-denominator '
                                                                                                                                      'communication '
                                                                                                                                      'without '
                                                                                                                                      'editing '
                                                                                                                                      'raw '
                                                                                                                                      'records.',
 'round-13 corrective amendment: exact cause, order-independent matching, R0 multiplicity audit': 'Make exact '
                                                                                                  'matching '
                                                                                                  'cause-aware and '
                                                                                                  'order-independent '
                                                                                                  'while preserving '
                                                                                                  'frozen task '
                                                                                                  'bytes.',
 'round-13 corrective-2 amendment: explicit prediction cause, cause-aware distillation, total overflow parsing': 'Require '
                                                                                                                 'explicit '
                                                                                                                 'prediction '
                                                                                                                 'causes, '
                                                                                                                 'filter '
                                                                                                                 'distillation '
                                                                                                                 'by '
                                                                                                                 'the '
                                                                                                                 'exact '
                                                                                                                 'multiset, '
                                                                                                                 'and '
                                                                                                                 'preserve '
                                                                                                                 'overflow '
                                                                                                                 'evidence.',
 'round-13 corrective-3 amendment: raw reader evidence reaches strict assembly': 'Preserve malformed raw reader '
                                                                                 'evidence into strict assembly '
                                                                                 'instead of normalizing it away.',
 'round-75 corrective amendment: provider-failure diagnostic rows, zero-denominator ratios undefined': 'Convert '
                                                                                                       'provider '
                                                                                                       'failures '
                                                                                                       'into '
                                                                                                       'diagnostic '
                                                                                                       'misses and '
                                                                                                       'report '
                                                                                                       'zero-denominator '
                                                                                                       'ratios as '
                                                                                                       'undefined.',
 'round-76 packaging amendment: installable research surfaces, console scripts, additive extension registries': 'Reverse '
                                                                                                                'the '
                                                                                                                'packaging '
                                                                                                                'prohibition '
                                                                                                                'for '
                                                                                                                'controlled '
                                                                                                                'installable '
                                                                                                                'packages, '
                                                                                                                'console '
                                                                                                                'scripts, '
                                                                                                                'and '
                                                                                                                'additive '
                                                                                                                'registries.',
 'round-82 contract correction: fail-closed model output, exact combinations, distinct injection': 'Make malformed '
                                                                                                   'model output '
                                                                                                   'fail closed and '
                                                                                                   'tighten '
                                                                                                   'exact-combination '
                                                                                                   'and injection '
                                                                                                   'semantics.',
 'round-82 strict-envelope amendment: exact raw completion parsing, closed object shapes': 'Require exactly one '
                                                                                           'closed JSON object as '
                                                                                           'the strict model-output '
                                                                                           'envelope.',
 'round-82 checkpoint-contract amendment: versioned resume trust, exact raw rescore, fail-closed incompatibility': 'Version '
                                                                                                                   'checkpointed '
                                                                                                                   'parser '
                                                                                                                   'contracts '
                                                                                                                   'and '
                                                                                                                   'fail '
                                                                                                                   'closed '
                                                                                                                   'when '
                                                                                                                   'a '
                                                                                                                   'resumed '
                                                                                                                   'row '
                                                                                                                   'is '
                                                                                                                   'incompatible.',
 'engineering correction: canonical PNG deflate bytes for seeded replay': 'Canonicalize PNG deflate container bytes '
                                                                          'without changing pixels, oracle semantics, '
                                                                          'or frozen evidence.',
 'issue-13 SROIE non-acquisition in the autonomous CPU lane': 'Do not acquire SROIE in the autonomous CPU lane; '
                                                              'keep the replication arm not run absent a lawful '
                                                              'local corpus and terms decision.',
 'round-85 statistical-boundary amendment: additive boundary-aware replay, no fabricated ratio intervals': 'Label degenerate bootstrap boundaries and restrict exact intervals to explicit binary estimands without rewriting frozen evidence.',
 'round-85 FUNSD derived-data privacy disclosure: notice and count-only surface, no autonomous redaction': 'Publish count-only FUNSD privacy/provenance disclosure while deferring redaction and minimization policy.',
 'round-85 evidence-construct correction: identity exactness named, narrow field-localization helper': 'Name identity exactness honestly and add only controlled-path localization with null empty denominators.',
 'F-KV 2.0 — protocol and predictions, written before the run': 'Register the full-split FUNSD field-reading protocol and predictions before any F-KV 2.0 test record.',
 'F-KV 2.0 execution governance, written before any test row': 'Require fresh full recordings, exact runtime/commands/output binding, fail-closed resume, offline CPU execution, and pre-outcome documentation of harness corrections.',
 'F-KV 2.0 pre-execution harness addendum: study loader fail-closed payload validation': 'Apply the strict structural validator in the study loader so missing or malformed payloads invalidate records instead of becoming empty predictions.',
 'F-KV 2.0 pre-execution harness addendum: upfront runtime, provenance and input binding': 'Fail before inference unless runtime versions, tag provenance, model identity, threads and the LayoutLM OCR input hash exactly match the execution decision.',
 'F-KV 2.0 pre-execution harness addendum: record meta completeness and stale-meta refusal': 'Require exact protocol-commit meta for required records and refuse stale or inconsistent meta state before resume or scoring.',
 'F-KV 2.0 pre-execution correction: canonical output binding, invocation-time input bytes, offline enforcement': 'Require canonical repository results paths, invocation-time byte-exact FUNSD/OCR input binding, and offline environment enforcement before registered inference.',
 'F-KV 2.0 pre-execution correction: hermetic tag-provenance tests and annotated-tag enforcement': 'Test tag provenance hermetically, reject lightweight provenance refs, and keep validation independent of checkout tag fetching.',
 'F-KV 2.0 failed invocation adjudication: pre-outcome module-resolution setup failure': 'Classify the preserved module-import failure as pre-outcome setup failure and authorize only exact module-resolution correction plus independent preflight reverification.',
 'F-KV 2.0 result-entry determinism clarification': 'Record the 98-of-98 determinism count and narrow the replay-check wording without altering the result.',
 'F-KV 2.0 h2h replay-scope correction': 'State that h2h checking compares the complete parsed object rather than raw bytes, with byte identity separately hash-bound.',
 'F-KV 2.0 corrected registered measurement result': 'Integrate the corrected registered measurement: H1, H2, H5 and controls/completeness met; H3 and H4 missed and reported without methodology changes.',
 'issue-14 Part A stakes pre-outcome lane boundary': 'Restate the operational stakes specification, hash-bind inputs, keep practitioner review absent and owner/human-blocked, and fix the negative-sentence population before lane-local outcome regeneration.',
 'issue-14 Part A stakes inherited-ordering limitation and generated-block binding': 'Record the inherited post hoc ordering limitation and require byte-exact generated stakes blocks in validation while keeping Part B absent and issue 14 open.',
 'adversarial-suite prefreeze scoring machinery — protocol before outcomes': 'Freeze adversarial scoring, false-fill, input-binding, and writer machinery before any adversarial outcome exists.',
 'adversarial-suite prefreeze schema correction — row schema key explicit': 'Require the exact self-identifying schema key in every future adversarial prediction row.',
 'adversarial-suite prefreeze instrument scan — strict-envelope cause collision disclosed': 'Disclose the unknown-document strict-envelope cause collision without repairing the oracle or schema.',
 'adversarial-suite prefreeze governance clarification — noninferential machinery grid': 'Clarify that the fixed case-condition machinery grid is noninferential and does not evade future measurement power gates.',
 'adversarial-suite replay-writer correction — recompute from canonical inputs': 'Require replay writing to recompute complete-grid science from the canonical artifact and original rows, with a fixed input-artifact digest pin.',
 'reproducibility lock freshness and caveat correction': 'Require offline freshness checks for both uv lockfiles in validation and preserve prominent reproducibility nonclaims and caveats.',
 'I9-IMG 2 registration-draft machinery — prefreeze boundary before implementation': 'Freeze only draft machinery semantics and fail-closed custody/admission rules before any implementation or seed-4409 outcome bytes exist.',
 'I9-IMG 2 prefreeze power and model-pin limitation — arithmetic fixed, base revision unresolved': 'Fix the McNemar planning arithmetic while requiring unresolved exact auditor pins to fail closed.',
 'I9-IMG 2 freeze-target correction — immutable tagged-tree and admission binding': 'Require immutable tagged-tree protocol/governance validation, hardened filesystem custody, reader provenance, governed head-to-head evidence, and deterministic floor derivation.',
 'I9-IMG 2 correction-schema constants — reader and head-to-head bindings fixed before implementation commit': 'Fix exact correction schema, prompt, scorer, canonical-digest, and input-format constants before implementation bytes are committed.',
 'I9-IMG 2 correction admission tightening — status-only tagged transition and scorer dependency': 'Permit only the registration-status line transition in tagged protocol bytes, bind scorer bytes, and forbid caller-controlled admission exceptions.',
 'I9-IMG 2 correction-2 exact canonical data boundary — path custody and byte-exact task JSONL': 'Reject every symlinked or ambiguous canonical-data path component and require byte-exact task JSONL with no ignored bytes.',
 'issue-14 Part B oracle-review instrument governance — inherited draft quarantined; packet semantics fixed before further implementation': 'Quarantine the inherited draft, fix the deterministic review seed and exact 110-row synthetic packet/custody rules, and create no reviewer evidence.',
 'issue-14 Part B oracle-review packet v2 governance — superseded draft family; exact rendering and CSV bytes fixed before implementation': 'Supersede the quarantined v1 draft family with a governed v2 family using i9_image.render pages, a disjoint derived seed, exact minimal CSV bytes, and no reviewer evidence.',
 'adversarial-suite input-byte architecture governance — floor-output packet track stopped': 'Stop the autonomous floor-output packet track and authorize only a future tiny deletion-first input-byte review lane.',
 'OCF-1 oracle construct and comparator-floor governance — protocol frozen before outcomes': 'Open only the narrowed delegated OCF-1 lane and freeze its deterministic comparator/construct protocol before outcomes.',
 'I9-IMG 2 freeze — owner authorization, status-only transition, tag and push': 'Freeze I9-IMG 2 as drafted on owner authorization; the base auditor stays unpinned and H4 unevaluated.',
 'I9-IMG 2R — multi-reader addendum, registered before seed 4409': 'Register five open VLM readers on the same 240 pages, scored on fields and on the derived audit.',
 'I9-IMG 2 recording path — runner, admission and environment, written before seed 4409': 'Fix the label-free runner, the Modal environment and fail-closed admission before the seed exists.',
 'I9-IMG 2 freeze proof — tag object, target and push': 'Record the pushed tag object and target commit before generating the seed.',
 'I9-IMG 2 and I9-IMG 2R — recorded, admitted and computed; what deviated': 'Publish both study artifacts as computed and disclose the interrupted recording and the working-directory workaround.',
 'I9-IMG 2R field-route breakdown — post-hoc, exploratory': 'Add a labelled post-hoc replay that locates audit errors in empty boxes and marks.',
 'I9-IMG 2R breakdown revised — tolerant reading and absent-value replays, post-hoc': 'Recompute the breakdown under a tolerant reading and withdraw three draft statements a review showed were scoring effects.',
 'I9-IMG 3 — second layout, scan-like pages, wording and size, registered before seed 5521': 'Register a fresh-seed study of a second layout, scan-like pages, three wordings and a 32B reader, with the tolerant reading primary.',
 'I9-IMG 3 freeze proof — tag object, target and push': 'Record the pushed tag object and target commit before generating seed 5521.',
 'I9-IMG 3 recorded, admitted and computed — results and what deviated': 'Admit the seed-5521 records, commit the study (17 of 24 predictions met) and record the interrupted recording.',
 'Paper corrections after a third review: label-echo count, abstract, length, statements': 'Count label echoes on expiration boxes in the post-hoc sensitivity table, shorten the paper, and state AI use, ethics and licences.',
 'Post-hoc attribution and scorer sensitivity for both image studies, after a second review': 'Add a post-hoc per-field attribution and scorer-sensitivity artifact and narrow the paper to what it shows.'}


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
