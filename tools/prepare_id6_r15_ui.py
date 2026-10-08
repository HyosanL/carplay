"""Prepare previews only; hardware logging/wake fixes remain unresolved."""
import argparse
import hashlib
import json
import shutil
from pathlib import Path
from mods.id6_r15_home import apply
from mods.id6_v5 import build_library,previews


def prepare(source,dest,out):
    if dest.exists() or out.exists():
        raise FileExistsError('Use fresh paths; existing artifacts are preserved')
    if not (source/'lib/libzkgui.so').is_file():
        raise FileNotFoundError('Build tree source missing')
    shutil.copytree(source,dest)
    apply(dest)
    (dest/'lib/libzkgui.so').write_bytes(build_library())
    previews(dest,out)
    manifest=dict(revision='r15-UI-ONLY-NOT-FOR-INSTALL',main_layout='4+4',
        card_colors='lossless RGBA; no pngquant after final card generation',
        max_wrapped_bytes=20689468,device_tested=False,ambient_fix=False,
        release_blockers=['USB diagnostics folder absent on r14 device',
                         'touch after screenOff reboots r14 device'],
        tree_sha256={p.relative_to(dest).as_posix():hashlib.sha256(p.read_bytes()).hexdigest()
                     for p in sorted(dest.rglob('*')) if p.is_file()})
    (out/'manifest.json').write_text(json.dumps(manifest,indent=2,ensure_ascii=False),encoding='utf-8')
    print('UI_PREVIEW_ONLY; NOT A FLASHABLE RELEASE')
    print(out.resolve())


if __name__=='__main__':
    ap=argparse.ArgumentParser()
    for name in ('source','dest','out'):ap.add_argument(name,type=Path)
    args=ap.parse_args();prepare(args.source,args.dest,args.out)
