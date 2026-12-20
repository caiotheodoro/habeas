# All targets run on Linux and macOS from a fresh clone. `forge/.python-version`
# pins CPython 3.11; `forge/uv.lock` pins the shared local dev environment.
# `model/uv.lock` pins the model project's own resolution (including the lazy
# training extra) and is freshness-checked here, but the model test suite and
# floors script need only the forge environment (pydantic, pillow, numpy,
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
FUNSD_KV2 := results/funsd-kv2-study.json
KIE_H2H := results/kie-h2h.json
PRIOR_OVERLAP := results/prior-benchmark-overlap.json
STAKES := results/stakes.json
FUNSD_DIR := $(DATA)/funsd
I9_IMG := results/i9-image-study.json
# I9-IMG (docs/I9-IMAGE.md): dev rehearsal seed 3101, test seed 1009.
I9_DEV := --seed 3101 --n 60 --vlm-n 6
I9_TEST := --seed 1009 --n 120
MANIFEST_FILES := data/golden.jsonl data/pilot-seed7-n2000.jsonl data/train.jsonl data/val.jsonl \
	data/r0-seed2777.jsonl data/r-pool-seed2025-n2000.jsonl data/r-train.jsonl data/r-val.jsonl
OPEN_MODEL := results/open-model-qwen2.5-1.5b-q4km-golden60.jsonl
# Empty when no completions are committed: the study then has no open-model row.
OPEN_MODEL_ARG := $(if $(wildcard $(OPEN_MODEL)),../$(OPEN_MODEL),)

.PHONY: sync lock-check validate study data bench results results-check privacy-gate ocr-record lint \
	funsd-fetch funsd-check fkv2-check funsd-study funsd-ocr-record funsd-vlm-record \
	i9-image-check i9-image-study i9-image-dev i9-image-pages i9-image-ocr-record \
	i9-image-vlm-record i9-image-2-check i9-image-2-replay i9-image-3-replay h2h-check prior-overlap-check stakes stakes-check evidence-matrix-check adversarial-check oracle-construct-floor-check

sync:
	cd forge && uv sync --frozen --extra dev
	@if [ "$$(uname)" = "Darwin" ]; then chflags -R nohidden forge/.venv; fi

# Ruff and mypy over both packages. The forge environment is the single locked
# dev environment used by both packages.
lint:
	cd forge && uv run --frozen --extra dev ruff check src tests
	cd model && uv run --frozen --extra dev --project ../forge ruff check src tests
	cd forge && uv run --frozen --extra dev mypy src
	cd model && uv run --frozen --extra dev --project ../forge mypy src/habeas_model/funsd_items.py src/habeas_model/funsd_metrics.py src/habeas_model/funsd_ocr.py src/habeas_model/funsd_kie.py src/habeas_model/funsd_kie_core.py src/habeas_model/funsd_protocol_2.py src/habeas_model/funsd_report.py src/habeas_model/funsd_privacy.py src/habeas_model/evidence_matrix.py src/habeas_model/i9_common.py src/habeas_model/i9_read.py src/habeas_model/i9_score.py src/habeas_model/i9_report.py src/habeas_model/i9_compute.py src/habeas_model/i9_boundary_analysis.py src/habeas_model/domain_report.py src/habeas_model/robustness_report.py src/habeas_model/claims_rows.py

# Lock freshness is part of offline validation. `--offline` forbids a network
# fallback while both committed locks are checked.
lock-check:
	cd forge && uv lock --check --offline --quiet
	cd model && uv lock --check --offline --quiet

# Both suites. forge: generator, oracle, scorers, contamination. model: dataset
# builder, eval loop, reward, floors, and the doc-vs-artifact claim checks.
validate: lock-check lint
	$(FORGE_RUN) -m pytest -q
	$(MODEL_RUN) -m pytest -q

# The 400-task smoke pilot (prints the FLAG count; writes forge/data/pilot.jsonl).
study:
	$(FORGE_RUN) -m habeas_forge.cli pilot --seed 7 --n 400 --oracle legacy-missing-expiration

# Regenerate the gitignored data the committed results/ were measured on:
# golden (seed 777, n=1000) and the seed-7 pool (n=2000) split into train/val.
# About 11 CPU-minutes; rendering dominates.
data: $(GOLDEN) $(TRAIN) $(R_EVAL) $(R_TRAIN)

$(R_EVAL):
	$(FORGE_RUN) -m habeas_forge.cli pilot --seed 2777 --n 1000 --domain randomized --oracle legacy-missing-expiration --out data/r0-seed2777.jsonl

$(R_POOL):
	$(FORGE_RUN) -m habeas_forge.cli pilot --seed 2025 --n 2000 --domain randomized --oracle legacy-missing-expiration --no-render \
		--out data/r-pool-seed2025-n2000.jsonl

$(R_TRAIN): $(R_POOL)
	$(FORGE_RUN) -m habeas_forge.cli split --pilot data/r-pool-seed2025-n2000.jsonl \
		--out-train data/r-train.jsonl --out-val data/r-val.jsonl

$(GOLDEN):
	$(FORGE_RUN) -m habeas_forge.cli pilot --seed 777 --n 1000 --oracle legacy-missing-expiration --out data/golden.jsonl

$(POOL):
	$(FORGE_RUN) -m habeas_forge.cli pilot --seed 7 --n 2000 --oracle legacy-missing-expiration --out data/pilot-seed7-n2000.jsonl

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
	$(MODEL_RUN) -m habeas_model.r0_corrected_analysis --out ../results/r0-instance-corrected-analysis.json
	$(MODEL_RUN) -m habeas_model.claims --write

# Regenerate and fail on any difference from the committed artifacts (CI runs this).
results-check: data
	$(FORGE_RUN) -m habeas_forge.cli manifest $(MANIFEST_FILES) --check ../$(MANIFEST)
	$(MODEL_RUN) -m habeas_model.baselines run --check ../$(FLOORS)
	$(FORGE_RUN) -m habeas_forge.cli leakprobe --train data/train.jsonl --eval-file data/golden.jsonl \
		--structural --pool data/pilot-seed7-n2000.jsonl --check ../$(CONTAM)
	$(MODEL_RUN) -m habeas_model.robustness run --completions "$(OPEN_MODEL_ARG)" --check ../$(ROBUST)
	$(MODEL_RUN) -m habeas_model.domain_study run --check ../$(DOMAIN)
	$(MODEL_RUN) -m habeas_model.r0_corrected_analysis --check ../results/r0-instance-corrected-analysis.json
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
	$(MODEL_RUN) -m habeas_model.funsd_privacy --check ../results/funsd-derived-privacy.json
	$(MAKE) fkv2-check
	$(MODEL_RUN) -m habeas_model.claims --check

# F-KV 2.0 replay rescores the registered committed records. It calls no model
# and no OCR engine.
fkv2-check: funsd-fetch
	$(MODEL_RUN) -m habeas_model.funsd_kie study --funsd ../$(FUNSD_DIR) --check ../$(FUNSD_KV2)
	$(MODEL_RUN) -m habeas_model.funsd_kie h2h --check ../$(KIE_H2H)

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

# I9-IMG: readers of an I-9-layout page, scored through verify()
# (docs/I9-IMAGE.md). `i9-image-check` regenerates the tasks from their seed,
# re-renders every page and compares its sha256 with the committed manifest,
# rescores the committed OCR tokens and model completions, and fails on any
# difference from the committed study. It calls no engine and no model, and
# it does not spend the test seed: the committed task file is what the seed
# generates, and the check says so or fails.
i9-image-check:
	$(MODEL_RUN) -m habeas_model.i9_image study $(I9_DEV) --verify-pages --check ../results/i9-image/dev-study.json
	@if [ -f $(I9_IMG) ]; then \
		cd model && uv run --frozen --extra dev --project ../forge python -m habeas_model.i9_image \
			study --verify-pages --check ../$(I9_IMG); \
	else echo "i9-image-check: $(I9_IMG) is not committed; seed 1009 was spent in the committed study and cannot be treated as fresh"; fi
	$(MODEL_RUN) -m habeas_model.corrected_analysis --check ../results/i9-image-corrected-analysis.json
	$(MODEL_RUN) -m habeas_model.i9_boundary_analysis --check ../results/i9-image-boundary-analysis.json
	$(MODEL_RUN) -m habeas_model.claims --check

i9-image-study:
	$(MODEL_RUN) -m habeas_model.i9_image study --out ../$(I9_IMG)
	$(MODEL_RUN) -m habeas_model.claims --write

i9-image-dev:
	$(MODEL_RUN) -m habeas_model.i9_image study $(I9_DEV) --out ../results/i9-image/dev-study.json

# Re-record the OCR comparator from the committed task file (locked `ocr`
# extra; about 15 CPU-seconds a page). The pages are re-rendered into
# forge/data/i9-image/ (gitignored) and must hash to the manifest. Delete the
# .ocr-template.jsonl file first to re-record from nothing. `pages` refuses
# to write the test seed's task file a second time; `render-pages` re-renders
# the committed task file and generates nothing.
i9-image-pages:
	$(MODEL_RUN) -m habeas_model.i9_image render-pages $(I9_TEST)

i9-image-ocr-record: i9-image-pages
	cd forge && uv sync --frozen --extra dev --extra ocr
	cd model && uv run --frozen --extra dev --extra ocr --project ../forge python -m habeas_model.i9_image \
		ocr-record $(I9_TEST)

# Re-record the model rows. Needs torch and transformers (versions in the
# committed .meta.json files), which this repository does not install.
#   VLM_PY=/path/to/python-with-torch make i9-image-vlm-record
i9-image-vlm-record: i9-image-pages
	@test -n "$(VLM_PY)" || (echo "set VLM_PY to a python with torch and transformers" && exit 2)
	cd model && $(VLM_PY) -m habeas_model.i9_image vlm-record --blank
	cd model && $(VLM_PY) -m habeas_model.i9_image vlm-record $(I9_TEST) --vlm-n 40

# I9-IMG 2 and head-to-head prefreeze checks are offline admission/replay
# surfaces only. They intentionally fail closed while real post-freeze records
# and artifacts are absent; no model, OCR, network, endpoint, seed generation,
# or outcome fabrication occurs.
i9-image-2-check:
	$(MODEL_RUN) -m habeas_model.i9_image_2 study --verify-pages --check ../results/i9-image-2-study.json

# Replay of the registered I9-IMG 2 and I9-IMG 2R studies from the admitted
# records. Run from the repository root: the seed-file custody check resolves
# its path from there (docs/DECISIONS.md, 2026-12-19).
i9-image-2-replay:
	PYTHONPATH=model/src uv run --frozen --extra dev --project forge python -m habeas_model.i9_image_2 study --results results --check results/i9-image-2-study.json
	PYTHONPATH=model/src uv run --frozen --extra dev --project forge python -m habeas_model.i9_image_2r study --results results --check results/i9-image-2r-study.json
	PYTHONPATH=model/src uv run --frozen --extra dev --project forge python -m habeas_model.i9_image_2r_breakdown --results results --check results/i9-image-2r-breakdown.json
	PYTHONPATH=model/src uv run --frozen --extra dev --project forge python -m habeas_model.paper --check

# I9-IMG 3: recompute the seed-5521 study from the admitted records. Run from the repository root.
i9-image-3-replay:
	PYTHONPATH=model/src uv run --frozen --extra dev --project forge python -m habeas_model.i9_image_3 --results results --check results/i9-image-3-study.json
	PYTHONPATH=model/src uv run --frozen --extra dev --project forge python -m habeas_model.i9_attribution --results results --check results/i9-attribution.json
	PYTHONPATH=model/src uv run --frozen --extra dev --project forge python -m habeas_model.paper --check

h2h-check:
	$(MODEL_RUN) -m habeas_model.head_to_head run --data ../$(DATA) --check ../results/head-to-head.json

# Replication of the published FUNSD template-overlap figure. This target
# uses the sha256-pinned local fetch path; it never writes corpus text.
prior-overlap-check: funsd-fetch
	$(MODEL_RUN) -m habeas_model.prior_overlap study --funsd ../$(FUNSD_DIR) \
		$(if $(SROIE_DIR),--sroie $(SROIE_DIR),) --check ../$(PRIOR_OVERLAP)
	$(MODEL_RUN) -m habeas_model.claims --check

# Descriptive reviewer-time and penalty-dollar stakes on already spent/dev sets.
stakes: data
	$(MODEL_RUN) -m habeas_model.stakes run --out ../$(STAKES) --write-readme

stakes-check: data
	$(MODEL_RUN) -m habeas_model.stakes run --check ../$(STAKES)

# Byte-check the frozen adversarial input-label instrument. This calls no model
# and creates no outcome; prediction-row scoring machinery is tested in validate.
adversarial-check:
	$(MODEL_RUN) -m habeas_model.adversarial_prefreeze --check ../results/adversarial-suite.json

# Byte-check the deterministic OCF-1 comparator/construct artifact. This calls no
# model, OCR, network, endpoint, cloud, or external acquisition.
oracle-construct-floor-check:
	$(MODEL_RUN) -m habeas_model.oracle_construct_floor_study --check ../results/oracle-construct-floor-study.json

# Offline evidence-ceiling map only: this hashes existing cited files and
# byte-checks the generated matrix/docs. It does not rerun heavyweight
# measurements, fetch external data, call inference, or inspect live CI state.
evidence-matrix-check:
	$(MODEL_RUN) -m habeas_model.evidence_matrix --check

# Key-shaped strings and cloud project ids must not be tracked.
privacy-gate:
	@git rev-parse --git-dir >/dev/null 2>&1 || (echo "privacy-gate: not a git checkout, nothing scanned" && exit 2)
	@! git grep -nIE '(hf_[A-Za-z0-9]{30,}|sk-[A-Za-z0-9]{20,}|AKIA[0-9A-Z]{16}|AIza[0-9A-Za-z_-]{35}|project-[0-9a-f]{8}-[0-9a-f]{4})' -- . ':!Makefile' \
		|| (echo "privacy-gate: key- or project-id-shaped string tracked" && exit 1)
	@echo "privacy-gate: clean"
