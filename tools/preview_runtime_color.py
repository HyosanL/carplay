"""Assemble/verify images emitted by the actual native C color pipeline."""
from pathlib import Path
from PIL import Image
from mods.id6_color_palette import PALETTE

def finish(build):
    build=Path(build);images=build/'native-colors';out=build/'previews'
    mask=Image.open(images/'mask.pgm').convert('L')
    expected_mask=list(mask.getdata());results=[]
    # Independently selected geometry points: glass, wheels, lights, grille and exterior.
    for x,y in [(195,85),(300,93),(325,98),(248,190),(339,163),(58,149),(205,155),(125,160),(10,10)]:
        assert mask.getpixel((x+58,y+245))==0,(x,y)
    for state in ('n','s'):
        baseline=Image.open(images/f'color-0-{state}.png').convert('RGB')
        assert baseline.size==(495,570)
        original=list(baseline.getdata())
        for index,(name,code,rgb) in enumerate(PALETTE):
            picture=Image.open(images/f'color-{index}-{state}.png').convert('RGB')
            assert picture.size==baseline.size
            pixels=list(picture.getdata())
            assert all(a==b for a,b,m in zip(original,pixels,expected_mask) if not m),(index,state)
            changed=sum(a!=b for a,b,m in zip(original,pixels,expected_mask) if m)
            assert changed==0 if index==0 else changed>2000
            results.append(dict(color=index,state=state,changed_body_pixels=changed))
            if state=='s':
                canvas=Image.open(out/'01-home.png').convert('RGB');canvas.paste(picture,(157,75))
                canvas.save(out/f'color-home-{index}.png',optimize=True)
    # Compact comparison with exactly the runtime-produced vehicle portions.
    sheet=Image.new('RGB',(1890,750),(8,12,16))
    from PIL import ImageDraw
    from mods.id6_v4 import ko_font
    draw=ImageDraw.Draw(sheet)
    for index,(name,code,rgb) in enumerate(PALETTE):
        x=index%5*378;y=index//5*375
        art=Image.open(images/f'color-{index}-n.png').crop((58,245,436,488))
        sheet.paste(art,(x,y+65));draw.text((x+12,y+15),name+' '+code,font=ko_font(24),fill='white')
    sheet.save(out/'runtime-colors.png',optimize=True)
    page=out/'gallery.html';html=page.read_text(encoding='utf8')
    html+='<section><h2>앱과 동일한 C 합성 결과 / F20 시험판</h2><img src="runtime-colors.png"></section>'
    for index,(name,code,rgb) in enumerate(PALETTE):html+=f'<section><h2>{name} {code}</h2><img src="color-home-{index}.png"></section>'
    page.write_text(html,encoding='utf8')
    return results
