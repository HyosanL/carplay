"""Inspect source textures without inventing replacement BMW artwork."""
from pathlib import Path
from PIL import Image,ImageDraw
from mods.id6_psdz_port import Originals,BMW

if __name__=='__main__':
    o=Originals('build/nbt-id6-original-inspection')
    target=Path('build/id6-background-source-review');target.mkdir(exist_ok=True)
    entries=[r for r in o.records if r['path'].startswith(BMW+'widgetasset/background/')]
    sheet=Image.new('RGB',(800,len(entries)*150),(35,35,35));d=ImageDraw.Draw(sheet)
    for i,r in enumerate(entries):
        im=o.get(r['path'][len(BMW):]);im.save(target/Path(r['path']).name)
        d.text((5,i*150),Path(r['path']).name,fill='white')
        sheet.paste(im.resize((512,110)),(5,i*150+25),im.resize((512,110)))
    sheet.save(target/'textures.png');o.close()
