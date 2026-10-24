"""Packaged-resource simulation of hour/minute/language and tunnel button states."""
import argparse
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
from zkfw import ftu
from mods.id6_theme import walk
from sim.id6_render import native

def export(build):
    build=Path(build);out=build/'settings-simulation';tree=build/'pack-tree'
    nodes={n.get('id'):n for n in walk(ftu.decode(tree/'ui/settings.ftu').data)}
    font=lambda size:ImageFont.truetype('C:/Windows/Fonts/malgun.ttf',size)
    pages=[('시간 · 시 편집 (값은 예시)',Image.open(out/'22034.jpg')),
           ('시간 · 분 편집 (값은 예시)',Image.open(out/'22036.jpg')),
           ('언어 · 개별 항목 선택 (목록은 예시)',Image.open(out/'22026.jpg'))]
    for i,text in enumerate(('터널 진입 시작','터널 종료 / 저장','터널 로그 USB 재저장')):
        image=native(tree,'settings','SystemWnd',language='ko_KR',font_fn=font,
            list_fixtures={'SettingListView':(['화면','사운드','언어','날짜 및 시간','후방 카메라','시스템'],5)},
            overrides={'ID6SystemJogFrame':{'visible':True,'position':dict(nodes[800023]['position'])},
                       'ID6TunnelMeasureButton':{'text':text}})
        image.save(out/f'tunnel-state-{i}.jpg',quality=96,subsampling=0)
        pages.append((text+' · 버튼 상태 예시',image))
    sheet=Image.new('RGB',(1920,3*400+55),'#080c10');d=ImageDraw.Draw(sheet)
    d.text((16,10),'r48 · 실제 FTU/PNG 정적 시뮬레이션 / 기기 캡처 아님 · 동적 값은 예시',font=font(27),fill='white')
    for i,(title,image) in enumerate(pages):
        x=i%2*960;y=i//2*400+55;d.text((x+10,y+5),title,font=font(23),fill='white')
        sheet.paste(image.resize((960,360)),(x,y+38))
    sheet.save(out/'r48-overview.jpg',quality=96,subsampling=0);print(out/'r48-overview.jpg')

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('build',type=Path);export(p.parse_args().build)
