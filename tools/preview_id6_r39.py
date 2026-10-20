"""Actual r39 assets, with explicitly labelled connection/focus fixtures."""
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont
from sim.id6_approved_render import home


def compose(tree,output):
    tree=Path(tree);output=Path(output)
    pages=[(home(tree,focus='none',connected='carplay'),'CarPlay · 기본 상태'),
           (home(tree,focus='none',connected='carplay',shortcut_state='selected'),'CarPlay · 누름 / 조그 선택'),
           (home(tree,focus='none',connected='android-auto'),'Android Auto · 기본 상태'),
           (home(tree,focus='none',connected='android-auto',shortcut_state='selected'),'Android Auto · 누름 / 조그 선택'),
           (home(tree,30003,focus='none'),'내비 하위 메뉴 · ID6 원본 뒤로 화살표'),
           (home(tree,30004,focus='idrive'),'미디어 하위 메뉴 · 뒤로 카드 유지')]
    sheet=Image.new('RGB',(1920,1260),'#080c10');draw=ImageDraw.Draw(sheet)
    font=ImageFont.truetype('C:/Windows/Fonts/malgun.ttf',23)
    for i,(im,title) in enumerate(pages):
        x=i%2*960;y=i//2*420;draw.text((x+14,y+8),title,font=font,fill='#e8e8e8')
        sheet.paste(im.resize((960,360),Image.Resampling.LANCZOS),(x,y+44))
    sheet.save(output,quality=96,subsampling=0)


if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser();p.add_argument('tree');p.add_argument('output');a=p.parse_args();compose(a.tree,a.output)
