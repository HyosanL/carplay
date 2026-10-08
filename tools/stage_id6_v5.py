"""Stage a hash-verified candidate for user-run Ubuntu packaging; never flash."""
import argparse
import hashlib
import json
import shutil
from pathlib import Path


def stage(tree,preview,dest):
    tree,preview,dest=map(Path,(tree,preview,dest))
    if dest.exists():raise FileExistsError(dest)
    manifest=json.loads((preview/'manifest.json').read_text(encoding='utf-8'))
    if manifest.get('release_blockers'):
        raise ValueError('UI-only candidate cannot be staged for installation: '+
                         '; '.join(manifest['release_blockers']))
    expected=manifest['tree_sha256']
    def hashes(root):
        return {p.relative_to(root).as_posix():hashlib.sha256(p.read_bytes()).hexdigest()
                for p in root.rglob('*') if p.is_file()}
    if hashes(tree)!=expected:raise ValueError('Source does not match candidate manifest')
    dest.mkdir(parents=True);shutil.copytree(tree,dest/'tree');(dest/'mods').mkdir()
    repo=Path(__file__).resolve().parent.parent
    for name in ('diagnostics_v3.py','diagnostics_v5.py','diagnostic_retention.py'):
        shutil.copyfile(repo/'mods'/name,dest/'mods'/name)
    for name in ('build_canbus_diag_vm.sh','build_id6_v5_user.sh','verify_id6_tree.py'):
        # Bash scripts must remain LF when copied from a Windows checkout.
        (dest/name).write_bytes((repo/'tools'/name).read_bytes().replace(b'\r\n',b'\n'))
    shutil.copytree(repo/'zkfw',dest/'zkfw',ignore=shutil.ignore_patterns('__pycache__','*.pyc'))
    shutil.copyfile(repo/'tests/test_diagnostics_v5.py',dest/'test_diagnostics_v5.py')
    shutil.copyfile(preview/'manifest.json',dest/'manifest.json')
    shutil.copyfile(repo/'docs/id6-r14-release.md',dest/'README.md')
    if hashes(dest/'tree')!=expected:raise ValueError('Staging copy verification failed')
    print(f'STAGED_AND_VERIFIED {len(expected)} files: {dest}')


if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('tree');ap.add_argument('preview');ap.add_argument('dest')
    a=ap.parse_args();stage(a.tree,a.preview,a.dest)
