"""Render current FTU controls/focus frames; not a physical device screenshot."""
import argparse
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
from zkfw import ftu
from mods.id6_theme import walk
from sim.id6_render import native


def preview(build):
    build=Path(build);tree=build/'pack-tree'
    nodes={n.get('id'):n for n in walk(ftu.decode(tree/'ui/settings.ftu').data)}
    font=lambda n:ImageFont.truetype('C:/Windows/Fonts/malgun.ttf',n)
    sheet=Image.new('RGB',(1920,2280),'#080c10');draw=ImageDraw.Draw(sheet)
    for i,(id,title) in enumerate([(20041,'첫 항목 · MCU 업그레이드'),(20005,'중간 항목 · OTA'),(800022,'마지막 항목 · 로그 종료 / 내보내기')]):
        pos=dict(nodes[id]['position'])
        im=native(tree,'settings','SystemWnd',language='ko_KR',font_fn=font,
            list_fixtures={'SettingListView':(['화면','사운드','언어','날짜 및 시간','후방 카메라','시스템'],5)},
            overrides={'ID6SystemJogFrame':{'visible':True,'position':pos}})
        im.save(build/f'settings-jog-{id}.png')
        draw.text((16,i*760+8),title+' · 실제 리소스 정적 미리보기 / 실기 캡처 아님',font=font(25),fill='white')
        sheet.paste(im,(0,i*760+40))
    sheet.save(build/'settings-jog-overview.jpg',quality=96,subsampling=0)
    print(build/'settings-jog-overview.jpg')


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('build',type=Path);preview(p.parse_args().build)
