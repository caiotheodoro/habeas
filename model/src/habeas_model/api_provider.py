"""OpenAI-compatible provider interface machinery, not an executable provider.

This module deliberately performs no network I/O, reads no secret, and creates
no client object. It exists so the future owner-authorized frontier trigger has
an explicit configuration/admission boundary. Until owner approval, budget,
credential custody, price-page evidence, and input-modality documentation are
supplied as structured evidence, construction and use fail closed.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from .providers import register_provider

AUTHORIZATION_SCHEMA = "habeas.frontier-api-authorization/v1"
REQUIRED_AUTHORIZATION_KEYS = {
    "schema", "owner_approval", "budget", "credential_custody", "price_pages", "image_input_docs",
}


@dataclass(frozen=True)
class ApiAuthorization:
    """Machine-checkable evidence references; none is itself a secret."""
    owner_approval: str
    budget: str
    credential_custody: str
    price_pages: tuple[dict[str, str], ...]
    image_input_docs: tuple[dict[str, str], ...]
    schema: str = AUTHORIZATION_SCHEMA

    def as_dict(self) -> dict[str, Any]:
        return {
            "schema": self.schema,
            "owner_approval": self.owner_approval,
            "budget": self.budget,
            "credential_custody": self.credential_custody,
            "price_pages": list(self.price_pages),
            "image_input_docs": list(self.image_input_docs),
        }


def authorization_errors(authorization: dict[str, Any] | None, *, image_input: bool) -> list[str]:
    """Fail-closed authorization validation. Strings are evidence references,
    not approvals invented by this module."""
    errors: list[str] = []
    if authorization is None:
        return ["frontier authorization evidence is absent"]
    if not isinstance(authorization, dict):
        return ["frontier authorization evidence is not an object"]
    if set(authorization) != REQUIRED_AUTHORIZATION_KEYS:
        errors.append("frontier authorization keys differ from the required schema")
    if authorization.get("schema") != AUTHORIZATION_SCHEMA:
        errors.append("frontier authorization schema is wrong")
    for key in ("owner_approval", "budget", "credential_custody"):
        if not isinstance(authorization.get(key), str) or not authorization[key].strip():
            errors.append(f"frontier authorization {key} is absent")
    for key in ("price_pages", "image_input_docs"):
        value = authorization.get(key)
        if not isinstance(value, list) or not value:
            errors.append(f"frontier authorization {key} has no recorded evidence")
            continue
        for i, entry in enumerate(value):
            if not isinstance(entry, dict) or not entry.get("url") or not entry.get("accessed"):
                errors.append(f"frontier authorization {key}[{i}] lacks URL/access date")
    if image_input and not authorization.get("image_input_docs"):
        errors.append("image input support is not documented")
    return errors


class OpenAICompatibleProvider:
    """Interface shell only. Construction validates evidence; generation always refuses."""

    def __init__(self, *, model: str, authorization: dict[str, Any] | None = None,
                 image_input: bool = False, endpoint: str | None = None) -> None:
        errors = authorization_errors(authorization, image_input=image_input)
        if not model or not isinstance(model, str):
            errors.append("model is absent")
        if endpoint is not None and (not isinstance(endpoint, str) or not endpoint.startswith("https://")):
            errors.append("endpoint must be an https URL when supplied")
        if errors:
            raise RuntimeError("frontier API provider refuses construction: " + "; ".join(errors))
        self.model = model
        self.endpoint = endpoint
        self.authorization_schema = authorization["schema"] if authorization else None

    def generate(self, *_args: Any, **_kwargs: Any) -> str:
        raise RuntimeError(
            "frontier API execution is outside the prefreeze machinery boundary; "
            "no network client, credential, or API call is implemented here"
        )

    def complete(self, *_args: Any, **_kwargs: Any) -> str:
        return self.generate(*_args, **_kwargs)


def _openai_compatible(**kwargs: Any) -> OpenAICompatibleProvider:
    return OpenAICompatibleProvider(**kwargs)


try:
    register_provider("openai-compat", _openai_compatible,
                      "interface-only frontier configuration; no network or secret use")
except ValueError:
    # Importing twice in one process must not replace the first registration.
    pass
