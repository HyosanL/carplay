"""Local BMW ID6 resource adaptation. Not the BMW HMI engine or an exact scene port.

Only presentation keys change. Original BIN/PNG bytes remain immutable. Every
used PNG is checked against the direct SWE FIL envelope, not nearest-header
guesswork. Original shaders' RGB masks are deliberately not used as RGB art.
"""
import hashlib
import json
import mmap
import re
import struct
from pathlib import Path
from PIL import Image, ImageDraw, ImageOps
from zkfw import ftu
from mods.id6_theme import walk
from mods.id6_v4 import LABELS, label
from mods.id6_r15_home import WIDTH
from mods.id6_open_surfaces import MODALS

BMW='bmw/id6l/'
COMMON='common/'
PRESENTATION={'backgroundPic','backgroundColor','picTab','colorTab','fontSize',
              'textColor','borderColor','progressPic','normalPic','pressedPic'}
TITLES={'settings':'설정','eq':'사운드','factory':'시스템 설정','bg':'화면 스타일',
        'linkhelp':'스마트폰 연결','wifisetting':'Wi-Fi','music':'미디어 / 음악',
        'video':'미디어 / 동영상','btsetting':'커뮤니케이션','btMusic':'블루투스 오디오',
        'btDial':'전화','btContacts':'연락처','btRecords':'통화 기록',
        'btOutgoing':'전화','calling':'전화','btTransmitWindow':'연결',
        'dash':'스포츠 디스플레이','car':'내 차량','airControl':'공조',
        'PhotoAlbum':'사진','backcarwindow':'후방 카메라','doorDisplay':'차량 상태',
        'linkDisplayAdjust':'화면 조정','lylinkview':'스마트폰 연결',
        'navibar':'내비게이션','statusbar':'상태'}


def semantics(value):
    if isinstance(value,dict):
        return {k:semantics(v) for k,v in value.items() if k not in PRESENTATION}
    if isinstance(value,list):return [semantics(v) for v in value]
    return value


class Originals:
    def __init__(self,root):
        self.root=Path(root);self.records=[];self.used={};self.maps={}
        for number in ('2719','2720'):
            report=json.loads((self.root/number/'inspection.json').read_text())
            source=Path(report['input'])
            stream=source.open('rb')
            self.maps[number]=(stream,mmap.mmap(stream.fileno(),0,access=mmap.ACCESS_READ))
            for r in report['resources']:
                h=r['preceding_header']
                match=re.fullmatch(r'TargetPath=([^;]+);Name=([^;]+);Tag=FIL;CPU=Omap;',h)
                if match:
                    path=match[1].split('/data/ro/',1)[-1]+match[2]
                    self.records.append(dict(r,number=number,path=path,header=h))

    def close(self):
        for stream,data in self.maps.values():data.close();stream.close()

    def get(self,suffix,prefix=BMW):
        entries=[r for r in self.records if r['path'].startswith(prefix) and r['path'].endswith(suffix)]
        if not entries:raise FileNotFoundError(prefix+'*'+suffix)
        if len({r['sha256'] for r in entries})!=1:
            raise ValueError('Ambiguous original; use a longer path: '+suffix)
        r=entries[0];data=self.maps[r['number']][1]
        start=r['offset'];header=r['header'].encode('ascii')
        # Direct file envelope: header, 04, u16 file index, u32 size, 01 00.
        # The file index differs between records; it is NOT a fixed magic.
        envelope=data[start-9:start]
        if (data[start-9-len(header):start-9]!=header or envelope[:1]!=b'\x04'
                or envelope[3:7]!=struct.pack('<I',r['size']) or envelope[7:]!=b'\x01\x00'):
            raise ValueError('Not a direct FIL-owned PNG: '+r['path'])
        raw=(self.root/r['number']/r['file']).read_bytes()
        if raw!=data[start:start+r['size']] or hashlib.sha256(raw).hexdigest()!=r['sha256']:
            raise ValueError('Original hash/content mismatch')
        with Image.open(self.root/r['number']/r['file']) as test:test.verify()
        self.used[r['path']]=r
        return Image.open(self.root/r['number']/r['file']).convert('RGBA')


def surface(size,home=False,*,horizon=None,horizon_line=True):
    """Adapted geometry; OEM shader masks need a different renderer, not pasting."""
    w,h=size;im=Image.new('RGBA',size);d=ImageDraw.Draw(im)
    for x in range(w):
        a=max(0,1-x/(w*.72))
        c=tuple(round(lo+(hi-lo)*a) for lo,hi in zip((8,12,16),(42,49,55)))
        d.line((x,0,x,h),fill=c)
    if home:
        horizon=h*.57 if horizon is None else horizon
        for y in range(h):
            glow=max(0,1-abs(y-horizon)/(720*.19))*10
            d.line((0,y,w,y),fill=tuple(round(v+glow) for v in (9,14,17)))
        if horizon_line:d.line((0,round(horizon),w,round(horizon)),fill=(69,83,87))
    return im


def row(size,selected=False):
    w,h=size;im=Image.new('RGBA',size);d=ImageDraw.Draw(im)
    if selected:
        for y in range(h):
            t=y/max(1,h-1)
            c=(round(64+117*t),round(11+11*t),round(15+7*t))
            d.line((0,y,w,y),fill=c)
        d.rectangle((0,0,w-1,h-1),outline=(225,74,63))
        d.line((1,1,1,h-2),fill=(255,194,112),width=2)
        d.line((2,1,w-3,1),fill=(184,109,93))
    return im


def contained(im,size):
    """Never enlarge OEM bitmaps or distort their aspect ratio."""
    result=Image.new('RGBA',size)
    copy=im.copy();copy.thumbnail(size,Image.Resampling.LANCZOS)
    result.alpha_composite(copy,((size[0]-copy.width)//2,(size[1]-copy.height)//2))
    return result


GLYPHS={
    'vehicle':'assetDB/Domains/Main/FBM/FBM_my_vehicle/my_vehicle.png',
    'phone':'assetDB/communication/phone/icon_com_phone_call/anruf_ausloesen.png',
    'dial':'assetDB/communication/phone/icon_com_phone_numpad/anruf_nummernpad.png',
    'contacts':'assetDB/Domains/Communication/Contacts/ContactBook/icon_kontakte.png',
    'clock':'assetDB/Domains/MyVehicle/clock/uhr.png',
    'settings':'assetDB/icon_display_settings/einstellungen.png',
    'display':'assetDB/icon_display_brightness/helligkeit.png',
    'nav':'assetDB/common/icon_common_flag/icon_common_flag.png',
    'music':'assetDB/media/icon_global_ent_info_song/icon_media_radio_song.png',
    'video':'assetDB/Domains/Entertainment/USB_Player_USB1_Customer_Access/Video/videos_.png',
    'sound':'assetDB/Domains/MyVehicle/Speaker_New/lautstaerke.png',
    'sports':'assetDB/Domains/MyVehicle/DrivingExcitement_InstrumentsOfSport/icon_instrumentsofsport/motordynamic.png',
    'play':'assetDB/common/icon_common_media/icon_common_media_play.png',
    'pause':'assetDB/common/icon_common_media/icon_common_media_pause.png',
    'prev':'assetDB/Domains/Entertainment/USB_Player_USB1_Customer_Access/previous/zum_anfang_springen.png',
    'next':'assetDB/Domains/Entertainment/USB_Player_USB1_Customer_Access/next/zum_schluss_springen.png',
}
HEADER_GLYPH={'home_icon_carinfo':'vehicle','home_icon_zlink':'nav',
    'home_icon_carlife':'phone','home_icon_dashboard':'sports','carlife':'music',
    'home_sound':'sound','home_bg':'display','home_icon_dvr':'settings',
    'home_icon_bluetooth':'phone','home_icon_miracast':'video','home_icon_airplay':'video',
    'home_icon_androidauto':'nav','home_icon_wiredcarplay':'nav',
    'za_home_icon_music':'music','home_icon_hidvideo':'video'}
BT_GLYPH={'DialRadioButton':'dial','BookRadioButton':'contacts',
          'RecordRadioButton':'clock','BtSettingRadioButton':'settings'}
GENERATED={'home_icon_androidauto':'android-auto.png','home_icon_airplay':'airplay.png'}


HOME_ART={
    'home_icon_carinfo':('Main/Heroes/hero_myvehicle_F20/id6hero_f20.png',BMW),
    'home_icon_zlink':('content_preview/navi/cp_nav_3d_buildings/cp_nav_3d_buildings.png',BMW),
    'home_icon_carlife':('content_preview/cp_phone_w_g/cp_phone.png',BMW),
    'home_icon_dashboard':('content_preview/cp_beladezustand_us_canada/cp_beladungszustand_kmh_plus.png',BMW),
    'carlife':('DefaultCover_Musicalnote/320x320_musicalnote.png',COMMON),
    'home_sound':('content_preview/cp_kopfhoerer/cp_kopfhoerer.png',BMW),
    'home_bg':('content_preview/cp_touchcommand/cp_touch_command.png',BMW),
    'home_icon_dvr':('content_preview/cp_settings/cp_settings.png',BMW),
    'home_icon_androidauto':('content_preview/cp_browser_app/cp_smartphone.png',BMW),
    'home_icon_wiredcarplay':('content_preview/cp_carplay/cp_carplay.png',BMW),
    'home_icon_hicar':('widgetasset/homebutton/home_icon.png',BMW),
    'home_icon_bluetooth':('content_preview/cp_bluetooth/cp_bluetooth.png',BMW),
    'home_icon_miracast':('content_preview/cp_wms/cp_wms.png',BMW),
    'home_icon_airplay':('content_preview/cp_browser_app/cp_smartphone.png',BMW),
    'za_home_icon_music':('DefaultCover_Musicalnote/320x320_musicalnote.png',COMMON),
    'home_icon_hidvideo':('content_preview/cp_video/cp_video.png',BMW),
}


def apply(tree,originals,generated=None,*,card_width=WIDTH,card_top=130):
    WIDTH=card_width
    ui=tree/'ui';o=Originals(originals);changes=[];retained=set()
    cache={};generated_used=[]
    def save(im,kind):
        # Same resulting bitmap reused across all layout resolutions/states.
        digest=hashlib.sha256(im.tobytes()+str(im.size).encode()).hexdigest()[:24]
        rel=f'id6/psdz/{kind}-{digest}.png'
        if rel not in cache:
            path=ui/rel;path.parent.mkdir(parents=True,exist_ok=True)
            im.save(path,optimize=True);cache[rel]=True
        return rel
    try:
        glyphs={k:o.get(v,COMMON) for k,v in GLYPHS.items()}
        # All main/submenu cards now use local OEM PNGs, no atlas/community fallback.
        for stem,(suffix,prefix) in HOME_ART.items():
            if stem in GENERATED and generated is not None:
                path=Path(generated)/GENERATED[stem]
                visual=Image.open(path).convert('RGBA')
                if visual.getextrema()[3][0]!=0:raise ValueError('Generated art requires real transparency')
                generated_used.append(dict(menu=stem,file=path.name,sha256=hashlib.sha256(path.read_bytes()).hexdigest(),
                                           origin='generated using imagegen; NOT BMW original'))
            else:visual=o.get(suffix,prefix)
            title,line1,line2=LABELS[stem]
            if stem=='home_icon_carinfo':line1,line2='차량 정보','차량 상태 보기'
            if stem=='home_icon_dashboard':title,line1,line2='스포츠 디스플레이','속도 / 엔진 회전수','주행 정보'
            for state in ('n','s'):
                im=surface((WIDTH,470),home=True,horizon=720*.57-card_top)
                d=ImageDraw.Draw(im)
                d.rectangle((0,0,WIDTH-1,61),fill=(37,42,45),outline=(93,98,99))
                if state=='s':im.alpha_composite(row((WIDTH,62),True))
                # Keep the exact image orientation, native alpha, highlights/floor.
                art=contained(visual,(WIDTH-24,285))
                im.alpha_composite(art,(12,174))
                d.line((0,69,WIDTH,69),fill=(125,130,131))
                d.rectangle((0,70,WIDTH-1,469),outline=(93,98,99))
                if stem in HEADER_GLYPH:
                    im.alpha_composite(contained(glyphs[HEADER_GLYPH[stem]],(32,32)),(14,15))
                    label(im,title,56,17,26,WIDTH-68)
                else:label(im,title,18,17,27,WIDTH-36)
                label(im,line1,18,91,25,WIDTH-36)
                label(im,line2,18,129,21,WIDTH-36)
                im.save(ui/'HomePage'/f'{stem}_{state}.png',optimize=True)
        # Main background path is also used by the static renderer.
        surface((1920,720),home=True).save(ui/'id6/background.png',optimize=True)
        focus=Image.new('RGBA',(WIDTH,470));fd=ImageDraw.Draw(focus)
        fd.rectangle((0,0,WIDTH-1,61),outline=(238,71,44),width=2)
        fd.line((1,1,1,60),fill=(255,199,112),width=2)
        focus.save(ui/'HomePage/home_right_biao.png',optimize=True)
        home=o.get('widgetasset/homebutton/home_icon.png')
        checkbox=[o.get('widgetasset/checkbox/resources/'+name) for name in
                  ('checkbox_no_fa.png','checkbox_yes_fa.png','checkbox_yes_fi.png')]
        slider=o.get('widgetasset/sliders/slider21/resources/slider_sound_fa_cursor.png')
        note=o.get('DefaultCover_Musicalnote/320x320_musicalnote.png',COMMON)
        for rel in ('MusicPlayer/music_defaultcover.png','bt/bt_music_cover.png'):
            if (ui/rel).exists():note.save(ui/rel,optimize=True)
        # Paths also written by runtime callbacks, not only FTU static state.
        for folder in ('MusicPlayer','media','bt-stock/MusicPlayer'):
            for file in (ui/folder).glob('*.png'):
                name=file.name
                kind=next((k for token,k in [('previous','prev'),('next','next'),('pause','pause'),('play','play')]
                           if '_btn_'+token+'_' in name),None)
                if kind:
                    size=Image.open(file).size;plate=row(size,name.endswith('_f.png'))
                    plate.alpha_composite(contained(glyphs[kind],size))
                    plate.save(file,optimize=True)
        # Keep the vendor's dynamic settings-icon paths, replace their art only.
        for token,kind in [('light','display'),('audio','sound'),('date','clock'),('system','settings')]:
            for file in (ui/'setting').glob(f'set_{token}_*.png'):
                contained(glyphs[kind],Image.open(file).size).save(file,optimize=True)
        for path in sorted(ui.glob('*.ftu')):
            doc=ftu.decode(path);before=semantics(doc.data)
            page=path.stem.split('_')[0];pos=doc.data['position'];size=pos['width'],pos['height']
            # Camera, vehicle overlays and projection windows must retain alpha.
            overlay=page in {'airControl','backcarwindow','doorDisplay','lylinkview','navibar','statusbar'}
            if not overlay and page!='dash':
                doc.data['backgroundPic']=save(surface(size,home=page=='main'),'surface')
                doc.data['backgroundColor']=0x080c10
            count=0
            for n in walk(doc.data):
                if n is doc.data:continue
                cap=n.get('caption','');p=n.get('position',{});w,h=p.get('width',0),p.get('height',0)
                if not w or not h:continue
                if cap=='HomeBgWindow':
                    n['backgroundPic']=save(surface((w,h),home=True),'surface')
                    n['backgroundColor']=-1;count+=1
                elif cap=='headWindow':
                    head=surface((w,h));d=ImageDraw.Draw(head)
                    d.line((round(w*.08),h-1,w-25,h-1),fill=(99,113,121))
                    title=TITLES.get(page,page)
                    label(head,title,round(w*.10),round(h*.27),max(16,round(w/60)),round(w*.49))
                    n['backgroundPic']=save(head,'header');n['backgroundColor']=-1;count+=1
                elif cap in MODALS or n.get('modal'):
                    panel=surface((w,h));ImageDraw.Draw(panel).rectangle((0,0,w-1,h-1),outline=(91,102,110))
                    n['backgroundPic']=save(panel,'modal');n['backgroundColor']=-1;count+=1
                elif 110000<=n.get('id',0)<120000 and not overlay and page!='dash':
                    n['backgroundPic']='';n['backgroundColor']=-1;count+=1
                # Keep error/disabled colours and -1 inherited-colour sentinel.
                pics=n.get('picTab',{})
                text=str(n.get('text',''))
                if 'SeekBar' in cap and page not in {'dash','video','music'}:
                    rail=Image.new('RGBA',(w,h));rd=ImageDraw.Draw(rail)
                    rd.line((0,h//2,w-1,h//2),fill=(130,140,144),width=2)
                    for x in range(0,w,max(8,round(w/24))):rd.line((x,h//2-5,x,h//2+5),fill=(117,130,137))
                    n['backgroundPic']=save(rail,'slider-rail')
                    if n.get('progressPic'):n['progressPic']=save(rail,'slider-rail')
                    thumb=n.get('thumb',{});ts=thumb.get('size',{})
                    if thumb.get('normalPic') and ts.get('width') and ts.get('height'):
                        thumb['normalPic']=save(contained(slider,(ts['width'],ts['height'])),'slider-thumb')
                    count+=1
                if pics and ('HomeButton' in cap or cap=='homeButton'):
                    for key,val in pics.items():
                        if val:pics[key]=save(contained(home,(w,h)),'home')
                    count+=1
                elif pics and all(not val or val in {'setting/off.png','setting/on.png'} for val in pics.values()):
                    ip=n.get('iconPosition',p);isz=(ip.get('width',w),ip.get('height',h))
                    for key,val in pics.items():
                        if val:pics[key]=save(contained(checkbox[1 if val.endswith('/on.png') else 0],isz),'check')
                    count+=1
                elif pics and 'CheckBox' in cap:
                    for key,val in pics.items():
                        if val:pics[key]=save(contained(checkbox[0 if key=='pic0' else 1],(w,h)),'check')
                    count+=1
                elif pics and text and ('Button' in cap or cap in {'item','settingTextSub'}):
                    # Only full-size text-row plates; never delete an inline icon.
                    ip=n.get('iconPosition',p)
                    if ip.get('width',w)>=w*.8 and ip.get('height',h)>=h*.6:
                        for key,val in pics.items():
                            if val:
                                plate=row((ip.get('width',w),ip.get('height',h)),key!='pic0')
                                if cap in BT_GLYPH:
                                    g=contained(glyphs[BT_GLYPH[cap]],(42,42))
                                    plate.alpha_composite(g,(22,(plate.height-42)//2))
                                pics[key]=save(plate,'row')
                        count+=1
                elif pics and 'RadioButton' in cap and not text:
                    # Selection frame only, leave checked/index/keyboard behavior intact.
                    if all(not v or v.startswith(('id6/v5-focus','id6/bt-focus','setting/set_first_menu')) for v in pics.values()):
                        for key,val in pics.items():
                            if val:pics[key]=save(row((w,h),True),'focus')
                        count+=1
                for value in pics.values():
                    if value and not value.startswith(('id6/psdz','HomePage/')):retained.add(value)
            assert semantics(doc.data)==before, 'Functional metadata changed: '+path.name
            path.write_bytes(ftu.encode(doc));changes.append(dict(layout=path.name,presentation_nodes=count))
        # Native setting-list population picks these filenames at runtime.
        for rel in ('setting/set_btn_n.png','setting/set_btn_f.png'):
            path=ui/rel
            if path.is_file():row(Image.open(path).size,rel.endswith('_f.png')).save(path,optimize=True)
        exact=[]
        for original,r in o.used.items():
            dest=ui/'id6/psdz-original'/original
            dest.parent.mkdir(parents=True,exist_ok=True)
            dest.write_bytes((o.root/r['number']/r['file']).read_bytes())
            exact.append(dict(path=original,sha256=r['sha256'],width=r['width'],height=r['height'],
                              swfl=r['number'],offset=r['offset'],ownership='verified direct FIL envelope'))
        return dict(source='User supplied PSdZData 4.60.42 / SWFL 007_051_002',
                    original_pngs=exact,layouts=changes,home_art=HOME_ART,generated_art=generated_used,
                    retained_control_resources=sorted(retained),
                    limitations=['BMW HMI/3D shaders not executable in the FlyThings app',
                        'Layouts, row chrome and backgrounds adapted; not pixel-identical BMW scenes',
                        'Navigation uses OEM content-preview PNG, not decoded 3D home skyline',
                        ('Android Auto/AirPlay use generated illustrations, explicitly not OEM' if generated_used
                         else 'Android Auto/AirPlay use generic OEM phone picture; no OEM brand artwork found'),
                        'Existing unmatched control/status/camera/gauge resources retained to preserve states'])
    finally:o.close()
