"""Development-only determinism checks for synthetic layout stress variants."""

import hashlib
import io

import pytest
from PIL import Image

from habeas_forge.cli import make_tasks
from habeas_forge.i9_layout import PAGE, render_i9_page
from habeas_forge.i9_layout_variants import (
    LADDER_VARIANTS,
    LayoutVariant,
    render_variant_page,
    transform_page_png,
    variant_by_name,
)

# A development seed only. This test renders no held-out task and records no result.
DEV_SEED = 3103


def _dev_form():
    return make_tasks(DEV_SEED, 1, False, "v2")[0].form


def test_zero_variant_is_exactly_the_base_canonical_page() -> None:
    form = _dev_form()
    base = render_i9_page(form, 0.0)
    clean = variant_by_name("L0-clean")
    assert render_variant_page(form, clean) == base
    assert transform_page_png(base, clean) == base


def test_every_ladder_variant_is_byte_deterministic() -> None:
    form = _dev_form()
    hashes = []
    for variant in LADDER_VARIANTS:
        a = render_variant_page(form, variant)
        b = render_variant_page(form, variant)
        assert a == b, variant.name
        assert Image.open(io.BytesIO(a)).size == PAGE
        hashes.append(hashlib.sha256(a).hexdigest())
    assert len(set(hashes)) == len(LADDER_VARIANTS)


def test_transform_is_deterministic_for_identical_variant_objects() -> None:
    form = _dev_form()
    base = render_i9_page(form, 0.0)
    spec = dict(name="L9-dev-check", translate_x=3, translate_y=-2, rotate_degrees=0.2,
                scale=0.98, blur_radius=0.2, brightness=1.01, contrast=0.98,
                noise_sigma=2.0, jpeg_quality=90, noise_seed=85)
    a = transform_page_png(base, LayoutVariant(**spec))
    b = transform_page_png(base, LayoutVariant(**spec))
    assert a == b
    assert a != base


def test_noise_seed_is_explicitly_part_of_the_bytes() -> None:
    form = _dev_form()
    base = render_i9_page(form, 0.0)
    common = dict(name="L9-dev-check", noise_sigma=2.0)
    a = transform_page_png(base, LayoutVariant(**common, noise_seed=1))
    b = transform_page_png(base, LayoutVariant(**common, noise_seed=2))
    assert a != b


@pytest.mark.parametrize("kwargs", [
    {"translate_x": 81},
    {"rotate_degrees": 3.1},
    {"scale": 0.89},
    {"blur_radius": 1.6},
    {"brightness": 0.74},
    {"contrast": 1.21},
    {"noise_sigma": 18.1},
    {"jpeg_quality": 34},
    {"noise_seed": 1},
])
def test_variant_bounds_are_closed_and_explicit(kwargs) -> None:
    with pytest.raises(ValueError):
        LayoutVariant(name="L9-dev-check", **kwargs).validate()


def test_unknown_variant_is_not_silently_created() -> None:
    with pytest.raises(KeyError):
        variant_by_name("L9-not-a-registered-arm")
