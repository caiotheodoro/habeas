"""A second page layout for the same form fields, and a scan-like degradation.

Layout B prints the same labels and values as `i9_layout.draw`, so the same
questions address it, but nothing sits where layout A puts it: the employer
file note is at the top, Supplement B comes before Section 2, the three
document lists are rows instead of columns, and box sizes, margins, fonts and
header bars differ. A reader that knows layout A's coordinates knows nothing
about this page.

`scan_like` is a seeded degradation of a rendered page: a small rotation,
blur, sensor noise, lower contrast and one JPEG round trip. It is a synthetic
stand-in for a scan, not a scan.
"""
from __future__ import annotations

import hashlib
import io

from PIL import Image, ImageDraw, ImageFilter

from .generate import canonicalize_png
from .i9_layout import (
    _ISSUER,
    ALT_PROCEDURE_TEXT,
    CATEGORY_TEXT,
    COPIES_TEXT,
    EVERIFY_TEXT,
    LABELS,
    PAGE,
    _font,
    fields,
    slots,
    us_date,
)
from .schema import FormI9

_M = 64
_H = 62  # box height; the label band of the template reader fits under the top edge
Box = tuple[int, int, int, int]


class _PenB:
    def __init__(self) -> None:
        self.img = Image.new("RGB", PAGE, "white")
        self.d = ImageDraw.Draw(self.img)
        self.boxes: dict[str, Box] = {}

    def box(self, key: str | None, label: str, value: str, x: int, y: int, w: int) -> None:
        self.d.rectangle((x, y, x + w, y + _H), outline=(70, 70, 70), width=2)
        self.d.text((x + 6, y + 4), label, fill=(40, 40, 40), font=_font(14))
        if value:
            self.d.text((x + 10, y + 30), value, fill="black", font=_font(21))
        if key:
            self.boxes[key] = (x, y, x + w, y + _H)

    def check(self, key: str, checked: bool, x: int, y: int) -> None:
        s = 20
        self.d.rectangle((x, y, x + s, y + s), outline="black", width=2)
        if checked:
            self.d.line((x + 3, y + 3, x + s - 3, y + s - 3), fill="black", width=3)
            self.d.line((x + 3, y + s - 3, x + s - 3, y + 3), fill="black", width=3)
        self.boxes[key] = (x, y, x + s, y + s)

    def header(self, text: str, y: int) -> int:
        self.d.rectangle((_M, y, PAGE[0] - _M, y + 30), fill=(45, 45, 45))
        self.d.text((_M + 10, y + 4), text, fill="white", font=_font(19))
        return y + 36

    def text(self, text: str, x: int, y: int, size: int = 16) -> None:
        self.d.text((x, y), text, fill="black", font=_font(size))


def draw_b(form: FormI9) -> tuple[Image.Image, dict[str, Box]]:
    """Layout B and the pixel box of every field and check box."""
    f = fields(form)
    col, _ = slots(form)
    p = _PenB()
    W = PAGE[0] - 2 * _M
    y = 24
    p.text("SYNTHETIC SPECIMEN - NOT A GOVERNMENT FORM", _M, y, 15)
    p.text("Employment Eligibility Verification", 600, y - 4, 28)
    y += 40

    y = p.header("Employer file note (not part of Form I-9)", y)
    p.text(EVERIFY_TEXT, _M, y + 4)
    p.check("everify_yes", f["everify"] == "yes", _M + 250, y + 2)
    p.text("Yes", _M + 278, y + 4)
    p.check("everify_no", f["everify"] == "no", _M + 330, y + 2)
    p.text("No", _M + 358, y + 4)
    p.text(COPIES_TEXT, _M, y + 34)
    p.check("copies_yes", f["copies"] == "yes", _M + 330, y + 32)
    p.text("Yes", _M + 358, y + 34)
    p.check("copies_no", f["copies"] == "no", _M + 410, y + 32)
    p.text("No", _M + 438, y + 34)
    p.box("inspection", LABELS["inspection"], f["inspection"], _M + 520, y, 320)
    p.box("edition", LABELS["edition"], f["edition"], _M + 860, y, W - 860)
    y += _H + 12

    y = p.header("Section 1. Employee Information and Attestation", y)
    half = W // 2
    p.box("s1_first", LABELS["s1_first"], f["s1_first"], _M, y, half)
    p.box("s1_last", LABELS["s1_last"], f["s1_last"], _M + half, y, W - half)
    y += _H
    p.box("s1_dob", LABELS["s1_dob"], f["s1_dob"], _M, y, 330)
    p.box(None, "Other Last Names Used", "N/A", _M + 330, y, 300)
    p.box(None, "Middle Initial", "", _M + 630, y, 150)
    p.box(None, "U.S. Social Security Number", "", _M + 780, y, W - 780)
    y += _H
    p.box(None, "Address (Street Number and Name)", "100 Example Street", _M, y, 430)
    p.box(None, "City or Town", "Springfield", _M + 430, y, 260)
    p.box(None, "State", "XX", _M + 690, y, 110)
    p.box(None, "ZIP Code", "00000", _M + 800, y, 150)
    p.box(None, "Employee's Telephone Number", "", _M + 950, y, W - 950)
    y += _H + 10
    p.text("I attest, under penalty of perjury, that I am (check one of the following boxes):", _M, y)
    y += 28
    top = y
    for box, text in CATEGORY_TEXT:
        p.text(text, _M + 10, y)
        p.check(f"category_{box}", f["category"] == box, _M + 560, y - 2)
        y += 30
    p.box("work_until", LABELS["work_until"], f["work_until"], _M + 660, top, W - 660)
    p.box("s1_signed", LABELS["s1_signed"], f["s1_signed"], _M + 660, top + _H, W - 660)
    y = max(y, top + 2 * _H) + 8
    signed = form.section1_complete
    p.box(None, "Signature of Employee", f"/s/ {form.name_section1}" if signed else "", _M, y, W)
    y += _H + 12

    y = p.header("Supplement B. Reverification and Rehire", y)
    third = W // 3
    p.box("sb_dob", LABELS["sb_dob"], f["sb_dob"], _M, y, third)
    p.box("sb_first", LABELS["sb_first"], f["sb_first"], _M + third, y, third)
    p.box("sb_last", LABELS["sb_last"], f["sb_last"], _M + 2 * third, y, W - 2 * third)
    y += _H
    rev = form.reverified
    p.box("rev_title", LABELS["rev_title"], f["rev_title"], _M, y, 430)
    p.box(None, "Reverification Document Number", "R000000000" if rev else "", _M + 430, y, 290)
    p.box(None, "Reverification Signature Date", us_date(form.work_auth_expiration) if rev else "",
          _M + 720, y, 250)
    p.box(None, "Date of Rehire (if applicable)", "", _M + 970, y, W - 970)
    y += _H + 12

    y = p.header("Section 2. Employer Review and Verification", y)
    for k in "abc":
        d = col.get(k.upper())
        up = k.upper()
        p.box(f"{k}_title", LABELS[f"{k}_title"], f[f"{k}_title"], _M, y, 400)
        p.box(f"{k}_exp", LABELS[f"{k}_exp"], f[f"{k}_exp"], _M + 400, y, 230)
        p.box(None, f"List {up} Document Number", d.number if d else "", _M + 630, y, 250)
        p.box(None, f"List {up} Issuing Authority", _ISSUER.get(d.doc_type, "") if d else "",
              _M + 880, y, W - 880)
        y += _H
    p.box("additional", LABELS["additional"], f["additional"], _M, y, W)
    y += _H + 10
    p.text(ALT_PROCEDURE_TEXT, _M, y)
    p.check("alt_procedure", f["alt_procedure"] == "yes", _M + 700, y - 2)
    y += 34
    p.box("s2_signed", LABELS["s2_signed"], f["s2_signed"], _M, y, 330)
    p.box("hire", LABELS["hire"], f["hire"], _M + 330, y, 360)
    p.box(None, "Signature of Employer or Authorized Representative", "/s/ H. R. Officer",
          _M + 690, y, W - 690)
    y += _H + 10
    p.text("Page 1 of 1", PAGE[0] - _M - 110, y)
    assert y + 30 < PAGE[1], "page overflow"
    return p.img, p.boxes


def render_b(form: FormI9) -> bytes:
    """Canonical PNG bytes of the layout-B page."""
    img, _ = draw_b(form)
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return canonicalize_png(buf.getvalue())


def scan_like(png: bytes, seed: int) -> bytes:
    """A seeded scan-like degradation of a rendered page (see module docstring)."""
    import numpy as np

    digest = hashlib.sha256(png).digest()
    rng = np.random.default_rng([seed, int.from_bytes(digest[:8], "big")])
    img = Image.open(io.BytesIO(png)).convert("L")
    angle = float(rng.uniform(-1.2, 1.2))
    img = img.rotate(angle, resample=Image.Resampling.BICUBIC, fillcolor=255)
    img = img.filter(ImageFilter.GaussianBlur(radius=float(rng.uniform(0.6, 1.0))))
    a = np.asarray(img, dtype=np.float32)
    a = 255.0 - (255.0 - a) * float(rng.uniform(0.78, 0.9))      # faded ink
    a = a - float(rng.uniform(4, 12))                             # grey paper
    noisy = a + rng.normal(0.0, float(rng.uniform(5.0, 9.0)), a.shape)
    img = Image.fromarray(np.clip(noisy, 0, 255).astype(np.uint8), "L")
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=int(rng.integers(40, 56)))
    out = io.BytesIO()
    Image.open(io.BytesIO(buf.getvalue())).convert("RGB").save(out, format="PNG")
    return canonicalize_png(out.getvalue())
