"""SquashFS 4.0 writer: directories + regular files, fragments, xz.

Structurally mirrors the vendor images: 128 KiB data blocks, sub-block file tails
and whole small files packed into shared fragment blocks, xz (CRC32 check, 128 KiB
dictionary), an NFS export table, a single-entry id table, section order
data / inode / dir / fragment / export / id, and superblock flags 0xC0
(DUPLICATES | EXPORTABLE).
"""
from __future__ import annotations

import hashlib
import lzma
import os
import struct

from .metablock import MetaWriter

_SQFS_MAGIC = 0x73717368
_BLOCK = 131072
# preset 6 ~ mksquashfs's default xz effort; overridable for fast test runs.
_XZ_PRESET = int(os.environ.get("ZKFW_XZ_PRESET", "6"))
_XZ_FILTERS = [{"id": lzma.FILTER_LZMA2, "preset": _XZ_PRESET, "dict_size": _BLOCK}]


def _xz(data: bytes) -> bytes:
    return lzma.compress(data, format=lzma.FORMAT_XZ, check=lzma.CHECK_CRC32,
                         filters=_XZ_FILTERS)


def _emit_block(out: bytearray, data: bytes) -> int:
    """Append `data` as a data/fragment block; return its u32 size word (with the
    0x1000000 'uncompressed' flag set when xz did not help)."""
    comp = _xz(data)
    if len(comp) < len(data):
        out += comp
        return len(comp)
    out += data
    return len(data) | 0x1000000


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

    # ---- data blocks + fragments (out begins with a 96-byte superblock placeholder) ----
    out = bytearray(96)
    frag_entries: list[tuple[int, int]] = []   # (image offset, size word) per fragment block
    cur_frag = bytearray()

    def frag_flush() -> None:
        nonlocal cur_frag
        if not cur_frag:
            return
        start = len(out)
        size_word = _emit_block(out, bytes(cur_frag))
        frag_entries.append((start, size_word))
        cur_frag = bytearray()

    def frag_add(tail: bytes) -> tuple[int, int]:
        nonlocal cur_frag
        if cur_frag and len(cur_frag) + len(tail) > _BLOCK:
            frag_flush()
        offset = len(cur_frag)
        cur_frag += tail
        return len(frag_entries), offset  # index this (still-open) block will get

    # (blocks_start, [block size words], frag_idx, block_off, fsize)
    layout: dict[str, tuple[int, list[int], int, int, int]] = {}
    seen: dict[bytes, tuple[int, list[int], int, int, int]] = {}  # dedup identical files
    for path in order:
        if path not in files:
            continue
        content = files[path]
        digest = hashlib.sha256(content).digest()
        hit = seen.get(digest)
        if hit is not None:
            layout[path] = hit
            continue
        nwhole = len(content) // _BLOCK
        blocks_start = len(out)
        sizes = [_emit_block(out, content[i * _BLOCK:(i + 1) * _BLOCK]) for i in range(nwhole)]
        tail = content[nwhole * _BLOCK:]
        if tail:
            frag_idx, block_off = frag_add(tail)
        else:
            frag_idx, block_off = 0xFFFFFFFF, 0
        layout[path] = seen[digest] = (blocks_start, sizes, frag_idx, block_off, len(content))
    frag_flush()

    # ---- inode table (files first, then dirs bottom-up) + directory table ----
    iw = MetaWriter()
    dw = MetaWriter()
    inode_ref: dict[str, int] = {}

    for path in order:
        if path not in files:
            continue
        blocks_start, sizes, frag_idx, block_off, fsize = layout[path]
        blk, off = iw.pos()
        inode_ref[path] = (blk << 16) | off
        hdr = struct.pack("<HHHHiI", 2, 0o100644, 0, 0, mod_time, inum[path])
        body = struct.pack("<IIII", blocks_start, frag_idx, block_off, fsize)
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

    # ---- fragment table: (start,size,unused) per fragment block ----
    fw = MetaWriter()
    for start, size_word in frag_entries:
        fw.write(struct.pack("<QII", start, size_word, 0))
    frag_meta = fw.finish()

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

    # ---- assemble: [sb][data+frags][inode][dir][frag ptrs+meta][export ptrs+meta][id ptrs+meta]
    inode_table_start = len(out)
    out += inode_table
    dir_table_start = len(out)
    out += dir_table

    def _write_ptr_table(meta: bytes) -> int:
        offs = _count_metablocks(meta)
        table_start = len(out)
        out.extend(b"\x00" * (8 * len(offs)))
        meta_pos = len(out)
        out.extend(meta)
        for i, rel in enumerate(offs):
            struct.pack_into("<Q", out, table_start + 8 * i, meta_pos + rel)
        return table_start

    if frag_entries:
        frag_table_start = _write_ptr_table(frag_meta)
    else:
        frag_table_start = len(out)
    export_table_start = _write_ptr_table(export_meta)
    id_table_start = _write_ptr_table(id_meta)

    bytes_used = len(out)

    sb = struct.pack("<IIIIIHHHHHH", _SQFS_MAGIC, n_inodes, mod_time, _BLOCK,
                     len(frag_entries), 4, 17, 0xC0, 1, 4, 0)
    sb += struct.pack("<QQQQQQQQ", inode_ref["/"], bytes_used, id_table_start,
                      0xFFFFFFFFFFFFFFFF, inode_table_start, dir_table_start,
                      frag_table_start, export_table_start)
    out[0:96] = sb
    out += b"\x00" * (-len(out) % 4096)
    return bytes(out)
