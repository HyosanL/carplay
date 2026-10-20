"""r39 shortcut states and an actual ID6 controller-back arrow composition."""
import copy
from pathlib import Path
from PIL import Image,ImageOps
from zkfw import ftu
from mods.id6_theme import walk
from mods.id6_psdz_port import Originals,BMW,row,surface
from mods.id6_r38_ui import apply as previous
from mods.id6_v4 import label


def apply(tree,originals):
    report=previous(tree,originals);ui=Path(tree)/'ui';out=ui/'id6/r39';out.mkdir(exist_ok=True)
    Image.new('RGBA',(1,1)).save(out/'empty.png')
    o=Originals(originals)
    try:
        # ID6 uses this orange controller arrow, not a 3D "back hero". Mirror
        # the source's right-facing bitmap for the back action; retain its color.
        source='widgetasset/controller_arrow/bitmaps/49ad320bdddb5156tex_arrow_bitmap.png'
        arrow=o.get(source,BMW);arrow=ImageOps.mirror(arrow.crop(arrow.getbbox())).resize((70,142),Image.Resampling.LANCZOS)
        for state in ('n','s'):
            path=ui/'HomePage'/f'home_icon_hicar_{state}.png';im=Image.open(path).convert('RGBA')
            box=(12,174,408,459);body=surface((420,470),home=True,horizon=720*.57-130)
            im.paste(body.crop(box),box);im.alpha_composite(arrow,(175,245));im.save(path,optimize=True)
        cp=o.get('assetDB/Domains/ConnectedDrive/carplay/carplay.png','common/')
        aa=Image.open('assets/id6-r17-generated/android-auto.png').convert('RGBA')
        for family,text,glyph in [('carplay','Apple CarPlay',cp),('android-auto','Android Auto',aa)]:
            for state in ('normal','selected'):
                im=row((447,56),state=='selected')
                if state=='normal':
                    im=Image.new('RGBA',(447,56),(30,35,39,245))
                icon=glyph.crop(glyph.getbbox());icon.thumbnail((40,40),Image.Resampling.LANCZOS)
                im.alpha_composite(icon,(12+(40-icon.width)//2,(56-icon.height)//2))
                label(im,text,64,10,27,370);im.save(out/f'shortcut-{family}-{state}.png',optimize=True)
        report['original_back_arrow']=list(o.used.values())[0]
    finally:o.close()
    for path in ui.glob('main*.ftu'):
        doc=ftu.decode(path);nodes={n.get('id'):n for n in walk(doc.data)}
        group=nodes[94001];radio=copy.deepcopy(group['radiobuttons'][1])
        radio.update(id=22011,caption='ID6ShortcutJogFocus',checked=False,picTab={'pic2':'/id6/r39/empty.png'})
        radio['position']={'left':0,'top':0,'width':1,'height':1};group['radiobuttons'].append(radio)
        button=nodes[800052];button.pop('backgroundPic',None)
        button['picTab']={'pic0':'id6/r39/shortcut-carplay-normal.png','pic1':'id6/r39/shortcut-carplay-selected.png'}
        path.write_bytes(ftu.encode(doc))
    report.update(shortcut='neutral normal; red pressed or separately jog-selected; nav submenu preserved',
        jog_order='vehicle / navigation / connected shortcut / communication / media / settings / screen-off',
        back='actual ID6 orange controller arrow, mirrored and composed on existing card; not an OEM 3D hero')
    return report
