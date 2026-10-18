"""Compose four actual candidate renders, with connected-state fixtures labelled."""
from pathlib import Path
from PIL import Image,ImageDraw,ImageFont


def compose(folder,output):
    folder=Path(folder);output=Path(output)
    pages=[('home-connected-carplay.png','홈 · CarPlay 연결 상태 예시'),
           ('home-connected-android-auto.png','홈 · Android Auto 연결 상태 예시'),
           ('navigation-idrive.png','내비 하위 메뉴 · 조그 선택 테두리'),
           ('media-idrive.png','미디어 하위 메뉴 · 확대된 뒤로 아이콘')]
    sheet=Image.new('RGB',(1920,840),'#090c0e');draw=ImageDraw.Draw(sheet)
    font=ImageFont.truetype('C:/Windows/Fonts/malgun.ttf',24)
    for i,(name,title) in enumerate(pages):
        x=(i%2)*960;y=(i//2)*420
        draw.text((x+16,y+8),title,font=font,fill='#f0f0f0')
        with Image.open(folder/name) as im:
            sheet.paste(im.convert('RGB').resize((960,360),Image.Resampling.LANCZOS),(x,y+48))
    sheet.save(output,quality=96,subsampling=0)


if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser();p.add_argument('folder');p.add_argument('output');a=p.parse_args();compose(a.folder,a.output)
