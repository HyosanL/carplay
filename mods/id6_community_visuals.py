"""Community artwork in reference-led ID6 chrome; no invented home illustrations."""
import math
from pathlib import Path
from PIL import Image, ImageDraw
from zkfw import ftu
from mods.id6_v4 import LABELS, WIDTH, HEIGHT, label, ko_font
from mods.id6_v5_theme import surface
from mods.id6_theme import walk

SOURCE=Path(__file__).resolve().parents[1]/'references/ext_ui/ui/HomePage'


def card(stem,selected=False):
    src=Image.open(SOURCE/f'{stem}_n.png').convert('RGBA')
    assert src.size==(425,620), 'Unrecognized community atlas geometry'
    im=Image.new('RGBA',(WIDTH,HEIGHT),(7,9,10))
    im.alpha_composite(surface((WIDTH,57),selected))
    label(im,LABELS[stem][0],17,15,28,WIDTH-34)
    # Native community tile viewport: exclude its blank title and outer gray frame.
    # No re-drawing, recoloring, keying, or replacement of the artwork.
    art=src.crop((2,114,423,530 if stem=='home_icon_carinfo' else 598))
    art.thumbnail((WIDTH-18,HEIGHT-88),Image.Resampling.LANCZOS)
    im.alpha_composite(art,((WIDTH-art.width)//2,70+(HEIGHT-88-art.height)//2))
    ImageDraw.Draw(im).rectangle((0,66,WIDTH-1,HEIGHT-1),outline=(77,84,87),width=1)
    return im


def backdrop(size=(1920,720),sub=False,rail=False):
    w,h=size;im=Image.new('RGBA',size);d=ImageDraw.Draw(im)
    for x in range(w):
        glow=math.exp(-((x/w-.12)/.22)**2) if sub else .12
        d.line((x,0,x,h),fill=(int(7+13*glow),int(10+17*glow),int(13+19*glow)))
    if sub and rail:
        for x in range(48,102):
            v=int(18+70*math.exp(-((x-92)/6)**2));d.line((x,110,x,h-28),fill=(v,int(v*1.08),int(v*1.13)))
        d.line((110,96,110,h-20),fill=(82,91,98))
        d.line((48,h-103,101,h-103),fill=(66,92,102))
    elif not sub:
        for y in range(int(h*.53),h):
            v=int(30*math.exp(-((y-h*.63)/(h*.085))**2))
            d.line((0,y,w,y),fill=(8+v,11+v,13+v))
        d.line((0,int(h*.63),w,int(h*.63)),fill=(89,100,104))
    return im


def apply(tree):
    ui=tree/'ui'
    bg=backdrop()
    # Reflections are subtle native-resource decoration beneath the first page.
    for index,stem in enumerate(list(LABELS)[:5]):
        tile=card(stem).transpose(Image.Transpose.FLIP_TOP_BOTTOM).crop((0,0,WIDTH,64))
        alpha=Image.new('L',tile.size);d=ImageDraw.Draw(alpha)
        for y in range(64):d.line((0,y,WIDTH,y),fill=int(42*(1-y/64)))
        tile.putalpha(alpha);bg.alpha_composite(tile,(68+366*index,604))
    bg.save(ui/'id6/background.png');bg.save(ui/'id6/home-power.png')
    for stem in LABELS:
        for state in ('n','s'):card(stem,state=='s').save(ui/'HomePage'/f'{stem}_{state}.png')
    for p in ui.glob('*.ftu'):
        base=p.stem.split('_')[0]
        if base not in ('settings','eq','music','video','factory','bg','linkhelp','wifisetting'):continue
        doc=ftu.decode(p);nodes=list(walk(doc.data))
        resolution=doc.data['position'];w,h=resolution['width'],resolution['height']
        rel=f'id6/reference-sub-{w}-{h}.png';backdrop((w,h),True).save(ui/rel)
        for n in nodes:
            cap=n.get('caption','')
            if cap.endswith('BgWindow'):n['backgroundPic']=rel
            if cap in ('lightWnd','soundWnd','Audio1Window'):
                n['backgroundPic']=''
            if cap=='headWindow':
                header=Image.open(ui/n['backgroundPic'].lstrip('/')).convert('RGBA')
                dd=ImageDraw.Draw(header)
                dd.line((round(w*.80),0,round(w*.82),header.height-10,w-32,header.height-10),fill=(122,136,145),width=1)
                header.save(ui/n['backgroundPic'].lstrip('/'))
                # Reparent the actual back button, retaining its id and native callback.
                for key,child in list(n.items()):
                    if not isinstance(child,dict) or not child.get('caption','').endswith('BackButton'):continue
                    x,y,bw,bh=round(w*.058),round(h*.46),round(w*.034),round(h*.13)
                    arrow=Image.new('RGBA',(bw,bh));ad=ImageDraw.Draw(arrow)
                    ad.line([(bw*.70,bh*.16),(bw*.30,bh*.50),(bw*.70,bh*.84)],fill=(244,62,35),width=max(3,round(w/300)),joint='curve')
                    path=f'id6/reference-back-{w}.png';arrow.save(ui/path)
                    child['position']=dict(left=x,top=y,width=bw,height=bh)
                    child['iconPosition']=dict(left=0,top=0,width=bw,height=bh)
                    child['picTab']={k:path for k in child.get('picTab',{})}
                    doc.data[key]=child;del n[key]
        if base=='settings':
            for n in nodes:
                if n.get('caption')=='Menu1Window':
                    n['position']['left']=round(w*.095)
                    # Scale all child hit boxes together; keep row heights and IDs.
                    for c in walk(n):
                        if 'position' in c:
                            q=c['position'];q['width']=round(q['width']*.79)
                            if c is not n:q['left']=round(q['left']*.79)
                        for prop in ('textPosition','iconPosition'):
                            if prop in c:
                                c[prop]['width']=round(c[prop]['width']*.79)
                                c[prop]['left']=round(c[prop]['left']*.79)
        if base=='music' and w==1920:
            for n in nodes:
                if n.get('caption') in ('TextView1','TextView2','TextView3'):
                    n['position']['left']=190
                if n.get('caption') in ('titleTextView','artistTextView','albumTextView'):
                    n['position']['left']=250;n['position']['width']=820
        if base=='eq':
            for n in nodes:
                if n.get('caption','').startswith('AudioButton'):
                    bw,bh=n['position']['width'],n['position']['height']
                    for k in n.get('picTab',{}):
                        selected=k in ('pic1','pic2','pic3')
                        tile=surface((bw,bh),True) if selected else Image.new('RGBA',(bw,bh))
                        path=f'id6/reference-preset-{bw}-{bh}-{int(selected)}.png';tile.save(ui/path)
                        n['picTab'][k]=path
        p.write_bytes(ftu.encode(doc))
    normal=ui/'setting/set_btn_n.png'
    Image.new('RGBA',Image.open(normal).size).save(normal)
    # Community music illustration instead of the stock OTA geometric cover.
    art=Image.open(SOURCE/'carlife_n.png').convert('RGBA').crop((28,170,397,539))
    art.save(ui/'MusicPlayer/music_defaultcover.png')
    # Music's opaque full-window backdrop must retain the same navigation rail.
    player=backdrop(sub=True);d=ImageDraw.Draw(player)
    label(player,'재생 중',190,164,30,900)
    d.line((190,211,1080,211),fill=(78,84,87));d.line((1160,150,1160,512),fill=(47,52,55))
    player.save(ui/'id6/music-player.png')


def sports_preview():
    """Separate proposed screen, NOT a telemetry-backed replacement for dash.ftu."""
    im=backdrop(sub=True);d=ImageDraw.Draw(im)
    label(im,'스포츠 디스플레이',175,35,36,1100)
    d.line((172,91,1780,91),fill=(94,106,116))
    for cx,maximum,unit,name in [(620,480,'hp','출력'),(1360,640,'Nm','토크')]:
        cy=395;r=255
        for radius in range(158,256):
            q=(radius-158)/97
            shade=int(13+45*q*q)
            d.arc((cx-radius,cy-radius,cx+radius,cy+radius),150,390,fill=(shade,int(shade*.35),int(shade*.30)),width=2)
        d.arc((cx-r,cy-r,cx+r,cy+r),150,390,fill=(237,73,60),width=4)
        d.arc((cx-r+10,cy-r+10,cx+r-10,cy+r-10),150,390,fill=(117,49,43),width=2)
        for i in range(41):
            a=math.radians(150+240*i/40);inner=r-(48 if i%10==0 else 78)
            d.line((cx+inner*math.cos(a),cy+inner*math.sin(a),cx+r*math.cos(a),cy+r*math.sin(a)),fill=(229,95,79) if i%10==0 else (110,55,49),width=3 if i%10==0 else 1)
            if i%10==0:
                tx=cx+(r-79)*math.cos(a);ty=cy+(r-79)*math.sin(a)
                text=str(maximum*i//40);font=ko_font(31)
                d.text((tx,ty),text,font=font,fill=(224,233,235),anchor='mm')
        d.text((cx,cy-18),unit,font=ko_font(49),fill=(229,235,236),anchor='mm')
        d.text((cx,cy+57),'—',font=ko_font(40),fill=(175,186,190),anchor='mm')
        d.text((cx,cy+183),name,font=ko_font(32),fill=(224,233,235),anchor='mm')
    label(im,'데이터 미연결 · 마력/토크 수신 경로 확인 필요',575,656,26,1250)
    return im.convert('RGB')
