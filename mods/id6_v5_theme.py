"""Reference-led native ID6 reconstruction, not extracted BMW OEM assets.

No generated icon atlas. Header glyphs and content are separate; the previously
approved F20 artwork is retained only for the vehicle tile. See design rules.
"""
import math
from pathlib import Path
from PIL import Image, ImageDraw
from zkfw import ftu
from mods.id6_theme import walk
from mods.id6_v4 import LABELS, WIDTH, HEIGHT, ko_font, label

from mods import id6_approved as approved
HERO={'home_icon_carinfo':4,'home_icon_zlink':2,'home_icon_carlife':1,
      'home_icon_dashboard':5,'carlife':0,'home_sound':6,'home_icon_dvr':7,
      'home_icon_bluetooth':1,'home_icon_miracast':3,'home_icon_airplay':3,
      'home_icon_androidauto':2,'home_icon_wiredcarplay':2,'za_home_icon_music':0,
      'home_icon_hidvideo':None,'home_bg':None,'home_icon_hicar':None}
KINDS={'home_icon_carinfo':'car','home_icon_zlink':'flag','home_icon_carlife':'phone',
       'home_icon_dashboard':'dial','carlife':'music','home_sound':'speaker',
       'home_bg':'display','home_icon_dvr':'sliders','home_icon_bluetooth':'phone',
       'home_icon_miracast':'globe','home_icon_airplay':'globe','home_icon_androidauto':'flag',
       'home_icon_wiredcarplay':'flag','za_home_icon_music':'music',
       'home_icon_hidvideo':'video','home_icon_hicar':'back'}


def glyph(kind,size=36):
    # Code-native redraw from ID6 header references, never stock app icon reuse.
    im=Image.new('RGBA',(144,144));d=ImageDraw.Draw(im);c=(230,236,239);w=6
    if kind=='music':
        d.line([(51,103),(51,35),(111,22),(111,91)],fill=c,width=w)
        d.line((52,49,110,36),fill=c,width=w)
        d.ellipse((23,95,54,116),fill=c);d.ellipse((83,84,114,105),fill=c)
    elif kind=='phone':
        d.line([(29,18),(49,36),(37,51),(56,78),(78,94),(94,80),(115,100),(104,118),
                (85,116),(52,94),(29,65),(16,39),(19,25),(29,18)],fill=c,width=w,joint='curve')
    elif kind=='flag':
        d.line((29,24,29,126),fill=c,width=w)
        for y in range(3):
            for x in range(4):
                if (x+y)%2==0:d.rectangle((33+x*20,26+y*20,52+x*20,45+y*20),fill=c)
        d.rectangle((32,25,112,86),outline=c,width=3)
    elif kind=='car':
        d.line([(20,82),(39,44),(103,44),(124,82),(125,113),(19,113),(20,82)],fill=c,width=w)
        d.line((23,80,121,80),fill=c,width=4)
        d.rectangle((29,91,45,98),fill=c);d.rectangle((98,91,114,98),fill=c)
        d.rounded_rectangle((54,87,70,101),radius=3,outline=c,width=3)
        d.rounded_rectangle((74,87,90,101),radius=3,outline=c,width=3)
        d.line((30,110,113,110),fill=c,width=3)
        d.line((39,44,49,33,94,33,103,44),fill=c,width=4)
    elif kind=='dial':
        d.arc((18,18,126,126),150,390,fill=c,width=w)
        for a in range(155,390,40):
            r=math.radians(a);d.line((72+43*math.cos(r),72+43*math.sin(r),72+52*math.cos(r),72+52*math.sin(r)),fill=c,width=4)
        d.line((72,74,104,45),fill=c,width=w)
    elif kind=='speaker':
        d.polygon([(25,59),(47,59),(73,36),(73,109),(47,86),(25,86)],outline=c,width=w)
        d.arc((51,35,115,111),-65,65,fill=c,width=w)
        d.arc((61,19,135,127),-60,60,fill=c,width=w)
    elif kind=='sliders':
        for y,x in ((35,48),(73,96),(111,64)):
            d.line((18,y,126,y),fill=c,width=4);d.rectangle((x-7,y-10,x+7,y+10),fill=(9,12,14),outline=c,width=4)
    elif kind=='globe':
        d.ellipse((19,19,125,125),outline=c,width=5)
        d.ellipse((46,19,98,125),outline=c,width=4);d.ellipse((19,49,125,95),outline=c,width=4)
    elif kind=='back':d.line([(91,25),(43,72),(91,119)],fill=c,width=8)
    else:
        d.rectangle((18,31,126,106),outline=c,width=w)
        if kind=='video':d.polygon([(60,48),(60,89),(91,68)],fill=c)
        else:d.line((72,107,72,123),fill=c,width=w);d.line((47,124,96,124),fill=c,width=w)
    return im.resize((size,size),Image.Resampling.LANCZOS)


def surface(size,selected=False):
    w,h=size;im=Image.new('RGBA',size);d=ImageDraw.Draw(im)
    for y in range(h):
        t=y/max(1,h-1)
        col=(int(71+143*t),int(9+17*t),int(9+12*t)) if selected else (int(34-14*t),int(37-14*t),int(39-14*t))
        d.line((0,y,w,y),fill=col)
    d.line((0,0,w,0),fill=(136,137,137) if not selected else (255,141,68))
    if selected:d.line((1,1,1,h-2),fill=(255,200,109),width=3)
    return im


def background(size=(1920,720)):
    w,h=size;im=Image.new('RGBA',size);d=ImageDraw.Draw(im)
    for y in range(h):
        glow=math.exp(-((y/h-.60)/.075)**2)
        d.line((0,y,w,y),fill=(int(8+12*glow),int(10+21*glow),int(12+24*glow)))
    d.line((0,int(h*.60),w,int(h*.60)),fill=(80,96,102))
    return im


def content(stem):
    """Content illustration, distinct from the small functional header symbol."""
    im=Image.new('RGBA',(WIDTH-2,HEIGHT-69)); d=ImageDraw.Draw(im)
    kind=KINDS[stem]
    if kind=='car':
        car=approved.hero('home_icon_carinfo');car.thumbnail((318,238),Image.Resampling.LANCZOS)
        im.alpha_composite(car,((318-car.width)//2,155))
    elif kind=='music':
        # ID6 no-source cover: square dark glass plate and a bevelled double note.
        for y in range(172):
            v=int(12+22*math.exp(-((y-140)/40)**2))
            d.line((74,183+y,244,183+y),fill=(v,v+6,v+8))
        d.rectangle((73,182,245,356),outline=(126,143,148),width=2)
        d.rectangle((78,187,240,351),outline=(39,53,59),width=2)
        note=glyph('music',128); im.alpha_composite(note,(96,201))
    elif kind=='phone':
        # No invented connected-device name/date; these are not live bindings.
        d.line((18,301,300,301),fill=(75,81,83))
        label(im,'모바일 기기',18,320,24,282)
        label(im,'전화 · 오디오 · 연결',18,359,20,282)
    elif kind=='flag':
        # Architectural wireframe motif of the ID6 navigation landing tile.
        # This is an illustration, not a fabricated live map.
        for cx,cy in ((153,177),(201,187),(153,211),(201,221)):
            d.rectangle((cx-20,cy,cx+20,350),fill=(18,27,30),outline=(112,145,153),width=1)
            for yy in range(cy+8,350,15):d.arc((cx-20,yy-5,cx+20,yy+7),0,180,fill=(113,145,151),width=1)
            d.ellipse((cx-20,cy-7,cx+20,cy+6),outline=(173,194,198),width=1)
        d.arc((6,246,138,387),0,180,fill=(137,163,168),width=2)
        for off in range(0,55,12):d.line((10+off,393,95+off,362,267,387),fill=(84,115,123),width=1)
    elif kind=='dial':
        im.alpha_composite(glyph('dial',184),(66,174))
    else:
        # Supplementary app destinations use quiet flat header-derived symbols.
        im.alpha_composite(glyph(kind,128),(96,214))
    return im


def card(stem,selected=False):
    im=Image.new('RGBA',(WIDTH,HEIGHT),(8,10,12));d=ImageDraw.Draw(im)
    im.alpha_composite(surface((WIDTH,60),selected))
    im.alpha_composite(glyph(KINDS[stem],31),(14,14))
    title,line1,line2=LABELS[stem]
    if stem=='home_icon_carinfo':line1,line2='차량 정보','현재 차량 상태'
    label(im,title,56,15,27,WIDTH-65)
    body=background((WIDTH-2,HEIGHT-69));im.alpha_composite(body,(1,69))
    im.alpha_composite(content(stem),(1,69))
    label(im,line1,18,90,24,WIDTH-36);label(im,line2,18,125,21,WIDTH-36)
    d.rectangle((0,68,WIDTH-1,HEIGHT-1),outline=(66,77,80))
    return im


def apply(tree):
    ui=tree/'ui'
    for stem in LABELS:
        for state in ('n','s'):card(stem,state=='s').save(ui/'HomePage'/f'{stem}_{state}.png')
    background().save(ui/'id6/background.png')
    Image.new('RGBA',(1920,720),(8,10,12)).save(ui/'id6/v5-subpage.png')
    # Remove visible power decoration. The corner gesture remains, but is invisible.
    background().save(ui/'id6/home-power.png')
    doc=ftu.decode(ui/'main.ftu')
    for n in walk(doc.data):
        if n.get('caption')=='HomeBgWindow':n['backgroundPic']='/id6/background.png'
    (ui/'main.ftu').write_bytes(ftu.encode(doc))
    # Stock BT pages use isolated original images and are intentionally not restyled.
    titles={'settings':'설정','eq':'사운드 설정','music':'미디어 / 음악','video':'미디어 / 동영상',
            'factory':'시스템 구성','bg':'화면 스타일','wifisetting':'Wi-Fi 설정','linkhelp':'스마트폰 연결'}
    for p in ui.glob('*.ftu'):
        stem=p.stem.split('_')[0]
        if stem not in titles:continue
        doc=ftu.decode(p)
        for n in walk(doc.data):
            if n.get('caption','').endswith('BgWindow'):
                n['backgroundPic']='id6/v5-subpage.png'
            if n.get('caption')=='headWindow':
                w,h=n['position']['width'],n['position']['height'];im=Image.new('RGBA',(w,h),(8,10,12))
                label(im,titles[stem],round(190*w/1920),round(30*h/100),max(18,round(32*w/1920)),w//2)
                ImageDraw.Draw(im).line((30,h-1,w-30,h-1),fill=(91,99,102))
                path=f'id6/v5-header-{stem}-{w}.png';im.save(ui/path);n['backgroundPic']=path
        p.write_bytes(ftu.encode(doc))
    # Filled home silhouette from the OEM title-bar reference (not a power key).
    for state in ('n','f'):
        target=ui/'status'/f'home_home_{state}.png'
        if target.exists():
            w,h=Image.open(target).size;im=Image.new('RGBA',(w,h));d=ImageDraw.Draw(im)
            cx,cy=w//2,h//2
            d.polygon([(cx-21,cy-1),(cx,cy-21),(cx+21,cy-1),(cx+16,cy-1),
                       (cx+16,cy+21),(cx+5,cy+21),(cx+5,cy+6),(cx-5,cy+6),
                       (cx-5,cy+21),(cx-16,cy+21),(cx-16,cy-1)],fill=(231,236,238))
            im.save(target)
    # Media content is flat and informational; remove the old 3D music-block art.
    player=Image.new('RGBA',(1920,720),(8,10,12));d=ImageDraw.Draw(player)
    label(player,'재생 중',85,164,30,1000)
    d.line((82,211,1080,211),fill=(78,84,87))
    d.line((1160,150,1160,512),fill=(47,52,55))
    player.save(ui/'id6/music-player.png')
    cover=Image.new('RGBA',(350,350),(8,10,12));d=ImageDraw.Draw(cover)
    for y in range(350):
        v=int(10+23*math.exp(-((y-260)/100)**2));d.line((0,y,350,y),fill=(v,v+5,v+7))
    d.rectangle((1,1,348,348),outline=(113,127,133),width=2)
    cover.alpha_composite(glyph('music',230),(60,60))
    cover.save(ui/'MusicPlayer/music_defaultcover.png')
    doc=ftu.decode(ui/'music.ftu')
    for n in walk(doc.data):
        if n.get('caption')=='picTextView':n['position']=dict(left=1300,top=155,width=350,height=350)
    (ui/'music.ftu').write_bytes(ftu.encode(doc))
    p=ui/'MusicPlayer/music_base_bg.png'
    if p.exists():Image.new('RGBA',Image.open(p).size,(8,10,12)).save(p)
    # OEM reference uses rectangular red bands, not aftermarket slanted boxes.
    for name in ('set_btn_n','set_btn_f','set_btn_s','set_first_menu_select','set_second_menu_select_f'):
        p=ui/'setting'/f'{name}.png'
        if not p.exists():continue
        w,h=Image.open(p).size
        im=Image.new('RGBA',(w,h),(8,10,12,255))
        if name!='set_btn_n':
            im.alpha_composite(surface((w,h),True))
        im.save(p)
    # Consistent new small symbols in the native settings list.
    for name,kind in [('light','display'),('audio','speaker'),('language','globe'),('date','dial'),('back','car'),('system','sliders')]:
        for state in ('n','f','s'):
            p=ui/'setting'/f'set_{name}_{state}.png'
            if p.exists():
                size=Image.open(p).size;glyph(kind,max(size)).resize(size,Image.Resampling.LANCZOS).save(p)
    for stem in ('settings','eq'):
        p=ui/(stem+'.ftu');doc=ftu.decode(p)
        for n in walk(doc.data):
            cap=n.get('caption','')
            if cap in ('soundWnd','lightWnd','Audio1Window'):
                w,h=n['position']['width'],n['position']['height'];im=Image.new('RGBA',(w,h),(8,10,12))
                d=ImageDraw.Draw(im)
                # Open black list surface rather than boxed cards and separators.
                rel=f'id6/v5-{cap}.png';im.save(ui/rel);n['backgroundPic']=rel
            if cap.endswith(('RadioButtonN','RadioButtonF')) and 'position' in n:
                # No persistent gray rectangular row boxes. Focus is a thin red edge.
                w,h=n['position']['width'],n['position']['height'];im=Image.new('RGBA',(w,h))
                if cap.endswith('F'):
                    d=ImageDraw.Draw(im);d.line((0,h-2,w-1,h-2),fill=(241,47,24),width=2)
                    d.line((1,2,1,h-2),fill=(251,134,66),width=2)
                rel=f'id6/v5-focus-{w}-{h}-{cap[-1]}.png';im.save(ui/rel)
                n['picTab']={k:rel for k in n.get('picTab',{})}
            if 'text' in n and str(n['text']).startswith('@'):
                n['fontSize']=30;n['alignment']=36
            if 'progressPic' in n and 'thumb' in n:
                w,h=n['position']['width'],n['position']['height']
                rail=Image.new('RGBA',(w,h));d=ImageDraw.Draw(rail)
                for x in range(2,w-2,16):d.line((x,h//2-5,x,h//2+5),fill=(122,135,140),width=2)
                rel=f'id6/v5-rail-{w}-{h}.png';rail.save(ui/rel)
                assert isinstance(n['progressPic'],str), 'Unexpected slider resource schema'
                n['progressPic']=rel
                n['backgroundPic']=rel
                tw,th=n['thumb']['size']['width'],n['thumb']['size']['height']
                thumb=Image.new('RGBA',(tw,th));td=ImageDraw.Draw(thumb)
                td.rectangle((tw//2-4,7,tw//2+4,th-7),fill=(225,229,230),outline=(255,255,255))
                tr=f'id6/v5-thumb-{tw}-{th}.png';thumb.save(ui/tr);n['thumb']['normalPic']=tr
        p.write_bytes(ftu.encode(doc))
