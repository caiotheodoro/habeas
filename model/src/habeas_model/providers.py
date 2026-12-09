"""In-process registry for benchmark-eval providers.

The registry stores factories, not live provider objects, so importing the
registry never imports torch, transformers, llama-cpp, or cloud SDKs. Those
imports happen only when a named provider is constructed. Registration is
process-local and additive: a name cannot be replaced in the same process.
"""

from __future__ import annotations

import re
from collections.abc import Callable
from dataclasses import dataclass
from typing import Any

from .dataset_builder import Provider

ProviderFactory = Callable[..., Provider]

_NAME = re.compile(r"^[a-z0-9][a-z0-9-]*$")


@dataclass(frozen=True)
class ProviderSpec:
    name: str
    factory: ProviderFactory
    description: str = ""


_REGISTRY: dict[str, ProviderSpec] = {}


def register_provider(name: str, factory: ProviderFactory,
                      description: str = "") -> ProviderSpec:
    """Register a provider factory and return its spec."""
    if not _NAME.fullmatch(name):
        raise ValueError(f"invalid provider name {name!r}")
    if name in _REGISTRY:
        raise ValueError(f"provider {name!r} is already registered")
    spec = ProviderSpec(name=name, factory=factory, description=description)
    _REGISTRY[name] = spec
    return spec


def get_provider(name: str) -> ProviderSpec:
    try:
        return _REGISTRY[name]
    except KeyError:
        raise KeyError(f"unknown provider {name!r}; expected one of {provider_names()}") from None


def create_provider(name: str, **kwargs: Any) -> Provider:
    """Construct a registered provider. Constructor arguments stay provider-
    specific; the registry deliberately does not invent a universal config."""
    return get_provider(name).factory(**kwargs)


def provider_names() -> tuple[str, ...]:
    return tuple(_REGISTRY)


def provider_specs() -> tuple[ProviderSpec, ...]:
    return tuple(_REGISTRY.values())


def _vertex(**kwargs: Any) -> Provider:
    from .vertex_provider import VertexProvider
    return VertexProvider(**kwargs)


def _local_hf(**kwargs: Any) -> Provider:
    from .local_provider import LocalHFProvider
    return LocalHFProvider(**kwargs)


def _llama_cpp(**kwargs: Any) -> Provider:
    from .open_model import LlamaCppProvider
    return LlamaCppProvider(**kwargs)


register_provider("vertex", _vertex,
                  "Vertex AI Gemini generateContent; requires gcloud auth")
register_provider("local-hf", _local_hf,
                  "local transformers Qwen plus a PEFT adapter; requires the train extra")
register_provider("llama-cpp", _llama_cpp,
                  "local GGUF through llama-cpp-python, which the caller installs")
