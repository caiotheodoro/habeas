# Extending habeas without editing core code

Habeas is a measurement-methodology artifact: a seeded generator, a frozen
deterministic oracle, and scorers. The oracle, scorers and violation
taxonomy are measurement instruments — anything that changed them would
invalidate the committed results. Extensions therefore compose *around*
the core rather than into it, through the registries in
`habeas_forge.ext`:

| Extension point | Registry | Protocol | Consumed by |
|---|---|---|---|
| rule | `habeas_forge.ext.RULES` | `callable(FormI9) -> list[Violation]` | `habeas_forge.ext.verify_extended` |
| reader | `habeas_forge.ext.READERS` | `callable(Task) -> dict[str, str]` | your assembly/scoring code, e.g. `habeas_model.i9_image.predict` |
| model backend | `habeas_forge.ext.BACKENDS` | object with `complete(system, user, image_b64) -> str` | `habeas_model.benchmark_eval.run_eval` |
| dataset | `habeas_forge.ext.DATASETS` | `callable() -> list[Task]` | your evaluation code |

Two registration paths:

1. **In code**: `register_rule("name", fn)` (and `register_reader`,
   `register_backend`, `register_dataset`).
2. **By entry point**, for a separately distributed package:
   `load_entry_points()` registers everything advertised under the
   `habeas.rules`, `habeas.readers`, `habeas.backends` and
   `habeas.datasets` groups. An advertisement whose object cannot be imported,
   instantiated (for a backend class), or validated as the required object shape
   is a warning, never an exception, so one bad advertisement cannot break
   plugin loading. Registration validates callability for rules, readers and
   datasets and the callable `complete` attribute for backends; it deliberately
   does not execute extension code, so a callable that raises when later run or
   returns malformed data remains the extension author's responsibility.
   `verify_extended` rejects a rule row that is not a `Violation`, or whose
   severity differs from the fixed contract severity for its type, rather than
   silently scoring it.

```toml
# in your own package's pyproject.toml
[project.entry-points."habeas.rules"]
my_rule = "my_package.rules:my_rule"
```

The tests `forge/tests/test_extensions.py` and
`model/tests/test_extensions.py` exercise every path below and pass
without any core edit.

## What extension cannot do

- **`verify()` never changes.** It is the frozen oracle every committed
  number cites. Registered rules apply only through `verify_extended`,
  whose output is the core verdict first, extension violations appended.
  The test-suite proves registration leaves `verify()` byte-identical.
- **The violation taxonomy is a contract** (`CONTRACTS.md`). Extension
  rules must reuse the existing `ViolationType` values and each type's fixed
  contract severity; a new type or a different severity is a contract change,
  not an extension.
- **Nothing here is legal validation.** An extension rule encodes its
  author's reading of a rule text, exactly like the core oracle — which
  has never been reviewed by a practitioner. Do not treat extension output
  as a compliance determination.

## Worked example: adding a rule

```python
from habeas_forge.ext import register_rule, verify_extended
from habeas_forge.schema import FormI9, Violation, ViolationType, Severity

def conservative_remote_rule(form: FormI9) -> list[Violation]:
    """Example only — an author's stricter reading, not validated law."""
    if form.remote_examination and form.audit_date >= "2027-01-01":
        return [Violation(type=ViolationType.REMOTE_EXAM_INVALID,
                          severity=Severity.HIGH, field="SECTION2.REMOTE",
                          observed="remote examination after 2026",
                          expected="in-person examination (toy rule)",
                          cfr="example — not a real citation",
                          correction="example")]
    return []

register_rule("conservative-remote", conservative_remote_rule)
verdict = verify_extended(form)   # core violations first, then this rule's
```

## Worked example: adding a reader

A reader maps a task to the field observations a scorer or assembler
consumes. The I9-IMG pipeline (`habeas_model.i9_image`) shows the shape:
readers produce `dict[str, str]` field values, `predict(fields)` assembles
them into a form and hands it to `verify()`.

```python
from habeas_forge.ext import register_reader

def constant_empty_reader(task):
    """Trivial reader: observes nothing. A real one reads OCR tokens or
    model completions — see habeas_model.i9_image.ocr_fields."""
    return {}

register_reader("constant-empty", constant_empty_reader)
```

## Worked example: adding a model backend

The eval loop `habeas_model.benchmark_eval.run_eval` owns prompting,
parsing, concurrency, checkpointing and scoring; a backend only answers
`complete(system, user, image_b64) -> str`. `model/tests/test_extensions.py`
proves a registered backend drives the real eval loop:

```python
from habeas_forge.ext import register_backend, BACKENDS
from habeas_model.benchmark_eval import run_eval

class MyBackend:
    def complete(self, system: str, user: str, image_b64: str) -> str:
        ...  # call your weights or API; return raw completion text
        return '{"verdict": "PASS", "violations": []}'

register_backend("mine", MyBackend())
summary = run_eval("tasks.jsonl", BACKENDS["mine"], "out/results.jsonl")
```

The two shipped implementations are `habeas_model.local_provider.LocalHFProvider`
(local transformers + PEFT) and `habeas_model.vertex_provider.VertexProvider`;
read them as reference implementations of the same protocol.

## Worked example: adding a dataset

```python
from habeas_forge.ext import register_dataset
from habeas_forge.cli import make_tasks

register_dataset("fixed-seed-42-small",
                 lambda: make_tasks(seed=42, n=20, render=False, domain="fixed"))
```

A dataset loader returns `list[habeas_forge.schema.Task]`. If tasks are
generated rather than loaded, prefer explicit seeds — the measurement
methodology this repository follows treats undocumented regeneration as a
defect, and extension datasets are no exception.
