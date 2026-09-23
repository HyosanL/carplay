import os

from zkfw import metablock


def test_roundtrip_small():
    mw = metablock.MetaWriter()
    mw.write(b"hello world")
    blob = mw.finish()
    out, nxt = metablock.read_metablock(blob, 0)
    assert out == b"hello world"
    assert nxt == len(blob)


def test_incompressible_is_stored_raw():
    payload = os.urandom(4000)
    mw = metablock.MetaWriter()
    mw.write(payload)
    blob = mw.finish()
    # 2-byte header, high bit set, low 15 bits == len
    hdr = int.from_bytes(blob[:2], "little")
    assert hdr & 0x8000
    assert hdr & 0x7FFF == len(payload)
    out, _ = metablock.read_metablock(blob, 0)
    assert out == payload


def test_multiblock_and_index():
    mw = metablock.MetaWriter()
    chunks = [os.urandom(5000) for _ in range(4)]  # forces >8192 spills
    for c in chunks:
        mw.write(c)
    blob = mw.finish()
    joined, index = metablock.read_meta_range(blob, 0, len(blob))
    assert joined == b"".join(chunks)
    assert index[0] == 0  # first block starts at concatenated offset 0
    assert sorted(index) == list(index)  # keys ascending
