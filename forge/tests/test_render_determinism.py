"""Cross-process and container-byte determinism probes for rendered tasks."""

import hashlib
import os
import random
import struct
import subprocess
import sys
import zlib

import pytest

from habeas_forge import generate

# `pilot --seed 7 --n 5 --oracle legacy-missing-expiration`, regenerated on the
# Linux evidence platform. This byte value is already implied by the frozen pool;
# pinning the small probe keeps codec/container regressions visible without
# regenerating 2,000 pages in a unit test.
SEED7_N5_SHA256 = "2c9e698000663f32f29e6366cc96d8ba64c9f04fcf8e3c838a24aeec0e664a4c"


def _png_chunks(png: bytes) -> list[tuple[bytes, bytes]]:
    out = []
    pos = len(generate.PNG_SIGNATURE)
    while pos < len(png):
        length = struct.unpack(">I", png[pos:pos + 4])[0]
        out.append((png[pos + 4:pos + 8], png[pos + 8:pos + 8 + length]))
        pos += 12 + length
    return out


def test_canonicalize_png_rejects_malformed_container_bytes() -> None:
    form = generate.generate_packet(random.Random(31), [], domain="fixed")
    canonical = generate.render_form(form, 0.2, random.Random(17))
    with pytest.raises(ValueError, match="not a PNG"):
        generate.canonicalize_png(b"not a png")
    with pytest.raises(ValueError, match="truncated"):
        generate.canonicalize_png(canonical[:-2])
    bad_crc = bytearray(canonical)
    bad_crc[29] ^= 1  # first byte of the IHDR CRC
    with pytest.raises(ValueError, match="bad PNG CRC"):
        generate.canonicalize_png(bytes(bad_crc))


def test_canonicalize_png_normalizes_only_the_deflate_container() -> None:
    form = generate.generate_packet(random.Random(31), [], domain="fixed")
    canonical = generate.render_form(form, 0.2, random.Random(17))
    assert generate.canonicalize_png(canonical) == canonical

    chunks = _png_chunks(canonical)
    filtered = zlib.decompress(b"".join(payload for typ, payload in chunks if typ == b"IDAT"))
    compressor = zlib.compressobj(1, zlib.DEFLATED, 15, 8, zlib.Z_DEFAULT_STRATEGY)
    divergent_stream = compressor.compress(filtered) + compressor.flush()
    variant = bytearray(generate.PNG_SIGNATURE)
    for typ, payload in chunks:
        if typ == b"IDAT":
            if divergent_stream:
                variant += generate._png_chunk(b"IDAT", divergent_stream)
                divergent_stream = b""
        else:
            variant += generate._png_chunk(typ, payload)
    variant = bytes(variant)

    assert variant != canonical
    assert generate.canonicalize_png(variant) == canonical


def test_rendered_pilot_is_byte_deterministic_across_process_hash_seeds(tmp_path) -> None:
    outputs = []
    split_outputs = []
    for hash_seed in ("0", "1", "42"):
        out = tmp_path / f"pilot-{hash_seed}.jsonl"
        train = tmp_path / f"train-{hash_seed}.jsonl"
        val = tmp_path / f"val-{hash_seed}.jsonl"
        env = dict(os.environ, PYTHONHASHSEED=hash_seed)
        subprocess.run(
            [sys.executable, "-m", "habeas_forge.cli", "pilot", "--seed", "7", "--n", "5",
             "--oracle", "legacy-missing-expiration", "--out", str(out)],
            cwd=tmp_path, env=env, check=True, capture_output=True,
        )
        subprocess.run(
            [sys.executable, "-m", "habeas_forge.cli", "split", "--pilot", str(out),
             "--out-train", str(train), "--out-val", str(val)],
            cwd=tmp_path, env=env, check=True, capture_output=True,
        )
        outputs.append(out.read_bytes())
        split_outputs.append((train.read_bytes(), val.read_bytes()))
    assert outputs[0] == outputs[1] == outputs[2]
    assert split_outputs[0] == split_outputs[1] == split_outputs[2]
    assert hashlib.sha256(outputs[0]).hexdigest() == SEED7_N5_SHA256
