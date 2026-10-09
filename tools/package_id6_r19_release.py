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
    assert m['linux_kernel_mount_and_full_tree_diff']
    assert m['final_extraction_all_hashes_verified']
    assert m['img_bytes'] <= m['max_wrapped_bytes']
    assert hashlib.sha256((build/'UI-ID6-r24.img').read_bytes()).hexdigest()==m['img_sha256']
    for rel,digest in m['tree_sha256'].items():
        assert hashlib.sha256((build/'pack-tree'/rel).read_bytes()).hexdigest()==digest,rel
    for folder,name in [('previews','ID6-r24-previews.zip'),('pack-tree','ID6-r24-verified-tree.zip')]:
        with zipfile.ZipFile(build/name,'w',zipfile.ZIP_DEFLATED,compresslevel=9) as z:
            for p in sorted((build/folder).rglob('*')):
                if p.is_file():z.write(p,p.relative_to(build/folder).as_posix())
    shutil.copyfile(Path('releases/id6-v5-r24/README.md'),build/'README.md')
    print(build)


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('build');package(p.parse_args().build)
