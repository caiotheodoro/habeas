"""Deterministic synthetic stress variants for the existing I-9-layout renderer.

This module is implementation scaffolding for a pre-freeze robustness-ladder
design. It is not a registered protocol, does not spend a seed, and does not
measure anything. The transformations are synthetic page stresses only: they
are not scans, photographs, handwriting, or real-world external-validity
evidence.
"""

from __future__ import annotations

import io
from dataclasses import dataclass

import numpy as np
from PIL import Image, ImageEnhance, ImageFilter

from .generate import canonicalize_png
from .i9_layout import PAGE, render_i9_page
from .schema import FormI9


@dataclass(frozen=True)
class LayoutVariant:
    """A deterministic page-level stress transform.

    Geometry is applied before photometric/compression stress. `noise_seed`
    is explicit so a future development renderer can reproduce bytes without
    consuming a task/test seed. All lengths are pixels on the fixed 150-dpi
    synthetic page.
    """

    name: str
    translate_x: int = 0
    translate_y: int = 0
    rotate_degrees: float = 0.0
    scale: float = 1.0
    blur_radius: float = 0.0
    brightness: float = 1.0
    contrast: float = 1.0
    noise_sigma: float = 0.0
    jpeg_quality: int | None = None
    noise_seed: int = 0

    def validate(self) -> None:
        if not self.name or not self.name.startswith("L"):
            raise ValueError("variant name must be a non-empty ladder label beginning with L")
        if abs(self.translate_x) > 80 or abs(self.translate_y) > 80:
            raise ValueError("translation outside the bounded synthetic-stress range")
        if abs(self.rotate_degrees) > 3.0:
            raise ValueError("rotation outside the bounded synthetic-stress range")
        if not 0.90 <= self.scale <= 1.05:
            raise ValueError("scale outside the bounded synthetic-stress range")
        if not 0.0 <= self.blur_radius <= 1.5:
            raise ValueError("blur outside the bounded synthetic-stress range")
        if not 0.75 <= self.brightness <= 1.15 or not 0.70 <= self.contrast <= 1.20:
            raise ValueError("brightness/contrast outside the bounded synthetic-stress range")
        if not 0.0 <= self.noise_sigma <= 18.0:
            raise ValueError("noise outside the bounded synthetic-stress range")
        if self.jpeg_quality is not None and not 35 <= self.jpeg_quality <= 100:
            raise ValueError("jpeg quality outside the bounded synthetic-stress range")
        if self.noise_sigma == 0.0 and self.noise_seed != 0:
            raise ValueError("a noise seed with zero noise sigma is ambiguous")


# Draft ladder labels only. They are implementation scaffolding for the
# pre-freeze document and are not arms frozen by a maintainer.
LADDER_VARIANTS: tuple[LayoutVariant, ...] = (
    LayoutVariant(name="L0-clean"),
    LayoutVariant(name="L1-placement", translate_x=12, translate_y=-9, scale=0.985),
    LayoutVariant(name="L2-imaging-mild", rotate_degrees=0.35, blur_radius=0.25,
                  brightness=0.97, contrast=0.92, jpeg_quality=88),
    LayoutVariant(name="L3-combined-moderate", translate_x=-18, translate_y=14,
                  rotate_degrees=-0.8, scale=0.965, blur_radius=0.55,
                  brightness=1.04, contrast=0.84, noise_sigma=5.0,
                  jpeg_quality=72, noise_seed=850003),
    LayoutVariant(name="L4-combined-high", translate_x=28, translate_y=24,
                  rotate_degrees=1.6, scale=0.94, blur_radius=1.0,
                  brightness=0.88, contrast=0.76, noise_sigma=11.0,
                  jpeg_quality=52, noise_seed=850004),
)


def variant_by_name(name: str) -> LayoutVariant:
    """Return a draft ladder variant by exact label."""
    for variant in LADDER_VARIANTS:
        if variant.name == name:
            return variant
    raise KeyError(f"unknown layout variant {name!r}")


def _centered_original_size(img: Image.Image, scale: float) -> Image.Image:
    if scale == 1.0:
        return img
    width, height = img.size
    resized = img.resize((round(width * scale), round(height * scale)),
                         resample=Image.Resampling.BICUBIC)
    out = Image.new("RGB", img.size, "white")
    out.paste(resized, ((width - resized.width) // 2, (height - resized.height) // 2))
    return out


def transform_page_png(png: bytes, variant: LayoutVariant) -> bytes:
    """Apply one bounded synthetic stress transform to canonical PNG bytes.

    The output is a canonicalized PNG of the original page dimensions. The
    function is deterministic for identical input bytes and variant values.
    """
    variant.validate()
    img = Image.open(io.BytesIO(png)).convert("RGB")
    if img.size != PAGE:
        raise ValueError(f"expected synthetic I-9 page size {PAGE}, got {img.size}")

    if variant.translate_x or variant.translate_y:
        moved = Image.new("RGB", img.size, "white")
        moved.paste(img, (variant.translate_x, variant.translate_y))
        img = moved
    if variant.rotate_degrees:
        img = img.rotate(variant.rotate_degrees, resample=Image.Resampling.BICUBIC,
                         expand=False, fillcolor="white")
    img = _centered_original_size(img, variant.scale)
    if variant.blur_radius:
        img = img.filter(ImageFilter.GaussianBlur(radius=variant.blur_radius))
    if variant.brightness != 1.0:
        img = ImageEnhance.Brightness(img).enhance(variant.brightness)
    if variant.contrast != 1.0:
        img = ImageEnhance.Contrast(img).enhance(variant.contrast)
    if variant.noise_sigma:
        arr = np.array(img).astype(np.float32)
        arr += np.random.RandomState(variant.noise_seed).normal(
            0.0, variant.noise_sigma, arr.shape)
        img = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))
    if variant.jpeg_quality is not None:
        buf = io.BytesIO()
        img.save(buf, format="JPEG", quality=variant.jpeg_quality)
        buf.seek(0)
        img = Image.open(buf).convert("RGB")

    out = io.BytesIO()
    img.save(out, format="PNG")
    return canonicalize_png(out.getvalue())


def render_variant_page(form: FormI9, variant: LayoutVariant) -> bytes:
    """Render the existing synthetic I-9-layout page, then apply `variant`.

    No oracle input is changed: this is purely a rendering-layer transform of
    the synthetic specimen. The base render uses zero OCR noise because ladder
    stress is represented explicitly in the variant object.
    """
    return transform_page_png(render_i9_page(form, 0.0), variant)
