"""ZKSW .ftu UI-layout files: 'ZKSW' header + zlib-compressed JSON + 6-byte trailer.

Header layout (little-endian):
    0x00  4  b'ZKSW'
    0x04  2  0xAA 0x55
    0x06  4  f06 = len(region) + 12; the zlib stream begins at offset 0x08 + f06
    0x0A  4  len(decompressed_json) + 8
    0x0E  4  len(zlib_stream) + 16
    0x12  2  f12  (opaque; carried verbatim on re-encode)
    0x14  N  region, N = f06 - 12  (opaque; carried verbatim on re-encode)
    ...      zlib stream (78 9C ...)
    +6       trailer, always 55 AA 5A 4B 53 57
"""
from __future__ import annotations

import json
import struct
import zlib
from dataclasses import dataclass
from pathlib import Path

from .errors import FtuError

_TRAILER = bytes.fromhex("55aa5a4b5357")


@dataclass
class FtuFile:
    data: dict
    f12: int
    region: bytes
    trailer: bytes = _TRAILER


def _as_bytes(src: bytes | str | Path) -> bytes:
    if isinstance(src, (str, Path)):
        return Path(src).read_bytes()
    return src


def decode(src: bytes | str | Path) -> FtuFile:
    d = _as_bytes(src)
    if d[:4] != b"ZKSW" or d[4:6] != b"\xaa\x55":
        raise FtuError("not a ZKSW .ftu file")
    f06 = struct.unpack_from("<I", d, 0x06)[0]
    f12 = struct.unpack_from("<H", d, 0x12)[0]
    zoff = 0x08 + f06
    region = d[0x14:zoff]
    dco = zlib.decompressobj()
    raw = dco.decompress(d[zoff:])
    trailer = dco.unused_data
    if trailer != _TRAILER:
        raise FtuError(f"unexpected .ftu trailer {trailer!r}")
    try:
        obj = json.loads(raw)
    except json.JSONDecodeError as exc:
        raise FtuError(f"decompressed .ftu payload is not JSON: {exc}") from exc
    return FtuFile(obj, f12, region, trailer)


def json_dumps_ftu(obj: dict) -> str:
    return json.dumps(obj, separators=(",", ":"), ensure_ascii=False)


def encode(ftu: FtuFile, *, level: int = 6) -> bytes:
    raw = json_dumps_ftu(ftu.data).encode("utf-8")
    stream = zlib.compress(raw, level)
    f06 = len(ftu.region) + 12
    head = bytearray()
    head += b"ZKSW"
    head += b"\xaa\x55"
    head += struct.pack("<I", f06)
    head += struct.pack("<I", len(raw) + 8)
    head += struct.pack("<I", len(stream) + 16)
    head += struct.pack("<H", ftu.f12)
    head += ftu.region
    assert len(head) == 0x08 + f06, (len(head), 0x08 + f06)
    return bytes(head) + stream + ftu.trailer
