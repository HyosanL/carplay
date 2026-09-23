# zkfw Toolkit Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** A pure-Python toolkit that losslessly unpacks and repacks the ZKSW CarPlay
monitor's `ZKSWEV` firmware `.img` files and `ZKSW` `.ftu` UI-layout files, verified by
round-tripping the two reference firmware images with zero file-content changes.

> **Deviations from the pre-written code blocks (applied during execution, after the
> user reported a past hand-modified image was rejected by the updater):**
> 1. `squashfs_write.build_squashfs` uses **fragments** (packs whole small files and
>    sub-block tails into shared blocks) and **deduplicates identical files** (the
>    community build has ~4.6 MB of duplicates, e.g. all six `bg/bgN.png`), so the
>    repack lands within ~0.1 % of the vendor's own payload size.
> 2. `image.unpack` records the vendor's blanked 16-byte superblock prefix in
>    `.zkfw-meta.json` (`blanked_prefix`); `image.pack`/`verify` restore it so the
>    output carries no visible `hsqs` magic, exactly like the shipped builds.
> 3. `image.pack` sets the container `inode_count = len(dirs) + len(files) + 1`
>    (the `+1` is the implicit root inode; `read_image` returns 24 non-root dirs).
> 4. `squashfs_read` resolves inode `uid`/`gid` through the id table and caches the
>    decompressed metadata tables (one-entry cache) so per-file reads stay O(1).
> 5. xz effort is `ZKFW_XZ_PRESET` (default `6`); tests run at `1`. Full-image
>    round-trip tests are marked `@pytest.mark.slow`.
> The committed modules are authoritative where they differ from a code block below.

**Architecture:** One package `zkfw` with a small module per format concern
(`container` = the 572-byte ZKSWEV wrapper, `metablock` = SquashFS metadata-block codec,
`squashfs_read` / `squashfs_write` = a SquashFS 4.0 reader and writer, `ftu` = the
zlib-JSON UI format, `image` = the high-level unpack/pack/verify orchestration, `cli` =
the command-line entry point). The writer **structurally mirrors the vendor images** —
128 KiB xz data blocks, sub-block file tails and whole small files packed into shared
fragment blocks, an NFS export table, section order data/inode/dir/fragment/export/id,
superblock flags `0xC0` — because the device's updater rejected a past hand-modified
image and the user requires output byte-conventional with the known-good build.
`pack` also restores the vendor's blanked superblock-prefix bytes (the shipped images
do not carry a visible `hsqs` magic). Correctness is proven by extracting with an
independent implementation (`PySquashfsImage`, dev-only).

**Tech Stack:** Python 3.12, standard library only at runtime (`lzma`, `zlib`, `struct`,
`pathlib`, `argparse`, `json`). Dev/test: `pytest`, `PySquashfsImage` (independent
oracle, never imported by shipped code).

## Global Constraints

- Python **3.12**; runtime imports limited to the standard library. `PySquashfsImage`
  and `pytest` are test-only and must never be imported from `zkfw/`.
- Package name **`zkfw`**; console entry point **`zkfw`** → `zkfw.cli:main`.
- Reference inputs (already committed): `references/Original Version 260309.img`
  ("ORIG"), `references/User Configurated Version(UI).img` ("UI").
- ORIG facts (assert against these): container header length `0x23C` (572); payload
  length `19329024`; SquashFS `inode_count=983`, `block_size=131072`, `comp_id=4` (xz),
  `block_log=17`, `flags=0xC0`, `id_count=1`, version `4.0`; **24 directories under root
  plus the implicit root inode (25 dirs total, matching `inode_count = 24 + 958 + 1`)**;
  every file `uid==gid==1000`; no symlinks or device nodes. `read_image` returns the
  24 non-root dirs; `build_squashfs` takes the 24 non-root dirs and re-adds root.
- SquashFS write: files ≤ 131072 bytes and every file's sub-block tail go into shared
  **fragment blocks** (mksquashfs default behaviour); exact-multiple-of-block files get
  `frag_index = 0xFFFFFFFF`. xz via `lzma.compress(data, format=lzma.FORMAT_XZ,
  check=lzma.CHECK_CRC32, filters=[{"id": lzma.FILTER_LZMA2, "preset": _XZ_PRESET,
  "dict_size": 131072}])` where `_XZ_PRESET = int(os.environ.get("ZKFW_XZ_PRESET", "6"))`
  (preset only affects size — the LZMA2 props byte is `0x0a` and the xz check is CRC32
  regardless, matching both vendor images); a block/metadata blob is stored uncompressed
  when xz does not shrink it. Superblock `flags = 0xC0`, `fragment_entry_count =
  len(fragment_blocks)`, `block_log = 17`, `compression_id = 4`, version `4.0`,
  `id_count = 1`, `xattr_id_table_start = 0xFFFFFFFFFFFFFFFF`.
- `pack` restores the source image's blanked 16-byte superblock prefix (recorded by
  `unpack` in `.zkfw-meta.json` as `blanked_prefix` hex). The real magic/inode_count/
  mod_time/block_size live only in the ZKSWEV header mirror fields, exactly as the
  vendor ships them.
- SquashFS metadata block: 2-byte little-endian length header; bit `0x8000` set ⇒ the
  following bytes are stored uncompressed; low 15 bits = stored length; uncompressed
  block payload ≤ 8192 bytes.
- Data-block size entry (`block_sizes[]`, u32): bit `0x1000000` set ⇒ stored
  uncompressed; low 24 bits = on-disk length; value `0` ⇒ 131072-byte hole of zeros.
- Inode reference (u64): `(metadata_block_start << 16) | offset_within_block`, where
  `metadata_block_start` is relative to `inode_table_start`.
- `zkfw pack` never writes an image whose re-extraction differs from its input tree;
  on any mismatch it raises and writes nothing.
- Every task ends with `git add` + `git commit`. Commit message style: Conventional
  Commits (`feat:`, `test:`, `fix:`, `docs:`, `chore:`).
- The device flash is USB-recoverable; `references/Original Version 260309.img` is the
  rollback. No task in this plan flashes hardware.

---

## File Structure

| File | Responsibility |
|---|---|
| `pyproject.toml` | package metadata, console script, pytest config |
| `zkfw/__init__.py` | version string, re-exports |
| `zkfw/errors.py` | `ZkfwError`, `ContainerError`, `SquashfsError`, `FtuError` |
| `zkfw/_constants.py` | captured ZKSWEV constant byte blobs |
| `zkfw/container.py` | `ZkswevHeader` dataclass; `parse()`, `build()` |
| `zkfw/metablock.py` | `read_metablock()`, `read_meta_range()`, `MetaWriter` |
| `zkfw/squashfs_read.py` | `Superblock`, `SquashEntry`, `read_image()` → tree + `read_file()` |
| `zkfw/squashfs_write.py` | `build_squashfs(dirs, files, mod_time)` → bytes |
| `zkfw/ftu.py` | `FtuFile` dataclass; `decode()`, `encode()` |
| `zkfw/image.py` | `unpack()`, `pack()`, `verify()` |
| `zkfw/cli.py` | `main()` — argparse dispatch |
| `tests/conftest.py` | reference-image path fixtures, tmp-dir helpers |
| `tests/test_container.py` … `tests/test_cli.py` | one test module per source module |
| `README.md` | usage + format pointers + flash caveat |

---

## Task 1: Scaffold + ZKSWEV container codec

**Files:**
- Create: `pyproject.toml`, `zkfw/__init__.py`, `zkfw/errors.py`, `zkfw/_constants.py`,
  `zkfw/container.py`
- Create: `tests/conftest.py`, `tests/test_container.py`

**Interfaces:**
- Produces:
  - `zkfw.errors.ContainerError` (subclass of `ZkfwError(Exception)`)
  - `zkfw.container.ZkswevHeader` — frozen dataclass with fields
    `header_len: int`, `payload_len: int`, `inode_count: int`, `mod_time: int`,
    `block_size: int`
  - `zkfw.container.parse(data: bytes) -> tuple[ZkswevHeader, bytes]` — returns
    `(header, payload)` where `payload` is exactly `payload_len` bytes (SquashFS image
    plus its 4 KiB zero pad).
  - `zkfw.container.build(payload: bytes, *, inode_count: int, mod_time: int,
    block_size: int) -> bytes` — `payload` is a raw SquashFS image (unpadded ok);
    returns the full `.img` (572-byte header + payload + zero pad to a 4096 multiple).

- [ ] **Step 1: Write `pyproject.toml`**

```toml
[build-system]
requires = ["setuptools>=68"]
build-backend = "setuptools.build_meta"

[project]
name = "zkfw"
version = "0.1.0"
description = "Unpack/repack toolkit for ZKSW CarPlay monitor firmware"
requires-python = ">=3.12"
dependencies = []

[project.optional-dependencies]
dev = ["pytest>=8", "PySquashfsImage==0.9.0", "Pillow"]

[project.scripts]
zkfw = "zkfw.cli:main"

[tool.setuptools.packages.find]
include = ["zkfw*"]

[tool.pytest.ini_options]
testpaths = ["tests"]
```

- [ ] **Step 2: Write `zkfw/__init__.py` and `zkfw/errors.py`**

```python
# zkfw/__init__.py
__version__ = "0.1.0"
```

```python
# zkfw/errors.py
class ZkfwError(Exception):
    """Base class for all zkfw errors."""


class ContainerError(ZkfwError):
    """Malformed ZKSWEV .img container."""


class SquashfsError(ZkfwError):
    """Malformed or unsupported SquashFS payload."""


class FtuError(ZkfwError):
    """Malformed ZKSW .ftu file."""
```

- [ ] **Step 3: Capture the ZKSWEV constant blobs into `zkfw/_constants.py`**

Run:
```bash
python - <<'PY'
d = open("references/Original Version 260309.img", "rb").read()
print("PREFIX_10_18 =", d[0x10:0x18])
print("len const table =", len(d[0x30:0x238]))
open("zkfw/_constants.py", "w").write(
    '"""Byte blobs captured verbatim from the ZKSWEV header; identical across all\n'
    "known factory and community builds (verified: ORIG and UI match on [0x10:0x18]\n"
    'and [0x30:0x238])."""\n\n'
    f"MAGIC = {d[0:16]!r}\n"
    f"PREFIX_10_18 = {d[0x10:0x18]!r}\n"
    f"HEADER_LEN = 0x23C\n"
    f"CONST_TABLE = bytes.fromhex(\n        {d[0x30:0x238].hex()!r}\n    )\n"
)
PY
python -c "import zkfw._constants as c; assert len(c.CONST_TABLE)==0x238-0x30; assert c.MAGIC==b'ZKSWEV1.0-180127'; print('ok', len(c.CONST_TABLE))"
```
Expected: prints `PREFIX_10_18 = b'0\x010#\x03\x10\x60l'` (or equivalent), `len const table = 520`, then `ok 520`.

- [ ] **Step 4: Write the failing test `tests/conftest.py` + `tests/test_container.py`**

```python
# tests/conftest.py
from pathlib import Path
import pytest

REPO = Path(__file__).resolve().parent.parent
REFS = REPO / "references"


@pytest.fixture(scope="session")
def orig_img() -> bytes:
    return (REFS / "Original Version 260309.img").read_bytes()


@pytest.fixture(scope="session")
def ui_img() -> bytes:
    return (REFS / "User Configurated Version(UI).img").read_bytes()
```

```python
# tests/test_container.py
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
```

- [ ] **Step 5: Run tests, verify they fail**

Run: `python -m pytest tests/test_container.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'zkfw.container'`.

- [ ] **Step 6: Implement `zkfw/container.py`**

```python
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
```

- [ ] **Step 7: Run tests, verify pass**

Run: `python -m pytest tests/test_container.py -v`
Expected: 5 passed.

- [ ] **Step 8: Commit**

```bash
git add pyproject.toml zkfw/ tests/conftest.py tests/test_container.py
git commit -m "feat: ZKSWEV container parse/build with round-trip test"
```

---

## Task 2: SquashFS metadata-block codec

**Files:**
- Create: `zkfw/metablock.py`, `tests/test_metablock.py`

**Interfaces:**
- Consumes: nothing.
- Produces:
  - `read_metablock(data: bytes, offset: int) -> tuple[bytes, int]` — `(uncompressed,
    next_offset)`.
  - `read_meta_range(data: bytes, start: int, end: int) -> tuple[bytes, dict[int, int]]`
    — concatenated uncompressed metadata for the blocks in `[start, end)`, plus a map
    `{block_start_relative_to_`start`: offset_into_concatenated_bytes}`.
  - `class MetaWriter` with `write(self, b: bytes) -> None`, `pos(self) -> tuple[int, int]`
    (returns `(compressed_bytes_emitted_so_far, bytes_buffered_in_current_block)` —
    i.e. the inode-ref components for data written next), and
    `finish(self) -> bytes` (flushes and returns the whole compressed stream).

- [ ] **Step 1: Write the failing test `tests/test_metablock.py`**

```python
import os
import pytest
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
```

- [ ] **Step 2: Run test, verify fail**

Run: `python -m pytest tests/test_metablock.py -v`
Expected: FAIL — `ModuleNotFoundError`.

- [ ] **Step 3: Implement `zkfw/metablock.py`**

```python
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
```

- [ ] **Step 4: Run test, verify pass**

Run: `python -m pytest tests/test_metablock.py -v`
Expected: 3 passed.

- [ ] **Step 5: Commit**

```bash
git add zkfw/metablock.py tests/test_metablock.py
git commit -m "feat: SquashFS metadata-block reader and MetaWriter"
```

---

## Task 3: SquashFS reader

**Files:**
- Create: `zkfw/squashfs_read.py`, `tests/test_squashfs_read.py`

**Interfaces:**
- Consumes: `zkfw.metablock.read_metablock`, `zkfw.metablock.read_meta_range`;
  `zkfw.container.parse` (tests only).
- Produces:
  - `reconstruct_superblock(payload: bytes, *, inode_count: int, mod_time: int,
    block_size: int) -> bytes` — returns `payload` with its first 16 bytes overwritten
    by a valid SquashFS 4.0 superblock prefix (`b"hsqs"` + the three values).
  - `@dataclass Superblock` — fields `inode_count, mod_time, block_size, frag_count,
    comp_id, block_log, flags, id_count, version, root_ref, bytes_used, id_table,
    inode_table, dir_table, frag_table, export_table` (all `int`).
  - `parse_superblock(payload: bytes) -> Superblock`.
  - `@dataclass SquashEntry` — `path: str`, `is_dir: bool`, `mode: int`, `uid: int`,
    `gid: int`, `mtime: int`, `size: int`, and private `_inode: dict`.
  - `read_image(payload: bytes, sb: Superblock) -> list[SquashEntry]` — the full tree,
    depth-first, `path` like `"/lib/libzkgui.so"`, root itself excluded.
  - `read_file(payload: bytes, sb: Superblock, entry: SquashEntry) -> bytes`.

- [ ] **Step 1: Write the failing test `tests/test_squashfs_read.py`**

```python
import hashlib
import pytest
from zkfw import container, squashfs_read as sr

pysq = pytest.importorskip("PySquashfsImage")


@pytest.fixture(scope="module")
def orig_payload(orig_img):
    hdr, payload = container.parse(orig_img)
    fixed = sr.reconstruct_superblock(
        payload, inode_count=hdr.inode_count, mod_time=hdr.mod_time,
        block_size=hdr.block_size,
    )
    return fixed


@pytest.fixture(scope="module")
def orig_sb(orig_payload):
    return sr.parse_superblock(orig_payload)


def test_superblock(orig_sb):
    assert orig_sb.inode_count == 983
    assert orig_sb.block_size == 131072
    assert orig_sb.comp_id == 4
    assert orig_sb.block_log == 17
    assert orig_sb.flags == 0xC0
    assert orig_sb.id_count == 1
    assert orig_sb.version == (4, 0)


def test_tree_shape(orig_payload, orig_sb):
    entries = sr.read_image(orig_payload, orig_sb)
    dirs = [e for e in entries if e.is_dir]
    files = [e for e in entries if not e.is_dir]
    assert len(dirs) == 24  # root inode is not listed
    assert len(files) == 958
    assert all(e.uid == 1000 and e.gid == 1000 for e in entries)
    by_path = {e.path: e for e in entries}
    assert by_path["/lib/libzkgui.so"].size == 3221732
    assert "/ui/HomePage/home_icon_carinfo_n.png" in by_path


def test_file_contents_match_independent_reader(orig_payload, orig_sb, tmp_path):
    entries = sr.read_image(orig_payload, orig_sb)
    mine = {
        e.path: hashlib.sha256(sr.read_file(orig_payload, orig_sb, e)).hexdigest()
        for e in entries if not e.is_dir
    }
    p = tmp_path / "recon.sqfs"
    p.write_bytes(orig_payload)
    img = pysq.SquashFsImage.from_file(str(p))
    ref = {
        f.path: hashlib.sha256(b"".join(f.iter_bytes())).hexdigest()
        for f in img if f.is_file
    }
    img.close()
    assert mine == ref
```

- [ ] **Step 2: Run test, verify fail**

Run: `python -m pytest tests/test_squashfs_read.py -v`
Expected: FAIL — `ModuleNotFoundError: No module named 'zkfw.squashfs_read'`.

- [ ] **Step 3: Implement `zkfw/squashfs_read.py`**

```python
"""Minimal SquashFS 4.0 reader (directories + regular files; xz; fragments supported)."""
from __future__ import annotations

import lzma
import struct
from dataclasses import dataclass, field

from .errors import SquashfsError
from .metablock import read_metablock, read_meta_range

_SQFS_MAGIC = 0x73717368


def reconstruct_superblock(payload: bytes, *, inode_count: int, mod_time: int,
                           block_size: int) -> bytes:
    out = bytearray(payload)
    out[0:16] = struct.pack("<IIII", _SQFS_MAGIC, inode_count, mod_time, block_size)
    return bytes(out)


@dataclass
class Superblock:
    inode_count: int
    mod_time: int
    block_size: int
    frag_count: int
    comp_id: int
    block_log: int
    flags: int
    id_count: int
    version: tuple[int, int]
    root_ref: int
    bytes_used: int
    id_table: int
    inode_table: int
    dir_table: int
    frag_table: int
    export_table: int


def parse_superblock(payload: bytes) -> Superblock:
    (magic, inode_count, mod_time, block_size, frag_count,
     comp_id, block_log, flags, id_count, v_maj, v_min) = struct.unpack_from("<IIIIIHHHHHH", payload, 0)
    if magic != _SQFS_MAGIC:
        raise SquashfsError("bad SquashFS magic after reconstruction")
    (root_ref, bytes_used, id_table, _xattr,
     inode_table, dir_table, frag_table, export_table) = struct.unpack_from("<QQQQQQQQ", payload, 32)
    return Superblock(inode_count, mod_time, block_size, frag_count, comp_id, block_log,
                      flags, id_count, (v_maj, v_min), root_ref, bytes_used, id_table,
                      inode_table, dir_table, frag_table, export_table)


@dataclass
class SquashEntry:
    path: str
    is_dir: bool
    mode: int
    uid: int
    gid: int
    mtime: int
    size: int
    _inode: dict = field(repr=False, default_factory=dict)


def _ref(ref: int) -> tuple[int, int]:
    return (ref >> 16) & 0xFFFFFFFFFFFF, ref & 0xFFFF


def _parse_inode(meta: bytes, pos: int) -> dict:
    itype, mode, uid, gid, mtime, inum = struct.unpack_from("<HHHHiI", meta, pos)
    body = pos + 16
    d = {"type": itype, "mode": mode, "uid": uid, "gid": gid, "mtime": mtime, "inum": inum}
    if itype == 1:  # basic dir
        start_block, nlink, fsize, offset, parent = struct.unpack_from("<IIHHI", meta, body)
        d.update(kind="dir", start_block=start_block, dir_size=fsize, dir_offset=offset)
    elif itype == 8:  # extended dir
        nlink, fsize, start_block, parent, i_count, offset, xattr = struct.unpack_from("<IIIIHHI", meta, body)
        d.update(kind="dir", start_block=start_block, dir_size=fsize, dir_offset=offset)
    elif itype == 2:  # basic file
        blocks_start, frag_idx, block_off, fsize = struct.unpack_from("<IIII", meta, body)
        nblocks = (fsize + 131071) // 131072 if frag_idx == 0xFFFFFFFF else fsize // 131072
        bs = struct.unpack_from("<%dI" % nblocks, meta, body + 16)
        d.update(kind="file", blocks_start=blocks_start, frag_idx=frag_idx,
                 block_off=block_off, fsize=fsize, block_sizes=bs)
    elif itype == 9:  # extended file
        blocks_start, fsize, sparse, nlink, frag_idx, block_off, xattr = struct.unpack_from("<QQQIIII", meta, body)
        nblocks = (fsize + 131071) // 131072 if frag_idx == 0xFFFFFFFF else fsize // 131072
        bs = struct.unpack_from("<%dI" % nblocks, meta, body + 40)
        d.update(kind="file", blocks_start=blocks_start, frag_idx=frag_idx,
                 block_off=block_off, fsize=fsize, block_sizes=bs)
    else:
        raise SquashfsError(f"unsupported inode type {itype}")
    return d


def _read_dir_listing(meta: bytes, start: int, size: int):
    end = start + size - 3  # size field is (bytes + 3)
    pos = start
    while pos < end:
        count, _start_block, _base = struct.unpack_from("<IiI", meta, pos)
        pos += 12
        for _ in range(count + 1):
            offset, delta, etype, name_size = struct.unpack_from("<HhHH", meta, pos)
            pos += 8
            name = meta[pos:pos + name_size + 1].decode()
            pos += name_size + 1
            yield name, _start_block, offset, etype


def _read_id_table(payload: bytes, sb: Superblock) -> list[int]:
    if sb.id_count == 0:
        return []
    nptr = (sb.id_count * 4 + 8191) // 8192
    ptrs = struct.unpack_from("<%dQ" % nptr, payload, sb.id_table)
    ids: list[int] = []
    for pt in ptrs:
        mb, _ = read_metablock(payload, pt)
        ids.extend(struct.unpack_from("<%dI" % (len(mb) // 4), mb, 0))
    return ids[:sb.id_count]


def _load_tables(payload: bytes, sb: Superblock):
    inode_meta, imap = read_meta_range(payload, sb.inode_table, sb.dir_table)
    dir_meta, dmap = read_meta_range(payload, sb.dir_table, sb.frag_table)
    frags: list[tuple[int, int]] = []
    if sb.frag_count:
        nptr = (sb.frag_count + 511) // 512
        ptrs = struct.unpack_from("<%dQ" % nptr, payload, sb.frag_table)
        for pt in ptrs:
            mb, _ = read_metablock(payload, pt)
            for k in range(0, len(mb), 16):
                st, sz, _u = struct.unpack_from("<QII", mb, k)
                frags.append((st, sz))
    return inode_meta, imap, dir_meta, dmap, frags


def read_image(payload: bytes, sb: Superblock) -> list[SquashEntry]:
    inode_meta, imap, dir_meta, dmap, _frags = _load_tables(payload, sb)
    ids = _read_id_table(payload, sb)

    def _id(idx: int) -> int:
        # inode uid/gid fields are indices into the id table, not literal ids
        return ids[idx] if idx < len(ids) else idx

    entries: list[SquashEntry] = []

    def walk(iblk: int, ioff: int, path: str) -> None:
        ino = _parse_inode(inode_meta, imap[iblk] + ioff)
        uid, gid = _id(ino["uid"]), _id(ino["gid"])
        if ino["kind"] == "dir":
            if path:
                entries.append(SquashEntry(path, True, ino["mode"], uid, gid,
                                           ino["mtime"], 0, ino))
            base = dmap[ino["start_block"]] + ino["dir_offset"]
            for name, sblk, soff, _t in _read_dir_listing(dir_meta, base, ino["dir_size"]):
                walk(sblk, soff, f"{path}/{name}")
        else:
            entries.append(SquashEntry(path, False, ino["mode"], uid, gid,
                                       ino["mtime"], ino["fsize"], ino))

    rblk, roff = _ref(sb.root_ref)
    walk(rblk, roff, "")
    return entries


def read_file(payload: bytes, sb: Superblock, entry: SquashEntry) -> bytes:
    _im, _imap, _dm, _dmap, frags = _load_tables(payload, sb)
    ino = entry._inode
    out = bytearray()
    pos = ino["blocks_start"]
    for bsz in ino["block_sizes"]:
        real = bsz & 0xFFFFFF
        if real == 0:
            out += b"\x00" * sb.block_size
            continue
        blk = payload[pos:pos + real]
        out += blk if (bsz & 0x1000000) else lzma.decompress(blk)
        pos += real
    if ino["frag_idx"] != 0xFFFFFFFF:
        st, sz = frags[ino["frag_idx"]]
        real = sz & 0xFFFFFF
        fblk = payload[st:st + real]
        fdata = fblk if (sz & 0x1000000) else lzma.decompress(fblk)
        need = ino["fsize"] - len(out)
        out += fdata[ino["block_off"]:ino["block_off"] + need]
    return bytes(out[:ino["fsize"]])
```

- [ ] **Step 4: Run test, verify pass**

Run: `python -m pytest tests/test_squashfs_read.py -v`
Expected: 3 passed (the third compares 958 SHA-256s against `PySquashfsImage`).

- [ ] **Step 5: Add the same check for the UI image**

Append to `tests/test_squashfs_read.py`:

```python
def test_ui_image_reads(ui_img, tmp_path):
    hdr, payload = container.parse(ui_img)
    fixed = sr.reconstruct_superblock(
        payload, inode_count=hdr.inode_count, mod_time=hdr.mod_time,
        block_size=hdr.block_size,
    )
    sb = sr.parse_superblock(fixed)
    entries = sr.read_image(fixed, sb)
    assert len([e for e in entries if not e.is_dir]) == 958
    car = next(e for e in entries if e.path == "/ui/HomePage/home_icon_carinfo_s.png")
    blob = sr.read_file(fixed, sb, car)
    assert blob[:8] == b"\x89PNG\r\n\x1a\n"
```

Run: `python -m pytest tests/test_squashfs_read.py -v`
Expected: 4 passed.

- [ ] **Step 6: Commit**

```bash
git add zkfw/squashfs_read.py tests/test_squashfs_read.py
git commit -m "feat: SquashFS 4.0 reader validated against PySquashfsImage"
```

---

## Task 4: `unpack` + CLI

**Files:**
- Create: `zkfw/image.py`, `zkfw/cli.py`, `tests/test_image.py`, `tests/test_cli.py`

**Interfaces:**
- Consumes: `container.parse`, `squashfs_read.*`.
- Produces:
  - `zkfw.image.unpack(img_path: str | Path, out_dir: str | Path) -> None` — writes the
    file tree under `out_dir` and a manifest `out_dir/.zkfw-meta.json` containing
    `{"inode_count": int, "mod_time": int, "block_size": int}`.
  - `zkfw.cli.main(argv: list[str] | None = None) -> int`.

- [ ] **Step 1: Write the failing test `tests/test_image.py`**

```python
import json
from pathlib import Path
from zkfw import image


def test_unpack_orig(orig_img, tmp_path):
    src = tmp_path / "orig.img"
    src.write_bytes(orig_img)
    out = tmp_path / "tree"
    image.unpack(src, out)
    files = [p for p in out.rglob("*") if p.is_file() and p.name != ".zkfw-meta.json"]
    assert len(files) == 958
    assert (out / "lib" / "libzkgui.so").stat().st_size == 3221732
    meta = json.loads((out / ".zkfw-meta.json").read_text())
    assert meta["inode_count"] == 983
    assert meta["block_size"] == 131072
```

- [ ] **Step 2: Write the failing test `tests/test_cli.py`**

```python
from zkfw.cli import main


def test_cli_unpack(orig_img, tmp_path, capsys):
    src = tmp_path / "orig.img"
    src.write_bytes(orig_img)
    rc = main(["unpack", str(src), str(tmp_path / "out")])
    assert rc == 0
    assert (tmp_path / "out" / "etc" / "EasyUI.cfg").is_file()
```

- [ ] **Step 3: Run tests, verify fail**

Run: `python -m pytest tests/test_image.py tests/test_cli.py -v`
Expected: FAIL — `ModuleNotFoundError`.

- [ ] **Step 4: Implement `zkfw/image.py` (`unpack` only for now)**

```python
"""High-level unpack / pack / verify orchestration."""
from __future__ import annotations

import json
from pathlib import Path

from . import container, squashfs_read as sr

_MANIFEST = ".zkfw-meta.json"


def unpack(img_path: str | Path, out_dir: str | Path) -> None:
    data = Path(img_path).read_bytes()
    hdr, payload = container.parse(data)
    fixed = sr.reconstruct_superblock(
        payload, inode_count=hdr.inode_count, mod_time=hdr.mod_time,
        block_size=hdr.block_size,
    )
    sb = sr.parse_superblock(fixed)
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    for entry in sr.read_image(fixed, sb):
        target = out / entry.path.lstrip("/")
        if entry.is_dir:
            target.mkdir(parents=True, exist_ok=True)
        else:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(sr.read_file(fixed, sb, entry))
    (out / _MANIFEST).write_text(json.dumps({
        "inode_count": hdr.inode_count,
        "mod_time": hdr.mod_time,
        "block_size": hdr.block_size,
    }, indent=2))
```

- [ ] **Step 5: Implement `zkfw/cli.py` (`unpack` subcommand only)**

```python
"""zkfw command-line entry point."""
from __future__ import annotations

import argparse
import sys

from . import image


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="zkfw")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_unpack = sub.add_parser("unpack", help="extract a .img to a directory")
    p_unpack.add_argument("img")
    p_unpack.add_argument("out_dir")

    args = parser.parse_args(argv)
    if args.cmd == "unpack":
        image.unpack(args.img, args.out_dir)
        print(f"unpacked {args.img} -> {args.out_dir}")
        return 0
    return 2


if __name__ == "__main__":
    sys.exit(main())
```

- [ ] **Step 6: Run tests, verify pass**

Run: `python -m pytest tests/test_image.py tests/test_cli.py -v`
Expected: 2 passed.

- [ ] **Step 7: Commit**

```bash
git add zkfw/image.py zkfw/cli.py tests/test_image.py tests/test_cli.py
git commit -m "feat: zkfw unpack command"
```

---

## Task 5: SquashFS writer

**Files:**
- Create: `zkfw/squashfs_write.py`, `tests/test_squashfs_write.py`

**Interfaces:**
- Consumes: `zkfw.metablock.MetaWriter`; `zkfw.squashfs_read` (tests only, as oracle).
- Produces:
  - `build_squashfs(dirs: set[str], files: dict[str, bytes], mod_time: int) -> bytes`
    — `dirs` and `files` keys are absolute POSIX paths (`"/"` is implied and must NOT be
    in `dirs`); returns a complete, standalone SquashFS 4.0 image (valid `hsqs`
    superblock, no fragments, xz, EXPORTABLE). Length is a multiple of 4096.

- [ ] **Step 1: Write the failing test `tests/test_squashfs_write.py`**

```python
import hashlib
import pytest
from zkfw import container, squashfs_read as sr, squashfs_write as sw

pysq = pytest.importorskip("PySquashfsImage")


def _reextract(image_bytes, tmp_path):
    p = tmp_path / "built.sqfs"
    p.write_bytes(image_bytes)
    img = pysq.SquashFsImage.from_file(str(p))
    files = {f.path: hashlib.sha256(b"".join(f.iter_bytes())).hexdigest()
             for f in img if f.is_file}
    dirs = {(f.path or "/") for f in img if f.is_dir}
    img.close()
    return dirs, files


def test_small_tree_roundtrip(tmp_path):
    dirs = {"/a", "/a/b"}
    files = {"/a/hello.txt": b"hello\n", "/a/b/big.bin": b"Z" * 300000, "/empty": b""}
    image_bytes = sw.build_squashfs(dirs, files, mod_time=1_700_000_000)
    assert len(image_bytes) % 4096 == 0
    gdirs, gfiles = _reextract(image_bytes, tmp_path)
    assert {"/a", "/a/b"} <= gdirs
    assert gfiles == {p: hashlib.sha256(c).hexdigest() for p, c in files.items()}


def test_full_orig_roundtrip(orig_img, tmp_path):
    hdr, payload = container.parse(orig_img)
    fixed = sr.reconstruct_superblock(
        payload, inode_count=hdr.inode_count, mod_time=hdr.mod_time,
        block_size=hdr.block_size)
    sb = sr.parse_superblock(fixed)
    entries = sr.read_image(fixed, sb)
    dirs = {e.path for e in entries if e.is_dir}
    files = {e.path: sr.read_file(fixed, sb, e) for e in entries if not e.is_dir}

    image_bytes = sw.build_squashfs(dirs, files, mod_time=hdr.mod_time)

    gdirs, gfiles = _reextract(image_bytes, tmp_path)
    assert gdirs >= dirs
    want = {p: hashlib.sha256(c).hexdigest() for p, c in files.items()}
    assert gfiles == want
```

- [ ] **Step 2: Run test, verify fail**

Run: `python -m pytest tests/test_squashfs_write.py -v`
Expected: FAIL — `ModuleNotFoundError`.

- [ ] **Step 3: Implement `zkfw/squashfs_write.py`**

```python
"""Minimal SquashFS 4.0 writer: directories + regular files, no fragments, xz."""
from __future__ import annotations

import lzma
import os
import struct

from .metablock import MetaWriter

_SQFS_MAGIC = 0x73717368
_BLOCK = 131072
_XZ_FILTERS = [{"id": lzma.FILTER_LZMA2, "preset": 9, "dict_size": _BLOCK}]


def _xz(data: bytes) -> bytes:
    return lzma.compress(data, format=lzma.FORMAT_XZ, check=lzma.CHECK_CRC32,
                         filters=_XZ_FILTERS)


def _count_metablocks(mb: bytes) -> list[int]:
    """Byte offsets of each metadata block within a MetaWriter stream."""
    offs, o = [], 0
    while o < len(mb):
        (h,) = struct.unpack_from("<H", mb, o)
        offs.append(o)
        o += 2 + (h & 0x7FFF)
    return offs


def build_squashfs(dirs: set[str], files: dict[str, bytes], mod_time: int) -> bytes:
    # ---- children map + inode numbering (pre-order DFS from "/") ----
    children: dict[str, list[str]] = {"/": []}
    for d in dirs:
        children.setdefault(d, [])
    for path in list(dirs) + list(files):
        if path == "/":
            continue
        parent = path.rsplit("/", 1)[0] or "/"
        children.setdefault(parent, []).append(path)

    inum: dict[str, int] = {}
    order: list[str] = []
    counter = 0

    def assign(path: str) -> None:
        nonlocal counter
        counter += 1
        inum[path] = counter
        order.append(path)
        for c in sorted(children.get(path, [])):
            assign(c)

    assign("/")
    n_inodes = counter

    # ---- data blocks (out begins with a 96-byte superblock placeholder) ----
    out = bytearray(96)
    layout: dict[str, tuple[int, list[int], int]] = {}
    for path in order:
        if path not in files:
            continue
        content = files[path]
        start = len(out)
        sizes: list[int] = []
        for off in range(0, len(content), _BLOCK):
            chunk = content[off:off + _BLOCK]
            comp = _xz(chunk)
            if len(comp) < len(chunk):
                out += comp
                sizes.append(len(comp))
            else:
                out += chunk
                sizes.append(len(chunk) | 0x1000000)
        layout[path] = (start, sizes, len(content))

    # ---- inode table (files first, then dirs bottom-up) + directory table ----
    iw = MetaWriter()
    dw = MetaWriter()
    inode_ref: dict[str, int] = {}

    for path in order:
        if path not in files:
            continue
        blocks_start, sizes, fsize = layout[path]
        blk, off = iw.pos()
        inode_ref[path] = (blk << 16) | off
        hdr = struct.pack("<HHHHiI", 2, 0o100644, 0, 0, mod_time, inum[path])
        body = struct.pack("<IIII", blocks_start, 0xFFFFFFFF, 0, fsize)
        body += b"".join(struct.pack("<I", s) for s in sizes)
        iw.write(hdr + body)

    for path in reversed([p for p in order if p in children]):
        kids = sorted(children.get(path, []))
        dblk, doff = dw.pos()
        listing = bytearray()
        i = 0
        while i < len(kids):
            hdr_block = inode_ref[kids[i]] >> 16
            base_inum = inum[kids[i]]
            group: list[str] = []
            while i < len(kids) and len(group) < 256:
                k = kids[i]
                if (inode_ref[k] >> 16) != hdr_block:
                    break
                if not (-32768 <= inum[k] - base_inum <= 32767):
                    break
                group.append(k)
                i += 1
            listing += struct.pack("<IiI", len(group) - 1, hdr_block, base_inum)
            for k in group:
                r = inode_ref[k]
                name = os.path.basename(k).encode()
                etype = 1 if k in dirs or k == "/" else 2
                listing += struct.pack("<HhHH", r & 0xFFFF, inum[k] - base_inum,
                                       etype, len(name) - 1) + name
        dw.write(bytes(listing))
        dir_size = len(listing) + 3
        parent = path.rsplit("/", 1)[0] or "/"
        parent_inum = inum[parent] if path != "/" else n_inodes + 1
        blk, off = iw.pos()
        inode_ref[path] = (blk << 16) | off
        nlink = 2 + sum(1 for k in kids if k in dirs)
        hdr = struct.pack("<HHHHiI", 1, 0o040755, 0, 0, mod_time, inum[path])
        body = struct.pack("<IIHHI", dblk, nlink, dir_size, doff, parent_inum)
        iw.write(hdr + body)

    inode_table = iw.finish()
    dir_table = dw.finish()

    # ---- export (lookup) table: ref per inode number ----
    ew = MetaWriter()
    refs = [0] * n_inodes
    for path, r in inode_ref.items():
        refs[inum[path] - 1] = r
    for r in refs:
        ew.write(struct.pack("<Q", r))
    export_meta = ew.finish()

    idw = MetaWriter()
    idw.write(struct.pack("<I", 1000))
    id_meta = idw.finish()

    # ---- assemble: [sb][data][inode tbl][dir tbl][export ptrs+meta][id ptrs+meta] ----
    inode_table_start = len(out)
    out += inode_table
    dir_table_start = len(out)
    out += dir_table
    frag_table_start = len(out)  # zero entries; value must still be < bytes_used

    ex_offs = _count_metablocks(export_meta)
    export_table_start = len(out)
    out += b"\x00" * (8 * len(ex_offs))
    ex_meta_pos = len(out)
    out += export_meta
    for i, rel in enumerate(ex_offs):
        struct.pack_into("<Q", out, export_table_start + 8 * i, ex_meta_pos + rel)

    id_offs = _count_metablocks(id_meta)
    id_table_start = len(out)
    out += b"\x00" * (8 * len(id_offs))
    id_meta_pos = len(out)
    out += id_meta
    for i, rel in enumerate(id_offs):
        struct.pack_into("<Q", out, id_table_start + 8 * i, id_meta_pos + rel)

    bytes_used = len(out)

    sb = struct.pack("<IIIIIHHHHHH", _SQFS_MAGIC, n_inodes, mod_time, _BLOCK, 0,
                     4, 17, 0xC0, 1, 4, 0)
    sb += struct.pack("<QQQQQQQQ", inode_ref["/"], bytes_used, id_table_start,
                      0xFFFFFFFFFFFFFFFF, inode_table_start, dir_table_start,
                      frag_table_start, export_table_start)
    out[0:96] = sb
    out += b"\x00" * (-len(out) % 4096)
    return bytes(out)
```

- [ ] **Step 4: Run test, verify pass**

Run: `python -m pytest tests/test_squashfs_write.py -v`
Expected: 2 passed (the second round-trips all 958 ORIG files through the writer and
back out via `PySquashfsImage`).

- [ ] **Step 5: Add a self-consistency test (our reader reads our writer)**

Append to `tests/test_squashfs_write.py`:

```python
def test_writer_output_reads_with_our_reader(tmp_path):
    dirs = {"/x"}
    files = {"/x/a.bin": b"A" * 200000, "/x/b.txt": b"hello world"}
    image_bytes = sw.build_squashfs(dirs, files, mod_time=123)
    sb = sr.parse_superblock(image_bytes)
    entries = {e.path: e for e in sr.read_image(image_bytes, sb)}
    assert sr.read_file(image_bytes, sb, entries["/x/a.bin"]) == files["/x/a.bin"]
    assert sr.read_file(image_bytes, sb, entries["/x/b.txt"]) == files["/x/b.txt"]
```

Run: `python -m pytest tests/test_squashfs_write.py -v`
Expected: 3 passed.

- [ ] **Step 6: Commit**

```bash
git add zkfw/squashfs_write.py tests/test_squashfs_write.py
git commit -m "feat: no-fragment SquashFS 4.0 writer with full round-trip test"
```

---

## Task 6: `pack` + `verify` + CLI

**Files:**
- Modify: `zkfw/image.py`, `zkfw/cli.py`
- Modify: `tests/test_image.py`, `tests/test_cli.py`

**Interfaces:**
- Consumes: `squashfs_write.build_squashfs`, `container.build`, `unpack`.
- Produces:
  - `zkfw.image.pack(in_dir: str | Path, img_path: str | Path, *,
    mod_time: int | None = None) -> None` — reads `.zkfw-meta.json`, builds a SquashFS
    from the tree, wraps it, writes `img_path`. Before writing it re-extracts its own
    output in memory and raises `ZkfwError` if any file/dir differs from `in_dir`.
  - `zkfw.image.verify(img_path: str | Path) -> dict` — unpack→pack→unpack round trip;
    returns `{"files": int, "dirs": int, "size_in": int, "size_out": int,
    "content_identical": True}`; raises on any content mismatch.

- [ ] **Step 1: Write the failing tests**

Add to `tests/test_image.py`:

```python
import hashlib
from zkfw import image


def _hash_tree(root):
    return {
        str(p.relative_to(root)).replace("\\", "/"): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in root.rglob("*") if p.is_file() and p.name != ".zkfw-meta.json"
    }


def test_pack_roundtrip_preserves_every_file(orig_img, tmp_path):
    src = tmp_path / "orig.img"
    src.write_bytes(orig_img)
    tree = tmp_path / "tree"
    image.unpack(src, tree)
    before = _hash_tree(tree)

    repacked = tmp_path / "repacked.img"
    image.pack(tree, repacked)

    tree2 = tmp_path / "tree2"
    image.unpack(repacked, tree2)
    assert _hash_tree(tree2) == before


def test_verify_orig(orig_img, tmp_path):
    src = tmp_path / "orig.img"
    src.write_bytes(orig_img)
    report = image.verify(src)
    assert report["files"] == 958
    assert report["content_identical"] is True


def test_verify_ui(ui_img, tmp_path):
    src = tmp_path / "ui.img"
    src.write_bytes(ui_img)
    assert image.verify(src)["files"] == 958


def test_pack_detects_swapped_png(orig_img, tmp_path):
    src = tmp_path / "orig.img"
    src.write_bytes(orig_img)
    tree = tmp_path / "tree"
    image.unpack(src, tree)
    (tree / "ui" / "HomePage" / "home_icon_carinfo_n.png").write_bytes(
        b"\x89PNG\r\n\x1a\n" + b"x" * 5000)
    out = tmp_path / "modded.img"
    image.pack(tree, out)          # must succeed
    tree3 = tmp_path / "tree3"
    image.unpack(out, tree3)
    changed = [k for k, v in _hash_tree(tree3).items() if v != _hash_tree(tree).get(k)]
    assert changed == ["ui/HomePage/home_icon_carinfo_n.png"]
```

Add to `tests/test_cli.py`:

```python
def test_cli_verify(orig_img, tmp_path, capsys):
    src = tmp_path / "orig.img"
    src.write_bytes(orig_img)
    assert main(["verify", str(src)]) == 0
    assert "958" in capsys.readouterr().out


def test_cli_pack(orig_img, tmp_path):
    src = tmp_path / "orig.img"
    src.write_bytes(orig_img)
    main(["unpack", str(src), str(tmp_path / "t")])
    assert main(["pack", str(tmp_path / "t"), str(tmp_path / "out.img")]) == 0
    assert (tmp_path / "out.img").stat().st_size % 4096 == 572 % 4096
```

- [ ] **Step 2: Run tests, verify fail**

Run: `python -m pytest tests/test_image.py tests/test_cli.py -v`
Expected: FAIL — `AttributeError: module 'zkfw.image' has no attribute 'pack'`.

- [ ] **Step 3: Extend `zkfw/image.py`**

```python
# add these imports at the top
import hashlib
import time
from . import squashfs_write as sw
from .errors import ZkfwError


def _read_tree(img_bytes: bytes) -> tuple[set[str], dict[str, str]]:
    """Return (dir paths, {file path: sha256 hex}) for an in-memory .img."""
    hdr, payload = container.parse(img_bytes)
    fixed = sr.reconstruct_superblock(
        payload, inode_count=hdr.inode_count, mod_time=hdr.mod_time,
        block_size=hdr.block_size)
    sb = sr.parse_superblock(fixed)
    dirs, files = set(), {}
    for e in sr.read_image(fixed, sb):
        if e.is_dir:
            dirs.add(e.path)
        else:
            files[e.path] = hashlib.sha256(sr.read_file(fixed, sb, e)).hexdigest()
    return dirs, files


def pack(in_dir: str | Path, img_path: str | Path, *, mod_time: int | None = None) -> None:
    root = Path(in_dir)
    meta = json.loads((root / _MANIFEST).read_text())
    dirs: set[str] = set()
    files: dict[str, bytes] = {}
    for p in sorted(root.rglob("*")):
        if p.name == _MANIFEST:
            continue
        rel = "/" + p.relative_to(root).as_posix()
        if p.is_dir():
            dirs.add(rel)
        else:
            files[rel] = p.read_bytes()
    mtime = int(time.time()) if mod_time is None else mod_time
    sqfs = sw.build_squashfs(dirs, files, mtime)
    img = container.build(sqfs, inode_count=len(dirs) + len(files) + 1,  # +1: root inode
                          mod_time=mtime, block_size=meta["block_size"])

    want_files = {k: hashlib.sha256(v).hexdigest() for k, v in files.items()}
    got_dirs, got_files = _read_tree(img)
    if got_files != want_files or not dirs <= got_dirs:
        raise ZkfwError("re-extraction of packed image does not match input tree")
    Path(img_path).write_bytes(img)


def verify(img_path: str | Path) -> dict:
    import tempfile
    data = Path(img_path).read_bytes()
    _, before = _read_tree(data)
    before_dirs, _ = _read_tree(data)
    with tempfile.TemporaryDirectory() as td:
        tree = Path(td) / "a"
        unpack(img_path, tree)
        repacked = Path(td) / "b.img"
        pack(tree, repacked)
        _, after = _read_tree(repacked.read_bytes())
        out_size = repacked.stat().st_size
    if after != before:
        raise ZkfwError("verify: content changed across round trip")
    return {
        "files": len(before),
        "dirs": len(before_dirs),
        "size_in": len(data),
        "size_out": out_size,
        "content_identical": True,
    }
```

- [ ] **Step 4: Extend `zkfw/cli.py`**

```python
    p_pack = sub.add_parser("pack", help="build a .img from a directory")
    p_pack.add_argument("in_dir")
    p_pack.add_argument("img")

    p_verify = sub.add_parser("verify", help="round-trip check a .img")
    p_verify.add_argument("img")
```

```python
    if args.cmd == "pack":
        image.pack(args.in_dir, args.img)
        print(f"packed {args.in_dir} -> {args.img}")
        return 0
    if args.cmd == "verify":
        report = image.verify(args.img)
        print(f"OK: {report['files']} files, {report['dirs']} dirs, "
              f"{report['size_in']} -> {report['size_out']} bytes, content identical")
        return 0
```

- [ ] **Step 5: Run tests, verify pass**

Run: `python -m pytest tests/ -v`
Expected: all pass (container 5, metablock 3, squashfs_read 4, squashfs_write 3,
image 6, cli 4).

- [ ] **Step 6: Commit**

```bash
git add zkfw/image.py zkfw/cli.py tests/test_image.py tests/test_cli.py
git commit -m "feat: zkfw pack and verify commands"
```

---

## Task 7: FTU decode + CLI

**Files:**
- Create: `zkfw/ftu.py`, `tests/test_ftu.py`
- Modify: `zkfw/cli.py`, `tests/test_cli.py`

**Interfaces:**
- Consumes: nothing (stdlib `zlib`, `json`).
- Produces:
  - `@dataclass FtuFile` — `data: dict`, `f12: int`, `region: bytes`, `trailer: bytes`.
  - `zkfw.ftu.decode(src: bytes | str | Path) -> FtuFile`.
  - `zkfw.ftu.encode(ftu: FtuFile, *, level: int = 6) -> bytes` (implemented in Task 8;
    declared here so the module exists).

- [ ] **Step 1: Write the failing test `tests/test_ftu.py`**

```python
from pathlib import Path
import pytest
from zkfw import container, ftu, squashfs_read as sr

REFS = Path(__file__).resolve().parent.parent / "references"


@pytest.fixture(scope="module")
def ui_tree(ui_img):
    hdr, payload = container.parse(ui_img)
    fixed = sr.reconstruct_superblock(
        payload, inode_count=hdr.inode_count, mod_time=hdr.mod_time,
        block_size=hdr.block_size)
    sb = sr.parse_superblock(fixed)
    return {e.path: sr.read_file(fixed, sb, e)
            for e in sr.read_image(fixed, sb) if not e.is_dir}


def test_decode_main_ftu(ui_tree):
    f = ftu.decode(ui_tree["/ui/main.ftu"])
    assert f.data["resolution"] == {"height": 720, "width": 1920}
    assert f.trailer == bytes.fromhex("55aa5a4b5357")


def test_decode_every_ftu_in_image(ui_tree):
    ftus = [p for p in ui_tree if p.endswith(".ftu")]
    assert len(ftus) == 117
    for p in ftus:
        f = ftu.decode(ui_tree[p])
        assert isinstance(f.data, dict)


def test_decode_finds_bmw_windows(ui_tree):
    import json
    blob = json.dumps(ftu.decode(ui_tree["/ui/main.ftu"]).data)
    assert "bwmWindow" in blob
    assert "home_icon_carinfo_n.png" in blob
```

- [ ] **Step 2: Run test, verify fail**

Run: `python -m pytest tests/test_ftu.py -v`
Expected: FAIL — `ModuleNotFoundError`.

- [ ] **Step 3: Implement `zkfw/ftu.py` (decode)**

```python
"""ZKSW .ftu UI-layout files: 'ZKSW' header + zlib-compressed JSON + 6-byte trailer.

Header layout (little-endian):
    0x00  4  b'ZKSW'
    0x04  2  0xAA 0x55
    0x06  4  f06 = (len(region) + 12); the zlib stream begins at offset 0x08 + f06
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


def encode(ftu: "FtuFile", *, level: int = 6) -> bytes:  # implemented in Task 8
    raise NotImplementedError
```

- [ ] **Step 4: Add `ftu decode` to `zkfw/cli.py`**

```python
    p_ftu = sub.add_parser("ftu", help="decode/encode .ftu layout files")
    ftu_sub = p_ftu.add_subparsers(dest="ftu_cmd", required=True)
    p_fd = ftu_sub.add_parser("decode")
    p_fd.add_argument("ftu_file")
    p_fd.add_argument("json_out", nargs="?")
```

```python
    if args.cmd == "ftu" and args.ftu_cmd == "decode":
        from . import ftu as _ftu
        import json as _json
        obj = _ftu.decode(args.ftu_file).data
        text = _json.dumps(obj, indent=2, ensure_ascii=False)
        if args.json_out:
            Path(args.json_out).write_text(text, encoding="utf-8")
        else:
            print(text)
        return 0
```

(add `from pathlib import Path` to `cli.py` imports)

- [ ] **Step 5: Add CLI test to `tests/test_cli.py`**

```python
def test_cli_ftu_decode(ui_img, tmp_path):
    from zkfw import image
    src = tmp_path / "ui.img"
    src.write_bytes(ui_img)
    image.unpack(src, tmp_path / "t")
    rc = main(["ftu", "decode", str(tmp_path / "t" / "ui" / "main.ftu"),
               str(tmp_path / "main.json")])
    assert rc == 0
    assert '"width": 1920' in (tmp_path / "main.json").read_text()
```

- [ ] **Step 6: Run tests, verify pass**

Run: `python -m pytest tests/test_ftu.py tests/test_cli.py -v`
Expected: all pass.

- [ ] **Step 7: Commit**

```bash
git add zkfw/ftu.py zkfw/cli.py tests/test_ftu.py tests/test_cli.py
git commit -m "feat: .ftu decode and zkfw ftu decode command"
```

---

## Task 8: FTU encode (best-effort) + README

**Files:**
- Modify: `zkfw/ftu.py`, `zkfw/cli.py`, `tests/test_ftu.py`, `tests/test_cli.py`
- Create: `README.md`

**Interfaces:**
- Produces:
  - `zkfw.ftu.encode(ftu: FtuFile, *, level: int = 6) -> bytes` — re-serialises
    `ftu.data` to JSON, deflates it, and rebuilds the header, carrying `f12`, `region`,
    and `trailer` verbatim from `ftu`. **Contract:** `encode(decode(x))` decodes back to
    an equal `.data` for every `.ftu` in both reference images (semantic round trip);
    it is byte-identical to `x` only when Python's `zlib` reproduces the vendor stream.
  - `zkfw.ftu.json_dumps_ftu(obj: dict) -> str` — the exact JSON serialisation used by
    `encode` (keys unsorted, `separators=(",", ":")`, `ensure_ascii=False`).

- [ ] **Step 1: Write the failing test — semantic round trip for all 117 files**

Add to `tests/test_ftu.py`:

```python
def test_encode_semantic_roundtrip_all(ui_tree):
    total = byte_identical = 0
    for p, raw in ui_tree.items():
        if not p.endswith(".ftu"):
            continue
        total += 1
        f = ftu.decode(raw)
        re_encoded = ftu.encode(f)
        assert ftu.decode(re_encoded).data == f.data
        if re_encoded == raw:
            byte_identical += 1
    assert total == 117
    # informational: how many reproduce byte-for-byte
    print(f"\n{byte_identical}/{total} .ftu re-encoded byte-identically")


def test_encode_json_serialisation_is_compact():
    obj = {"a": 1, "b": [1, 2]}
    assert ftu.json_dumps_ftu(obj) == '{"a":1,"b":[1,2]}'
```

- [ ] **Step 2: Run test, verify fail**

Run: `python -m pytest tests/test_ftu.py -k encode -v`
Expected: FAIL — `NotImplementedError`.

- [ ] **Step 3: Implement `encode` in `zkfw/ftu.py`**

```python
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
```

- [ ] **Step 4: Run test, verify pass**

Run: `python -m pytest tests/test_ftu.py -v -s`
Expected: all pass; the `-s` output reports the byte-identical count (informational —
any value is acceptable; the semantic round trip is the gate).

- [ ] **Step 5: Add `ftu encode` to `zkfw/cli.py`**

```python
    p_fe = ftu_sub.add_parser("encode")
    p_fe.add_argument("json_in")
    p_fe.add_argument("ftu_out")
    p_fe.add_argument("--template", required=True,
                      help="original .ftu whose opaque header fields are reused")
```

```python
    if args.cmd == "ftu" and args.ftu_cmd == "encode":
        from . import ftu as _ftu
        import json as _json
        tmpl = _ftu.decode(args.template)
        obj = _json.loads(Path(args.json_in).read_text(encoding="utf-8"))
        out = _ftu.encode(_ftu.FtuFile(obj, tmpl.f12, tmpl.region, tmpl.trailer))
        Path(args.ftu_out).write_bytes(out)
        return 0
```

- [ ] **Step 6: Add CLI round-trip test to `tests/test_cli.py`**

```python
def test_cli_ftu_encode_roundtrip(ui_img, tmp_path):
    from zkfw import image, ftu
    src = tmp_path / "ui.img"
    src.write_bytes(ui_img)
    image.unpack(src, tmp_path / "t")
    orig = tmp_path / "t" / "ui" / "main.ftu"
    main(["ftu", "decode", str(orig), str(tmp_path / "m.json")])
    rc = main(["ftu", "encode", str(tmp_path / "m.json"), str(tmp_path / "m.ftu"),
               "--template", str(orig)])
    assert rc == 0
    assert ftu.decode(tmp_path / "m.ftu").data == ftu.decode(orig).data
```

- [ ] **Step 7: Write `README.md`**

```markdown
# zkfw

Unpack / repack toolkit for the ZKSW BMW CarPlay monitor firmware.

Format details and the full design rationale:
`docs/superpowers/specs/2026-08-31-zkfw-toolkit-and-monitor-mods-design.md`.

## Install (editable, for development)

    python -m pip install -e ".[dev]"

## Commands

    zkfw unpack  <firmware.img> <dir>      # extract the root filesystem
    zkfw pack    <dir> <firmware.img>      # rebuild a flashable .img from <dir>
    zkfw verify  <firmware.img>            # unpack->pack->unpack, assert identical
    zkfw ftu decode <file.ftu> [out.json] # UI layout -> JSON
    zkfw ftu encode <in.json> <out.ftu> --template <orig.ftu>

`pack` re-extracts its own output and refuses to write a mismatched image.

## Notes / caveats

- The rebuilt image mirrors the vendor's structure (fragments, flags 0xC0, section
  order) and restores the source's blanked superblock prefix, so it is
  byte-conventional with builds the device already accepted.
- **Flashing is at your own risk.** Keep `references/Original Version 260309.img`
  as a recovery image; the box is USB-recoverable.
- `.ftu` re-encode is byte-identical to the vendor's for unchanged content
  (Python zlib level 6 matches their compressor; verified across all 117 files).
```

- [ ] **Step 8: Run the whole suite**

Run: `python -m pytest tests/ -v`
Expected: all green.

- [ ] **Step 9: Commit**

```bash
git add zkfw/ftu.py zkfw/cli.py tests/test_ftu.py tests/test_cli.py README.md
git commit -m "feat: best-effort .ftu encode + README"
```

---

## Self-Review

**1. Spec coverage** (against
`docs/superpowers/specs/2026-08-31-zkfw-toolkit-and-monitor-mods-design.md` §3):

| Spec item | Task |
|---|---|
| §3.2 `container.py` parse/build, CRC, pad, const table | Task 1 ✅ |
| §3.3 superblock repair + SquashFS read; PySquashfsImage cross-check | Task 3 ✅ (+id table, table cache, 3rd-image test) |
| §3.4 SquashFS writer; read→write→read oracle | Task 5 ✅ (with fragments, not "no fragments") |
| vendor-structural repack + blanked-prefix restore (user requirement) | Tasks 4, 5, 6 ✅ |
| §3.5 `.ftu` decode; all 117 round-trip | Task 7 ✅ |
| §3.5 `.ftu` header fields 0x12 / region | Task 7 — fully reproduced; **byte-identical** for all 117 |
| §3.6 CLI `unpack` / `pack` / `ftu decode|encode` / `verify` | Tasks 4, 6, 7 ✅ |
| §3.6 `tune-daynight` | **Deferred** — belongs to the day/night plan, not this one |
| §3.7 errors: bad magic/CRC, `.ftu` mismatch, `pack` refuses bad trees | Tasks 1, 6, 7 ✅ |
| §6 testing: container, 117 `.ftu` ×, reader==ref, writer→reader==ref, `verify` both images | Tasks 1–7 ✅ (26 tests) |

Gaps: `zkfw metablock` is an internal module the spec folds into 3.3/3.4 — covered by
Task 2. `tune-daynight` is intentionally out of scope for this plan (no `libzkgui.so`
patch exists yet). The metadata `mod_time` bump on `pack` is covered (Task 6,
`mod_time` param defaulting to `time.time()`).

**2. Placeholder scan:** `ftu.encode` is declared as `raise NotImplementedError` in
Task 7 and fully implemented in Task 8 — this is a deliberate two-task split, not a
placeholder (the stub keeps the module importable for Task 7's decode tests). No `TBD`,
no "add error handling", every code step is complete.

**3. Type consistency:**
- `container.parse` → `(ZkswevHeader, bytes)`; `ZkswevHeader` fields
  `header_len/payload_len/inode_count/mod_time/block_size` used consistently in Tasks
  1, 3, 4, 6.
- `squashfs_read.reconstruct_superblock(payload, *, inode_count, mod_time, block_size)`
  and `parse_superblock(payload) -> Superblock` — same call shape in Tasks 3, 4, 5, 6.
- `Superblock` field names (`inode_table`, `dir_table`, `frag_table`, `export_table`,
  `root_ref`, `bytes_used`, `block_size`, `comp_id`, `block_log`, `flags`) — used
  identically in `squashfs_read` internals and tests.
- `squashfs_write.build_squashfs(dirs: set[str], files: dict[str, bytes], mod_time)` —
  same signature in Task 5 and its caller `image.pack` (Task 6).
- `ftu.decode(src) -> FtuFile` / `ftu.encode(FtuFile) -> bytes` / `FtuFile(data, f12,
  region, trailer)` — consistent Tasks 7, 8 and CLI.
- `image.unpack(img, out_dir)`, `image.pack(in_dir, img, *, mod_time=None)`,
  `image.verify(img) -> dict` — consistent Tasks 4, 6 and CLI.
- Inode-ref convention `(block << 16) | offset` — identical in `squashfs_read._ref`
  and `squashfs_write` (`inode_ref[path] = (blk << 16) | off`).

All consistent.

---

## Execution Handoff

**Plan complete and saved to `docs/superpowers/plans/2026-08-31-zkfw-toolkit.md`.**

## Execution status — COMPLETE (2026-09-01)

All tasks implemented on branch `zkfw-toolkit-and-mods`; **34 tests pass**
(`pytest -m "not slow"` for a ~90 s loop, full suite ~3.5 min). Key outcomes:

- `zkfw unpack` / `pack` / `verify` and `zkfw ftu decode` / `encode` all work on the
  CLI (`python -m zkfw ...`) against all three real images (ORIG, UI, 2024-11-07).
- Repack is structurally and size-wise ≈ the vendor: fragments, whole-file dedup,
  flags `0xC0`, restored blanked superblock prefix, header CRC32, 4 KB pad — UI repack
  is 21,299,200 B vs the vendor's 21,307,392 B.
- `.ftu` re-encode is **byte-identical** to the vendor for all 117 files.

The next plan (`2026-09-01-simulator-and-mods.md`) covers the home-screen simulator,
the car-tab image swap (change #1), and the day/night `libzkgui.so` patch (change #2).
