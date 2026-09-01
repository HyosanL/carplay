"""ZKSWEV firmware container: a 572-byte header wrapping an XZ-SquashFS payload."""
from __future__ import annotations

import struct
import zlib
from dataclasses import dataclass

from ._constants import CONST_TABLE, HEADER_LEN, MAGIC, PREFIX_10_18
from .errors import ContainerError

_PAD = 4096


@dataclass(frozen=True)
class ZkswevHeader:
    header_len: int
    payload_len: int
    inode_count: int
    mod_time: int
    block_size: int


def parse(data: bytes) -> tuple[ZkswevHeader, bytes]:
    if len(data) < HEADER_LEN or data[:16] != MAGIC:
        raise ContainerError("not a ZKSWEV image (bad magic)")
    header_len = struct.unpack_from("<I", data, 0x18)[0]
    if header_len != HEADER_LEN:
        raise ContainerError(f"unexpected header length {header_len:#x}")
    stored_crc = struct.unpack_from("<I", data, 0x238)[0]
    calc_crc = zlib.crc32(data[:0x238]) & 0xFFFFFFFF
    if stored_crc != calc_crc:
        raise ContainerError(f"header CRC mismatch: {stored_crc:#010x} != {calc_crc:#010x}")
    payload_len = struct.unpack_from("<I", data, 0x1C)[0]
    inode_count, mod_time, block_size = struct.unpack_from("<III", data, 0x24)
    payload = data[HEADER_LEN:HEADER_LEN + payload_len]
    if len(payload) != payload_len:
        raise ContainerError("truncated payload")
    return ZkswevHeader(header_len, payload_len, inode_count, mod_time, block_size), payload


def build(payload: bytes, *, inode_count: int, mod_time: int, block_size: int) -> bytes:
    padded = payload + b"\x00" * (-len(payload) % _PAD)
    head = bytearray()
    head += MAGIC
    head += PREFIX_10_18
    head += struct.pack("<I", HEADER_LEN)
    head += struct.pack("<I", len(padded))
    head += b"hsqs"
    head += struct.pack("<III", inode_count, mod_time, block_size)
    head += CONST_TABLE
    assert len(head) == 0x238, len(head)
    head += struct.pack("<I", zlib.crc32(bytes(head)) & 0xFFFFFFFF)
    return bytes(head) + padded
