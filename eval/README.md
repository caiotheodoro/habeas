# Habeas eval harness

Deterministic golden harness; core metrics are oracle-scored
(`forge/src/habeas_forge/score.py`, strict and contract scorers side by
side). `make validate` runs `forge/tests/` and `model/tests/`.

No-model floors and ceiling: `make bench`
(`model/src/habeas_model/baselines.py`), committed as
`results/floors-golden-seed777.json`. A model row is read beside that table
or not at all.

Residual prose may use a pairwise LLM judge per CONTRACTS §7 (not built).
