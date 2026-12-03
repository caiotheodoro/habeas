# All targets run on Linux and macOS from a fresh clone. `forge/.python-version`
# pins CPython 3.11; `forge/uv.lock` pins the packages. The model test suite and
# the floors script need only the forge environment (pydantic, pillow, numpy,
# click, pytest) -- torch is never installed here.
PY := uv run --frozen --extra dev python
export PYTHONPATH := $(CURDIR)/forge/src:$(CURDIR)/model/src
FORGE_RUN := cd forge && $(PY)
MODEL_RUN := cd model && uv run --frozen --extra dev --project ../forge python

DATA := forge/data
GOLDEN := $(DATA)/golden.jsonl
POOL := $(DATA)/pilot-seed7-n2000.jsonl
TRAIN := $(DATA)/train.jsonl
VAL := $(DATA)/val.jsonl
# Randomised value domain (docs/DECISIONS.md, 2026-12-03): pool seed 2025
# (text only), eval seed 2777 (rendered), called R0.
R_POOL := $(DATA)/r-pool-seed2025-n2000.jsonl
R_TRAIN := $(DATA)/r-train.jsonl
R_VAL := $(DATA)/r-val.jsonl
R_EVAL := $(DATA)/r0-seed2777.jsonl
FLOORS := results/floors-golden-seed777.json
CONTAM := results/contamination-seed7-vs-777.json
MANIFEST := results/data-manifest.json
ROBUST := results/robustness-study.json
DOMAIN := results/domain-image-study.json
FUNSD_KV := results/funsd-kv-study.json
FUNSD_DIR := $(DATA)/funsd
MANIFEST_FILES := data/golden.jsonl data/pilot-seed7-n2000.jsonl data/train.jsonl data/val.jsonl \
	data/r0-seed2777.jsonl data/r-pool-seed2025-n2000.jsonl data/r-train.jsonl data/r-val.jsonl
OPEN_MODEL := results/open-model-qwen2.5-1.5b-q4km-golden60.jsonl
# Empty when no completions are committed: the study then has no open-model row.
OPEN_MODEL_ARG := $(if $(wildcard $(OPEN_MODEL)),../$(OPEN_MODEL),)

.PHONY: sync validate study data bench results results-check privacy-gate ocr-record \
	funsd-fetch funsd-check funsd-study funsd-ocr-record funsd-vlm-record

sync:
	cd forge && uv sync --frozen --extra dev
	@if [ "$$(uname)" = "Darwin" ]; then chflags -R nohidden forge/.venv; fi

# Both suites. forge: generator, oracle, scorers, contamination. model: dataset
# builder, eval loop, reward, floors, and the doc-vs-artifact claim checks.
validate:
	$(FORGE_RUN) -m pytest -q
	$(MODEL_RUN) -m pytest -q

# The 400-task smoke pilot (prints the FLAG count; writes forge/data/pilot.jsonl).
study:
	$(FORGE_RUN) -m habeas_forge.cli pilot --seed 7 --n 400

# Regenerate the gitignored data the committed results/ were measured on:
# golden (seed 777, n=1000) and the seed-7 pool (n=2000) split into train/val.
# About 11 CPU-minutes; rendering dominates.
data: $(GOLDEN) $(TRAIN) $(R_EVAL) $(R_TRAIN)

$(R_EVAL):
	$(FORGE_RUN) -m habeas_forge.cli pilot --seed 2777 --n 1000 --domain randomized --out data/r0-seed2777.jsonl

$(R_POOL):
	$(FORGE_RUN) -m habeas_forge.cli pilot --seed 2025 --n 2000 --domain randomized --no-render \
		--out data/r-pool-seed2025-n2000.jsonl

$(R_TRAIN): $(R_POOL)
	$(FORGE_RUN) -m habeas_forge.cli split --pilot data/r-pool-seed2025-n2000.jsonl \
		--out-train data/r-train.jsonl --out-val data/r-val.jsonl

$(GOLDEN):
	$(FORGE_RUN) -m habeas_forge.cli pilot --seed 777 --n 1000 --out data/golden.jsonl

$(POOL):
	$(FORGE_RUN) -m habeas_forge.cli pilot --seed 7 --n 2000 --out data/pilot-seed7-n2000.jsonl

$(TRAIN): $(POOL)
	$(FORGE_RUN) -m habeas_forge.cli split --pilot data/pilot-seed7-n2000.jsonl \
		--out-train data/train.jsonl --out-val data/val.jsonl

# No-model floors and ceiling on golden (seconds once the data exists).
bench: data
	$(MODEL_RUN) -m habeas_model.baselines run

# Rewrite the committed artifacts under results/ from regenerated data.
results: data
	$(MODEL_RUN) -m habeas_model.baselines run --out ../$(FLOORS)
	$(FORGE_RUN) -m habeas_forge.cli leakprobe --train data/train.jsonl --eval-file data/golden.jsonl \
		--structural --pool data/pilot-seed7-n2000.jsonl --report ../$(CONTAM)
	$(FORGE_RUN) -m habeas_forge.cli manifest $(MANIFEST_FILES) --out ../$(MANIFEST)
	$(MODEL_RUN) -m habeas_model.robustness run --completions "$(OPEN_MODEL_ARG)" --out ../$(ROBUST)
	$(MODEL_RUN) -m habeas_model.domain_study run --out ../$(DOMAIN)
	$(MODEL_RUN) -m habeas_model.claims --write

# Regenerate and fail on any difference from the committed artifacts (CI runs this).
results-check: data
	$(FORGE_RUN) -m habeas_forge.cli manifest $(MANIFEST_FILES) --check ../$(MANIFEST)
	$(MODEL_RUN) -m habeas_model.baselines run --check ../$(FLOORS)
	$(FORGE_RUN) -m habeas_forge.cli leakprobe --train data/train.jsonl --eval-file data/golden.jsonl \
		--structural --pool data/pilot-seed7-n2000.jsonl --check ../$(CONTAM)
	$(MODEL_RUN) -m habeas_model.robustness run --completions "$(OPEN_MODEL_ARG)" --check ../$(ROBUST)
	$(MODEL_RUN) -m habeas_model.domain_study run --check ../$(DOMAIN)
	$(MODEL_RUN) -m habeas_model.claims --check

# Record the open-model completions (not part of `results`: it needs
# llama-cpp-python and the GGUF named in habeas_model/open_model.py, neither of
# which this repository installs). `results` and `results-check` only replay the
# committed completions; they never call a model.
#   cd model && PYTHONPATH=../forge/src:src python -m habeas_model.open_model record \
#       --gguf /path/to/qwen2.5-1.5b-instruct-q4_k_m.gguf --out ../$(OPEN_MODEL)

# Record the OCR text the image-only rows replay (not part of `results`: it
# needs the locked `ocr` extra and about 100 CPU-minutes for 800 pages).
# Resumable; delete the two files to re-record from nothing.
ocr-record: data
	cd forge && uv sync --frozen --extra dev --extra ocr
	cd model && uv run --frozen --extra dev --extra ocr --project ../forge python -m habeas_model.page_ocr \
		record --tasks ../forge/data/golden.jsonl --n 400 --out ../results/ocr-rapidocr-golden400.jsonl
	cd model && uv run --frozen --extra dev --extra ocr --project ../forge python -m habeas_model.page_ocr \
		record --tasks ../forge/data/r0-seed2777.jsonl --n 400 --out ../results/ocr-rapidocr-r0-400.jsonl

# F-KV: field reading on the FUNSD test scans (docs/FUNSD.md). The corpus is
# not committed and not redistributed: `funsd-fetch` downloads the authors'
# archive (16.8 MB) and refuses any other sha256. `funsd-check` rescores the
# committed predictions against the fetched annotations and fails on any
# difference from the committed study; it calls no engine and no model.
funsd-fetch:
	$(MODEL_RUN) -m habeas_model.funsd_kv fetch --dir ../$(FUNSD_DIR)

funsd-check: funsd-fetch
	$(MODEL_RUN) -m habeas_model.funsd_kv study --funsd ../$(FUNSD_DIR) --check ../$(FUNSD_KV)
	$(MODEL_RUN) -m habeas_model.claims --check

funsd-study: funsd-fetch
	$(MODEL_RUN) -m habeas_model.funsd_kv study --funsd ../$(FUNSD_DIR) --out ../$(FUNSD_KV)
	$(MODEL_RUN) -m habeas_model.claims --write

# Re-record the OCR arm (locked `ocr` extra; about 15 CPU-minutes for 50 pages).
# The page-level OCR text stays under forge/data/ (gitignored); only the
# per-item predictions are written to results/.
funsd-ocr-record: funsd-fetch
	cd forge && uv sync --frozen --extra dev --extra ocr
	cd model && uv run --frozen --extra dev --extra ocr --project ../forge python -m habeas_model.funsd_kv \
		ocr-record --funsd ../$(FUNSD_DIR) --split test --out ../$(FUNSD_DIR)/ocr-rapidocr-test.jsonl
	$(MODEL_RUN) -m habeas_model.funsd_kv predict-ocr --funsd ../$(FUNSD_DIR) --split test \
		--record ../$(FUNSD_DIR)/ocr-rapidocr-test.jsonl \
		--out ../results/funsd-kv-ocr-layout-test.jsonl \
		--goldbox-out ../results/funsd-kv-ocr-goldbox-test.jsonl

# Re-record the vision-language rows. Not part of any other target: it needs
# torch and transformers (versions in the committed .meta.json files), which
# this repository does not install, and several CPU-hours. Resumable.
#   VLM_PY=/path/to/python-with-torch make funsd-vlm-record
funsd-vlm-record: funsd-fetch
	@test -n "$(VLM_PY)" || (echo "set VLM_PY to a python with torch and transformers" && exit 2)
	cd model && for c in image wrong_image blank_image; do \
		s=$$( [ $$c = image ] && echo "" || echo "-$$(echo $$c | tr _ -)" ); \
		$(VLM_PY) -m habeas_model.funsd_kv vlm-record --funsd ../$(FUNSD_DIR) --split test \
			--condition $$c --out ../results/funsd-kv-smolvlm500m-test$$s.jsonl || exit 1; done

# Key-shaped strings and cloud project ids must not be tracked.
privacy-gate:
	@git rev-parse --git-dir >/dev/null 2>&1 || (echo "privacy-gate: not a git checkout, nothing scanned" && exit 2)
	@! git grep -nIE '(hf_[A-Za-z0-9]{30,}|sk-[A-Za-z0-9]{20,}|AKIA[0-9A-Z]{16}|AIza[0-9A-Za-z_-]{35}|project-[0-9a-f]{8}-[0-9a-f]{4})' -- . ':!Makefile' \
		|| (echo "privacy-gate: key- or project-id-shaped string tracked" && exit 1)
	@echo "privacy-gate: clean"
