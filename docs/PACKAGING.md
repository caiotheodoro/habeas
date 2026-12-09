# Packaging and reusable entry points

This file is operational documentation only. It does not change the oracle,
the scorer, benchmark labels, frozen data, or any measured claim.

## Installable projects

`forge/` is the `habeas-forge` Python project: the seeded synthetic generator,
the M-274 / 8 CFR 274a.2 oracle, scorers, and contamination tools. `model/` is
the `habeas-model` Python project: dataset construction, provider adapters,
evaluation loops, training entry points, and evidence-replay analyses.

Neither project is published to a package index. Install both local projects
together so the `habeas-model -> habeas-forge` dependency is satisfied by the
same checkout:

```sh
python3.11 -m venv .venv
.venv/bin/pip install ./forge ./model
```

The default `habeas-model` install is the CPU research/evidence-replay surface.
The CUDA-sized training and local-HF inference stack is optional:

```sh
.venv/bin/pip install ./forge './model[train]'
```

`llama-cpp-python` and the OCR engine remain deliberately outside the default
install. The GGUF recorder documents its own sha256-checked input in
`habeas_model.open_model`; the OCR extra is `habeas-forge[ocr]` in the current
repository layout.

For locked repository development, `make sync` and `make validate` remain the
canonical commands. They use uv's frozen lockfiles and the source-tree
`PYTHONPATH`; installing the wheels is an additional regression surface, not a
replacement for artifact replay.

Lint and type hygiene are deliberately asymmetric. `make lint` runs Ruff over
both packages and mypy over all of `forge`. On the model side mypy is scoped
to the modules created by the byte-preserving split (`funsd_items`,
`funsd_metrics`, `funsd_ocr`, `funsd_report`, `i9_common`, `i9_read`,
`i9_score`, `i9_report`, `i9_compute`, `domain_report`, and
`robustness_report`, and `claims_rows`); those modules also disallow untyped definitions. The
older dynamic research modules are not type-gated in this wave rather than
rewritten wholesale. Ruff still gates them.

## Console scripts

Two console scripts are installed:

```sh
habeas-forge --help
habeas-model --help
```

`habeas-forge` is the forge command group (`pilot`, `split`, `leakprobe`,
`manifest`, and the read-only `domains` registry listing).

`habeas-model` is a thin command registry over the model-side modules. Its
subcommands are convenience aliases; they do not replace the explicit module
invocations used by the Makefile and artifact-reproduction docs. Wheels do not
contain the repository's committed `results/` evidence or README, so commands
that compare generated blocks or replay committed artifacts must be run from a
source checkout through the module forms below (often with the Makefile's
exact arguments). Useful forms include:

```sh
habeas-model dataset build --help
habeas-model baselines run --help
habeas-model robustness run --help
habeas-model domain-study run --help
habeas-model funsd study --help
habeas-model i9-image study --help
habeas-model providers
habeas-model eval-local --help
habeas-model train-sft --help
habeas-model train-rlvr --help
```

## Explicit module entry points

The module forms remain supported and are the canonical form where a command
writes or checks a committed artifact:

```sh
python -m habeas_forge.cli pilot --help
python -m habeas_model.dataset_builder build --help
python -m habeas_model.baselines run --help
python -m habeas_model.robustness run --help
python -m habeas_model.domain_study run --help
python -m habeas_model.funsd_kv study --help
python -m habeas_model.i9_image study --help
python -m habeas_model.corrected_analysis --help
python -m habeas_model.r0_corrected_analysis --help
python -m habeas_model.claims --check
python -m habeas_model.eval_cli --help
python -m habeas_model.train_cli --help
python -m habeas_model.rlvr_cli --help
python -m habeas_model.open_model record --help
python -m habeas_model.page_ocr record --help
```

## Minimal extension example

`examples/minimal_extension.py` demonstrates the two process-local extension
registries without weakening the oracle gate:

- `habeas_forge.domains.register_domain` adds a synthetic document-domain
  factory. The factory receives the seeded RNG and requested injections, and
  `generate.task` still applies the same oracle gate before a task exists.
- `habeas_model.providers.register_provider` adds a provider factory matching
  the `dataset_builder.Provider` protocol. Provider factories are lazy, so
  importing the registry does not import torch, transformers, llama-cpp, or a
  cloud SDK.

Run it against wheel-installed packages with no source-tree `PYTHONPATH`:

```sh
python examples/minimal_extension.py
```

Expected shape (the exact JSON spacing is not contractual):

```json
{"domain": "example-fixed-names", "domain_verdict": "PASS", "provider": "example-canned-pass", "provider_completion": "{\"verdict\": \"PASS\", \"violations\": []}"}
```

The registries are deliberately additive within a process: once a name is
registered it cannot be replaced. They are not an automatic third-party plugin
discovery mechanism; an experiment imports and registers its extension before
use. That limitation is intentional in this minimal increment because implicit
entry-point discovery would execute third-party code in artifact-replay
commands.
