"""Refresh only the runtime of an unshipped, hash-verified candidate tree."""
import hashlib
import json
from pathlib import Path
import sys
from mods.id6_v5 import build_library
from tools.verify_id6_tree import verify


def refresh(tree,preview):
    tree,preview=Path(tree),Path(preview)
    manifest=preview/'manifest.json'
    verify(tree,manifest)
    binary=build_library()
    (tree/'lib/libzkgui.so').write_bytes(binary)
    data=json.loads(manifest.read_text(encoding='utf-8'))
    data['tree_sha256']['lib/libzkgui.so']=hashlib.sha256(binary).hexdigest()
    manifest.write_text(json.dumps(data,ensure_ascii=False,indent=2),encoding='utf-8')
    verify(tree,manifest)


if __name__=='__main__':refresh(*sys.argv[1:])
