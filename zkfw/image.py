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
        # The vendor's MD5 seal over *their* payload. Informational only — `pack`
        # recomputes the seal over the new payload (copying this stale value is the
        # "regenerate the package" rejection). See container.py.
        "vendor_md5_seal": payload[:16].hex(),
    }, indent=2))


def _read_tree_bytes(img_bytes: bytes) -> tuple[set[str], dict[str, bytes], int]:
    """Return (dir paths, {file path: bytes}, mod_time)."""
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
    return dirs, files, hdr.mod_time


def _read_tree(img_bytes: bytes) -> tuple[set[str], dict[str, str]]:
    """Return (dir paths, {file path: sha256 hex}) for an in-memory .img."""
    dirs, files, _mt = _read_tree_bytes(img_bytes)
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
    sqfs = sw.build_squashfs(dirs, files, mtime)

    # container.build re-seals the 16-byte MD5 prefix over this exact payload.
    img = container.build(sqfs, inode_count=len(dirs) + len(files) + 1,  # +1: root
                          mod_time=mtime, block_size=meta["block_size"])

    want_files = {k: hashlib.sha256(v).hexdigest() for k, v in files.items()}
    got_dirs, got_files = _read_tree(img)
    if got_files != want_files or not dirs <= got_dirs:
        raise ZkfwError("re-extraction of packed image does not match input tree")
    Path(img_path).write_bytes(img)


def extract_sqfs(img_path: str | Path, sqfs_path: str | Path) -> dict:
    """Write the payload as a plain mountable SquashFS (real `hsqs` superblock
    reconstructed from the header mirror). For `mount -o loop` / `unsquashfs -s`
    sanity checks in a Linux VM."""
    data = Path(img_path).read_bytes()
    hdr, payload = container.parse(data)
    fixed = sr.reconstruct_superblock(
        payload, inode_count=hdr.inode_count, mod_time=hdr.mod_time,
        block_size=hdr.block_size)
    Path(sqfs_path).write_bytes(fixed)
    return {"size": len(fixed), "inode_count": hdr.inode_count,
            "block_size": hdr.block_size, "mod_time": hdr.mod_time}


def wrap_sqfs(sqfs_path: str | Path, img_path: str | Path, *,
              mod_time: int | None = None,
              max_bytes: int | None = None) -> dict:
    """Wrap a real `mksquashfs` output into a device `.img`.

    The `.sqfs` must be a SquashFS 4.0 image with a 128 KiB block size (the only
    size this device mounts). inode_count / mod_time are read from its own
    superblock; pass `mod_time` to override. The MD5 seal is computed by
    `container.build`. If `max_bytes` is supplied, an oversized wrapped image is
    rejected before the output file is written.
    """
    import struct

    blob = Path(sqfs_path).read_bytes()
    magic, inode_count, sb_mtime, block_size = struct.unpack_from("<IIII", blob, 0)
    if magic != 0x73717368:
        raise ZkfwError(f"{sqfs_path}: not a SquashFS image (magic {magic:#x}); "
                        "mksquashfs writes 'hsqs' at offset 0")
    if block_size != 131072:
        raise ZkfwError(f"{sqfs_path}: block size {block_size} — rebuild with "
                        "`mksquashfs ... -b 131072`")
    mtime = sb_mtime if mod_time is None else mod_time
    if mtime != sb_mtime:
        blob = blob[:8] + struct.pack("<I", mtime) + blob[12:]

    img = container.build(blob, inode_count=inode_count, mod_time=mtime,
                          block_size=block_size)

    if max_bytes is not None and len(img) > max_bytes:
        raise ZkfwError(
            f"wrapped image would be {len(img)} bytes, exceeding the configured "
            f"limit of {max_bytes} bytes; optimize the source tree and rebuild"
        )

    dirs, files, _ = _read_tree_bytes(img)  # re-parse: proves the seal + reader agree
    Path(img_path).write_bytes(img)
    return {"files": len(files), "dirs": len(dirs),
            "size_in": len(blob), "size_out": len(img),
            "inode_count": inode_count, "mod_time": mtime}


def verify(img_path: str | Path) -> dict:
    """Round-trip a .img entirely in memory; raise on any content change."""
    data = Path(img_path).read_bytes()
    hdr, _ = container.parse(data)
    dirs, files, mod_time = _read_tree_bytes(data)
    before = {p: hashlib.sha256(c).hexdigest() for p, c in files.items()}

    sqfs = sw.build_squashfs(dirs, files, mod_time)
    img = container.build(sqfs, inode_count=len(dirs) + len(files) + 1,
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
