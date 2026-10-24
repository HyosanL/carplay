"""Build the v5 validation candidate; Linux packaging remains mandatory."""
import argparse
import hashlib
import json
from pathlib import Path
from PIL import Image, ImageDraw, ImageOps
from mods.id6_v4 import (build_tree, OTA_TREE, OTA_IMG, patch, art, details,
    restore_bluetooth, home_layout, patch_grid, enable_rx_log, optimize_tree, ko_font)
from mods.diagnostics_v5 import commands
from mods.runtime_v5 import apply as runtime
from mods.id6_v5_theme import apply as theme
from mods.id6_stock_icons import restore as stock_icons
from mods.id6_community_visuals import apply as community_visuals, sports_preview
from mods.id6_home_restore import restore_home,hide_back_buttons
from mods.id6_r8_details import apply as details_r8
from mods.id6_r9_finish import apply as details_r9
from mods.id6_gauges import apply as gauges,patch as gauge_patch
from mods.id6_open_surfaces import apply as open_surfaces
from sim.id6_approved_render import home
from sim.id6_render import native


def previews(tree,out):
    out.mkdir(parents=True,exist_ok=True)
    pages=[('01-home',home(tree)),('02-home-page2',home(tree,page=1)),
           ('03-navigation',home(tree,30003)),('04-connections',home(tree,30002)),
           ('05-media',home(tree,30004))]
    labels=['디스플레이','사운드','언어','날짜 및 시간','후방 카메라','시스템']
    for i,panel in enumerate(('lightWnd','soundWnd','languageWnd','timeDateWnd','backCarWnd','SystemWnd')):
        fixtures={'SettingListView':(labels,i)}
        if panel=='languageWnd':fixtures['LanguageListView2']=(['한국어','English','Deutsch'],0)
        if panel=='timeDateWnd':
            for cap,values in [('yearListView',['2025','2026','2027']),('monthListView',['08','09','10']),
                               ('dayListView',['27','28','29']),('hourListView',['11','12','13']),('minListView',['29','30','31'])]:
                fixtures[cap]=(values,1)
        pages.append((f'{6+i:02d}-settings-{i}',native(tree,'settings',panel,
            list_fixtures=fixtures,language='ko_KR',font_fn=ko_font)))
    for name,layout,panel in [('12-sound','eq','Audio1Window'),('13-player','music','MusicWindow'),
        ('14-bluetooth-themed','btsetting','btSettingWindow'),('15-bluetooth-player-themed','btMusic','BtMusicWindow'),
        ('16-system-config','factory','FactoryWindow'),('17-wallpaper','bg',None),
        ('18-wifi','wifisetting',None),('19-link-help','linkhelp','aaWindow'),('20-video','video',None)]:
        fixture=None
        if layout=='btsetting':fixture={'matchedListView':(['예시 휴대폰'],0),'btListView':(['예시 기기'],0)}
        if layout=='wifisetting':fixture={'ListViewWifiInfo':([{'LISTSUBITEM_NAME':'예시 Wi-Fi','LISTSUBITEM_SUB':'WPA2'}],0)}
        pages.append((name,native(tree,layout,panel,list_fixtures=fixture,language='ko_KR',font_fn=ko_font)))
    for name,layout,panel in [('22-bluetooth-dial','btsetting','DialWindow'),
        ('23-bluetooth-contacts','btsetting','BtContactWindow'),('24-bluetooth-history','btsetting','BtRecardWindow'),
        ('25-calling','calling',None)]:
        if (tree/'ui'/f'{layout}.ftu').exists():
            fixture={'ContactListView':([{'text':'000-0000-0000','ContactNameSubItem':'예시 연락처'}],0)} if panel=='BtContactWindow' else None
            pages.append((name,native(tree,layout,panel,list_fixtures=fixture,language='ko_KR',font_fn=ko_font)))
    for name,im in pages: im.save(out/(name+'.png'))
    native(tree,'dash',language='ko_KR',font_fn=ko_font).save(out/'21-speed-rpm.png')
    native(tree,'dash',language='ko_KR',font_fn=ko_font,overrides={
        'speedTextView':{'text':'100'},'rotateTextView':{'text':'3.0'},
        'SpeedDisplayTextView':{'backgroundPic':'id6/gauges/speed-050.png'},
        'RotateDisplayTextView':{'backgroundPic':'id6/gauges/rpm-060.png'},
    }).save(out/'21-speed-rpm-SAMPLE-NOT-LIVE.png')
    extra=[]
    for layout,panels in {'linkhelp':['cpWindow','mcWindow','apWindow'],
                         'factory':['moreWindow','uiSelectWindow','AdbWindow','luminanceWindow'],
                         'wifisetting':['WindowSet','WindowDisconnect','WindowMenuMore']}.items():
        for panel in panels:
            filename=f'{layout}-{panel}.png'
            im=native(tree,layout,panel,language='ko_KR',font_fn=ko_font)
            im.save(out/filename);extra.append((filename,im))
    # Expose media browser states separately; runtime normally hides the player.
    for layout,listcap,menucap in [('music','musicListView','MusicMenuListView'),('video','videoListView','VideoMenuListView')]:
        overrides={('MusicWindow' if layout=='music' else 'videoPlayWindow'):{'visible':False},
                   'WindowMask':{'visible':False},'VideoCtrlWindow':{'visible':False}}
        im=native(tree,layout,language='ko_KR',font_fn=ko_font,overrides=overrides,
                  list_fixtures={listcap:([f'예시 {"음악" if layout=="music" else "동영상"} 파일'],0),menucap:(['내장 메모리','USB 1','USB 2'],1)})
        filename=f'{layout}-browser-SAMPLE.png';im.save(out/filename);extra.append((filename,im))
    sheet=Image.new('RGB',(1440,290*((len(extra)+1)//2)),(8,10,12));dd=ImageDraw.Draw(sheet)
    for i,(filename,im) in enumerate(extra):
        x=i%2*720;y=i//2*290;thumb=ImageOps.contain(im,(720,270))
        sheet.paste(thumb,(x+(720-thumb.width)//2,y+20));dd.text((x+8,y),filename,font=ko_font(13),fill='white')
    sheet.save(out/'additional-dialogs.jpg',quality=95)
    from html import escape
    names=sorted(p.name for p in out.glob('*.png'))
    html='<!doctype html><meta charset="utf-8"><title>ID6 r9 미리보기</title><style>body{background:#101214;color:#eee;font:18px sans-serif;margin:30px}img{width:100%;max-width:1440px}section{margin:30px 0}a{color:#e9b9af}</style>'
    html+='<h1>ID6 r9 화면 미리보기</h1><p>실제 후보 FTU/PNG의 정적 렌더입니다. 실차 사진이 아닙니다. 날짜·목록·SAMPLE 값은 표시 확인용 예시입니다. 장치에서 채워지는 일부 목록은 비어 있습니다.</p>'
    for name in names:html+=f'<section><h2>{escape(name)}</h2><img loading="lazy" src="{escape(name)}"></section>'
    (out/'gallery.html').write_text(html,encoding='utf-8')
    for filename,indices in [('overview.jpg',range(len(pages))),('highlights.jpg',[0,1,5,6,11,12]),
        ('additional-settings.jpg',[7,8,9,10,16,17]),('bluetooth-pages.jpg',[13,14,20,21,22]),
        ('connection-menus.jpg',[2,3,4]),('other-pages.jpg',[15,18,19])]:
        indices=list(indices);sheet=Image.new('RGB',(1440,290*((len(indices)+1)//2)),(8,10,12));d=ImageDraw.Draw(sheet)
        for i,j in enumerate(indices):
            x=i%2*720;y=i//2*290
            thumb=ImageOps.contain(pages[j][1],(720,270))
            sheet.paste(thumb,(x+(720-thumb.width)//2,y+20))
            d.text((x+8,y),pages[j][0]+' | static resource preview',font=ko_font(13),fill='white')
        sheet.save(out/filename,quality=95)
    (out/'PREVIEW-NOTE.txt').write_text('Actual candidate FTU/PNG resources, NOT device screenshots.\n'
        'Lists/date pickers include explicitly illustrative sample values, NOT live device data.\n'
        'Bluetooth retains stock IDs/state/behavior; main BT settings/player geometry is restyled. Hardware checks still needed.\n'
        'Home restored to user-selected v4 artwork, without power decoration.\n'
        '21-speed-rpm uses native speed/RPM bindings; static zero values are NOT a vehicle measurement.\n',encoding='utf-8')


def build_library(*, native_helper=False, grid_cols=4,main_indices=None,details=False,diagnostic_events=False,home_polish=False,focus_overlay=False,bt_startup=False,settings_jog=False,jog_tilt=False,left_home=False,tunnel_capture=False):
    if focus_overlay and home_polish not in ('r39','r40'):
        raise ValueError('Explicit focus overlay requires the independent shortcut UI')
    original=(OTA_TREE/'lib/libzkgui.so').read_bytes()
    screen=patch(original,diag=True,menu=True,diagnostic_commands=commands(),screen_v5=True,screen_native=native_helper,main_indices=main_indices)
    data=screen.data
    data=patch_grid(enable_rx_log(data),original,cols=grid_cols,item_count=len(main_indices) if main_indices else 8)
    dispatcher=None
    if native_helper:
        from mods.native_id6_patch import apply as native_patch
        data,labels=native_patch(data,original,screen);dispatcher=labels['dispatch']
        if details:
            from mods.id6_device_features import patch as device_features
            data=device_features(data,original,screen,dispatcher)
    data,_=runtime(data,native_dispatch=dispatcher)
    if diagnostic_events:
        if dispatcher is None:raise ValueError('Event trace requires the native helper dispatcher')
        from mods.event_trace import apply as event_trace
        data,_=event_trace(data,dispatcher)
    data,_=gauge_patch(data)
    if home_polish:
        if dispatcher is None:raise ValueError('UI polish requires native dispatcher')
        if home_polish in ('r39','r40'):from mods.id6_r39 import patch as polish
        else:from mods.id6_home_polish import patch as polish
        data,_=polish(data,original,dispatcher,**({'focus_overlay':True} if focus_overlay else {}))
    if bt_startup:
        if dispatcher is None:raise ValueError('BT startup hooks require native dispatcher')
        from mods.bluetooth_startup_patch import patch as bt_patch
        data,_=bt_patch(data,original,dispatcher)
    if settings_jog:
        if dispatcher is None:raise ValueError('Settings jog requires native dispatcher')
        from mods.id6_settings_jog import patch as settings_patch
        data,_=settings_patch(data,original,dispatcher)
    if jog_tilt:
        if not settings_jog or not focus_overlay:raise ValueError('Tilt requires the verified settings/focus adapters')
        from mods.id6_tilt import patch as tilt_patch
        data,_=tilt_patch(data,original,dispatcher,left_home=left_home)
    if left_home:
        if not jog_tilt:raise ValueError('Left-home requires tilt')
        from mods.id6_left_home import patch as left_home_patch
        data,_=left_home_patch(data,original,dispatcher)
    if tunnel_capture:
        if not left_home:raise ValueError('Tunnel capture requires complete settings input profile')
        from mods.id6_tunnel import patch as tunnel_patch
        data,_=tunnel_patch(data,original,dispatcher)
    return data


def build(dest,out):
    if dest.exists() or out.exists():raise FileExistsError('Use fresh output paths')
    build_tree(dest,diag=True,community=True)
    (dest/'lib/libzkgui.so').write_bytes(build_library())
    art.theme(dest);details(dest);home_layout(dest);theme(dest)
    stock_icons(dest,include_home=False);community_visuals(dest)
    restore_home(dest)
    restored=restore_bluetooth(dest)
    optimized=optimize_tree(dest,baseline=OTA_TREE)
    stock_icons(dest,include_home=False)
    # The community cover intentionally supersedes the OTA fallback cover.
    from mods.id6_community_visuals import SOURCE
    Image.open(SOURCE/'carlife_n.png').convert('RGBA').crop((28,170,397,539)).save(dest/'ui/MusicPlayer/music_defaultcover.png')
    restore_bluetooth(dest)
    details_r8(dest)
    details_r9(dest);gauges(dest)
    open_panels=open_surfaces(dest)
    from mods.id6_r8_details import KINDS
    new_assets=[dest/'ui/HomePage'/f'{stem}_{state}.png' for stem in KINDS for state in ('n','s')]
    new_assets += [dest/'ui/id6/gauges/background.png',*list((dest/'ui/dash').glob('dash_bg*.png'))]
    optimized_extra=optimize_tree(dest,paths=new_assets,min_quality=90,max_quality=96)
    from mods.id6_r15_home import apply as four_column_home
    four_column_home(dest)
    hidden=hide_back_buttons(dest)
    previews(dest,out)
    manifest=dict(revision='ID6-v5-validation-candidate',base_app_version='T113-01-02-20260910-01',
        base_sha256=hashlib.sha256(OTA_IMG.read_bytes()).hexdigest(),
        main_layout='4 + 4; Korean; lossless RGBA cards; no visible power button',restored_layouts=restored,
        screen_off='SDK screenOff on release; touch to wake; no timed auto recovery',
        brightness='physical floor 40 -> 38; 41 -> 40; persisted setting unchanged',
        diagnostics='r14: 2580 fresh RX; 2582 stop/export; 600s/4MiB stop; rotate completed ID6 exports at 8 sessions/128MiB',
        optimization=optimized,max_wrapped_bytes=20689468,CAN_version_bypass=False,
        final_asset_optimization=optimized_extra,
        open_surface_panels=open_panels,
        ambient_fix=False,device_tested=False,
        hardware_issues='r14: no USB diagnostic folder; reboot logo on touch after screenOff; unresolved in this UI-only candidate',
        release_blockers=['USB diagnostics folder absent on r14 device',
                          'touch after screenOff reboots r14 device'],
        icons='user-selected v4 home restored; no visible power decoration',
        hidden_back_buttons=hidden,decorative_left_rail=False,
        sports_display='native dashboard speed 0-260 km/h; RPM 0-6 x1000; needle hooks; not device tested',
        tree_sha256={p.relative_to(dest).as_posix():hashlib.sha256(p.read_bytes()).hexdigest()
                     for p in sorted(dest.rglob('*')) if p.is_file()})
    (out/'manifest.json').write_text(json.dumps(manifest,indent=2,ensure_ascii=False),encoding='utf-8')
    print(f'ID6 v5 candidate: {len(manifest["tree_sha256"])} files; Linux packaging not yet performed')


if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('dest',type=Path);ap.add_argument('out',type=Path)
    args=ap.parse_args();build(args.dest,args.out)
