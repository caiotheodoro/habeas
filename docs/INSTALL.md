# Installing habeas

Habeas is two Python packages in one repository:

- **`habeas-forge`** (`forge/`) — the seeded generator, the frozen
  M-274 / 8 CFR 274a.2 oracle, the scorers and the CLI. Light dependencies
  (pydantic, pillow, numpy, click). This is the package a second user
  almost certainly wants.
- **`habeas-model`** (`model/`) — the dataset builder, benchmark eval
  loop, training and RLVR CLIs. Depends on `habeas-forge` plus the
  training stack (torch, transformers, peft, trl, bitsandbytes — several
  GB on Linux because torch pulls CUDA libraries). The benchmark-eval and
  scoring modules import lazily, so the eval path works wherever the
  packages install, but a full `pip install` of `habeas-model` downloads
  the whole training stack.

Neither package is on PyPI. Install from a clone.

## What habeas is (read before installing)

A measurement-methodology artifact: synthetic I-9-style packets, a
deterministic rules oracle encoding one author's reading of M-274 / 8 CFR
274a.2, and measurements of how various arms score against it. It is not a
compliance product, has never been reviewed by an immigration or
employment-law practitioner, has never been run against a real Form I-9,
and no result here is evidence about applied performance on real forms.
The README's claims table is the honest summary; nothing in this document
extends it.

## Path A — pip/uv install (validated 2026-12-08 in a clean venv)

```sh
git clone <this repository> && cd habeas

uv venv .venv --python 3.11          # or: python3.11 -m venv .venv
uv pip install ./forge               # or: pip install ./forge
```

Validated end to end with no `PYTHONPATH` anywhere: the console script
`habeas-forge` is on the venv's `bin/`, and

```sh
habeas-forge pilot --seed 7 --n 5 --no-render --oracle corrected --out tasks.jsonl
python -c "
from habeas_forge.schema import Task
from habeas_forge.verify import verify
ts = [Task.model_validate_json(l) for l in open('tasks.jsonl')]
assert all(verify(t.form).verdict == t.expected.verdict for t in ts)
print('ok')"
```

generates five synthetic tasks, round-trips them through the schema and
reproduces the oracle verdicts. `habeas-forge --help` lists `pilot`,
`split`, `leakprobe` and `manifest`.

For the model package:

```sh
uv pip install ./forge ./model       # full training stack, several GB on Linux
```

`pip install ./forge ./model` in one command also resolves
`habeas-model`'s dependency on `habeas-forge` from the local `./forge`.
This install was validated metadata- and build-wise (both wheels build,
all four console scripts `habeas-forge` / `habeas-train` / `habeas-eval` /
`habeas-rlvr` install and `habeas-eval --help` runs) and module-wise for
the non-torch import path; the full multi-GB torch download itself was not
re-run for this document. Training (`habeas-train`, `habeas-rlvr`) targets
cloud GPUs — see `cloud/` and `docs/TRAINING_PLAN.md`; nothing in the
training path has a positive result to reproduce.

## Path B — the locked development environment (reproducing results)

The committed results were measured inside the uv-locked forge
environment, not a pip install. To reproduce or check them:

```sh
make sync            # CPython 3.11 + exact locked packages (forge/uv.lock)
make validate        # both test suites
make results-check   # regenerate data (~8 CPU-minutes first time), then check
                     # the regenerated-data manifest, floors, contamination,
                     # robustness, domain-study, R0 corrected-analysis, and
                     # claims gates against their committed results/ artifacts
```

`results-check` does not itself check the F-KV prediction rows/study or OCR
JSONL/meta files (`make funsd-check` does, after the pinned FUNSD fetch), nor
the i9-image dev/held-out artifacts or i9 corrected analysis
(`make i9-image-check` does).

The Makefile still exports `PYTHONPATH` for historical reasons, but `make sync`
also installs both packages into the uv environment as editable projects:
`habeas-forge` through `uv sync` and `habeas-model` with `--no-deps` so the
locked dev path does not download torch or the rest of the training stack.
Module imports and the tests therefore pass with `PYTHONPATH` unset. The locked
path is the one CI runs (`.github/workflows/ci.yml`) and the only path that
validates the frozen artifacts byte-for-byte.

## Second-user notes

- **Python**: `requires-python >= 3.11`; the locked dev environment pins
  CPython 3.11 exactly (`forge/.python-version`).
- **OCR recording** needs the locked `ocr` extra
  (`uv sync --extra ocr` in `forge/`); scoring never does — it replays
  committed OCR tokens.
- **Platform**: Linux and macOS for the dev path. `liger-kernel` (a
  training-only dependency of `habeas-model`) is Linux-only and is
  excluded by marker on macOS.
- **Extending** habeas — rules, readers, model backends, datasets — does
  not require editing this repository; see `docs/EXTENSIONS.md`.
