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


_TABLE_CACHE: dict[str, tuple] = {}


def _load_tables(payload: bytes, sb: Superblock):
    key = (id(payload), sb.inode_table, sb.dir_table, sb.frag_table, sb.export_table)
    cached = _TABLE_CACHE.get("last")
    if cached is not None and cached[0] == key and cached[2] is payload:
        return cached[1]
    result = _load_tables_uncached(payload, sb)
    # Retain the object too: Python may recycle id() after a previous IMG is
    # freed. A stale inode cache must not validate a different IMG's permissions.
    _TABLE_CACHE["last"] = (key, result, payload)
    return result


def _load_tables_uncached(payload: bytes, sb: Superblock):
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
