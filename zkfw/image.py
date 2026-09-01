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
