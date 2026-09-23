"""Check every extracted file against an ID6 build manifest (no writes)."""
import argparse
import hashlib
import json
from pathlib import Path


def verify(tree, manifest):
    expected=json.loads(Path(manifest).read_text(encoding='utf-8'))['tree_sha256']
    tree=Path(tree)
    actual={p.relative_to(tree).as_posix():hashlib.sha256(p.read_bytes()).hexdigest()
            for p in tree.rglob('*') if p.is_file() and p.name!='.zkfw-meta.json'}
    if actual != expected:
        changed=sorted(k for k in set(expected)|set(actual) if actual.get(k)!=expected.get(k))
        raise RuntimeError(f'File/hash mismatch: {changed[:30]}')
    print(f'FULL_TREE_SHA256_OK: {len(actual)} files')


if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('tree');ap.add_argument('manifest')
    a=ap.parse_args();verify(a.tree,a.manifest)
