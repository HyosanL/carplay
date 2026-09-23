"""Approved F20 LCI design -> native FTU and texture resources, revision 2.

The approved raster art is used as a texture atlas. Text, focus chrome, sliders
and layout remain native. No full-screen mockup is shipped as a fake live UI.
"""
from __future__ import annotations

import argparse
import copy
import hashlib
import json
import math
from pathlib import Path

from PIL import Image, ImageDraw
from mods import id6_theme as v1
from mods.build_ota_tree import build_tree, OTA_IMG, OTA_TREE
from mods.canbus_diagnostics import enable_rx_log
from zkfw import ftu

ROOT=Path(__file__).resolve().parent.parent
ASSETS=ROOT/'assets/id6-approved'
SIZE=(425,500)
HEADER=76
MAIN_POS={'left':50,'top':110,'width':1820,'height':500}
SOURCES=('main-production-atlas.png','secondary-atlas.png','connectivity-atlas.png')
X_BOUNDS=((80,540),(565,1013),(1039,1491),(1517,1966))
# stem: atlas index, column, header icon, two static explanatory lines.
CARDS={
 'home_icon_carinfo':(0,0,'car','BMW','Vehicle information'),
 'home_icon_zlink':(0,1,'nav','Phone navigation','CarPlay / Android Auto'),
 'home_icon_carlife':(0,2,'connect','Phone connections','Bluetooth / Mirroring'),
 'home_icon_dashboard':(0,3,'dash','Driving information','Instrument display'),
 'carlife':(1,0,'music','Media collection','Music & video'),
 'home_sound':(1,1,'eq','Sound settings','Equalizer & balance'),
 'home_bg':(1,2,'style','Display style','Select a background'),
 'home_icon_dvr':(1,3,'settings','System settings','Display, sound & system'),
 'home_icon_androidauto':(2,2,'android','Android Auto','Connect your phone'),
 'home_icon_wiredcarplay':(2,1,'carplay','Apple CarPlay','Connect your iPhone'),
 'home_icon_hicar':(2,3,'back','Previous menu','Return to the main menu'),
 'home_icon_bluetooth':(2,0,'bt','Bluetooth','Telephone & audio'),
 'home_icon_miracast':(2,2,'mirror','Miracast','Wireless screen sharing'),
 'home_icon_airplay':(2,1,'airplay','AirPlay','Wireless screen sharing'),
 'za_home_icon_music':(1,0,'music','Music library','Local & USB audio'),
 'home_icon_hidvideo':(1,2,'video','Video library','Local & USB video'),
}


def chrome(size,selected=False):
    w,h=size
    im=Image.new('RGBA',size)
    d=ImageDraw.Draw(im)
    stops=((38,6,8),(105,8,15),(214,15,22)) if selected else ((29,31,32),(25,27,28),(37,39,40))
    for y in range(h):
        t=y/max(h-1,1)*2; a=min(int(t),1); q=t-a
        col=tuple(round(stops[a][i]*(1-q)+stops[a+1][i]*q) for i in range(3))
        d.line((0,y,w,y),fill=col)
    d.rectangle((0,0,w-1,h-1),outline=(237,91,71) if selected else (100,104,105),width=1)
    if selected:
        for x,c in enumerate(((255,216,130),(255,179,99),(246,99,52),(198,43,30))):
            d.line((x,2,x,h-3),fill=c,width=1)
    return im


def background(size=(1920,720)):
    w,h=size
    im=Image.new('RGBA',size)
    d=ImageDraw.Draw(im)
    for y in range(h):
        glow=math.exp(-((y/h-.575)/.07)**2)
        c=round(9+19*glow)
        d.line((0,y,w,y),fill=(c,c+2,c+3))
    d.line((0,round(h*.575),w,round(h*.575)),fill=(76,80,81))
    return im


def icon(kind,size=(42,42)):
    # Small native header icons only. Hero art is from the approved raster atlas.
    im=Image.new('RGBA',(168,168))
    if kind=='car':
        d=ImageDraw.Draw(im)
        d.line([(24,96),(40,56),(123,56),(145,96),(145,133),(24,133),(24,96)],fill=v1.INK,width=8)
        d.line((28,95,142,95),fill=v1.INK,width=8)
        d.line((39,113,57,113),fill=v1.INK,width=7)
        d.line((111,113,130,113),fill=v1.INK,width=7)
    elif kind=='connect':
        d=ImageDraw.Draw(im)
        d.ellipse((20,20,148,148),outline=v1.INK,width=7)
        d.ellipse((52,20,116,148),outline=v1.INK,width=6)
        d.ellipse((20,56,148,112),outline=v1.INK,width=6)
    elif kind=='nav':
        d=ImageDraw.Draw(im)
        d.line((32,30,32,146),fill=v1.INK,width=7)
        d.rectangle((34,28,138,101),outline=v1.INK,width=5)
        for row in range(3):
            for col in range(4):
                if (row+col)%2==0:
                    d.rectangle((36+col*25,30+row*23,60+col*25,52+row*23),fill=v1.INK)
    else:
        v1.glyph(im,kind,(18,16,132,134))
    return im.resize(size,Image.Resampling.LANCZOS)


def hero(stem):
    atlas,col,*_=CARDS[stem]
    image=Image.open(ASSETS/SOURCES[atlas]).convert('RGBA')
    assert image.size==(2048,768), 'Atlas coordinates require 2048x768 source'
    x0,x1=X_BOUNDS[col]
    # Texture atlas viewport: discard generated text/frame, keep approved illustration.
    return image.crop((x0,326,x1,652)).resize((423,302),Image.Resampling.LANCZOS)


def card(stem,selected=False):
    _,_,kind,line1,line2=CARDS[stem]
    im=Image.new('RGBA',SIZE)
    im.alpha_composite(chrome((425,HEADER),selected),(0,0))
    atlas,col,*_=CARDS[stem]
    texture=Image.open(ASSETS/SOURCES[atlas]).convert('RGBA')
    x0,x1=X_BOUNDS[col]
    # Complete text-free panel texture avoids a seam between native text and hero art.
    im.alpha_composite(texture.crop((x0,212,x1,652)).resize((423,415),Image.Resampling.LANCZOS),(1,85))
    d=ImageDraw.Draw(im)
    d.rectangle((0,84,424,499),outline=(106,110,110),width=1)
    d.text((25,103),line1,font=v1.font(34),fill=v1.INK)
    # Fit only descriptive labels; native menu titles remain separately translated.
    fs=32
    while d.textlength(line2,font=v1.font(fs))>376: fs-=1
    d.text((25,148),line2,font=v1.font(fs),fill=v1.INK)
    im.alpha_composite(icon(kind),(20,17))
    return im


def semantic(doc):
    """Only presentation keys are ignored; native IDs/text/state/routes must survive."""
    ignored={'position','textPosition','iconPosition','iconSize','iconTextPadding',
             'fontSize','alignment','iconTextAlignment','backgroundPic','colorTab','picTab',
             'progressPic','normalPic','size','padding','rowSpacing','colSpacing'}
    if isinstance(doc,dict): return {k:semantic(v) for k,v in doc.items() if k not in ignored}
    if isinstance(doc,list): return [semantic(v) for v in doc]
    return doc


def theme(tree):
    ui=tree/'ui'
    def save(rel,im):
        path=ui/rel; path.parent.mkdir(parents=True,exist_ok=True); im.save(path)
    old_docs={p.name:ftu.decode(p).data for p in ui.glob('*.ftu')}
    v1.apply_theme(tree)
    save('id6/background.png',background()); save('bg/bg1.png',background())
    for stem in CARDS:
        for state in ('n','s'): save(f'HomePage/{stem}_{state}.png',card(stem,state=='s'))
    # iDrive hover overlays text. Keep its centre translucent so native labels stay legible.
    focus=Image.new('RGBA',SIZE)
    bar=chrome((425,HEADER),True)
    bar.putalpha(95)
    focus.alpha_composite(bar)
    d=ImageDraw.Draw(focus)
    d.rectangle((0,0,424,75),outline=(244,73,48,255),width=2)
    d.line((2,2,2,73),fill=(255,204,126,255),width=3)
    save('HomePage/home_right_biao.png',focus)
    # Restyle the chrome allowlisted by v1, excluding semantic pictures and all safety art.
    for folder in ('setting','MusicPlayer','bt','HomePage','media'):
        for p in (ui/folder).glob('*.png'):
            name=p.stem
            if name.startswith('home_icon') or name in ('home_right_biao','home_sound_n','home_sound_s','home_bg_n','home_bg_s','carlife_n','carlife_s','za_home_icon_music_n','za_home_icon_music_s'): continue
            is_surface=(name in ('set_base_bg','set_right_bg','set_fullscreen_bg','ota_bg','popwbag','set_time_bg',
                                'music_base_bg','file_right_bg','bt_base_bg','bt_call_btnbg','home_top_bg','home_left_bg','vedio_btnbg','vedio_btn_bg','bag')
                        or name.startswith(('set_btn_','file_btn_','setfactory_btn1_','bt_btn1_','set_second_menu_select'))
                        or name in ('set_n','set_s','set_p','set_first_menu_select','set_language_btn_f','language_confir_select','set_choice','file_choice','bt_choice'))
            if not is_surface: continue
            selected=name.endswith(('_f','_s','_p')) or 'choice' in name or 'select' in name and not name.endswith('_n')
            size=Image.open(p).size
            save(p.relative_to(ui),chrome(size,selected) if selected or size[1]<140 else v1.gradient(size,(20,22,23),(10,12,13)))
    # Unselected settings rows remain quiet; selection alone becomes a red band.
    size=Image.open(ui/'setting/set_btn_n.png').size
    row=v1.gradient(size,(13,15,16),(17,19,20)); rd=ImageDraw.Draw(row)
    rd.line((0,size[1]-1,size[0],size[1]-1),fill=(71,75,76))
    save('setting/set_btn_n.png',row)
    # Silver slider rails + rectangular thumb, native positions and ranges retained.
    for p in list((ui/'setting').glob('set_adjust*.png'))+list((ui/'MusicPlayer').glob('*slide*.png')):
        w,h=Image.open(p).size; im=Image.new('RGBA',(w,h)); d=ImageDraw.Draw(im)
        if 'click' in p.stem or 'btn' in p.stem:
            tw=max(7,min(18,w//3)); x=(w-tw)//2
            im.alpha_composite(v1.gradient((tw,max(8,h-6)),(238,239,239),(125,130,132)),(x,3))
            d.rectangle((x,3,x+tw-1,h-4),outline=(223,225,226))
        else:
            fill=(64,67,69) if '_bg' in p.stem else (182,186,188)
            d.rectangle((0,h//2-3,w-1,h//2+3),fill=fill,outline=(113,118,120))
        save(p.relative_to(ui),im)
    for state in ('on','off'):
        w,h=Image.open(ui/'setting'/f'{state}.png').size
        im=Image.new('RGBA',(w,h)); d=ImageDraw.Draw(im)
        x=(w-h)//2; d.rectangle((x+3,3,x+h-4,h-4),outline=v1.INK,width=2)
        if state=='on': d.line([(x+8,h//2),(x+h//2-2,h-9),(x+h-8,9)],fill=v1.INK,width=3)
        save(f'setting/{state}.png',im)
        for btname in (f'bt_btn_{state}',state.upper()):
            bp=ui/'bt'/f'{btname}.png'
            if bp.exists(): save(bp.relative_to(ui),im.resize(Image.open(bp).size,Image.Resampling.LANCZOS))
    for state in ('n','f'):
        rel=f'bt/bt_set_{state}.png'; size=Image.open(ui/rel).size
        im=Image.new('RGBA',size); s=min(size)//2
        im.alpha_composite(icon('settings',(s,s)),((size[0]-s)//2,(size[1]-s)//2))
        save(rel,im)
    # Covers and player art use the same metallic imagery, not the old line icons.
    for rel,stem in [('MusicPlayer/music_defaultcover.png','carlife'),('bt/za_btmusic_defaultcover.png','carlife')]:
        save(rel,hero(stem).resize(Image.open(ui/rel).size,Image.Resampling.LANCZOS))
    headings={'settings':'Settings','factory':'System configuration','music':'Media / Music','video':'Media / Video',
              'btsetting':'Communication','eq':'Sound settings','bg':'Display style','linkhelp':'Phone connection',
              'wifisetting':'Wi-Fi','btMusic':'Bluetooth audio','calling':'Telephone','btOutgoing':'Telephone'}
    changes={}
    for p in sorted(ui.glob('*.ftu')):
        doc=ftu.decode(p); before=copy.deepcopy(old_docs[p.name])
        stem=p.stem.split('_')[0]
        for n in v1.walk(doc.data):
            if n.get('caption')=='headWindow':
                w=n['position']['width']; h=n['position']['height']; scale=w/1920
                rel=f'id6/native-header-{stem}-{w}-{h}.png'
                im=v1.gradient((w,h),(9,11,12),(12,14,15)); d=ImageDraw.Draw(im)
                d.line((30,h-2,w-30,h-2),fill=(96,99,100))
                title=headings.get(stem,'')
                if title: d.text((round(220*scale),round(25*scale)),title,font=v1.font(max(15,round(34*scale))),fill=v1.INK)
                save(rel,im); n['backgroundPic']='/'+rel
            if stem not in ('car','dash','doorDisplay','airControl','backcarwindow'):
                for k,val in list(n.get('colorTab',{}).items()):
                    if val in (0xE44849,6091519): n['colorTab'][k]=0xF0F0F0
        if p.name=='main.ftu':
            for n in v1.walk(doc.data):
                if n.get('id') in (30001,30002,30003,30004):
                    n['position']=MAIN_POS.copy(); n['iconSize']={'width':425,'height':500}
                    n['iconTextAlignment']=36; n['fontSize']=34
                    n['iconTextPadding']={'top':20,'left':76,'right':4,'bottom':0}
                if n.get('caption')=='hoverWindow': n['position']=MAIN_POS.copy()
                if n.get('id')==94001:
                    n['position']={'left':0,'top':0,'width':1820,'height':500}
                    for i,b in enumerate(n['radiobuttons']):
                        b['position']={'left':15+(i%4)*455,'top':0,'width':425,'height':500}
        if p.name=='settings.ftu':
            # Preserve six native menu items, including reversing (not shown in concept).
            for n in v1.walk(doc.data):
                if n.get('caption')=='Menu1Window':
                    n['position']={'left':60,'top':145,'width':480,'height':534}
                if n.get('caption')=='SettingListView':
                    n['position']={'left':0,'top':0,'width':480,'height':534}
                    n['rowSpacing']=3
                    for sub in v1.walk(n['item']):
                        pos=sub.get('position')
                        if pos and pos['width']>300: pos['width']=480
                        if sub.get('caption')=='settingTextSub':
                            sub['fontSize']=32
                            sub['textPosition']={'left':95,'top':0,'width':375,'height':68}
            for key,n in doc.data.items():
                if not isinstance(n,dict) or not n.get('caption','').endswith('Wnd'): continue
                pos=n.get('position',{})
                if pos.get('left',0)<400: continue
                old_width=pos['width']; ratio=1280/old_width
                pos.update(left=580,top=145,width=1280)
                for childkey,child in n.items():
                    if not isinstance(child,dict) or '__' not in childkey: continue
                    for desc in v1.walk(child):
                        for geom in ('position','textPosition','iconPosition'):
                            if geom in desc:
                                desc[geom]['left']=round(desc[geom].get('left',0)*ratio)
                                desc[geom]['width']=round(desc[geom].get('width',0)*ratio)
                if n['caption'] in ('lightWnd','soundWnd'):
                    for desc in v1.walk(n):
                        dp=desc.get('position',{})
                        if desc.get('id',0)//1000==91: dp.update(left=600,width=560)
                        if desc.get('text') in ('60','40'): dp.update(left=1190,width=60)
                        if str(desc.get('text','')).startswith('@'):
                            dp.update(left=40,width=535); desc['fontSize']=30
                        if desc.get('caption')=='autoBrightButton': dp.update(left=610)
                rel=f'id6/settings-{n["caption"]}.png'
                bg=v1.gradient((1280,pos['height']),(19,21,22),(11,13,14)); d=ImageDraw.Draw(bg)
                if n['caption'] in ('lightWnd','soundWnd'):
                    for y in (91,191,291,391): d.line((15,y,1260,y),fill=(56,60,61))
                save(rel,bg); n['backgroundPic']='/'+rel
        assert semantic(before)==semantic(doc.data),f'Functional layout mutation in {p.name}'
        if before!=doc.data: changes[p.name]=True
        p.write_bytes(ftu.encode(doc))
    return changes


def build(dest,previews):
    if dest.exists(): raise FileExistsError(f'Refusing to overwrite {dest}')
    build_tree(dest,diag=True,community=True)
    lib=dest/'lib/libzkgui.so'; lib.write_bytes(enable_rx_log(lib.read_bytes()))
    changes=theme(dest)
    from sim.id6_approved_render import export
    export(dest,previews)
    hashes={p.relative_to(dest).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(dest.rglob('*')) if p.is_file()}
    manifest={'revision':'approved-v2','base_app_version':'T113-01-02-20260910-01',
              'base_sha256':hashlib.sha256(OTA_IMG.read_bytes()).hexdigest(),
              'main_layout':'4 columns x 2 pages, 1920x720','changed_layouts':list(changes),
              'preview_type':'native resources, static rendering with explicit runtime list fixtures',
              'not_claimed':['on-device validation','ambient light fixed','CAN update fixed'],
              'tree_sha256':hashes,'asset_sha256':{p.name:hashlib.sha256(p.read_bytes()).hexdigest() for p in ASSETS.glob('*.png')}}
    (previews/'manifest.json').write_text(json.dumps(manifest,indent=2),encoding='utf-8')
    print(f'Approved v2: {len(hashes)} files, {len(changes)} layouts, {dest}')


if __name__=='__main__':
    ap=argparse.ArgumentParser(); ap.add_argument('dest',type=Path); ap.add_argument('previews',type=Path)
    a=ap.parse_args(); build(a.dest,a.previews)
