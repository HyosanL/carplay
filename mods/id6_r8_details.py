"""Distinct connection symbols, balanced settings, cosmetic-only Bluetooth skin."""
import math
from PIL import Image,ImageDraw
from zkfw import ftu
from mods.id6_v4 import LABELS,label,WIDTH,HEIGHT
from mods.id6_approved import chrome,background
from mods.id6_theme import walk

KINDS={'home_icon_androidauto':'androidauto','home_icon_wiredcarplay':'carplay',
       'home_icon_miracast':'miracast','home_icon_airplay':'airplay','home_icon_hidvideo':'video'}


def symbol(kind,size=220):
    # New code-native monochrome symbols, retaining recognizable service forms.
    im=Image.new('RGBA',(440,440));d=ImageDraw.Draw(im);c=(229,234,237);shade=(116,130,140)
    if kind=='androidauto':
        d.polygon([(220,51),(368,365),(220,285),(72,365)],fill=c)
        d.polygon([(220,147),(290,302),(220,264),(150,302)],fill=(17,22,26))
        d.line((92,378,220,311,348,378),fill=shade,width=14,joint='curve')
    elif kind=='carplay':
        d.arc((63,63,377,377),43,317,fill=c,width=20)
        d.polygon([(195,127),(195,313),(322,220)],fill=c)
    elif kind=='airplay':
        d.line([(143,328),(58,328),(58,78),(382,78),(382,328),(297,328)],fill=c,width=15)
        d.polygon([(220,235),(123,369),(317,369)],fill=c)
    elif kind=='miracast':
        d.line([(65,194),(65,77),(381,77),(381,327),(265,327)],fill=c,width=15)
        for r in (62,120,181):d.arc((59-r,337-r,59+r,337+r),270,360,fill=c,width=14)
        d.ellipse((46,324,74,352),fill=c)
    elif kind=='video':
        d.rounded_rectangle((55,85,385,350),radius=12,outline=c,width=14)
        for x in range(77,380,53):
            d.rectangle((x,103,x+25,128),fill=shade);d.rectangle((x,306,x+25,331),fill=shade)
        d.polygon([(180,153),(180,280),(281,217)],fill=c)
    return im.resize((size,size),Image.Resampling.LANCZOS)


def connection_card(stem,selected=False):
    kind=KINDS[stem];im=background((WIDTH,HEIGHT));d=ImageDraw.Draw(im)
    im.alpha_composite(chrome((WIDTH,62),selected))
    im.alpha_composite(symbol(kind,31),(14,15))
    title,a,b=LABELS[stem];label(im,title,57,17,28,WIDTH-67)
    label(im,a,18,91,25,WIDTH-36);label(im,b,18,129,22,WIDTH-36)
    im.alpha_composite(symbol(kind,210),(55,213))
    d.rectangle((0,69,WIDTH-1,HEIGHT-1),outline=(103,108,110))
    return im


def apply(tree):
    ui=tree/'ui'
    for stem in KINDS:
        for s in ('n','s'):connection_card(stem,s=='s').save(ui/'HomePage'/f'{stem}_{s}.png')
    for p in ui.glob('settings*.ftu'):
        doc=ftu.decode(p);w=doc.data['position']['width'];scale=w/1920
        for n in walk(doc.data):
            cap=n.get('caption','')
            if cap=='Menu1Window':n['position']['left']=round(60*scale)
            elif cap in ('lightWnd','soundWnd','languageWnd','timeDateWnd','backCarWnd','SystemWnd'):
                n['position']['left']-=round(100*scale)
        p.write_bytes(ftu.encode(doc))
    # Start from restored stock BT layouts: only resource/color/font presentation keys change.
    for p in ui.glob('*.ftu'):
        if not p.stem.lower().startswith(('bt','calling')):continue
        doc=ftu.decode(p)
        for n in walk(doc.data):
            cap=n.get('caption','');pos=n.get('position',{});w=pos.get('width',0);h=pos.get('height',0)
            if not w or not h:continue
            if cap.endswith('BgWindow') or cap in ('headWindow','BtMenuWindow'):
                im=Image.new('RGBA',(w,h),(8,10,12))
                if cap=='headWindow':
                    label(im,'블루투스',round(w*.10),round(h*.30),max(18,round(w/60)),round(w*.5))
                    ImageDraw.Draw(im).line((25,h-1,w-25,h-1),fill=(81,91,96))
                path=f'id6/bt-skin-{cap}-{w}-{h}.png';im.save(ui/path);n['backgroundPic']=path
            text=n.get('text','')
            plain=bool(text) and (str(text).startswith('@') or str(text) in tuple('123456789*#')+('0/+',))
            if plain and n.get('picTab') and ('Button' in cap or cap=='item'):
                n['iconPosition']=dict(left=0,top=0,width=w,height=h)
                for k,value in n['picTab'].items():
                    if not value:continue
                    selected=k in ('pic1','pic2','pic3')
                    im=chrome((w,h),True) if selected else Image.new('RGBA',(w,h))
                    path=f'id6/bt-row-{w}-{h}-{int(selected)}.png';im.save(ui/path);n['picTab'][k]=path
            # Focus markers remain transparent in the centre, keeping label/icon visible.
            if 'RadioButton' in cap and not text:
                for k,value in n.get('picTab',{}).items():
                    if not value:continue
                    im=Image.new('RGBA',(w,h));d=ImageDraw.Draw(im)
                    d.rectangle((1,1,w-2,h-2),outline=(231,59,35),width=2)
                    path=f'id6/bt-focus-{w}-{h}.png';im.save(ui/path);n['picTab'][k]=path
        p.write_bytes(ftu.encode(doc))
    # Remove the blue/purple connect plate without altering its native state mapping.
    for p in (ui/'bt').glob('bt_set_*connect*.png'):
        w,h=Image.open(p).size;im=chrome((w,h),p.stem.endswith('_f'));d=ImageDraw.Draw(im)
        cx,cy=w//2,h//2
        d.rounded_rectangle((cx-32,cy-12,cx+6,cy+12),radius=10,outline=(230,235,238),width=3)
        d.rounded_rectangle((cx-6,cy-12,cx+32,cy+12),radius=10,outline=(230,235,238),width=3)
        if 'unconnect' in p.stem:d.line((cx-31,cy-22,cx+31,cy+22),fill=(230,235,238),width=3)
        im.save(p)
    p=ui/'bt/bt_icon.png'
    if p.exists():
        w,h=Image.open(p).size;im=Image.new('RGBA',(w,h));d=ImageDraw.Draw(im)
        points=[(.33,.27),(.69,.66),(.49,.84),(.49,.16),(.69,.34),(.33,.73)]
        d.line([(round(x*w),round(y*h)) for x,y in points],fill=(230,235,238),width=max(3,w//22))
        im.save(p)
