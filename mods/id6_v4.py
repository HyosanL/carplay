"""Korean five-column home and isolated OTA Bluetooth UI rollback.

Produces a resource tree, NOT a flashable image. Linux packaging is mandatory.
"""
import argparse
import hashlib
import json
import os
import shutil
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont
from zkfw import ftu
from mods import id6_approved as art
from mods.id6_theme import walk
from mods.id6_details import apply as details
from mods.build_ota_tree import build_tree, OTA_TREE, OTA_IMG
from mods.patch_screenoff import build as patch
from mods.diagnostics_v3 import commands
from mods.canbus_diagnostics import enable_rx_log
from mods.id6_grid import patch_grid
from mods.optimize_pngs import optimize_tree
from sim.id6_approved_render import export
from sim.id6_render import native

COLS, WIDTH, HEIGHT, PITCH = 5, 320, 470, 366
POSITION = dict(left=45, top=130, width=1830, height=HEIGHT)
LABELS = {
    'home_icon_carinfo': ('내 차량', 'BMW 1시리즈', '차량 정보'),
    'home_icon_zlink': ('내비게이션', '스마트폰 내비게이션', 'CarPlay / Android Auto'),
    'home_icon_carlife': ('커뮤니케이션', '전화 및 연결', '블루투스 / 화면 공유'),
    'home_icon_dashboard': ('계기판', '주행 정보', '차량 상태 보기'),
    'carlife': ('미디어', '음악 및 동영상', 'USB 미디어'),
    'home_sound': ('사운드', '오디오 설정', '이퀄라이저 / 밸런스'),
    'home_bg': ('화면 스타일', '디스플레이', '배경 선택'),
    'home_icon_dvr': ('설정', '시스템 설정', '화면 / 사운드 / 시스템'),
    'home_icon_androidauto': ('Android Auto', '안드로이드 연결', '스마트폰을 연결하세요'),
    'home_icon_wiredcarplay': ('Apple CarPlay', '아이폰 연결', '아이폰을 연결하세요'),
    'home_icon_hicar': ('뒤로', '이전 메뉴', '홈 화면으로 돌아가기'),
    'home_icon_bluetooth': ('블루투스', '전화 및 오디오', '블루투스 설정'),
    'home_icon_miracast': ('Miracast', '무선 화면 공유', '안드로이드 연결'),
    'home_icon_airplay': ('AirPlay', '무선 화면 공유', '아이폰 연결'),
    'za_home_icon_music': ('음악', '음악 라이브러리', '내장 / USB 음악'),
    'home_icon_hidvideo': ('동영상', '동영상 라이브러리', '내장 / USB 동영상'),
}


def ko_font(size):
    paths = [os.environ.get('ID6_KOREAN_FONT', ''), 'C:/Windows/Fonts/malgun.ttf',
             '/usr/share/fonts/truetype/nanum/NanumGothic.ttf',
             '/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc']
    for p in paths:
        if p and Path(p).is_file():
            return ImageFont.truetype(p, size)
    raise RuntimeError('Install a Korean font or set ID6_KOREAN_FONT')


def label(im, text, x, y, size, max_width):
    d = ImageDraw.Draw(im)
    while d.textlength(text, font=ko_font(size)) > max_width and size > 14:
        size -= 1
    # Explicit top anchoring: independent of proprietary native font alignment.
    d.text((x, y), text, font=ko_font(size), fill=(235,237,239), anchor='lt')


def card(stem, selected=False, *, lines=None, width=WIDTH, height=HEIGHT):
    title, line1, line2 = LABELS[stem]
    if lines is not None:line1,line2=lines
    im = Image.new('RGBA', (width, height))
    im.alpha_composite(art.chrome((width, 62), selected))
    atlas, col, kind, *_ = art.CARDS[stem]
    src = Image.open(art.ASSETS/art.SOURCES[atlas]).convert('RGBA')
    x0, x1 = art.X_BOUNDS[col]
    im.alpha_composite(src.crop((x0,212,x1,652)).resize((width-2,height-70), Image.Resampling.LANCZOS), (1,70))
    d = ImageDraw.Draw(im)
    d.rectangle((0,69,width-1,height-1), outline=(103,108,110))
    im.alpha_composite(header_icon(kind),(14,15))
    label(im,title,57,17,28,width-67)
    label(im,line1,18,91,25,width-36)
    label(im,line2,18,129,22,width-36)
    return im


def header_icon(kind):
    if kind!='connect':
        return art.icon(kind,(31,31))
    # Communication uses a telephone handset, not the ConnectedDrive globe.
    im=Image.new('RGBA',(124,124)); d=ImageDraw.Draw(im)
    points=[(27,12),(48,32),(38,46),(49,67),(73,85),(85,73),(108,94),
            (97,111),(80,111),(49,91),(26,62),(13,33),(15,20),(27,12)]
    d.line(points,fill=(235,237,239),width=7,joint='curve')
    return im.resize((31,31),Image.Resampling.LANCZOS)


def restore_bluetooth(tree, baseline=OTA_TREE):
    """Restore original widget geometry/state plus original referenced images.

    Namespace shared art to avoid rolling back unrelated ID6 settings screens.
    Runtime-loaded bt/* images retain their stock paths and exact bytes.
    """
    ui, src = tree/'ui', baseline/'ui'
    shutil.copytree(src/'bt', ui/'bt', dirs_exist_ok=True)
    restored = []
    def resources(value):
        if isinstance(value, dict):
            return {k:resources(v) for k,v in value.items()}
        if isinstance(value, list):
            return [resources(v) for v in value]
        if isinstance(value,str) and value.lower().endswith(('.png','.jpg','.jpeg','.bmp')):
            rel = value.lstrip('/')
            original = src/rel
            if not original.is_file():
                # Vendor layouts contain stale design-time references too.
                # Preserve them verbatim instead of inventing a new asset.
                return value
            target = rel if rel.startswith('bt/') else 'bt-stock/'+rel
            dest = ui/target
            dest.parent.mkdir(parents=True,exist_ok=True)
            shutil.copyfile(original,dest)
            return ('/' if value.startswith('/') else '')+target
        return value
    for p in sorted(src.glob('*.ftu')):
        if not p.stem.lower().startswith(('bt','calling')):
            continue
        doc = ftu.decode(p)
        doc.data = resources(doc.data)
        (ui/p.name).write_bytes(ftu.encode(doc))
        restored.append(p.name)
    return restored


def home_layout(tree, *, cols=COLS, width=WIDTH, pitch=PITCH, position=None):
    position=POSITION.copy() if position is None else position.copy()
    ui=tree/'ui'
    for stem in LABELS:
        for state in ('n','s'):
            card(stem,state=='s',width=width).save(ui/'HomePage'/f'{stem}_{state}.png')
    focus=Image.new('RGBA',(width,HEIGHT))
    d=ImageDraw.Draw(focus)
    # Transparent centre preserves the baked Korean titles under iDrive focus.
    d.rectangle((0,0,width-1,61),outline=(249,84,47,255),width=3)
    d.line((2,2,2,59),fill=(255,204,125,255),width=3)
    focus.save(ui/'HomePage/home_right_biao.png')
    if (ui/'id6/home-power.png').exists():
        bg=Image.open(ui/'id6/home-power.png').convert('RGBA')
        # Only change the instructional label; the existing 160x100 gesture remains.
        d=ImageDraw.Draw(bg); d.rectangle((9,59,149,90),fill=(25,28,29))
        label(bg,'길게 눌러 끄기',16,66,18,126)
        bg.save(ui/'id6/home-power.png')
    doc=ftu.decode(ui/'main.ftu')
    for n in walk(doc.data):
        if n.get('id') in (30001,30002,30003,30004):
            n['position']=position.copy()
            n['cols']=cols
            n['iconSize']=dict(width=width,height=HEIGHT)
            for item in n['items']:
                item['text']=''
        if n.get('caption')=='hoverWindow':
            n['position']=position.copy()
        if n.get('id')==94001:
            n['position']=dict(left=0,top=0,width=position['width'],height=HEIGHT)
            for i,b in enumerate(n['radiobuttons']):
                b['position']=dict(left=(pitch-width)//2+(i%cols)*pitch,top=0,width=width,height=HEIGHT)
    (ui/'main.ftu').write_bytes(ftu.encode(doc))


def build(dest,out):
    if dest.exists() or out.exists():
        raise FileExistsError('Use new output paths; existing builds are preserved')
    ko_font(28)
    build_tree(dest,diag=True,community=True)
    data=patch((OTA_TREE/'lib/libzkgui.so').read_bytes(),diag=True,menu=True,diagnostic_commands=commands()).data
    (dest/'lib/libzkgui.so').write_bytes(patch_grid(enable_rx_log(data),(OTA_TREE/'lib/libzkgui.so').read_bytes()))
    art.theme(dest); details(dest)
    restored=restore_bluetooth(dest)
    home_layout(dest)
    # Stock namespaced resources must also remain byte-identical during optimization.
    optimized=optimize_tree(dest,baseline=OTA_TREE)
    restore_bluetooth(dest)
    export(dest,out)
    native(dest,'btsetting','btSettingWindow').save(out/'21-bluetooth-stock-settings.png')
    native(dest,'btMusic','BtMusicWindow').save(out/'22-bluetooth-stock-player.png')
    manifest=dict(revision='ID6-v4-candidate',base_app_version='T113-01-02-20260910-01',
        base_sha256=hashlib.sha256(OTA_IMG.read_bytes()).hexdigest(),
        main_layout='5 columns; 8 existing menus (5 + 3); Korean bitmap titles',
        bluetooth_ui='OTA original, shared images namespaced with original bytes',
        restored_layouts=restored,optimization=optimized,max_wrapped_bytes=20689468,
        CAN_version_bypass=False,ambient_fix=False,device_tested=False,
        idrive_five_column_device_validation_required=True,
        tree_sha256={p.relative_to(dest).as_posix():hashlib.sha256(p.read_bytes()).hexdigest()
                     for p in sorted(dest.rglob('*')) if p.is_file()})
    (out/'manifest.json').write_text(json.dumps(manifest,indent=2,ensure_ascii=False),encoding='utf-8')
    print(f'ID6 v4 candidate: {len(manifest["tree_sha256"])} files; Linux packaging still required')


if __name__=='__main__':
    ap=argparse.ArgumentParser(); ap.add_argument('dest',type=Path); ap.add_argument('out',type=Path)
    args=ap.parse_args();build(args.dest,args.out)
