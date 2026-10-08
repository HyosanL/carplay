"""Contact sheets for local OEM inspection; no invented/recoloured artwork."""
import json
import re
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont


def catalog(root, out):
    out.mkdir(parents=True, exist_ok=False)
    records=[]
    for number in ('2719','2720'):
        report=json.loads((root/number/'inspection.json').read_text())
        for r in report['resources']:
            header=r['preceding_header']
            if '/bmw/id6l/' in header and re.search(
                r'content_preview/|DefaultCover|widgetasset/(background/|cursor/|pad/|homebutton)|hero_myvehicle_F20', header):
                records.append(dict(r,number=number))
            elif '/common/' in header and re.search(r'main_menu_plusplus_heroes/|DefaultCover|hero_',header):
                records.append(dict(r,number=number))
    font=ImageFont.truetype('C:/Windows/Fonts/arial.ttf',12)
    for start in range(0,len(records),40):
        sheet=Image.new('RGB',(1200,260*8),(10,15,19))
        draw=ImageDraw.Draw(sheet)
        for i,r in enumerate(records[start:start+40]):
            x=i%5*240;y=i//5*260
            im=Image.open(root/r['number']/r['file']).convert('RGBA')
            im.thumbnail((230,200))
            sheet.paste(im,(x+(240-im.width)//2,y+40),im)
            name=re.search(r'Name=([^;]+)',r['preceding_header'])[1]
            draw.text((x+3,y+3),f'{start+i}: {name[:32]}',font=font,fill='white')
            draw.text((x+3,y+20),f'{r["width"]}x{r["height"]}',font=font,fill='white')
        sheet.save(out/f'sheet-{start//40:02d}.png')
    (out/'index.json').write_text(json.dumps(records,indent=2))
    print(len(records), 'entries',out)


if __name__=='__main__':
    catalog(Path('build/nbt-id6-original-inspection'),Path('build/nbt-ui-catalog'))
