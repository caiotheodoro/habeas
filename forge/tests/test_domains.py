"""Process-local document-domain registry tests."""

from __future__ import annotations

import random

import pytest

from habeas_forge.domains import domain_names, get_domain, register_domain
from habeas_forge.generate import generate_packet, task
from habeas_forge.verify import verify


def test_builtin_domains_are_registered_and_cannot_be_replaced():
    assert domain_names()[:3] == ("fixed", "randomized", "v2")
    assert get_domain("fixed").description
    with pytest.raises(ValueError, match="already registered"):
        register_domain("fixed", get_domain("fixed").factory)


def test_minimal_custom_document_domain_extension():
    def custom_packet(rng, injections, avoid_missing_expiration):
        form = get_domain("fixed").factory(rng, injections, avoid_missing_expiration)
        form.name_section1 = "Registry Example"
        if not injections:
            form.name_section2 = form.name_section1
        return form

    name = "test-registry-fixed-names"
    if name not in domain_names():
        register_domain(name, custom_packet, "test extension")
    form = generate_packet(random.Random(0), [], domain=name)
    assert form.name_section1 == "Registry Example"
    assert verify(form).verdict == "PASS"
    gated = task(random.Random(0), seed=7600, n_violations=0, render=False, domain=name)
    assert gated.expected.verdict == "PASS"


def test_unknown_domain_error_names_live_registry():
    with pytest.raises(ValueError, match="unknown domain"):
        generate_packet(random.Random(0), [], domain="not-a-registered-domain")
