"""Minimal process-local extension example for the packaged research APIs.

It registers one synthetic document domain and one benchmark provider, then
uses both through the registries. It changes no oracle, scorer, benchmark,
or committed evidence. Run after installing the two local projects:

    pip install ./forge ./model
    python examples/minimal_extension.py
"""

from __future__ import annotations

import json
import random

from habeas_forge.domains import domain_names, get_domain, register_domain
from habeas_forge.generate import task as generate_task
from habeas_forge.schema import ViolationType
from habeas_model.providers import create_provider, provider_names, register_provider

DOMAIN = "example-fixed-names"
PROVIDER = "example-canned-pass"


def example_packet(rng, injections, avoid_missing_expiration):
    """A tiny domain extension: the fixed domain with one stable synthetic
    name. Violation injection and the oracle gate stay exactly where they are;
    this example deliberately does not weaken either."""
    form = get_domain("fixed").factory(rng, injections, avoid_missing_expiration)
    form.name_section1 = "Example Person"
    if ViolationType.DATA_INCONSISTENT not in set(injections):
        form.name_section2 = form.name_section1
    return form


class CannedPassProvider:
    def complete(self, system: str, user: str, image_b64: str = "") -> str:
        return json.dumps({"verdict": "PASS", "violations": []})


def main() -> None:
    if DOMAIN not in domain_names():
        register_domain(DOMAIN, example_packet,
                        "documentation example: fixed domain with stable synthetic names")
    if PROVIDER not in provider_names():
        register_provider(PROVIDER, lambda **kwargs: CannedPassProvider(),
                          "documentation example: always emits valid PASS JSON")

    example_task = generate_task(random.Random(0), seed=7600, n_violations=0,
                                 render=False, domain=DOMAIN)
    provider = create_provider(PROVIDER)
    print(json.dumps({
        "domain": DOMAIN,
        "domain_verdict": example_task.expected.verdict,
        "provider": PROVIDER,
        "provider_completion": provider.complete("system", "user"),
    }, sort_keys=True))


if __name__ == "__main__":
    main()
