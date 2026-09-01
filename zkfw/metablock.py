"""SquashFS metadata-block stream codec (2-byte length header, 8 KiB blocks)."""
from __future__ import annotations

import lzma
import struct

_BLOCK = 8192
_XZ_FILTERS = [{"id": lzma.FILTER_LZMA2, "preset": 9, "dict_size": 131072}]


def _xz(data: bytes) -> bytes:
    return lzma.compress(data, format=lzma.FORMAT_XZ, check=lzma.CHECK_CRC32,
                         filters=_XZ_FILTERS)


def read_metablock(data: bytes, offset: int) -> tuple[bytes, int]:
    (hdr,) = struct.unpack_from("<H", data, offset)
    size = hdr & 0x7FFF
    raw = data[offset + 2:offset + 2 + size]
    payload = raw if (hdr & 0x8000) else lzma.decompress(raw)
    return payload, offset + 2 + size


def read_meta_range(data: bytes, start: int, end: int) -> tuple[bytes, dict[int, int]]:
    buf = bytearray()
    index: dict[int, int] = {}
    off = start
    while off < end:
        index[off - start] = len(buf)
        chunk, off = read_metablock(data, off)
        buf += chunk
    return bytes(buf), index


class MetaWriter:
    def __init__(self) -> None:
        self._out = bytearray()
        self._cur = bytearray()

    def _flush(self) -> None:
        if not self._cur:
            return
        raw = bytes(self._cur)
        comp = _xz(raw)
        if len(comp) < len(raw):
            self._out += struct.pack("<H", len(comp)) + comp
        else:
            self._out += struct.pack("<H", len(raw) | 0x8000) + raw
        self._cur = bytearray()

    def pos(self) -> tuple[int, int]:
        return len(self._out), len(self._cur)

    def write(self, b: bytes) -> None:
        self._cur += b
        while len(self._cur) >= _BLOCK:
            spill = bytes(self._cur[_BLOCK:])
            self._cur = self._cur[:_BLOCK]
            self._flush()
            self._cur = bytearray(spill)

    def finish(self) -> bytes:
        self._flush()
        return bytes(self._out)
