"""Extension points for habeas: user-registered rules, readers, model
backends and datasets, added without editing core code.

The core oracle, scorers and generator never consult these registries, so
nothing registered here can change a committed measurement. Extensions
compose *around* the core:

- a rule is `callable(FormI9) -> list[Violation]`; `verify_extended` runs
  the core `verify()` first and appends what registered rules return;
- a reader is `callable(Task) -> dict[str, str]` mapping a task to the
  observed field values a scorer or assembler consumes (see
  `habeas_model.i9_image.predict` for how observations are scored);
- a backend is any object with `complete(system, user, image_b64) -> str`,
  the provider protocol `habeas_model.benchmark_eval.run_eval` consumes;
- a dataset is `callable() -> list[Task]` (or a path-reading callable).

Third-party packages can advertise extensions through entry points in the
`habeas.rules`, `habeas.readers`, `habeas.backends` and `habeas.datasets`
groups; `load_entry_points()` registers them. See docs/EXTENSIONS.md for
worked examples.
"""

from __future__ import annotations

import warnings
from importlib import metadata
from typing import Callable

from .schema import FormI9, Task, Verdict, Violation
from .verify import _SEV, verify

Rule = Callable[[FormI9], list[Violation]]
Reader = Callable[[Task], dict[str, str]]
DatasetLoader = Callable[[], list[Task]]

RULES: dict[str, Rule] = {}
READERS: dict[str, Reader] = {}
BACKENDS: dict[str, object] = {}
DATASETS: dict[str, DatasetLoader] = {}

_GROUPS = {
    "habeas.rules": RULES,
    "habeas.readers": READERS,
    "habeas.backends": BACKENDS,
    "habeas.datasets": DATASETS,
}


def _register(registry: dict, kind: str, name: str, obj) -> None:
    if name in registry and registry[name] is not obj:
        warnings.warn(f"{kind} {name!r} re-registered; the new object replaces the old",
                      stacklevel=3)
    registry[name] = obj


def _require_callable(kind: str, obj) -> None:
    """Reject an object that cannot satisfy a callable extension protocol.

    Registration cannot know whether the object will return well-formed data
    without executing user code, and registration deliberately does not execute
    it. It can and must reject objects that are not callable at all; otherwise a
    bad plugin would register silently and fail only in a later evaluation run.
    """
    if not callable(obj):
        raise TypeError(f"a {kind} extension must be callable, got {type(obj).__name__}")


def register_rule(name: str, rule: Rule) -> None:
    """Register an extra rule. It applies only through `verify_extended`;
    `verify()` is the frozen oracle and is not modified by registration."""
    _require_callable("rule", rule)
    _register(RULES, "rule", name, rule)


def register_reader(name: str, reader: Reader) -> None:
    _require_callable("reader", reader)
    _register(READERS, "reader", name, reader)


def register_backend(name: str, backend: object) -> None:
    """Register a model backend. It must expose
    `complete(system: str, user: str, image_b64: str) -> str`."""
    if not callable(getattr(backend, "complete", None)):
        raise TypeError("a backend must expose complete(system, user, image_b64)")
    _register(BACKENDS, "backend", name, backend)


def register_dataset(name: str, loader: DatasetLoader) -> None:
    _require_callable("dataset", loader)
    _register(DATASETS, "dataset", name, loader)


_REGISTRARS = {
    "habeas.rules": register_rule,
    "habeas.readers": register_reader,
    "habeas.datasets": register_dataset,
}


def load_entry_points() -> dict[str, list[str]]:
    """Register everything advertised under the `habeas.*` entry-point
    groups. Returns what was loaded. An advertisement that cannot be imported,
    instantiated (for a backend class), or validated as the required object
    shape is a warning, not an exception, so one bad plugin cannot break plugin
    loading. Loading does not execute extension callables, so this is not a
    guarantee that a registered callable will succeed when later run."""
    loaded: dict[str, list[str]] = {g: [] for g in _GROUPS}
    for group in _GROUPS:
        for ep in metadata.entry_points(group=group):
            try:
                obj = ep.load()
                if group == "habeas.backends":
                    register_backend(ep.name, obj() if isinstance(obj, type) else obj)
                else:
                    _REGISTRARS[group](ep.name, obj)
                loaded[group].append(ep.name)
            except Exception as e:  # noqa: BLE001 - a plugin must not kill the host
                warnings.warn(f"entry point {group}:{ep.name} failed to load: {e}",
                              stacklevel=2)
    return loaded


def verify_extended(form: FormI9, verify_fn=verify,
                    rules: dict[str, Rule] | None = None) -> Verdict:
    """`verify()` plus any registered extra rules. Core violations come
    first and are byte-identical to `verify()`'s output; extension
    violations are appended in registration order. The verdict is FLAG if
    either half flags."""
    base = verify_fn(form)
    extra: list[Violation] = []
    for name, rule in (rules if rules is not None else RULES).items():
        for v in rule(form):
            if not isinstance(v, Violation):
                raise TypeError(f"rule {name!r} returned a non-Violation: {v!r}")
            contract_severity = _SEV.get(v.type)
            if contract_severity is not None and v.severity != contract_severity:
                raise ValueError(
                    f"rule {name!r} returned {v.type.value} with severity "
                    f"{v.severity.value}; the contract fixes it as {contract_severity.value}")
            extra.append(v)
    violations = list(base.violations) + extra
    return Verdict(verdict="FLAG" if violations else "PASS", violations=violations)


def clear_registry() -> None:
    """Test isolation helper: drop every registration."""
    for registry in (RULES, READERS, BACKENDS, DATASETS):
        registry.clear()
