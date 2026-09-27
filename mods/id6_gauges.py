"""ID6-style speed/RPM dials, using the stock dashboard's live packet path.

No power/torque inference. D0/43/55 carries the stock one-byte km/h field;
D0/43/5C carries the stock big-endian RPM field. Stock numeric updates remain.
Only the old bar-position calls are replaced with needle-background updates.
"""
import math
import struct
from PIL import Image, ImageDraw
from zkfw import ftu
from mods.id6_theme import walk
from mods.id6_v4 import ko_font
from mods.id6_approved import background
from mods.elf32 import Elf
from mods.menu_port import Block, b_word

SPEED_SITES=(0x1d191c,0x1d1cb8)  # shared 1920/1280/1600/2400 and 1024 paths
RPM_SITES=(0x1d1a48,0x1d1aa4)    # shared 1920/2400/1600/1024 and 1280 paths
INIT_SPEED_SITES=(0x1d276c,0x1d2ac4)
INIT_RPM_SITES=(0x1d270c,0x1d295c,0x1d2a14,0x1d2b74)
SECONDARY_READOUTS=('consumptionIconTextView','safetyTextView','pTextView',
                    'tempTextView','consumptionTextView')
GAUGE_Y_OFFSET=28  # 1920x720 design coordinates; numeric readouts stay fixed


def patch(data):
    e=Elf(data); setpos=e.plt_stub('_ZN6ZKBase11setPositionERK14LayoutPosition')
    for site in SPEED_SITES+RPM_SITES+INIT_SPEED_SITES+INIT_RPM_SITES:
        assert e.u32(site)==b_word(14,site,setpos)|0x01000000,hex(site)
    assert e.u32(0x1d158c)==0xe1a02008 # numeric speed: mov r2,r8
    assert e.u32(0x1d23b0)==0xe1a02005 # initial numeric speed: mov r2,r5
    i,p=next((i,p) for i,p in enumerate(e.phdrs()) if p[0]==1 and p[1]+p[4]==len(data))
    assert p[4]==p[5]
    base=p[2]+p[4];b=Block()
    for kind,maximum,step in [('speed',260,2),('rpm',6000,50),('init_speed',260,2),('init_rpm',6000,50)]:
        b.L(kind);b.I('push {r0-r8, lr}');b.I('sub sp, sp, #80')
        b.I({'speed':'ldrb r2, [r5, #12]','rpm':'mov r2, r8',
             'init_speed':'ldr r2, [r4, #0x5ec]','init_rpm':'mov r2, r4'}[kind])
        b.I('mov r4, r0')
        b.I(f'movw r3, #{maximum}');b.I('cmp r2, r3');b.I('movhi r2, r3')
        # Bounded integer division; <=130 iterations, no ABI-specific divide helper.
        b.I('mov r3, #0');b.L(kind+'_divide');b.I(f'cmp r2, #{step}')
        b.I(f'blt #@{kind}_format');b.I(f'sub r2, r2, #{step}')
        b.I('add r3, r3, #1');b.I(f'b #@{kind}_divide')
        b.L(kind+'_format');b.I('mov r2, r3');b.I('mov r0, sp');b.G(1,kind.removeprefix('init_')+'_path')
        b.I('bl #@sprintf');b.I('mov r0, r4');b.I('mov r1, sp');b.I('bl #@setpic')
        b.I('add sp, sp, #80');b.I('pop {r0-r8, pc}')
    ext={'sprintf':e.plt_stub('sprintf'),'setpic':e.plt_stub('_ZN6ZKBase16setBackgroundPicEPKc')}
    strings={k+'_path':f'/id6/gauges/{k}-%03d.png\0'.encode() for k in ('speed','rpm')}
    probe,_=b.build(base,{**ext,**{k:base for k in strings}});tail=bytearray()
    for k,v in strings.items():ext[k]=base+len(probe)+len(tail);tail.extend(v)
    blob,labels=b.build(base,ext);blob+=tail;blob+=bytes(-len(blob)%4)
    out=bytearray(data+blob)
    for kind,sites in [('speed',SPEED_SITES),('rpm',RPM_SITES),('init_speed',INIT_SPEED_SITES),('init_rpm',INIT_RPM_SITES)]:
        for site in sites:struct.pack_into('<I',out,site,b_word(14,site,labels[kind])|0x01000000)
    # Keep the new km/h label honest even when another page uses imperial units.
    struct.pack_into('<I',out,0x1d158c,0xe5d5200c) # ldrb r2,[r5,#12]
    struct.pack_into('<I',out,0x1d23b0,0xe59425ec) # ldr r2,[r4,#0x5ec]
    phoff=struct.unpack_from('<I',out,0x1c)[0];ent=struct.unpack_from('<H',out,0x2a)[0]
    struct.pack_into('<II',out,phoff+i*ent+16,p[4]+len(blob),p[5]+len(blob))
    return bytes(out),labels


def dial_background():
    im=background();d=ImageDraw.Draw(im)
    d.text((178,32),'스포츠 디스플레이',font=ko_font(34),fill='#e8e9eb')
    d.line((178,90,1790,90),fill='#62676b')
    for cx,maximum,step,unit in [(565,260,20,'km/h'),(1355,6,1,'×1000 rpm')]:
        cy=375+GAUGE_Y_OFFSET;r=248
        for radius in range(172,249):
            v=int(16+48*((radius-172)/76)**2)
            d.arc((cx-radius,cy-radius,cx+radius,cy+radius),150,390,fill=(v,v//3,v//4),width=2)
        for rr,col in [(248,'#e74c41'),(241,'#8e3931')]:
            d.arc((cx-rr,cy-rr,cx+rr,cy+rr),150,390,fill=col,width=3)
        subdivisions=maximum//step*5
        for j in range(subdivisions+1):
            a=math.radians(150+240*j/subdivisions);major=j%5==0
            r0=220 if major else 234
            d.line((cx+r0*math.cos(a),cy+r0*math.sin(a),cx+r*math.cos(a),cy+r*math.sin(a)),fill='#ed796d' if major else '#965046',width=3 if major else 1)
            if major:d.text((cx+192*math.cos(a),cy+192*math.sin(a)),str(j//5*step),font=ko_font(24),anchor='mm',fill='#e7e9ec')
        d.text((cx,440),unit,font=ko_font(29),anchor='mm',fill='#e0e3e6')
    return im


def needle(index,maximum):
    im=Image.new('RGBA',(520,520));d=ImageDraw.Draw(im)
    a=math.radians(150+240*index/maximum);cx=cy=260
    # Short pointer stays in the outer annulus, leaving native numeric text clear.
    p=lambda r,da=0:(cx+r*math.cos(a+da),cy+r*math.sin(a+da))
    d.polygon([p(166,-.025),p(249),p(166,.025)],fill='#ffbca2')
    d.line([p(171),p(246)],fill='#ff4735',width=3)
    return im


def apply(tree):
    ui=tree/'ui';folder=ui/'id6/gauges';folder.mkdir(parents=True,exist_ok=True)
    backdrop=dial_background();backdrop.save(folder/'background.png')
    # Stock initialization selects a language-specific dashboard background.
    # Theme those targets too, so opening/resuming cannot restore the old dials.
    for path in (ui/'dash').glob('dash_bg*.png'):
        size=Image.open(path).size;backdrop.resize(size,Image.Resampling.LANCZOS).save(path)
    for kind,count in [('speed',130),('rpm',120)]:
        for i in range(count+1):needle(i,count).save(folder/f'{kind}-{i:03d}.png',optimize=True)
    for path in ui.glob('dash*.ftu'):
        doc=ftu.decode(path);w=doc.data['position']['width'];h=doc.data['position']['height']
        sx=w/1920;sy=h/720
        def position(x,y,ww,hh):return dict(left=round(x*sx),top=round(y*sy),width=round(ww*sx),height=round(hh*sy))
        nodes={n.get('caption'):n for n in walk(doc.data) if n.get('caption')}
        bg=nodes['HomeBgWindow'];bg['position']=position(0,0,1920,720);bg['backgroundPic']='/id6/gauges/background.png'
        nodes['headWindow']['backgroundPic']=''
        for cap,x in [('SpeedDisplayTextView',305),('RotateDisplayTextView',1095)]:
            n=nodes[cap];n['position']=position(x,115+GAUGE_Y_OFFSET,520,520);n['text']=''
            n['backgroundPic']='/id6/gauges/'+('speed' if cap.startswith('Speed') else 'rpm')+'-000.png'
        for cap,x in [('speedTextView',435),('rotateTextView',1225)]:
            n=nodes[cap];n['position']=position(x,330,260,85);n['fontSize']=round(66*sy);n['alignment']=37
        for cap in ('speedRemindTextView','rotateRemindTextView','rotateRemindTextView2'):
            nodes[cap]['visible']=False # units drawn in background, never changed to mph
        for cap in SECONDARY_READOUTS:
            # Retain native lookup IDs/callback targets, but never render the old
            # footer. Off-canvas placement also covers a runtime setVisible(true).
            n=nodes[cap];n['visible']=False
            n['position']=position(2000,800,90,45)
        # Background must precede the pointers, not mask the original bar controls.
        roots=[(k,v) for k,v in doc.data.items() if isinstance(v,dict) and v.get('caption')=='HomeBgWindow']
        for k,_ in roots:doc.data.pop(k)
        doc.data=dict(roots+list(doc.data.items()))
        path.write_bytes(ftu.encode(doc))
