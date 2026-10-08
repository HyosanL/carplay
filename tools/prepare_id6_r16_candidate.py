"""Prepare review-only resources/native fix candidate. Never package or flash."""
import argparse
import hashlib
import json
import shutil
import struct
from pathlib import Path
from zkfw import ftu
from mods.id6_v5 import build_library,previews
from mods.id6_r15_home import apply as home
from mods.id6_oem_resources import apply as oem


def prepare(source,dest,out,helper,originals):
    if dest.exists() or out.exists():raise FileExistsError('Use fresh paths')
    # User rejected this candidate's community home-art fallback. Do not copy
    # a tree or emit another preview until verified BMW ID6 heroes are wired.
    raise RuntimeError('R16 UI rejected: genuine BMW ID6 home artwork is not '
                       'available or wired; community/generated fallback forbidden. '
                       'See docs/id6-original-source-audit.md')
    binary=helper.read_bytes()
    if binary[:7]!=b'\x7fELF\x01\x01\x01' or struct.unpack_from('<H',binary,18)[0]!=40:
        raise ValueError('Helper must be little-endian ARM ELF32')
    if struct.unpack_from('<I',binary,36)[0]!=0x5000400:
        raise ValueError('Helper ABI must match original ARM hard-float ABI')
    shutil.copytree(source,dest)
    home(dest);resources=oem(dest,originals)
    (dest/'lib/libzkgui.so').write_bytes(build_library(native_helper=True))
    shutil.copyfile(helper,dest/'lib/libid6native.so')
    # A new full-screen opaque overlay; never reuse the vendor modal/error window.
    for path in (dest/'ui').glob('main*.ftu'):
        doc=ftu.decode(path)
        doc.data['window__9999']={
            'id':800016,'caption':'ID6NativeBlankWindow','position':doc.data['position'].copy(),
            'backgroundColor':0,'backgroundPic':'','visible':False,'touchable':False,
            'modal':False,'beepEnable':False}
        path.write_bytes(ftu.encode(doc))
    previews(dest,out)
    gallery=out/'gallery.html'
    gallery.write_text(gallery.read_text(encoding='utf-8').replace('ID6 r9','ID6 r16 후보'),encoding='utf-8')
    manifest=dict(revision='r16-REVIEW-CANDIDATE-NOT-FOR-INSTALL',device_tested=False,
        ambient_fix=False,main_layout='4+4',resources=resources,
        native_diagnostics='2580 start / 2582 stop+export; 600s or 4MiB; fixed latest USB snapshot',
        native_screen='black overlay + SDK brightness 0; no screenOff/suspend API; physical wake unverified',
        vehicle_selection='requested, not implemented: verified model assets and dynamic slide-item API required',
        release_blockers=['Native helper cold-load and device library/SDK integration require validation',
                          'USB exporter and touch wake need hardware test',
                          'Not all OEM scenes decoded; UI is an adaptation, not identical BMW ID6'],
        max_wrapped_bytes=20689468,
        tree_sha256={p.relative_to(dest).as_posix():hashlib.sha256(p.read_bytes()).hexdigest()
                     for p in sorted(dest.rglob('*')) if p.is_file()})
    (out/'manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf-8')
    print('R16_REVIEW_ONLY; '+str(out.resolve()))


if __name__=='__main__':
    ap=argparse.ArgumentParser()
    for name in ('source','dest','out','helper','originals'):ap.add_argument(name,type=Path)
    a=ap.parse_args();prepare(a.source,a.dest,a.out,a.helper,a.originals)
