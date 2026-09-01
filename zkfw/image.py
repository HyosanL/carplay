"""High-level unpack / pack / verify orchestration."""
from __future__ import annotations

import hashlib
import json
import time
from pathlib import Path

from . import container, squashfs_read as sr, squashfs_write as sw
from .errors import ZkfwError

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
        # first 16 bytes of the SquashFS superblock as the vendor ships them (magic +
        # values blanked/scrambled); restored on repack so the image is byte-for-byte
        # conventional with the source the device already accepted.
        "blanked_prefix": payload[:16].hex(),
    }, indent=2))


def _read_tree_bytes(img_bytes: bytes) -> tuple[str, set[str], dict[str, bytes], int]:
    """Return (blanked_prefix_hex, dir paths, {file path: bytes}, mod_time)."""
    hdr, payload = container.parse(img_bytes)
    fixed = sr.reconstruct_superblock(
        payload, inode_count=hdr.inode_count, mod_time=hdr.mod_time,
        block_size=hdr.block_size)
    sb = sr.parse_superblock(fixed)
    dirs: set[str] = set()
    files: dict[str, bytes] = {}
    for e in sr.read_image(fixed, sb):
        if e.is_dir:
            dirs.add(e.path)
        else:
            files[e.path] = sr.read_file(fixed, sb, e)
    return payload[:16].hex(), dirs, files, hdr.mod_time


def _read_tree(img_bytes: bytes) -> tuple[set[str], dict[str, str]]:
    """Return (dir paths, {file path: sha256 hex}) for an in-memory .img."""
    _prefix, dirs, files, _mt = _read_tree_bytes(img_bytes)
    return dirs, {p: hashlib.sha256(c).hexdigest() for p, c in files.items()}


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
    sqfs = bytearray(sw.build_squashfs(dirs, files, mtime))

    blanked = meta.get("blanked_prefix")
    if blanked:
        sqfs[0:16] = bytes.fromhex(blanked)

    img = container.build(bytes(sqfs), inode_count=len(dirs) + len(files) + 1,  # +1: root
                          mod_time=mtime, block_size=meta["block_size"])

    want_files = {k: hashlib.sha256(v).hexdigest() for k, v in files.items()}
    got_dirs, got_files = _read_tree(img)
    if got_files != want_files or not dirs <= got_dirs:
        raise ZkfwError("re-extraction of packed image does not match input tree")
    Path(img_path).write_bytes(img)


def verify(img_path: str | Path) -> dict:
    """Round-trip a .img entirely in memory; raise on any content change."""
    data = Path(img_path).read_bytes()
    hdr, _ = container.parse(data)
    prefix, dirs, files, mod_time = _read_tree_bytes(data)
    before = {p: hashlib.sha256(c).hexdigest() for p, c in files.items()}

    sqfs = bytearray(sw.build_squashfs(dirs, files, mod_time))
    sqfs[0:16] = bytes.fromhex(prefix)
    img = container.build(bytes(sqfs), inode_count=len(dirs) + len(files) + 1,
                          mod_time=mod_time, block_size=hdr.block_size)

    _, after = _read_tree(img)
    if after != before:
        raise ZkfwError("verify: content changed across round trip")
    return {
        "files": len(before),
        "dirs": len(dirs),
        "size_in": len(data),
        "size_out": len(img),
        "content_identical": True,
    }
