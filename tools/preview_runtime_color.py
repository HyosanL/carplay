"""Inspect images emitted by the actual native C pipeline for every model."""
import json
from pathlib import Path
from PIL import Image,ImageDraw
from mods.id6_color_palette import PALETTE
from mods.id6_vehicle_catalog import MODELS
from mods.id6_v4 import ko_font

def finish(build):
    build=Path(build);images=build/'native-colors';out=build/'previews'
    metadata=json.loads((out/'manifest.json').read_text(encoding='utf8'))
    points={r['model']:r['protected_points'] for r in metadata['runtime_color_masks']}
    results=[]
    for model in MODELS:
        mask=Image.open(images/f'{model}-mask.pgm').convert('L');expected=list(mask.getdata())
        assert mask.size==(495,570)
        for x,y in points[model]:assert mask.getpixel((x+58,y+245))==0,(model,x,y)
        for state in ('n','s'):
            baseline=Image.open(images/f'{model}-color-0-{state}.png').convert('RGB');original=list(baseline.getdata())
            assert baseline.size==(495,570)
            for index in (range(10) if model=='F20' else (0,1,7,8)):
                picture=Image.open(images/f'{model}-color-{index}-{state}.png').convert('RGB')
                assert picture.size==baseline.size
                pixels=list(picture.getdata())
                assert all(a==b for a,b,m in zip(original,pixels,expected) if not m),(model,index,state)
                changed=sum(a!=b for a,b,m in zip(original,pixels,expected) if m)
                assert changed==0 if index==0 else changed>2000
                results.append(dict(model=model,color=index,state=state,changed_body_pixels=changed))
                if model=='F20' and state=='s':
                    canvas=Image.open(out/'01-home.png').convert('RGB');canvas.paste(picture,(157,75))
                    canvas.save(out/f'color-home-{index}.png',optimize=True)
    sheet=Image.new('RGB',(1890,750),(8,12,16));draw=ImageDraw.Draw(sheet)
    for index,(name,code,rgb) in enumerate(PALETTE):
        x=index%5*378;y=index//5*375
        art=Image.open(images/f'F20-color-{index}-n.png').crop((58,245,436,488))
        sheet.paste(art,(x,y+65));draw.text((x+12,y+15),name+' '+code,font=ko_font(24),fill='white')
    sheet.save(out/'runtime-colors.png',optimize=True)
    for color,title in ((1,'white'),(7,'blue'),(8,'red')):
        sheet=Image.new('RGB',(1512,1960),(8,12,16));draw=ImageDraw.Draw(sheet)
        for index,model in enumerate(MODELS):
            x=index%4*378;y=index//4*280
            sheet.paste(Image.open(images/f'{model}-color-{color}-n.png').crop((58,245,436,488)),(x,y+30))
            draw.text((x+8,y+2),model,font=ko_font(20),fill='white')
        sheet.save(out/f'all-models-{title}.png',optimize=True)
    page=out/'gallery.html';html=page.read_text(encoding='utf8')
    for filename in ['runtime-colors.png',*[f'all-models-{c}.png' for c in ('white','blue','red')]]:
        html+=f'<section><h2>Native C paint results: {filename}</h2><img src="{filename}"></section>'
    for index,(name,code,rgb) in enumerate(PALETTE):html+=f'<section><h2>{name} {code}</h2><img src="color-home-{index}.png"></section>'
    page.write_text(html,encoding='utf8');return results
