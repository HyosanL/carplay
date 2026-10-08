"""Metallic connection assets and consistent native detail presentation."""
from pathlib import Path
import shutil
import json
from PIL import Image,ImageDraw
from zkfw import ftu
from mods.id6_r8_details import KINDS,symbol
from mods.id6_v4 import LABELS,label,ko_font
from mods.id6_approved import background,chrome
from mods.id6_theme import walk
from mods.id6_details import apply as reflow

ASSETS=Path(__file__).resolve().parent.parent/'assets/id6-r9'


def card(stem,selected=False,*,width=320):
    col=list(KINDS).index(stem)
    src=Image.open(ASSETS/('connections-atlas-clean.png' if col==4 else 'connections-atlas.png')).convert('RGBA')
    # Native card compositor: preserve bitmap proportions in a body viewport.
    x0=round(src.width*col/5);x1=round(src.width*(col+1)/5)
    cropheight=(x1-x0)*400/318;y0=round(src.height*.227)
    body=src.crop((x0,y0,x1,round(y0+cropheight))).resize((width-2,400),Image.Resampling.LANCZOS)
    im=background((width,470));im.alpha_composite(body,(1,70))
    im.alpha_composite(chrome((width,62),selected));im.alpha_composite(symbol(KINDS[stem],29),(16,16))
    title,a,b=LABELS[stem]
    label(im,title,57,17,28,width-67);label(im,a,18,91,25,width-36);label(im,b,18,129,22,width-36)
    ImageDraw.Draw(im).rectangle((0,69,width-1,469),outline=(103,108,110))
    return im


def apply(tree):
    ui=tree/'ui'
    for stem in KINDS:
        for state in ('n','s'):card(stem,state=='s').save(ui/'HomePage'/f'{stem}_{state}.png')
    reflow(tree,only={'btsetting','btMusic'})
    # The reflow writes a historical home decoration resource: restore it immediately.
    shutil.copyfile(ui/'id6/background.png',ui/'id6/home-power.png')
    # Use native translated headings, not duplicated English baked labels.
    plate=Image.new('RGBA',(1420,462));d=ImageDraw.Draw(plate)
    for x in (720,1070):
        plate.alpha_composite(chrome((310,58)),(x,8))
        for y in (148,213,278,343):d.line((x,y,x+309,y),fill=(50,54,55))
    plate.save(ui/'id6/bt-devices.png')
    # Player retains all native metadata, seek and transport widgets.
    player=background();d=ImageDraw.Draw(player)
    label(player,'블루투스 오디오',180,35,34,900)
    d.line((180,91,1790,91),fill=(83,89,92))
    for y in (304,399,491):d.line((80,y,1080,y),fill=(64,68,70))
    player.alpha_composite(chrome((1800,86)),(60,617))
    player.save(ui/'id6/btMusic-player.png')
    for p in ui.glob('*.ftu'):
        stem=p.stem.split('_')[0]
        if stem not in ('settings','wifisetting','btsetting','btMusic','factory','linkhelp','video','music','bg','eq'):continue
        doc=ftu.decode(p)
        if stem=='wifisetting':doc.data['backgroundColor']=0x0b0e10
        for n in walk(doc.data):
            pos=n.get('position',{});w=pos.get('width',0);h=pos.get('height',0);cap=n.get('caption','')
            if not w or not h:continue
            if stem=='linkhelp':
                if n.get('backgroundColor',-1)>=0:n['backgroundColor']=0x101416
                if n.get('text'):
                    n['fontSize']=min(n.get('fontSize',30),30)
                    if 'aa_help_remind' in n['text']:
                        index=int(n['text'].split('remind')[-1]);scale=doc.data['position']['width']/1920
                        n['position'].update(left=round(165*scale),top=round((140+(index-1)*56)*scale),width=round(1560*scale))
                        n['fontSize']=round((31 if index in (1,4,6) else 27)*scale)
            if stem=='wifisetting' or (stem=='settings' and n.get('backgroundColor',-1)>0x606060):
                if n.get('backgroundColor',-1)>=0:
                    n['backgroundColor']=0x4c5357 if h<=2 else 0x191e22
                if 'colorTab' in n:
                    n['colorTab']={k:(0x969ea5 if k=='color4' else 0xe6e9ec) for k in n['colorTab']}
            # Fit Korean button labels into their original touch targets.
            if stem in ('settings','factory') and n.get('text') and 'Button' in cap and w<220:
                n['fontSize']=min(n.get('fontSize',30),max(15,round(w/8)))
            if stem=='btsetting' and cap in ('matchTextView','scanDevTextView'):
                n['fontSize']=25;n['alignment']=37
                n['text']='등록된 기기' if cap=='matchTextView' else '검색된 기기'
                n['visible']=True
            if stem in ('btsetting','btMusic'):
                for state,value in list(n.get('picTab',{}).items()):
                    if value and 'choice' in value.lower():
                        rel=f'id6/bt-choice-{w}-{h}.png';chrome((w,h),True).save(ui/rel)
                        n['picTab'][state]=rel
            if stem=='wifisetting' and cap in ('ButtonConnect','ButtonDisconnect'):
                for state in ('pic0','pic1'):
                    rel=f'id6/wifi-{cap}-{state}-{w}-{h}.png';chrome((w,h),state=='pic1').save(ui/rel)
                    n.setdefault('picTab',{})[state]=rel
        if p.name=='settings.ftu':
            nodes={n.get('caption'):n for n in walk(doc.data) if n.get('caption')}
            buttons=('testButton','mcuUpadate2Button','mcuUpadate3Button','enterFactoryButton',
                     'RebootButton','otaButton','linkAdjustButton','resetFactoryButton')
            confirms=('McuUpdateConfirTextView','Mcu107UpdateConfirTextView','McuCanUpdateConfirTextView','FactoryConfirTextView','RebootConfirTextView')
            for i,cap in enumerate(buttons):
                n=nodes[cap];new=dict(left=40+(i%4)*302,top=350+(i//4)*75,width=276,height=65)
                n['position']=new;n['fontSize']=24;n['alignment']=37
                if 'textPosition' in n:n['textPosition']=dict(left=0,top=0,width=276,height=65)
                if 'iconPosition' in n:n['iconPosition']=dict(left=0,top=0,width=276,height=65)
                if i<len(confirms):nodes[confirms[i]]['position']=dict(new)
        p.write_bytes(ftu.encode(doc))
    translations=tree/'tr/ko_KR.json'
    if translations.exists():
        tr=json.loads(translations.read_text(encoding='utf-8'))
        # Repair vendor Korean Android Auto help against the bundled English keys.
        aa=['Android Auto 무선 연결','1. 안드로이드 휴대폰의 블루투스와 Wi-Fi를 켜세요.',
            '2. 휴대폰에서 BTXXXX에 연결하세요. 기본 PIN: 0000',
            'Android Auto 유선 연결','1. 데이터 전송용 USB 케이블로 전용 USB 포트에 연결하세요.',
            '연결되지 않을 때','1. 휴대폰에서 기존 차량 블루투스 등록을 삭제하세요.',
            '2. 차량 블루투스 설정에서도 등록된 휴대폰을 삭제하세요.',
            '3. 기기와 휴대폰을 재시작한 뒤 다시 연결하세요.']
        tr.update({f'aa_help_remind{i+1}':s for i,s in enumerate(aa)})
        tr['WiFi Settings']='Wi-Fi 설정'
        translations.write_text(json.dumps(tr,ensure_ascii=False,indent=2),encoding='utf-8')
