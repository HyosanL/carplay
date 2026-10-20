"""Package verified r19 artifacts for a source-independent PC handoff."""
import argparse
import hashlib
import json
import shutil
import zipfile
from pathlib import Path


def package(build):
    build=Path(build).resolve()
    m=json.loads((build/'manifest.json').read_text(encoding='utf8'))
    revision=m['revision'].split('-')[0]
    assert revision in ('r28','r29','r30','r31','r32','r33','r34','r35','r36','r37','r38','r39')
    assert m['linux_kernel_mount_and_full_tree_diff']
    assert m['final_extraction_all_hashes_verified']
    assert m['img_bytes'] <= m['max_wrapped_bytes']
    assert hashlib.sha256((build/f'UI-ID6-{revision}.img').read_bytes()).hexdigest()==m['img_sha256']
    for rel,digest in m['tree_sha256'].items():
        assert hashlib.sha256((build/'pack-tree'/rel).read_bytes()).hexdigest()==digest,rel
    for folder,name in [('previews',f'ID6-{revision}-previews.zip'),('pack-tree',f'ID6-{revision}-verified-tree.zip')]:
        with zipfile.ZipFile(build/name,'w',zipfile.ZIP_DEFLATED,compresslevel=9) as z:
            for p in sorted((build/folder).rglob('*')):
                if p.is_file():z.write(p,p.relative_to(build/folder).as_posix())
    shutil.copyfile(Path(f'releases/id6-v5-{revision}/README.md'),build/'README.md')
    print(build)


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('build');package(p.parse_args().build)
