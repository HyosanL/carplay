"""Six-menu OEM ID6 candidate; widget IDs and native routes mapped explicitly."""
import argparse
import hashlib
import json
import shutil
from pathlib import Path
from PIL import Image,ImageDraw
from zkfw import ftu
from mods.id6_theme import walk
from mods.id6_psdz_port import apply,Originals,BMW,surface,contained,row,HOME_ART
from mods.id6_v4 import label,ko_font,LABELS
from mods.id6_v5 import build_library,previews
from sim.id6_approved_render import home
from sim.id6_render import native

INDICES=(0,1,2,4,7,6)
from mods.id6_vehicle_catalog import MODELS
CW,CH,TOP,PITCH=495,570,75,555
LEFT=127
_card_texture=None
STEMS=('home_icon_carinfo','home_icon_zlink','home_icon_carlife','carlife','home_icon_dvr','home_bg')

def card_surface():
    if _card_texture is not None:return _card_texture.resize((CW,CH),Image.Resampling.LANCZOS)
    return surface((CW,CH),home=True,horizon=410-TOP,horizon_line=False)


def button(wid,caption,text,x,y,w=290,h=50):
    return dict(id=wid,caption=caption,position=dict(left=x,top=y,width=w,height=h),
                text=text,fontSize=24,alignment=37,visible=True,touchable=True,
                backgroundColor=-1,colorTab={'color0':16777215},picTab={'pic0':'id6/r19/button.png','pic1':'id6/r19/button-selected.png'})


def prepare(source,dest,out,originals,helper,*,preview_only=False,speed_runtime=None,home_polish=False):
    if dest.exists() or out.exists():raise FileExistsError('Fresh output required')
    if not preview_only and b'ID6-R28-EVENT-TRACE-1' not in helper.read_bytes():
        raise ValueError('Build the current native helper first; old r16/r18 helper is not sufficient')
    shutil.copytree(source,dest);ui=dest/'ui';(ui/'id6/r19').mkdir(parents=True,exist_ok=True)
    resources=apply(dest,originals,Path('assets/id6-r17-generated'),card_width=420)
    row((290,50)).save(ui/'id6/r19/button.png');row((290,50),True).save(ui/'id6/r19/button-selected.png')
    o=Originals(originals);vehicles=[]
    try:
        global _card_texture
        base=o.get('widgetasset/background/bitmaps/6617f57d6ac0b3a4wi_texture2d1_bitmap.png').resize((1920,720),Image.Resampling.LANCZOS)
        _card_texture=o.get('widgetasset/background/bitmaps/7a2cdd46f8dac0a3wi_texture2d2_bitmap.png')
        base.save(ui/'id6/background.png',optimize=True)
        # Only HOME gets larger assets. Four-column submenus retain their size.
        for stem in STEMS:
            suffix,prefix=HOME_ART[stem];art=o.get(suffix,prefix)
            title,line1,line2=LABELS[stem]
            if stem=='home_icon_carinfo':line1,line2='차량 정보','차량 상태 보기'
            if stem=='home_bg':title,line1,line2='화면 끄기','디스플레이 끄기','화면을 탭하면 다시 켜집니다'
            glyph=Image.open(ui/'HomePage'/f'{stem}_n.png').convert('RGBA').crop((14,15,46,47))
            for state in ('n','s'):
                im=card_surface()
                if stem!='home_icon_carinfo':im.alpha_composite(contained(art,(CW-24,CH-185)),(12,174))
                d=ImageDraw.Draw(im);d.rectangle((0,0,CW-1,61),fill=(37,42,45),outline=(93,98,99))
                if state=='s':im.alpha_composite(row((CW,62),True))
                d.line((0,69,CW-1,69),fill=(125,130,131));d.rectangle((0,70,CW-1,CH-1),outline=(93,98,99))
                im.alpha_composite(glyph,(14,15));label(im,title,56,14,31,CW-68)
                label(im,line1,18,90,29,CW-36);label(im,line2,18,133,24,CW-36)
                im.save(ui/f'id6/r19/home-{stem}_{state}.png',optimize=True)
        focus=Image.new('RGBA',(CW,CH));fd=ImageDraw.Draw(focus)
        fd.rectangle((0,0,CW-1,61),outline=(238,71,44),width=2)
        fd.line((1,1,1,60),fill=(255,199,112),width=2)
        focus.save(ui/'id6/r19/home-focus.png',optimize=True)
        arrow_sources=[]
        for state,suffix in [('normal','widgetasset/controller_arrow/bitmaps/49ad320bdddb5156tex_arrow_bitmap.png'),
                             ('pressed','widgetasset/controller_arrow/bitmaps/a9092c249d29cbc5tex_arrow_pressed_bitmap.png')]:
            art=o.get(suffix,BMW)
            art.save(ui/f'id6/r19/arrow-right-{state}.png',optimize=True)
            art.transpose(Image.Transpose.FLIP_LEFT_RIGHT).save(ui/f'id6/r19/arrow-left-{state}.png',optimize=True)
            r=next(r for r in o.used.values() if r['path'].endswith(suffix))
            arrow_sources.append(dict(path=r['path'],sha256=r['sha256'],left_transform='horizontal mirror; OEM pixels otherwise unchanged'))
        for model in MODELS:
            suffix=(f'hero_myvehicle_{model}/id6_main_{model.lower()}_hero.png' if model in ('G01','G30','F52')
                    else f'hero_myvehicle_{model}/id6hero_{model.lower()}.png')
            art=o.get(suffix,'bmwm/id6l/' if model in ('F90','F97','F98') else BMW)
            folder=ui/'id6/vehicles';folder.mkdir(exist_ok=True)
            # High-quality JPEG, no chroma subsampling; immutable OEM PNG remains in audit cache.
            # Composite against the identical card texture so opaque JPEG has no fake black box.
            for state in ('n','s'):
                picture=Image.open(ui/f'id6/r19/home-home_icon_carinfo_{state}.png').convert('RGBA')
                picture.alpha_composite(contained(art,(CW-24,CH-185)),(12,174))
                picture.convert('RGB').save(folder/f'tile-{model}-{state}.jpg',quality=94,subsampling=0,optimize=False,restart_marker_rows=1)
            art.save(folder/f'{model}.png',optimize=True)
            r=next(r for r in o.used.values() if r['path'].endswith(suffix))
            vehicles.append(dict(model=model,path=r['path'],sha256=r['sha256']))
    finally:o.close()
    # New controls are looked up by ID, never inserted in generated native global arrays.
    for path in list(ui.glob('main*.ftu')):
        doc=ftu.decode(path);scale=doc.data['position']['width']/1920
        p=dict(left=LEFT,top=TOP,width=PITCH*3,height=CH)
        for n in walk(doc.data):
            if n.get('id')==30001:
                n['items']=[n['items'][i] for i in INDICES];n['cols']=3
                for item in n['items']:
                    item['picTab']={k:'id6/r19/home-'+Path(v).name for k,v in item['picTab'].items()}
                n['items'][0]['picTab']={'pic0':'id6/vehicles/tile-F20-n.jpg','pic1':'id6/vehicles/tile-F20-s.jpg'}
                n['position']={k:round(v*scale) for k,v in p.items()}
                n['iconSize']=dict(width=round(CW*scale),height=round(CH*scale))
            elif n.get('id') in (30002,30003,30004):n['iconSize']['width']=round(420*scale)
            elif n.get('id')==94001:
                n['radiobuttons']=n['radiobuttons'][:6]
                n['position']=dict(left=0,top=0,width=round(PITCH*3*scale),height=round(CH*scale))
                for i,b in enumerate(n['radiobuttons']):
                    b['position']=dict(left=round(((PITCH-CW)//2+i%3*PITCH)*scale),top=0,width=round(CW*scale),height=round(CH*scale))
                    b['picTab']={'pic2':'/id6/r19/home-focus.png'}
            elif n.get('caption')=='hoverWindow':n['position']={k:round(v*scale) for k,v in p.items()}
            elif n.get('caption')=='HomeBgWindow':n['backgroundPic']='/id6/background.png';n['backgroundColor']=-1
        # Vehicle is now part of the slide item's picture, never a stationary overlay.
        # Blank window must stay last, above every touchable navigation control.
        blank_key=next(k for k,n in doc.data.items() if isinstance(n,dict) and n.get('id')==800016)
        blank=doc.data.pop(blank_key)
        for wid,direction,x in [(800050,'left',55),(800051,'right',1817)]:
            doc.data[f'button__{wid}']=dict(id=wid,caption='ID6Page'+direction.title(),
                position=dict(left=round(x*scale),top=round((TOP+(CH-96)//2)*scale),width=round(48*scale),height=round(96*scale)),
                visible=False,touchable=True,backgroundColor=-1,
                picTab={'pic0':f'id6/r19/arrow-{direction}-normal.png','pic1':f'id6/r19/arrow-{direction}-pressed.png'})
        doc.data[blank_key]=blank
        path.write_bytes(ftu.encode(doc))
        import copy
        for model in MODELS:
            variant=copy.deepcopy(doc)
            slide=next(n for n in walk(variant.data) if n.get('id')==30001)
            slide['items'][0]['picTab']={'pic0':f'id6/vehicles/tile-{model}-n.jpg','pic1':f'id6/vehicles/tile-{model}-s.jpg'}
            (ui/f'{path.stem}-{model}.ftu').write_bytes(ftu.encode(variant))
    for path in ui.glob('settings*.ftu'):
        doc=ftu.decode(path);scale=doc.data['position']['width']/1920
        parent=next(n for n in walk(doc.data) if n.get('caption')=='CameraWnd')
        # Integrate with the existing system/OTA controls, not floating root controls.
        for n in parent.values():
            if not isinstance(n,dict) or 'position' not in n:continue
            pos=n['position'];y=round(pos['top']/scale)
            if n.get('id') in (50005,50002,50019,50006,50007,50013,50014,50015,50020,50031):
                pos['top']=round((10+(y-10)//70*50)*scale);pos['height']=round(42*scale)
            elif y in (350,425) and n.get('id',0)<100000:
                pos['top']=round((260 if y==350 else 335)*scale)
        import copy
        template=next(n for n in parent.values() if isinstance(n,dict) and n.get('caption')=='otaButton')
        additions={}
        for wid,cap,text,x,w in [(800020,'ID6VehicleChoose','차량 아이콘 선택',40,276),
                               (800021,'ID6LogStart','진단 로그 시작',342,276),(800022,'ID6LogExport','로그 종료 / 내보내기',644,578)]:
            b=copy.deepcopy(template);b.update(id=wid,caption=cap,text=text,visible=True,touchable=True)
            b['position']=dict(left=round(x*scale),top=round(410*scale),width=round(w*scale),height=round(65*scale))
            additions[f'button__{wid}']=b
        # Keep modal windows above the new buttons.
        for key in list(parent):
            if key.startswith('window__'):additions[key]=parent.pop(key)
        parent.update(additions)
        parent['textview__800031']=dict(id=800031,caption='ID6LogStatus',
            position=dict(left=round(40*scale),top=round(485*scale),width=round(1182*scale),height=round(30*scale)),
            text='로그: 최대 10분 / 4MiB · USB 최신본 갱신',fontSize=round(19*scale),backgroundColor=-1,colorTab={'color0':16777215})
        path.write_bytes(ftu.encode(doc))
    for path in ui.glob('bg*.ftu'):
        doc=ftu.decode(path);scale=doc.data['position']['width']/1920
        for n in walk(doc.data):
            cap=n.get('caption','');wid=n.get('id',0)
            if wid in (94002,94009):
                import copy
                n['position']['height']=round(330*scale)
                template=copy.deepcopy(n['radiobuttons'][0]);n['radiobuttons']=[]
                for i,model in enumerate(MODELS):
                    child=copy.deepcopy(template);child['id']=(22100 if wid==94002 else 22200)+i
                    child['caption']='Vehicle'+model;child['text']=model;child['fontSize']=round(20*scale)
                    child['position']=dict(left=round((70+i%5*340)*scale),top=round((i//5*55)*scale),width=round(320*scale),height=round(50*scale))
                    child['picTab']={'pic0':f'id6/r19/model-{model}.jpg','pic2':f'id6/r19/model-{model}-selected.jpg'}
                    child['iconPosition']=dict(left=0,top=0,width=round(320*scale),height=round(50*scale))
                    child['textPosition']=dict(left=round(210*scale),top=round(10*scale),width=round(100*scale),height=round(30*scale))
                    n['radiobuttons'].append(child)
            if cap=='BgWindow':n['position'].update(top=round(125*scale),height=round(330*scale))
            if cap=='headWindow':
                im=surface((1920,100));label(im,'차량 그림 선택',192,27,32,900);im.save(ui/'id6/r19/vehicle-title.png')
                n['backgroundPic']='id6/r19/vehicle-title.png'
            if 22005<=wid<=22010 or 22040<=wid<=22045:
                i=wid-(22005 if wid<=22010 else 22040);model=MODELS[i];n['text']=model;n['fontSize']=round(24*scale)
                n['alignment']=37
                n['position']=dict(left=round((170+i%3*500)*scale),top=round((40+i//3*220)*scale),width=round(420*scale),height=round(200*scale))
                n['picTab']={'pic0':f'id6/r19/model-{model}.jpg','pic2':f'id6/r19/model-{model}-selected.jpg'}
                n['iconPosition']=dict(left=0,top=0,width=n['position']['width'],height=n['position']['height'])
                n['textPosition']=dict(left=0,top=round(160*scale),width=n['position']['width'],height=round(36*scale))
            if cap=='customWindow':n['visible']=False;n['touchable']=False
        container=next(n for n in walk(doc.data) if n.get('caption')=='BBgWindow')
        control=button(800080,'ID6VehicleSaveReboot','저장 및 재부팅',650,565,w=600,h=65)
        control['position']={k:round(v*scale) for k,v in control['position'].items()}
        control['fontSize']=round(26*scale)
        container['button__800080']=control
        container['textview__800030']=dict(id=800030,caption='ID6VehicleSaveStatus',position=dict(left=round(250*scale),top=round(650*scale),width=round(1450*scale),height=round(50*scale)),text='선택은 저장되며 다음 앱 시작 시 적용됩니다.',fontSize=round(24*scale),backgroundColor=-1,colorTab={'color0':16777215})
        path.write_bytes(ftu.encode(doc))
    for model in MODELS:
        for selected in (False,True):
            im=row((320,50),selected);im.alpha_composite(contained(Image.open(ui/f'id6/vehicles/{model}.png').convert('RGBA'),(200,48)),(5,0))
            im.convert('RGB').save(ui/f'id6/r19/model-{model}{"-selected" if selected else ""}.jpg',quality=94,subsampling=0,optimize=True)
    polish_report=None
    if home_polish:
        if home_polish=='r39':from mods.id6_r39_ui import apply as polish_ui
        else:from mods.id6_r38_ui import apply as polish_ui
        polish_report=polish_ui(dest,originals)
    (dest/'lib/libzkgui.so').write_bytes(build_library(native_helper=True,grid_cols=3,main_indices=INDICES,details=True,diagnostic_events=True,home_polish=home_polish))
    shutil.copyfile(helper,dest/'lib/libid6native.so')
    if b'ID6-R31-LOCATION-METADATA-1' in helper.read_bytes():
        from mods.carplay_location_trace import apply as trace_location
        pristine=Path('build/base_ota/lib/libiap.so').read_bytes()
        assert (dest/'lib/libiap.so').read_bytes()==pristine
        traced,_=trace_location(pristine,callback_trace=b'ID6-R32-LOCATION-CALLBACK-1' in helper.read_bytes(),
                               route_trace=b'ID6-R34-CARPLAY-ROUTES-1' in helper.read_bytes(),
                               session_trace=b'ID6-R36-IAP-SESSION-METADATA-1' in helper.read_bytes(),
                               speed_runtime=speed_runtime is not None)
        if speed_runtime is not None:
            from mods.carplay_speed_patch import apply as patch_speed
            traced,_=patch_speed(traced,Path(speed_runtime).read_bytes())
        (dest/'lib/libiap.so').write_bytes(traced)
    previews(dest,out);native(dest,'bg',language='ko_KR',font_fn=ko_font).save(out/'vehicle-selector.png')
    if home_polish:
        for family in ('carplay','android-auto'):
            home(dest,connected=family).save(out/f'home-connected-{family}.png')
            if home_polish=='r39':
                for state in ('pressed','selected'):
                    home(dest,connected=family,shortcut_state=state).save(out/f'home-{family}-{state}.png')
        for menu,name in ((30003,'navigation'),(30002,'connections'),(30004,'media')):
            home(dest,menu,focus='idrive').save(out/f'{name}-idrive.png')
    coverage=[]
    for path in sorted(ui.glob('*.ftu')):
        if '_' in path.stem or path.stem=='main' or path.stem.endswith('-color'):continue
        doc=ftu.decode(path).data
        panels=[n['caption'] for n in doc.values() if isinstance(n,dict) and n.get('caption')
                and 110000<=n.get('id',0)<120000 and n.get('caption')!='headWindow'
                and n.get('position',{}).get('width',0)>150 and n.get('position',{}).get('height',0)>80]
        for panel in [None,*panels]:
            name=f'all-{path.stem}-{panel or "default"}.png'
            native(dest,path.stem,panel,language='ko_KR',font_fn=ko_font).save(out/name)
            coverage.append(dict(layout=path.name,panel=panel,file=name))
    # Remove obsolete third-page preview if inherited; fresh output never has it.
    from html import escape
    html='<!doctype html><meta charset="utf-8"><title>ID6 r28</title><style>body{background:#080c10;color:white;font:18px sans-serif;margin:24px}img{width:100%;max-width:1920px}section{margin:30px 0}</style><h1>ID6 r28 / expanded diagnostics, OEM vehicle selection</h1><p>실제 FTU/리소스 정적 렌더. 실기 동작 확인은 별도입니다.</p>'
    for p in sorted(out.glob('*.png')):html+=f'<section><h2>{escape(p.name)}</h2><img src="{escape(p.name)}"></section>'
    (out/'gallery.html').write_text(html,encoding='utf8')
    manifest=dict(revision='r28-UI-DRAFT' if preview_only else 'r28-device-candidate',home_indices=INDICES,home_layout='3+3',vehicles=vehicles,
                   diagnostics='native button start/stop; pre-filter RX, TX requests, app messages, CAN branches/header/checksum, timer/state/display trace; 600s; RX/events each4MiB',
                   brightness_max='UI60 +40 = SDK100; maximum unchanged; no verified higher supported range',
                  runtime_color_enabled=False,vehicle_color_mode='immutable OEM artwork',
                  resources=resources,arrows=arrow_sources,coverage=coverage,device_tested=False,ambient_fix=False,card_top=TOP,card_horizon_line=False,card_size=[CW,CH],
                  background_sources=[r for r in o.used.values() if '/widgetasset/background/' in r['path']],background_method='OEM RGB texture resampling, no invented lines; not the original shader engine',vehicle_delivery_encoding='JPEG quality 94, chroma subsampling 0, restart rows 1; source PNG audit retained',
                  tree_sha256={p.relative_to(dest).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in dest.rglob('*') if p.is_file()})
    if preview_only:manifest['release_blockers']=['Current native helper not Linux compiled', 'UI draft is not a flashable release']
    if home_polish:manifest['r39_ui' if home_polish=='r39' else 'r38_ui']=polish_report
    (out/'manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf8')
    print(out.resolve())


if __name__=='__main__':
    ap=argparse.ArgumentParser()
    for n in ('source','dest','out','originals','helper'):ap.add_argument(n,type=Path)
    ap.add_argument('--preview-only',action='store_true')
    a=ap.parse_args();prepare(a.source,a.dest,a.out,a.originals,a.helper,preview_only=a.preview_only)
