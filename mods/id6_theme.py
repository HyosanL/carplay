"""Native ID6-inspired skin, preserving widget IDs and native menu routing.

Build: py -3.12 -m mods.id6_theme NEW_TREE PREVIEW_DIR
Only produces a tree; use real mksquashfs and zkfw wrap for the app image.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

from mods.build_ota_tree import build_tree, OTA_IMG, OTA_TREE, TILES_SRC
from mods.canbus_diagnostics import enable_rx_log
from zkfw import ftu

RED = (198, 40, 43)
INK = (231, 236, 242)
MUTED = (160, 173, 189)
BLUE = (31, 43, 59)


def font(size):
    for path in ('C:/Windows/Fonts/segoeui.ttf', 'DejaVuSans.ttf'):
        try:
            return ImageFont.truetype(path, size)
        except OSError:
            pass
    raise RuntimeError('A TrueType font is required')


def gradient(size, top=(41, 53, 70), bottom=(9, 14, 22)):
    im = Image.new('RGBA', size)
    d = ImageDraw.Draw(im)
    for y in range(size[1]):
        t = y / max(1, size[1] - 1)
        color = tuple(round(a * (1-t) + b*t) for a, b in zip(top, bottom))
        d.line((0, y, size[0], y), fill=color)
    return im


def panel(size, selected=False):
    im = gradient(size, (55, 63, 76), (23, 30, 40))
    d = ImageDraw.Draw(im)
    w, h = size
    d.line((0, h-1, w, h-1), fill=(86, 96, 109), width=1)
    if selected:
        d.rectangle((0, h-5, w, h), fill=RED)
        d.rectangle((0, 0, 5, h), fill=RED)
    return im


def glyph(im, kind, box, color=INK):
    """Code-native monochrome pictograms, not edits of vendor artwork."""
    d = ImageDraw.Draw(im)
    x, y, w, h = box
    def pt(a, b): return (round(x+a*w), round(y+b*h))
    def line(coords, width=5):
        d.line([pt(a,b) for a,b in coords], fill=color, width=width, joint='curve')
    def rect(a,b,c,e): d.rectangle((*pt(a,b),*pt(c,e)), outline=color, width=4)
    if kind in ('nav', 'map'):
        for i in range(1,5):
            line([(0,i/5),(1,i/5)],2)
            line([(i/5,0),(i/5,1)],2)
        line([(0.05,.8),(.35,.8),(.35,.35),(.75,.35)],7)
        d.polygon([pt(.7,.15),pt(.57,.47),pt(.7,.4),pt(.84,.47)], fill=RED)
    elif kind in ('phone','connect','carplay','android','airplay','mirror'):
        rect(.34,.05,.66,.91)
        line([(.43,.15),(.57,.15)],3)
        line([(.46,.82),(.54,.82)],4)
        for i in range(3):
            d.arc((*pt(.07-i*.055,.21-i*.055),*pt(.49+i*.055,.76+i*.055)),100,255, fill=MUTED,width=3)
            d.arc((*pt(.51-i*.055,.21-i*.055),*pt(.93+i*.055,.76+i*.055)),285,80, fill=MUTED,width=3)
    elif kind == 'bt':
        line([(.48,.05),(.48,.95),(.76,.72),(.2,.28),(.48,.5),(.76,.28),(.48,.05)],6)
        line([(.48,.5),(.2,.75)],6)
    elif kind in ('music','media'):
        line([(.37,.72),(.37,.23),(.75,.13),(.75,.62)],7)
        line([(.37,.35),(.75,.25)],7)
        d.ellipse((*pt(.15,.62),*pt(.39,.8)),fill=color)
        d.ellipse((*pt(.53,.52),*pt(.77,.7)),fill=color)
    elif kind == 'video':
        rect(.08,.19,.92,.81)
        d.polygon([pt(.42,.31),pt(.42,.69),pt(.7,.5)], fill=color)
    elif kind == 'eq':
        for a,b in ((.2,.32),(.5,.64),(.8,.42)):
            line([(a,.05),(a,.95)],4)
            d.rectangle((*pt(a-.07,b-.07),*pt(a+.07,b+.07)),fill=BLUE,outline=color,width=4)
    elif kind == 'dash':
        d.arc((*pt(.08,.08),*pt(.92,.95)),150,390,fill=color,width=5)
        for a in range(150,391,30):
            r=math.radians(a)
            line([(.5+.34*math.cos(r),.52+.34*math.sin(r)),(.5+.41*math.cos(r),.52+.41*math.sin(r))],3)
        line([(.5,.52),(.77,.28)],6)
        d.ellipse((*pt(.46,.48),*pt(.54,.56)),fill=RED)
    elif kind == 'style':
        for a,b in ((.05,.15),(.17,.3),(.29,.45)):
            d.rectangle((*pt(a,b),*pt(a+.63,b+.42)),fill=BLUE,outline=color,width=3)
    elif kind == 'back':
        line([(.55,.19),(.22,.5),(.55,.8)],7)
        line([(.23,.5),(.87,.5)],7)
    else:
        for a in range(0,360,45):
            r=math.radians(a)
            line([(.5+.33*math.cos(r),.5+.33*math.sin(r)),(.5+.44*math.cos(r),.5+.44*math.sin(r))],12)
        d.ellipse((*pt(.2,.2),*pt(.8,.8)),outline=color,width=6)
        d.ellipse((*pt(.38,.38),*pt(.62,.62)),outline=color,width=5)


# Keyed by the native image stem, leaving native menu item ordering untouched.
TILES = {
    'home_icon_carinfo': ('car', 'BMW F20', 'Vehicle information'),
    'home_icon_zlink': ('nav', 'Navigation', 'Phone navigation'),
    'home_icon_carlife': ('connect', 'ConnectedDrive', 'Phone & connectivity'),
    'home_icon_dashboard': ('dash', 'Driving information', 'Digital instrument display'),
    'carlife': ('media', 'Media collection', 'Music & video'),
    'home_sound': ('eq', 'Sound experience', 'Equalizer & balance'),
    'home_bg': ('style', 'Display style', 'Select a background'),
    'home_icon_dvr': ('settings', 'Vehicle settings', 'Display, sound & system'),
    'home_icon_androidauto': ('android', 'Android Auto', 'Connect your phone'),
    'home_icon_wiredcarplay': ('carplay', 'Apple CarPlay', 'Connect your iPhone'),
    'home_icon_hicar': ('back', 'Previous menu', 'Return to the main menu'),
    'home_icon_bluetooth': ('bt', 'Bluetooth', 'Telephone & audio'),
    'home_icon_miracast': ('mirror', 'Miracast', 'Wireless screen sharing'),
    'home_icon_airplay': ('airplay', 'AirPlay', 'Wireless screen sharing'),
    'za_home_icon_music': ('music', 'Music library', 'Local & USB audio'),
    'home_icon_hidvideo': ('video', 'Video library', 'Local & USB video'),
}


def tile(kind, title, description, selected=False):
    im=gradient((425,580), (39,53,73),(8,12,19))
    d=ImageDraw.Draw(im)
    d.rectangle((0,0,424,70),fill=(64,73,87))
    d.line((0,71,425,71),fill=(119,128,141),width=1)
    if kind == 'car':
        # A viewport of the user's existing F20 art; the original asset is unmodified.
        source=Image.open(TILES_SRC/'home_icon_carinfo_n.png').convert('RGBA')
        im.alpha_composite(source.crop((24,175,400,482)).resize((377,308)),(24,115))
    else:
        glyph(im,kind,(92,165,241,211))
    d.text((24,433),title,font=font(27),fill=INK)
    d.text((24,477),description,font=font(22),fill=MUTED)
    d.rectangle((0,537,424,579),fill=RED if selected else (34,43,55))
    d.line((0,537,425,537),fill=RED if selected else (74,85,98),width=2)
    d.text((379,540),'›',font=font(28),fill=INK)
    d.rectangle((0,0,424,579),outline=(111,119,132),width=1)
    return im


def walk(value):
    if isinstance(value,dict):
        yield value
        for v in value.values(): yield from walk(v)
    elif isinstance(value,list):
        for v in value: yield from walk(v)


def apply_theme(tree):
    ui=tree/'ui'
    changed=[]
    def save(rel,im):
        p=ui/rel
        p.parent.mkdir(parents=True,exist_ok=True)
        im.save(p)
        changed.append('ui/'+rel)
    bg=gradient((1920,720),(13,20,31),(4,7,12))
    d=ImageDraw.Draw(bg)
    d.line((0,688,1920,688),fill=(61,71,84),width=1)
    save('bg/bg1.png',bg)
    save('id6/background.png',bg)
    for stem,(kind,title,desc) in TILES.items():
        for state in ('n','s'):
            save(f'HomePage/{stem}_{state}.png',tile(kind,title,desc,state=='s'))
    select=Image.new('RGBA',(425,580))
    sd=ImageDraw.Draw(select)
    sd.rectangle((1,537,423,578),fill=(*RED,255))
    sd.text((379,540),'›',font=font(28),fill=INK)
    sd.rectangle((0,0,424,579),outline=(*RED,255),width=2)
    save('HomePage/home_right_biao.png',select)
    # Explicit allowlist: replace chrome, never erase symbols, warnings or live gauges.
    panels={
        'setting': ['set_base_bg','set_right_bg','set_fullscreen_bg','ota_bg','popwbag','set_time_bg',
                    'set_btn_n','set_btn_f','set_btn_s_n','set_btn_s_f','set_n','set_s','set_p',
                    'set_first_menu_select','set_second_menu_select_f','set_second_menu_select_n',
                    'set_language_btn_f','language_confir_select','set_choice',
                    'setfactory_btn1_n','setfactory_btn1_f'],
        'MusicPlayer':['bg','music_bg','music_base_bg','file_right_bg','file_btn_n','file_btn_f','file_choice','vedio_btnbg'],
        'bt':['bt_base_bg','set_fullscreen_bg','bt_choice','bt_call_btnbg','bt_btn1_n','bt_btn1_f'],
        'car':['car_bg','car_list_bg'],
        'HomePage':['home_top_bg','home_left_bg'],
        'media':['vedio_btn_bg','bag'],
    }
    for folder,names in panels.items():
        for name in names:
            p=ui/folder/(name+'.png')
            if not p.is_file(): continue
            size=Image.open(p).size
            selected=(name.endswith(('_f','_s','_p')) or 'choice' in name or 'select' in name and not name.endswith('_n'))
            save(f'{folder}/{name}.png',gradient(size,(22,31,44),(6,10,17)) if size==(1920,720) else panel(size,selected))
    for p in sorted((ui/'setting').glob('set_adjust*.png')):
        size=Image.open(p).size
        im=Image.new('RGBA',size)
        d=ImageDraw.Draw(im)
        w,h=size
        if 'click' in p.stem:
            d.rectangle((w//2-5,3,w//2+5,h-4),fill=INK)
        else:
            d.rectangle((0,h//2-3,w,h//2+3),fill=(78,87,101) if '_bg' in p.stem else RED)
        save(p.relative_to(ui).as_posix(),im)
    for state in ('on','off'):
        p=ui/'setting'/f'{state}.png'
        im=Image.new('RGBA',Image.open(p).size)
        d=ImageDraw.Draw(im); w,h=im.size
        d.rounded_rectangle((1,5,w-2,h-6),radius=11,fill=RED if state=='on' else (75,82,94))
        cx=w-h//2 if state=='on' else h//2
        d.ellipse((cx-14,h//2-14,cx+14,h//2+14),fill=INK)
        save(f'setting/{state}.png',im)
    # New native cover and Bluetooth symbols remove the unrelated vendor blue artwork.
    for rel,kind in [('MusicPlayer/music_defaultcover.png','music'),
                     ('bt/za_btmusic_defaultcover.png','music'),('bt/bt_icon.png','bt'),
                     ('bt/bt_music.png','bt'),('bt/bt_music_f.png','bt')]:
        p=ui/rel
        if not p.exists(): continue
        w,h=Image.open(p).size
        im=panel((w,h),'_f.' in rel) if w>250 or 'bt_music' in rel else Image.new('RGBA',(w,h))
        box=(w*.08,h*.23,w*.16,h*.54) if 'bt_music' in rel else (w*.22,h*.2,w*.56,h*.6)
        glyph(im,kind,box)
        save(rel,im)
    headings={'settings':'Settings','factory':'System configuration','music':'Media / Music',
              'video':'Media / Video','btsetting':'Communication','btMusic':'Bluetooth audio',
              'eq':'Sound settings','bg':'Display style','wifisetting':'Wi-Fi',
              'linkhelp':'Phone connection','linkDisplayAdjust':'Display adjustment',
              'btOutgoing':'Telephone','calling':'Telephone','btTransmitWindow':'Bluetooth',
              'PhotoAlbum':'Photo album'}
    # Apply the same neutral/white/red UI chrome to all native layout variants.
    # Warning/camera/vehicle/sensor semantic colors are deliberately untouched.
    protected=('backcarwindow','doorDisplay','airControl','dash','car')
    for path in sorted(ui.glob('*.ftu')):
        doc=ftu.decode(path)
        before=json.dumps(doc.data,sort_keys=True)
        for node in walk(doc.data):
            if node.get('backgroundPic','').lstrip('/')=='bg/bg1.png':
                node['backgroundPic']='/id6/background.png'
            if not path.stem.startswith(protected):
                for k,v in list(node.get('colorTab',{}).items()):
                    if isinstance(v,int) and 0<=v<=0xffffff:
                        r,g,b=(v>>16)&255,(v>>8)&255,v&255
                        if b>r+25 and g>r+20:
                            node['colorTab'][k]=0xE6EAF0 if k=='color0' else 0xE44849
            stem=re.sub(r'_\d+.*$','',path.stem)
            if node.get('caption')=='headWindow' and stem in headings:
                # Keep status icons and home/back touch targets exactly where they were.
                size=(node['position']['width'],node['position']['height'])
                rel=f'id6/header-{stem}-{size[0]}-{size[1]}.png'
                if not (ui/rel).exists():
                    im=panel(size); d=ImageDraw.Draw(im)
                    scale=size[0]/1920
                    d.text((round(220*scale),round(25*scale)),headings[stem],
                           font=font(max(15,round(34*scale))),fill=INK)
                    save(rel,im)
                node['backgroundPic']='/'+rel
        if path.name=='main.ftu':
            for node in walk(doc.data):
                if node.get('id') in (30001,30002,30003,30004):
                    assert node['cols']==4 and node['rows']==1
                    node['iconSize']={'width':425,'height':580}
                    node['fontSize']=32
                    node['iconTextPadding']={'top':18,'left':0,'right':0,'bottom':0}
        if before!=json.dumps(doc.data,sort_keys=True):
            path.write_bytes(ftu.encode(doc)); changed.append(path.relative_to(tree).as_posix())
    return sorted(set(changed))


def build(dest,previews):
    if dest.exists(): raise FileExistsError(f'Refusing to replace {dest}')
    build_tree(dest,diag=True,community=True)
    lib=dest/'lib/libzkgui.so'
    lib.write_bytes(enable_rx_log(lib.read_bytes()))
    theme_changes=apply_theme(dest)
    from sim.id6_render import export
    export(dest,previews)
    files={p.relative_to(dest).as_posix():hashlib.sha256(p.read_bytes()).hexdigest()
           for p in sorted(dest.rglob('*')) if p.is_file()}
    changed=[rel for rel,h in files.items() if not (OTA_TREE/rel).exists() or hashlib.sha256((OTA_TREE/rel).read_bytes()).hexdigest()!=h]
    manifest={'base_file':str(OTA_IMG),'base_sha256':hashlib.sha256(OTA_IMG.read_bytes()).hexdigest(),
              'base_app_version':'T113-01-02-20260910-01','main_layout':'1920x720; 4 columns; 2 main pages',
              'features':['community menu routing','F20 art','screen-off corrected registerUserTimer',
                          'screen-off diagnostic markers','native serial RX logging','ID6-inspired native chrome'],
              'not_claimed':['physical device tested','ambient-light fix','CAN update fixed','OEM ID6 software'],
              'preview_type':'static native asset/layout render; not a device screenshot',
              'theme_changes':theme_changes,'changed_vs_ota':changed,'tree_sha256':files}
    (previews/'manifest.json').write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf-8')
    print(f'Tree: {dest}; files={len(files)}; changed={len(changed)}; theme={len(theme_changes)}')


if __name__=='__main__':
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('dest',type=Path); ap.add_argument('previews',type=Path)
    args=ap.parse_args(); build(args.dest,args.previews)
