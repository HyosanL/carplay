"""Reuse the community metallic return artwork in the existing ID6 card.

No generated artwork, recoloring or enlargement. Only atlas cropping and a
soft viewport edge to avoid pasting the old card's rectangular background.
"""
from pathlib import Path
from PIL import Image,ImageDraw,ImageChops
from mods.id6_psdz_port import surface


def back_cards(tree):
    ui=Path(tree)/'ui'
    source=Path('references/ext_ui/ui/HomePage/home_icon_hicar_n.png')
    original=Image.open(source).convert('RGBA')
    if original.size!=(425,620):raise ValueError('Unknown community back atlas')
    crop=original.crop((80,200,370,485))
    edge=Image.new('L',crop.size);draw=ImageDraw.Draw(edge)
    for inset in range(13):
        draw.rectangle((inset,inset,crop.width-1-inset,crop.height-1-inset),fill=round(255*inset/12))
    # Extract the metal from the old atlas' near-black field. Keep its original
    # RGB texture; do not paste a second rectangular background over the horizon.
    tone=ImageChops.lighter(ImageChops.lighter(crop.getchannel('R'),crop.getchannel('G')),crop.getchannel('B'))
    matte=tone.point(lambda v:0 if v<=20 else 255 if v>=44 else round((v-20)*255/24))
    crop.putalpha(ImageChops.multiply(edge,matte));crop.thumbnail((260,255),Image.Resampling.LANCZOS)
    for state in ('n','s'):
        path=ui/'HomePage'/f'home_icon_hicar_{state}.png';im=Image.open(path).convert('RGBA')
        box=(12,174,408,459);body=surface((420,470),home=True,horizon=720*.57-130)
        im.paste(body.crop(box),box);im.alpha_composite(crop,((420-crop.width)//2,190));im.save(path,optimize=True)
    import hashlib
    return dict(source=source.as_posix(),sha256=hashlib.sha256(source.read_bytes()).hexdigest(),
        crop=[80,200,370,485],viewport=list(crop.size),generated=False,recolored=False,enlarged=False)


def apply(tree,originals):
    from mods.id6_r39_ui import apply as previous
    report=previous(tree,originals);report.pop('original_back_arrow',None);report['back']=back_cards(tree)
    return report
