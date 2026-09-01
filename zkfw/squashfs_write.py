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
