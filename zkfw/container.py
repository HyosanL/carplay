"""ZKSWEV firmware container: a 572-byte header wrapping an MD5-sealed SquashFS payload.

Layout of a shipped `.img`::

    0x000  "ZKSWEV1.0-180127"                         (16)  magic
    0x010  30 01 30 23 03 10 60 6c                     (8)   PREFIX_10_18 (constant)
    0x018  3c 02 00 00                                 (4)   header_len (== 0x23C)
    0x01c  <u32>                                       (4)   payload_len (4K-padded squashfs)
    0x020  "hsqs"                                      (4)   literal
    0x024  <u32> <u32> <u32>                          (12)   inode_count, mod_time, block_size
    0x030  CONST_TABLE                              (0x208)   constant blob (verified ORIG==UI==UPD)
    0x238  <u32>                                       (4)   CRC32 over [0x000:0x238]
    0x23c  payload ...

**The payload is a normal SquashFS 4.0 image with one twist:** its first 16 bytes
(`hsqs` magic + inode_count + mod_time + block_size) are overwritten with the
**MD5 of the whole padded payload as it would be with a real superblock**. The
real superblock values survive only in the 0x24/0x28/0x2c header mirror, and the
device reconstructs `[0:16]` from them, recomputes the MD5, and refuses the update
with *"업그레이드 패키지 형식 오류, 업그레이드 패키지를 다시 생성해 주세요!"* if it
doesn't match. Proven by rebuilding ORIG and UI byte-for-byte from first
principles (see tests). Every packer that targets this device MUST recompute this
digest over its own payload — copying the vendor's stale 16 bytes is exactly the
"regenerate the package" failure.
"""
from __future__ import annotations

import hashlib
import struct
import zlib
from dataclasses import dataclass

from ._constants import CONST_TABLE, HEADER_LEN, MAGIC, PREFIX_10_18
from .errors import ContainerError

_PAD = 4096
_SQFS_MAGIC = 0x73717368  # "hsqs"


@dataclass(frozen=True)
class ZkswevHeader:
    header_len: int
    payload_len: int
    inode_count: int
    mod_time: int
    block_size: int


def real_superblock_prefix(inode_count: int, mod_time: int, block_size: int) -> bytes:
    """The 16 bytes a stock SquashFS superblock starts with."""
    return struct.pack("<IIII", _SQFS_MAGIC, inode_count, mod_time, block_size)


def seal_prefix(payload: bytes, *, inode_count: int, mod_time: int,
                block_size: int) -> bytes:
    """Return `payload` with `[0:16]` set to the device's MD5 seal.

    `payload` may start with either a real `hsqs` superblock or an existing seal;
    `[0:16]` is rewritten to the real superblock, the MD5 taken over the result,
    and that MD5 written back to `[0:16]`.
    """
    body = bytearray(payload)
    body[0:16] = real_superblock_prefix(inode_count, mod_time, block_size)
    body[0:16] = hashlib.md5(bytes(body)).digest()
    return bytes(body)


def prefix_matches(payload: bytes, *, inode_count: int, mod_time: int,
                   block_size: int) -> bool:
    real = real_superblock_prefix(inode_count, mod_time, block_size)
    return hashlib.md5(real + payload[16:]).digest() == payload[:16]


def parse(data: bytes, *, check_prefix: bool = True) -> tuple[ZkswevHeader, bytes]:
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
    if check_prefix and not prefix_matches(
        payload, inode_count=inode_count, mod_time=mod_time, block_size=block_size
    ):
        raise ContainerError(
            "payload MD5 seal mismatch — the device would reject this with "
            "'upgrade package format error'. Rebuild so the 16-byte seal covers "
            "this exact payload."
        )
    return ZkswevHeader(header_len, payload_len, inode_count, mod_time, block_size), payload


def build(payload: bytes, *, inode_count: int, mod_time: int, block_size: int) -> bytes:
    """Wrap a SquashFS blob (real `hsqs` superblock) into a shipped `.img`.

    Pads the payload to 4 KiB, seals `[0:16]` with the MD5 the device checks, then
    prepends the ZKSWEV header and its CRC32.
    """
    padded = payload + b"\x00" * (-len(payload) % _PAD)
    sealed = seal_prefix(padded, inode_count=inode_count, mod_time=mod_time,
                         block_size=block_size)
    head = bytearray()
    head += MAGIC
    head += PREFIX_10_18
    head += struct.pack("<I", HEADER_LEN)
    head += struct.pack("<I", len(sealed))
    head += b"hsqs"
    head += struct.pack("<III", inode_count, mod_time, block_size)
    head += CONST_TABLE
    assert len(head) == 0x238, len(head)
    head += struct.pack("<I", zlib.crc32(bytes(head)) & 0xFFFFFFFF)
    return bytes(head) + sealed
