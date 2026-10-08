"""Prepare a fresh OEM-resource UI tree/gallery, never an installable release."""
import argparse
import hashlib
import json
import shutil
from pathlib import Path
from PIL import Image,ImageDraw,ImageOps
from mods.id6_psdz_port import apply
from mods.id6_v5 import previews
from mods.id6_v4 import ko_font
from sim.id6_render import native
from zkfw import ftu
from mods.id6_theme import walk
from mods.id6_v5 import build_library
from sim.id6_approved_render import home


def three_column_home(tree):
    """Change only home slide geometry; IDs/items/order/routes stay intact."""
    for path in (tree/'ui').glob('main*.ftu'):
        doc=ftu.decode(path);scale=doc.data['position']['width']/1920
        for n in walk(doc.data):
            if n.get('id')==30001:
                n['cols']=3
                n['position']=dict(left=round(96*scale),top=round(130*scale),
                                   width=round(1728*scale),height=round(470*scale))
                n['iconSize']=dict(width=round(400*scale),height=round(470*scale))
            elif n.get('id')==94001:
                n['position']=dict(left=0,top=0,width=round(1728*scale),height=round(470*scale))
                for i,b in enumerate(n['radiobuttons']):
                    b['position']=dict(left=round((88+(i%3)*576)*scale),top=0,
                                       width=round(400*scale),height=round(470*scale))
            elif n.get('caption')=='hoverWindow':
                n['position']=dict(left=round(96*scale),top=round(130*scale),
                                   width=round(1728*scale),height=round(470*scale))
        path.write_bytes(ftu.encode(doc))


def prepare(source,dest,out,originals,generated=None,cols=4):
    if dest.exists() or out.exists():raise FileExistsError('Use fresh paths')
    if not (source/'lib/libzkgui.so').is_file():raise FileNotFoundError(source)
    shutil.copytree(source,dest)
    resources=apply(dest,originals,generated)
    if cols==3:
        three_column_home(dest)
        (dest/'lib/libzkgui.so').write_bytes(build_library(native_helper=True,grid_cols=3))
    # This is a UI port; native code and all other non-UI files stay identical.
    for p in source.rglob('*'):
        if p.is_file() and p.relative_to(source).parts[0]!='ui' and not (cols==3 and p.relative_to(source).as_posix()=='lib/libzkgui.so'):
            assert p.read_bytes()==(dest/p.relative_to(source)).read_bytes(),str(p)
    previews(dest,out)
    if cols==3:
        home(dest,page=2).save(out/'02b-home-page3.png')
        for page in range(3):
            home(dest,page=page,focus='idrive').save(out/f'home-page{page+1}-idrive.png')
    coverage=[]
    for path in sorted((dest/'ui').glob('*.ftu')):
        if '_' in path.stem:continue
        page=path.stem
        if page=='main':continue
        doc=ftu.decode(path).data
        panels=[n['caption'] for n in doc.values() if isinstance(n,dict) and n.get('caption')
                and 110000<=n.get('id',0)<120000 and n.get('caption')!='headWindow'
                and n.get('position',{}).get('width',0)>150
                and n.get('position',{}).get('height',0)>80]
        for panel in [None,*panels]:
            name=f'all-{page}-{panel or "default"}.png'
            native(dest,page,panel,language='ko_KR',font_fn=ko_font).save(out/name)
            coverage.append(dict(layout=path.name,panel=panel,file=name,
                                 kind='static resource render; runtime-only overlays not simulated'))
    from html import escape
    files=sorted(out.glob('*.png'))
    html='<!doctype html><meta charset="utf-8"><title>ID6 PSdZData UI port r17</title>'
    html+='<style>body{background:#080c10;color:#eee;font:18px sans-serif;margin:24px}img{width:100%;max-width:1920px}section{margin:32px 0}</style>'
    html+=f'<h1>ID6 원본 리소스 포팅 / {cols}열</h1><p>실제 FTU/PNG 정적 미리보기. 실기 사진이나 설치용 IMG가 아닙니다. BMW 원본 PNG + 앱에 맞춘 배치·배경. 3D 장면/런타임은 동일하지 않습니다. SAMPLE 값은 예시.</p>'
    for p in files:html+=f'<section><h2>{escape(p.name)}</h2><img loading="lazy" src="{escape(p.name)}"></section>'
    (out/'gallery.html').write_text(html,encoding='utf-8')
    manifest=dict(revision='r17-PSDZ-OEM-UI-PORT-REVIEW-ONLY',resources=resources,
        main_layout=('3+3+2' if cols==3 else '4+4')+'; no power decoration',device_tested=False,ambient_fix=False,
        binaries=('rebuilt native candidate with three-page iDrive selection adapter' if cols==3 else 'identical to supplied r16 native candidate')+'; no new hardware fix claims',
        coverage=coverage,max_wrapped_bytes=20689468,
        release_blockers=['Not Linux packaged/size-validated',
            'Native logging and wake still require physical device validation',
            '3D home scenes not decoded; unmatched controls remain; not exact full OEM HMI'],
        tree_sha256={p.relative_to(dest).as_posix():hashlib.sha256(p.read_bytes()).hexdigest()
                     for p in sorted(dest.rglob('*')) if p.is_file()})
    (out/'manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf-8')
    (out/'PREVIEW-NOTE.txt').write_text('Static FTU/PNG render, not device screenshots.\nOEM PNGs and generated Android Auto/AirPlay are separately identified in manifest.\nHome columns: '+str(cols)+'; geometry and native iDrive adapter require hardware checks.\nNo Linux IMG packaging or hardware logging/wake success claimed.\n',encoding='utf-8')
    print(f'R17_UI_PORT_REVIEW_ONLY: {len(resources["layouts"])} layouts / {len(coverage)} previews')
    print(out.resolve())


if __name__=='__main__':
    ap=argparse.ArgumentParser()
    for name in ('source','dest','out','originals'):ap.add_argument(name,type=Path)
    ap.add_argument('--generated',type=Path)
    ap.add_argument('--cols',type=int,choices=(3,4),default=4)
    a=ap.parse_args();prepare(a.source,a.dest,a.out,a.originals,a.generated,a.cols)
