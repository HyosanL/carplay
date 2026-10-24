"""Audit final IMG inode permissions, independently of NTFS/content hashes."""
from __future__ import annotations
import argparse
import hashlib
import json
from pathlib import Path

from zkfw import container, squashfs_read as sr


def inspect_image(image):
    blob = Path(image).read_bytes()
    header, payload = container.parse(blob)
    fixed = sr.reconstruct_superblock(payload, inode_count=header.inode_count,
                                     mod_time=header.mod_time, block_size=header.block_size)
    sb = sr.parse_superblock(fixed)
    entries = sr.read_image(fixed, sb)
    # Existing reader intentionally excludes root from normal extraction. Read
    # its inode as well so an unusable root directory cannot pass this gate.
    inode_meta, imap, *_ = sr._load_tables(fixed, sb)
    block, offset = sr._ref(sb.root_ref)
    root = sr._parse_inode(inode_meta, imap[block] + offset)
    ids = sr._read_id_table(fixed, sb)
    records = {'/': dict(mode=f"{root['mode'] & 0o7777:04o}", uid=ids[root['uid']],
                         gid=ids[root['gid']], directory=True)}
    records.update({e.path.lstrip('/'): dict(mode=f'{e.mode & 0o7777:04o}', uid=e.uid,
                                           gid=e.gid, directory=e.is_dir) for e in entries})
    return dict(img_sha256=hashlib.sha256(blob).hexdigest(), entries=records)


def validate(records, *, expected_files=None):
    if '/' not in records or not records['/']['directory']:
        raise ValueError('Missing root inode')
    bad = [name for name, item in records.items()
           if item['mode'] != '0770' or item['uid'] != 0 or item['gid'] != 0]
    if bad:
        raise ValueError('Nonconforming permissions/ownership: ' + ', '.join(sorted(bad)[:15]))
    for name in ('bin/blink', 'bin/lylinkapp'):
        if name not in records or records[name]['directory']:
            raise ValueError('Missing required executable: ' + name)
    files = {name for name, item in records.items() if not item['directory']}
    if expected_files is not None and files != set(expected_files):
        raise ValueError('Unexpected file set in permission audit')
    return dict(all_inodes_verified=True, entries=len(records), files=len(files),
                directories=len(records)-len(files), mode='0770', uid=0, gid=0,
                required_daemons_executable=True)


def verify(image, *, expected_files=None):
    result = inspect_image(image)
    return dict(img_sha256=result['img_sha256'],
                **validate(result['entries'], expected_files=expected_files))


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('image', type=Path)
    args = parser.parse_args()
    print(json.dumps(verify(args.image), indent=2))
