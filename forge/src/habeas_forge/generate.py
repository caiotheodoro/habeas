"""Seeded I-9 packet generator with violation injection + oracle gate.

Builds a valid packet, injects N violations, renders the form to an image,
and emits a Task with a contamination signature. Synthetic only. See
CONTRACTS.md §3–§5.
"""

from __future__ import annotations

import binascii
import datetime as dt
import hashlib
import io
import json
import random
import struct
import zlib

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

from .domains import domain_names, get_domain, register_domain
from .schema import FormI9, PresentedDoc, Task, ViolationType
from .verify import DOC_LIST, _add_business_days, oracle_gate, verify, verify_pre_round82

ALL = list(ViolationType)
# Fixed domain: every packet is inspected on this date; a valid authorization
# runs past it and the injected lapse falls between hire and inspection.
FIXED_AUDIT_DATE = "2027-02-01"
FIXED_LAPSE_DATE = "2026-11-30"
FIRST = ["Ana", "Liam", "Sofia", "Noah", "Maya", "Elias", "Zoe", "Omar"]


def _valid_packet(rng: random.Random) -> FormI9:
    name = f"{rng.choice(FIRST)} {rng.choice(FIRST)}son"
    dob = "1992-04-17"
    hire = dt.date(2026, 8, 3)
    s2 = _add_business_days(hire, 2)
    edition = rng.choice(["2023-08-01", "2025-01-20"])
    use_list_a = rng.random() < 0.7
    if use_list_a:
        docs = [PresentedDoc(doc_type="passport", list_type="A",
                             number=f"P{rng.randint(10**8, 10**9)}",
                             expiration="2031-01-01")]
    else:
        docs = [PresentedDoc(doc_type="driver_license", list_type="B",
                             number=f"D{rng.randint(10**7, 10**8)}",
                             expiration="2029-05-01"),
                PresentedDoc(doc_type="ssn_card", list_type="C",
                             number=f"{rng.randint(10**8, 10**9)}", expiration=None)]
    category = "citizen" if rng.random() < 0.6 else "authorized"
    work_exp = None if category == "citizen" else "2028-12-31"
    remote = rng.random() < 0.15
    return FormI9(
        edition=edition, hire_date=hire.isoformat(), section2_date=s2.isoformat(),
        section1_complete=True, habeasation_category=category, documents=docs,
        reverified=False,
        work_auth_expiration=work_exp,
        name_section1=name, name_section2=name,
        dob_section1=dob, dob_section2=dob,
        remote_examination=remote,
        everify_enrolled=remote,
        remote_copies_retained=True,
        audit_date=FIXED_AUDIT_DATE,
    )


# --- randomised value domain (docs/DECISIONS.md, 2026-12-03) -----------------
# The fixed domain above has one hire date, one DOB, three document types and
# one literal per violation, so a substring test per class reproduces every
# label. This domain draws the values. Labels are still verify() of the form.

R_FIRST = ["Ana", "Liam", "Sofia", "Noah", "Maya", "Elias", "Zoe", "Omar", "Iris", "Hugo",
           "Lena", "Tomas", "Nadia", "Felix", "Carmen", "Ravi", "Greta", "Samir", "Ines",
           "Pavel", "Amara", "Dario", "Yuki", "Bruno", "Elena", "Kofi", "Marta", "Jonas",
           "Priya", "Luca", "Hana", "Diego"]
R_LAST = ["Alves", "Baker", "Castro", "Dimitrov", "Eze", "Fontaine", "Garcia", "Haddad",
          "Ivanov", "Jensen", "Kowalski", "Lopez", "Moreau", "Nakamura", "Okafor", "Petrov",
          "Quinn", "Rossi", "Silva", "Tanaka", "Ueda", "Vargas", "Weber", "Xavier", "Young",
          "Zamora", "Abbas", "Brandt", "Costa", "Duarte", "Engel", "Farah"]
R_OLD_EDITIONS = ["2017-07-17", "2019-10-21", "2021-10-21"]
R_BAD_CATEGORIES = ["undocumented", "tourist", "student", "visitor", "pending"]
R_SUFFIXES = [" Jr.", " Sr.", " II", " III"]
R_HIRE_FIRST = dt.date(2024, 1, 1)
R_HIRE_LAST = dt.date(2026, 10, 30)
_LIST_A_BY_CATEGORY = {
    "citizen": ["passport"], "noncitizen_national": ["passport"],
    "lpr": ["green_card", "foreign_passport_i94"],
    "authorized": ["ead", "foreign_passport_i94", "parole"],
}
_LIST_B = ["driver_license", "state_id", "military_id"]
_LIST_C = ["ssn_card", "birth_certificate"]


def _days(rng: random.Random, start: dt.date, lo: int, hi: int) -> dt.date:
    return start + dt.timedelta(days=rng.randint(lo, hi))


def _doc_number(rng: random.Random, doc_type: str) -> str:
    return f"{doc_type[0].upper()}{rng.randint(10**7, 10**9)}"


def _random_packet(rng: random.Random, inj: set[ViolationType],
                   avoid_missing_expiration: bool = False) -> FormI9:
    """One packet from the randomised domain with `inj` injected. Built in one
    pass so that every date is drawn relative to the dates it is judged
    against. The oracle gate still decides whether the draw is kept."""
    first, last = rng.choice(R_FIRST), rng.choice(R_LAST)
    name = f"{first} {last}"
    dob = _days(rng, dt.date(1960, 1, 1), 0, 16800)

    hire = _days(rng, R_HIRE_FIRST, 0, (R_HIRE_LAST - R_HIRE_FIRST).days)
    while hire.weekday() >= 5:
        hire += dt.timedelta(days=1)
    late = ViolationType.TIMELINESS in inj
    s2 = _add_business_days(hire, rng.randint(4, 10) if late else rng.randint(0, 3))
    audit = _days(rng, s2, 30, 900)

    edition = rng.choice(R_OLD_EDITIONS) if ViolationType.EDITION_WRONG in inj \
        else rng.choice(["2023-08-01", "2025-01-20"])

    category = rng.choices(["citizen", "noncitizen_national", "lpr", "authorized"],
                           weights=[40, 5, 20, 35])[0]
    if ViolationType.REVERIFICATION in inj:
        category = "authorized"

    def expiry() -> str | None:
        # The Section 2 date itself is still unexpired: a boundary distractor.
        # Under the corrected fail-closed oracle the generator does not emit a
        # missing expiration accidentally; the oracle gate remains the check.
        if avoid_missing_expiration:
            return _days(rng, s2, 0, 3000).isoformat()
        return None if rng.random() < 0.1 else _days(rng, s2, 0, 3000).isoformat()

    if rng.random() < 0.5:
        t = rng.choice(_LIST_A_BY_CATEGORY[category])
        docs = [PresentedDoc(doc_type=t, list_type="A", number=_doc_number(rng, t),
                             expiration=expiry())]
    else:
        b, c = rng.choice(_LIST_B), rng.choice(_LIST_C)
        docs = [PresentedDoc(doc_type=b, list_type="B", number=_doc_number(rng, b),
                             expiration=expiry()),
                PresentedDoc(doc_type=c, list_type="C", number=_doc_number(rng, c),
                             expiration=None)]

    work_exp, reverified = None, False
    if category == "authorized":
        if ViolationType.REVERIFICATION in inj:
            work_exp = _days(rng, hire, 0, (audit - hire).days - 1)
        elif rng.random() < 0.35:
            # Lapsed during employment and reverified: a distractor.
            work_exp, reverified = _days(rng, hire, 0, (audit - hire).days - 1), True
        else:
            # Lapses on or after the audit date: nothing was due yet.
            work_exp = _days(rng, audit, 0, 900)
    elif category == "lpr" and rng.random() < 0.25:
        # A card expiry copied into the work-authorization field of a permanent
        # resident, before the audit date and never reverified: a distractor,
        # because a permanent resident is not reverified.
        work_exp = _days(rng, hire, 0, (audit - hire).days - 1)

    if ViolationType.CATEGORY_MISMATCH in inj:
        category = rng.choice(R_BAD_CATEGORIES)

    name2, dob2 = name, dob
    if ViolationType.DATA_INCONSISTENT in inj:
        kind = rng.choice(["suffix", "first", "order", "dob_day", "dob_year"])
        if kind == "suffix":
            name2 = name + rng.choice(R_SUFFIXES)
        elif kind == "first":
            name2 = f"{rng.choice([f for f in R_FIRST if f != first])} {last}"
        elif kind == "order":
            name2 = f"{last} {first}"
        elif kind == "dob_day":
            dob2 = dob + dt.timedelta(days=rng.choice([-1, 1]))
        else:
            dob2 = dob.replace(year=dob.year + rng.choice([-1, 1]), day=min(dob.day, 28))
            if dob2 == dob:
                dob2 = dob + dt.timedelta(days=1)

    if ViolationType.COMBINATION_INVALID in inj:
        keep = rng.choice(["B", "C"])
        t = rng.choice(_LIST_B if keep == "B" else _LIST_C)
        docs = [PresentedDoc(doc_type=t, list_type=keep, number=_doc_number(rng, t),
                             expiration=expiry() if keep == "B" else None)]
    if ViolationType.DOC_INVALID in inj:
        d = rng.choice(docs)
        d.list_type = rng.choice([x for x in "ABC" if x != d.list_type])
    if ViolationType.DOC_EXPIRED in inj:
        dated = [d for d in docs if d.list_type in ("A", "B")]
        if dated:
            rng.choice(dated).expiration = _days(rng, s2, -1500, -1).isoformat()

    remote = rng.random() < 0.2
    everify, copies = remote, True
    if ViolationType.REMOTE_EXAM_INVALID in inj:
        remote = True
        everify, copies = rng.choice([(False, True), (True, False), (False, False)])

    return FormI9(
        edition=edition, hire_date=hire.isoformat(), section2_date=s2.isoformat(),
        section1_complete=ViolationType.FIELD_INCOMPLETE not in inj,
        habeasation_category=category, documents=docs,
        reverified=reverified,
        work_auth_expiration=work_exp.isoformat() if work_exp else None,
        name_section1=name, name_section2=name2,
        dob_section1=dob.isoformat(), dob_section2=dob2.isoformat(),
        remote_examination=remote, everify_enrolled=everify,
        remote_copies_retained=copies, audit_date=audit.isoformat(),
    )


# --- v2 domain (docs/DECISIONS.md, 2026-12-04) -------------------------------
# The randomised domain with two repairs that change no label. Seed 2777 (R0)
# was drawn without them and keeps its bytes; this domain is for pages a model
# is shown.
EDITION_2025 = "2025-01-20"


def repair_v2(form: FormI9) -> FormI9:
    """1. A form whose hire date or Section 2 date is before 2025-01-20 cannot carry the 2025-01-20 edition;
    it gets 2023-08-01. Both are accepted editions, so `verify()` is unmoved.
    2. A List A document of an `authorized` worker expires when the
    authorization does, where that leaves the document unexpired at Section 2
    and it was unexpired before. `verify()` reads a document's expiry only
    against the Section 2 date, so it is unmoved. Consumes no random number.
    """
    s2 = dt.date.fromisoformat(form.section2_date)
    first = min(s2, dt.date.fromisoformat(form.hire_date))
    if form.edition == EDITION_2025 and first < dt.date.fromisoformat(EDITION_2025):
        form.edition = "2023-08-01"
    wx = form.work_auth_expiration
    if form.habeasation_category == "authorized" and wx and dt.date.fromisoformat(wx) >= s2:
        for d in form.documents:
            if (d.list_type == "A" and DOC_LIST.get(d.doc_type) == "A" and d.expiration
                    and dt.date.fromisoformat(d.expiration) >= s2):
                d.expiration = wx
    return form


def _fixed_domain_packet(rng: random.Random, injections: list[ViolationType],
                         avoid_missing_expiration: bool = False) -> FormI9:
    """The original fixed value domain. `avoid_missing_expiration` is part of
    the registry-wide factory contract and is deliberately unused here: the
    fixed domain never emits an accidental missing expiration."""
    del avoid_missing_expiration
    form = _valid_packet(rng)
    inj = set(injections)
    if ViolationType.EDITION_WRONG in inj:
        form.edition = "2021-10-21"
    if ViolationType.FIELD_INCOMPLETE in inj:
        form.section1_complete = False
    if ViolationType.DATA_INCONSISTENT in inj:
        form.name_section2 = form.name_section1 + " Jr."
    if ViolationType.CATEGORY_MISMATCH in inj:
        form.habeasation_category = "undocumented"
    if ViolationType.COMBINATION_INVALID in inj:
        form.documents = [d for d in form.documents if d.list_type == "B"]
        if not form.documents:
            form.documents = [PresentedDoc(
                doc_type="driver_license", list_type="B",
                number=f"D{rng.randint(10**7, 10**8)}", expiration="2029-05-01")]
    if ViolationType.DOC_INVALID in inj and form.documents:
        form.documents[0].list_type = "B" if form.documents[0].list_type != "B" else "A"
    if ViolationType.DOC_EXPIRED in inj:
        for d in form.documents:
            if d.list_type in ("A", "B") and d.expiration:
                d.expiration = "2025-01-01"
    if ViolationType.TIMELINESS in inj:
        form.section2_date = (_add_business_days(dt.date.fromisoformat(form.hire_date), 6)).isoformat()
    if ViolationType.REVERIFICATION in inj:
        # Only a noncitizen authorized to work until a date is reverified, so
        # the injection sets the category as well as the lapse.
        form.habeasation_category = "authorized"
        form.work_auth_expiration = FIXED_LAPSE_DATE
        form.reverified = False
    if ViolationType.REMOTE_EXAM_INVALID in inj:
        form.remote_examination = True
        if rng.random() < 0.5:
            form.everify_enrolled = False
            form.remote_copies_retained = True
        else:
            form.everify_enrolled = True
            form.remote_copies_retained = False

    return form


def _randomized_domain_packet(rng: random.Random, injections: list[ViolationType],
                              avoid_missing_expiration: bool = False) -> FormI9:
    return _random_packet(rng, set(injections), avoid_missing_expiration)


def _v2_domain_packet(rng: random.Random, injections: list[ViolationType],
                      avoid_missing_expiration: bool = False) -> FormI9:
    return repair_v2(_random_packet(rng, set(injections), avoid_missing_expiration))


register_domain("fixed", _fixed_domain_packet,
                "the original fixed value domain used by the frozen benchmark")
register_domain("randomized", _randomized_domain_packet,
                "randomized dates, names, categories and document types")
register_domain("v2", _v2_domain_packet,
                "randomized domain with label-preserving page repairs")

# Compatibility snapshot of the built-in domains. Use `domain_names()` for the
# live registry after an extension has registered another process-local domain.
DOMAINS = domain_names()


def generate_packet(rng: random.Random,
                    injections: list[ViolationType] | None = None,
                    difficulty: float = 0.5, domain: str = "fixed",
                    avoid_missing_expiration: bool = False) -> FormI9:
    if injections is None:
        injections = []
    try:
        spec = get_domain(domain)
    except KeyError:
        raise ValueError(f"unknown domain {domain!r}; expected one of {domain_names()}") from None
    return spec.factory(rng, list(injections), avoid_missing_expiration)


NOT_RENDERED = "not-rendered"
INJECTION_DISTINCT = "distinct"
INJECTION_LEGACY_WITH_REPLACEMENT = "legacy-with-replacement"
INJECTION_MODES = (INJECTION_DISTINCT, INJECTION_LEGACY_WITH_REPLACEMENT)


def draw_injections(rng: random.Random, n_violations: int,
                    mode: str = INJECTION_DISTINCT) -> list[ViolationType]:
    """Draw the injected violation types for one task.

    Current tasks honour the written contract literally: N violations means N
    distinct types, sampled without replacement. `legacy-with-replacement`
    exists only to regenerate artifacts frozen before the round-82 correction;
    in that mode duplicate draws collapsed in the oracle gate and fewer than N
    distinct types could be realized.
    """
    if not 0 <= n_violations:
        raise ValueError(f"n_violations must be non-negative, got {n_violations}")
    if mode == INJECTION_DISTINCT:
        if n_violations > len(ALL):
            raise ValueError(f"cannot draw {n_violations} distinct violations from {len(ALL)} types")
        return list(rng.sample(ALL, n_violations))
    if mode == INJECTION_LEGACY_WITH_REPLACEMENT:
        return [ViolationType(rng.choice(ALL)) for _ in range(n_violations)]
    raise ValueError(f"unknown injection mode {mode!r}; expected one of {INJECTION_MODES}")


def task(rng: random.Random, seed: int, n_violations: int = 1,
         difficulty: float = 0.5, max_tries: int = 12, render: bool = True,
         domain: str = "fixed", verify_fn=None,
         injection_mode: str = INJECTION_DISTINCT) -> Task:
    """One oracle-gated task. `render=False` skips the page render for
    text-channel studies: it is much cheaper, it does not consume the random
    numbers the render would, so the same seed gives a different task list,
    and `image_form_sha256` is the literal `NOT_RENDERED`.

    `injection_mode` defaults to distinct-without-replacement. The legacy
    with-replacement mode is not a valid new-benchmark semantic; it exists
    only for bit-replaying pre-round-82 frozen task generation."""
    vf = verify_fn or verify
    fail_closed = vf in (verify, verify_pre_round82)
    for _ in range(max_tries):
        inj = draw_injections(rng, n_violations, injection_mode)
        form = generate_packet(rng, inj, difficulty, domain,
                               avoid_missing_expiration=fail_closed)
        if oracle_gate(form, set(inj), vf):
            noise = max(0.0, min(1.0, difficulty)) * 0.6
            image_sha = NOT_RENDERED
            if render:
                img = render_form(form, ocr_noise_level=noise, rng=rng)
                image_sha = hashlib.sha256(img).hexdigest()
            return Task(
                task_id=f"i9-{seed}-{rng.randint(0, 10**9):09d}",
                seed=seed, form=form,
                image_form_sha256=image_sha,
                expected=vf(form),
                ocr_noise_level=noise,
                signature=signature(form),
            )
    raise RuntimeError(f"oracle gate failed n_violations={n_violations}")


def signature(form: FormI9) -> str:
    return hashlib.sha256(
        json.dumps(form.model_dump(mode="json"), sort_keys=True,
                   separators=(",", ":")).encode()).hexdigest()


PNG_SIGNATURE = b"\x89PNG\r\n\x1a\n"
PNG_IDAT_CHUNK_SIZE = 65536


def _png_chunk(chunk_type: bytes, payload: bytes) -> bytes:
    return (struct.pack(">I", len(payload)) + chunk_type + payload
            + struct.pack(">I", binascii.crc32(chunk_type + payload) & 0xFFFFFFFF))


def canonicalize_png(png: bytes) -> bytes:
    """Recompress a Pillow PNG's filtered scanlines with the process Python's zlib.

    Pillow's platform wheels do not link the same deflate implementation: the Linux
    wheel uses the system zlib while the macOS wheel bundles zlib-ng. Those encoders
    are both correct but do not emit identical deflate streams, so the same pixels
    hashed to different PNG bytes across CI operating systems. The filtered image
    payload is already deterministic. Recompressing that payload through the
    managed CPython's zlib, with Pillow's PNG encoder parameters, makes the PNG
    container bytes as deterministic as the pixels. On the Linux evidence platform
    this is byte-identical to the original Pillow output. Changing pixels, filters,
    dimensions, or chunk layout still changes the hash; changing the fixed canonical
    compression parameters in this function would too. Compression parameters of the
    input container deliberately do not: normalizing that representation is the point.
    """
    if not png.startswith(PNG_SIGNATURE):
        raise ValueError("not a PNG byte stream")
    chunks: list[tuple[bytes, bytes]] = []
    pos = len(PNG_SIGNATURE)
    while pos < len(png):
        if pos + 12 > len(png):
            raise ValueError("truncated PNG chunk")
        length = struct.unpack(">I", png[pos:pos + 4])[0]
        end = pos + 12 + length
        if end > len(png):
            raise ValueError("truncated PNG chunk payload")
        chunk_type = png[pos + 4:pos + 8]
        payload = png[pos + 8:pos + 8 + length]
        crc = struct.unpack(">I", png[pos + 8 + length:end])[0]
        if crc != binascii.crc32(chunk_type + payload) & 0xFFFFFFFF:
            raise ValueError(f"bad PNG CRC in {chunk_type!r}")
        chunks.append((chunk_type, payload))
        pos = end
    if pos != len(png):
        raise ValueError("trailing bytes after PNG")
    idat = b"".join(payload for chunk_type, payload in chunks if chunk_type == b"IDAT")
    if not idat:
        raise ValueError("PNG has no IDAT chunk")
    filtered = zlib.decompress(idat)
    compressor = zlib.compressobj(6, zlib.DEFLATED, 15, 9, zlib.Z_FILTERED)
    canonical = compressor.compress(filtered) + compressor.flush()

    out = bytearray(PNG_SIGNATURE)
    idat_written = False
    for chunk_type, payload in chunks:
        if chunk_type == b"IDAT":
            if idat_written:
                continue
            idat_written = True
            for offset in range(0, len(canonical), PNG_IDAT_CHUNK_SIZE):
                out += _png_chunk(b"IDAT", canonical[offset:offset + PNG_IDAT_CHUNK_SIZE])
        else:
            out += _png_chunk(chunk_type, payload)
    return bytes(out)


def render_form(form: FormI9, ocr_noise_level: float = 0.0,
                rng: random.Random | None = None) -> bytes:
    img = Image.new("RGB", (700, 920), "white")
    d = ImageDraw.Draw(img)
    font = ImageFont.load_default(size=18)
    small = ImageFont.load_default(size=14)
    y = 20
    d.text((20, y), "FORM I-9  Employment Eligibility Verification", fill="black", font=font)
    y += 24
    d.text((20, y), f"Edition: {form.edition}", fill="black", font=small)
    y += 20
    d.text((20, y), f"Section 1 name: {form.name_section1}", fill="black", font=small)
    y += 16
    # "Habeasation" is the frozen rendered label: committed page sha256s and OCR
    # records depend on these exact bytes. Legal term: "attestation" (schema.py).
    d.text((20, y), f"DOB: {form.dob_section1}   Habeasation: {form.habeasation_category}", fill="black", font=small)
    y += 16
    d.text((20, y), f"Complete: {form.section1_complete}", fill="black", font=small)
    y += 22
    d.text((20, y), "SECTION 2", fill="black", font=font)
    y += 20
    d.text((20, y), f"Hire date: {form.hire_date}   Section 2 date: {form.section2_date}", fill="black", font=small)
    y += 16
    for doc in form.documents:
        d.text((24, y), f"List {doc.list_type}: {doc.doc_type}  #{doc.number}  exp {doc.expiration or 'n/a'}", fill="black", font=small)
        y += 16
    y += 6
    d.text((20, y), f"Section 3 name: {form.name_section2}   DOB: {form.dob_section2}", fill="black", font=small)
    y += 16
    d.text((20, y), f"Reverified: {form.reverified}   Work auth exp: {form.work_auth_expiration or 'n/a'}", fill="black", font=small)
    y += 16
    d.text((20, y), f"Audit date: {form.audit_date}", fill="black", font=small)
    y += 16
    if form.remote_examination:
        d.text((20, y), f"Remote exam: E-Verify enrolled {form.everify_enrolled}   "
                        f"copies retained {form.remote_copies_retained}",
               fill="black", font=small)
        y += 16
    if ocr_noise_level > 0:
        img = _apply_ocr_noise(img, ocr_noise_level, rng or random.Random())
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return canonicalize_png(buf.getvalue())


def _apply_ocr_noise(img: Image.Image, level: float, rng: random.Random) -> Image.Image:
    """Rendering-layer-only perturbation. Never touches FormI9 fields, so the
    oracle gate (which traces the ground-truth form, not pixels) is unaffected.
    """
    level = max(0.0, min(1.0, level))
    arr = np.array(img).astype(np.float32)
    arr += np.random.RandomState(rng.randint(0, 2**31 - 1)).normal(0, 18 * level, arr.shape)
    img = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8))
    if level > 0.3:
        img = img.filter(ImageFilter.GaussianBlur(radius=level * 1.2))
    if level > 0.5:
        img = img.rotate(rng.uniform(-1.5, 1.5) * level, fillcolor="white", expand=False)
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=max(35, int(95 - 60 * level)))
    buf.seek(0)
    return Image.open(buf).convert("RGB")
