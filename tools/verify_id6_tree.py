"""Hash gate for a staged or re-extracted candidate (stdlib only)."""
import hashlib
import json
import sys
from pathlib import Path


def verify(root, manifest, *, extracted=False):
    expected=json.loads(Path(manifest).read_text(encoding='utf-8'))['tree_sha256'].copy()
    actual={p.relative_to(root).as_posix():hashlib.sha256(p.read_bytes()).hexdigest()
            for p in Path(root).rglob('*') if p.is_file()}
    if extracted:
        expected.pop('.zkfw-meta.json',None)
        actual.pop('.zkfw-meta.json',None)
    if actual!=expected:
        changed=sorted(k for k in actual.keys()|expected.keys() if actual.get(k)!=expected.get(k))
        raise ValueError('Tree mismatch: '+', '.join(changed[:20]))
    print('FULL_TREE_SHA256_OK',len(actual),'files')


if __name__=='__main__':
    verify(Path(sys.argv[1]),Path(sys.argv[2]),extracted='--extracted' in sys.argv[3:])
