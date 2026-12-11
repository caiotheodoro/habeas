# Rules for agents in habeas

- Frozen: `model/src/habeas_model/funsd_protocol.py`, `model/src/habeas_model/i9_protocol.py`, and every `*_protocol*.py` added later. A change is a new dated entry in `docs/DECISIONS.md`, never an edit after freeze.
- Seeds: 777 is a development set (`docs/DECISIONS.md`, 2026-12-01, Decision 4). 1009 is spent (2026-12-05). 3101–3103 are development seeds. A new test seed is generated only by its protocol's seed-spending command after the protocol tag is pushed.
- Numbers: every figure in `README.md` comes from the generated claims block (`python -m habeas_model.claims --check`); prose counts outside it fail the gate. Claims rows are four fields `(claim, status, evidence, qualifier)`; generated README/`docs/BENCHMARK.md` blocks are rewritten only by the generator. Keep `docs/RED-TEAM.md` at one attack per final claims row and keep `docs/RETRACTIONS.md` honest about withdrawn or superseded claims.
- Results JSONL files are gitignored by pattern; add intended evidence records with `git add -f`.
- Synthetic I-9 data only. Never use or commit a real form, real packet, employer data, employee data, customer trace, or secret. This repository is not legal advice (`README.md`, “Scope and limits”).
- Never write the withdrawn phrases listed in `model/tests/test_claims.py` except in a sentence that also says “withdrawn”, “not run”, or “not established”.
- `docs/DECISIONS.md` entries are append-only history. Do not rewrite entry text; only the generated marked index block may be refreshed by `python -m habeas_model.decisions_index --write`.
- Checks: `make validate`, `make results-check`, `make funsd-check`, `make i9-image-check`, `make privacy-gate`, and `make lint` when present. Run the narrowest relevant check first, then the broader gates.
- `make funsd-fetch` is the only FUNSD acquisition path; never commit corpus text, images, annotations, or the extracted corpus. Campaign work may use only an already present hash-verified local snapshot when fresh downloads are forbidden.
- GPU training and evaluation run on GCP (`cloud/gcp_spot.sh`, `cloud/gcp_rlvr.sh`, `docs/HANDOFF.md`); nothing in this repository trains locally.
- No outward uploads, releases, tags, or publication actions from an agent lane unless the owner explicitly authorizes that exact action.
