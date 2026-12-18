# I9-IMG 2R: five readers, two scores per page

Status: **registered 2026-12-18, in the `i9img2-protocol` freeze commit, before seed 4409 existed.** Constants are in `model/src/habeas_model/i9_protocol_2r.py`; the replay is `model/src/habeas_model/i9_image_2r.py`. This file explains them; where the two disagree the code is the registration.

## Question

When a vision-language model reads a form well, is the audit derived from its readings right? I9-IMG 2 cannot say: it has one document model and 40 pages of one small model. This addendum asks five open models the same 24 questions on the same 240 synthetic I-9-layout pages and scores every page twice: how many boxes were read correctly, and whether `verify()` applied to those readings returns exactly the violations the oracle returns for the true form.

## Arms

| Arm | Model | Pages |
|---|---|---|
| `smolvlm500m` | HuggingFaceTB/SmolVLM-500M-Instruct | 240 |
| `smolvlm2_2b` | HuggingFaceTB/SmolVLM2-2.2B-Instruct | 240 |
| `qwen25vl7b` | Qwen/Qwen2.5-VL-7B-Instruct | 240 |
| `qwen3vl8b` | Qwen/Qwen3-VL-8B-Instruct | 240 |
| `internvl35_8b` | OpenGVLab/InternVL3_5-8B-HF | 240 |

Revisions are pinned in the protocol module. Beside them stand the I9-IMG 2 arms on the same pages: template OCR, PASS on every page, and flag every type.

Each reader is recorded under five conditions:

- **image**: the task page, the 24 frozen questions.
- **image_abstain**: the task page, the 20 text-field questions with one added sentence, `If the field is empty, answer "EMPTY".` The four mark answers are taken from the image condition.
- **wrong_page**: another task's page, first 40 pages only.
- **blank**: one white page.
- **audit**: the page and the audit prompt; the model writes the verdict itself.

## What is predicted

One Holm family of 25 tests, five per reader:

- **RA** template OCR beats the reader's derived audit.
- **RB** PASS on every page beats the reader's derived audit.
- **RC** the reader matches more filled boxes on the task page than on a wrong page.
- **RE** template OCR still beats the derived audit when the reader may answer EMPTY.
- **RF** the EMPTY sentence raises the reader's derived audit.

Outside the family: **T1** some reader matches at least 90% of filled boxes while RA holds for it; **T2** no reader gets all 24 fields right on half the pages; **RD** derived audit against the model's own direct audit, no direction predicted; **S** every field-route number repeated under a lenient reading.

The author had seen the seed-1009 SmolVLM-500M result and two 4-page rehearsals on development seed 3102 before writing these. They are informed guesses. The decision entry of 2026-12-18 says what the rehearsals showed.

## Limits fixed in advance

- Pages are synthetic specimens drawn by this repository, labelled by `verify()`. No real Form I-9 is read. A practitioner has not reviewed the oracle.
- Five models and one page layout. A rank statistic over six systems is reported as description only.
- Exact violation-multiset match is strict: one wrong box can fail a page. The replay therefore also reports the share of pages with every field right, and the audit rate on pages with and without a field error.
- The lenient reading was designed on rehearsal pages. It is a sensitivity check and no verdict depends on it.
- The checks bind rows to page hashes, prompts and model revisions. They cannot prove what a remote GPU ran.

## Commands

    cd model
    python -m habeas_model.i9img2_recorder export --out <bundle>      # label-free bundle
    modal run ../cloud/modal_i9img2.py --bundle <bundle> --arm <arm> --out <raw> --conditions ...
    python -m habeas_model.i9img2_recorder admit --job <bundle>/job.json --raw <raw> --arm <arm>
    python -m habeas_model.i9_image_2r study --out ../results/i9-image-2r-study.json
