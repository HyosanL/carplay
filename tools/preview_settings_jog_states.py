"""Render every primary settings decoration from packaged FTU resources.

Static text-engine approximation, NOT a device screenshot. Dynamic list values
are deliberately marked as fixtures. Native harness/ARM tests cover input.
"""
import argparse,json
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
from mods.id6_settings_presentation import index,TARGETS,GROUPS
from sim.id6_render import native
from zkfw import ftu

PRIOR=Path('build/id6-r46-20261024-204516-c1d858/pack-tree')
PANELS={94001:('SetBackCarWnd',4,'후방 카메라'),94004:('lightWnd',0,'화면 밝기'),
        94005:('soundWnd',1,'사운드'),94006:('LanguageWnd',2,'언어'),94007:('SetTimeWnd',3,'날짜 및 시간')}

def export(build):
    build=Path(build);tree=build/'pack-tree';out=build/'settings-simulation';out.mkdir(exist_ok=True)
    n,a,g=index(ftu.decode(tree/'ui/settings.ftu').data)
    # Use the actual panel captions, not guesses made for other resolutions.
    panels={}
    def find(node,parent=None):
        if not isinstance(node,dict):return
        if node.get('id') in GROUPS:panels[node['id']]=parent['caption']
        for k,v in node.items():
            if isinstance(v,dict) and '__' in k:find(v,node)
    find(ftu.decode(tree/'ui/settings.ftu').data)
    font=lambda s:ImageFont.truetype('C:/Windows/Fonts/malgun.ttf',s)
    cases=[];examples={94004:22015,94005:22017,94006:22024,94007:22037,94001:22001}
    overview=Image.new('RGB',(1920,6*410+60),'#080c10');d=ImageDraw.Draw(overview)
    d.text((16,10),'수정 전 / 수정 후 · 실제 리소스 정적 재현 (동적 값은 예시, 실기 캡처 아님)',font=font(26),fill='white')
    for ident in TARGETS:
        group=g[ident];_,selected,title=PANELS[group];panel=panels[group]
        overrides={n[i]['caption']:{'visible':i==group} for i in GROUPS}
        overrides.update({n[i]['caption']:{'visible':True,'checked':i==ident} for i in TARGETS})
        kw=dict(language='ko_KR',font_fn=font,overrides=overrides,
            list_fixtures={'SettingListView':(['화면','사운드','언어','날짜 및 시간','후방 카메라','시스템'],selected),
                           'LanguageListView2':(['한국어','English','[언어 목록 예시]'],0),
                           'yearListView':(['2025','2026','2027'],1),'monthListView':(['09','10','11'],1),
                           'dayListView':(['23','24','25'],1),'hourListView':(['12','13','14'],1),
                           'minListView':(['29','30','31'],1)})
        image=native(tree,'settings',panel,**kw);name=f'{ident}.jpg';image.save(out/name,quality=95,subsampling=0)
        cases.append(dict(id=ident,panel=panel,caption=n[ident]['caption'],image=name))
        if examples[group]==ident:
            old=native(PRIOR,'settings',panel,**kw);row=list(examples).index(group);y=60+row*410
            d.text((16,y+4),title+' · '+n[ident]['caption'],font=font(22),fill='white')
            overview.paste(old.resize((960,360)),(0,y+40));overview.paste(image.resize((960,360)),(960,y+40))
    # All system items use the C-computed rectangle of the actual button.
    from mods.id6_settings_jog import BUTTONS
    if 800023 in n:BUTTONS=(*BUTTONS,800023)
    for ident in BUTTONS:
        kw=dict(language='ko_KR',font_fn=font,
            list_fixtures={'SettingListView':(['화면','사운드','언어','날짜 및 시간','후방 카메라','시스템'],5)},
            overrides={'ID6SystemJogFrame':{'visible':True,'position':dict(n[ident]['position'])}})
        image=native(tree,'settings','SystemWnd',**kw);name=f'system-{ident}.jpg';image.save(out/name,quality=95,subsampling=0)
        cases.append(dict(id=ident,panel='SystemWnd',image=name))
    y=60+5*410;d.text((16,y+4),'시스템 · 마지막 항목까지 선택 / 기존 확인 절차 유지',font=font(22),fill='white')
    overview.paste(Image.open(out/f'system-{BUTTONS[0]}.jpg').resize((960,360)),(0,y+40))
    overview.paste(image.resize((960,360)),(960,y+40));overview.save(out/'before-after.jpg',quality=96,subsampling=0)
    (out/'simulation.json').write_text(json.dumps(dict(cases=cases,states=len(cases),physical_device=False,
        primary_resolution=[1920,720],other_layout_transparent_states=170,dynamic_values='fixtures, not measured'),ensure_ascii=False,indent=2),encoding='utf8')
    (out/'gallery.html').write_text('<!doctype html><meta charset="utf-8"><title>ID6 r47 설정 시뮬레이션</title>'
        '<style>body{background:#080c10;color:white;font:18px sans-serif}img{width:100%}section{margin:28px 0}</style>'
        '<p>실제 FTU/PNG 리소스의 정적 재현. 동적 값은 예시이며 실제 기기 캡처가 아닙니다.</p><img src="before-after.jpg">'+
        ''.join(f'<section>{c["panel"]} · {c["id"]}<img loading="lazy" src="{c["image"]}"></section>' for c in cases),encoding='utf8')
    print(out)

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('build',type=Path);export(p.parse_args().build)
