"""Compare actual C-rendered releases without substituting a Python recolor."""
import argparse
from pathlib import Path
from PIL import Image,ImageDraw
from mods.id6_v4 import ko_font

def compare(before,after):
    before,after=Path(before),Path(after)
    sheet=Image.new('RGB',(1134,1180),(8,12,16));draw=ImageDraw.Draw(sheet)
    headings=('이전 화이트','수정 화이트','수정 실버 / 원본')
    for col,title in enumerate(headings):draw.text((col*378+12,10),title,font=ko_font(24),fill='white')
    for row,model in enumerate(('F20','F30','F15','F97')):
        y=50+row*280;draw.text((12,y),model,font=ko_font(20),fill='white')
        for col,(build,color) in enumerate(((before,1),(after,1),(after,5 if model=='F20' else 0))):
            art=Image.open(build/'native-colors'/f'{model}-color-{color}-n.png').crop((58,245,436,488))
            sheet.paste(art,(col*378,y+30))
    result=after/'previews/paint-before-after.png';sheet.save(result,optimize=True)
    page=after/'previews/gallery.html'
    with page.open('a',encoding='utf8') as f:
        f.write('<section><h2>화이트 도장 수정: 이전 / 수정 / 실버(F20) 또는 원본</h2><img src="paint-before-after.png"></section>')
    print(result.resolve())

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('before');p.add_argument('after');a=p.parse_args();compare(a.before,a.after)
