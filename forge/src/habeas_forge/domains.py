"""In-process registry for synthetic document domains.

A domain factory receives the seeded RNG, the violation types the generator
intends to inject, and the fail-closed missing-expiration flag. It returns a
`FormI9`; the oracle gate in `generate.task` remains the only arbiter of
whether the injected labels are the labels the oracle derives. Registration
is process-local and additive: a registered name cannot be replaced, so an
extension cannot silently change a built-in domain or a previously registered
experiment in the same process.
"""

from __future__ import annotations

import random
import re
from collections.abc import Callable
from dataclasses import dataclass

from .schema import FormI9, ViolationType

DocumentDomainFactory = Callable[
    [random.Random, list[ViolationType], bool], FormI9
]

_NAME = re.compile(r"^[a-z0-9][a-z0-9-]*$")


@dataclass(frozen=True)
class DocumentDomain:
    name: str
    factory: DocumentDomainFactory
    description: str = ""


_REGISTRY: dict[str, DocumentDomain] = {}


def register_domain(name: str, factory: DocumentDomainFactory,
                    description: str = "") -> DocumentDomain:
    """Register a new synthetic document domain and return its spec.

    Names are lowercase hyphenated tokens. Re-registration, even with the
    same factory, is an error rather than a silent no-op: duplicate registry
    setup is almost always an import-order mistake in an experiment.
    """
    if not _NAME.fullmatch(name):
        raise ValueError(f"invalid domain name {name!r}")
    if name in _REGISTRY:
        raise ValueError(f"document domain {name!r} is already registered")
    spec = DocumentDomain(name=name, factory=factory, description=description)
    _REGISTRY[name] = spec
    return spec


def get_domain(name: str) -> DocumentDomain:
    try:
        return _REGISTRY[name]
    except KeyError:
        raise KeyError(f"unknown domain {name!r}; expected one of {domain_names()}") from None


def domain_names() -> tuple[str, ...]:
    return tuple(_REGISTRY)


def domain_specs() -> tuple[DocumentDomain, ...]:
    return tuple(_REGISTRY.values())
