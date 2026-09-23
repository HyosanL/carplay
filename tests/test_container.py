import zlib

import pytest

from zkfw import container
from zkfw.errors import ContainerError


def test_parse_orig(orig_img):
    hdr, payload = container.parse(orig_img)
    assert hdr.header_len == 0x23C
    assert hdr.payload_len == 19329024
    assert hdr.inode_count == 983
    assert hdr.block_size == 131072
    assert len(payload) == hdr.payload_len
    assert payload[:4] != b"hsqs"  # vendor blanks the superblock magic


def test_parse_rejects_bad_magic():
    with pytest.raises(ContainerError):
        container.parse(b"NOTZKSW" + b"\x00" * 1000)


def test_parse_rejects_bad_crc(orig_img):
    bad = bytearray(orig_img)
    bad[0x100] ^= 0xFF  # inside the CRC-covered region
    with pytest.raises(ContainerError):
        container.parse(bytes(bad))


def test_build_roundtrips_orig(orig_img):
    hdr, payload = container.parse(orig_img)
    rebuilt = container.build(
        payload,
        inode_count=hdr.inode_count,
        mod_time=hdr.mod_time,
        block_size=hdr.block_size,
    )
    assert rebuilt == orig_img


def test_build_pads_and_crcs():
    payload = b"\x01\x02\x03"  # tiny, unaligned
    img = container.build(payload, inode_count=1, mod_time=0, block_size=131072)
    assert img[:16] == b"ZKSWEV1.0-180127"
    assert (len(img) - 0x23C) % 4096 == 0
    assert zlib.crc32(img[:0x238]) & 0xFFFFFFFF == int.from_bytes(img[0x238:0x23C], "little")
