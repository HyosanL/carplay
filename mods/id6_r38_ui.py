"""r38 presentation repair over the existing r37 UI, using existing OEM art."""
from pathlib import Path
from PIL import Image,ImageDraw
from zkfw import ftu
from mods.id6_theme import walk
from mods.id6_psdz_port import row,Originals,BMW
from mods.id6_v4 import label


def apply(tree,originals,baseline=Path('build/base_ota')):
    ui=Path(tree)/'ui';folder=ui/'id6/r38';folder.mkdir(parents=True,exist_ok=True)
    # A frame is a header, not a full-card texture. Runtime resizes its widget
    # from the ACTIVE slide's own LayoutPosition, also on submenu entry.
    focus=Image.new('RGBA',(495,62));d=ImageDraw.Draw(focus)
    d.rectangle((0,0,494,61),outline=(238,71,44),width=2)
    d.line((1,1,1,60),fill=(255,199,112),width=2);focus.save(folder/'focus.png')
    o=Originals(originals)
    try:
        # Enlarge only the back-card glyph. Never enlarge all submenu artwork.
        glyph=o.get('widgetasset/homebutton/home_icon.png',BMW)
        art=glyph.crop(glyph.getbbox()).resize((96,96),Image.Resampling.LANCZOS)
        for state in ('n','s'):
            path=ui/'HomePage'/f'home_icon_hicar_{state}.png'
            im=Image.open(path).convert('RGBA');box=(12,174,408,459)
            # Recreate the same quiet card body before placing the larger glyph.
            from mods.id6_psdz_port import surface
            body=surface((420,470),home=True,horizon=720*.57-130)
            im.paste(body.crop(box),box);im.alpha_composite(art,(162,268))
            im.save(path,optimize=True)
        cp=o.get('assetDB/Domains/ConnectedDrive/carplay/carplay.png','common/')
        aa=Image.open('assets/id6-r17-generated/android-auto.png').convert('RGBA')
        for family,text,g in [('carplay','Apple CarPlay',cp),('android-auto','Android Auto',aa)]:
            im=row((447,56),True)
            glyph=g.crop(g.getbbox());glyph.thumbnail((40,40),Image.Resampling.LANCZOS)
            im.alpha_composite(glyph,(12+(40-glyph.width)//2,(56-glyph.height)//2))
            label(im,text,64,10,27,370);im.save(folder/f'shortcut-{family}.png',optimize=True)
    finally:o.close()
    for path in ui.glob('main*.ftu'):
        doc=ftu.decode(path);scale=doc.data['position']['width']/1920
        for n in walk(doc.data):
            if n.get('id')==94001:
                for r in n['radiobuttons']:
                    r['position']['height']=round(62*scale);r['picTab']={'pic2':'/id6/r38/focus.png'}
        # Insert immediately below the opaque blank overlay, never above it.
        key=next(k for k,n in doc.data.items() if isinstance(n,dict) and n.get('id')==800016)
        blank=doc.data.pop(key)
        doc.data['button__800052']=dict(id=800052,caption='ID6ConnectedShortcut',visible=False,touchable=True,
            backgroundColor=-1,backgroundPic='id6/r38/shortcut-carplay.png',
            position={k:round(v*scale) for k,v in dict(left=736,top=569,width=447,height=56).items()})
        doc.data[key]=blank;path.write_bytes(ftu.encode(doc))
    restored=[]
    for path in ui.glob('car*.ftu'):
        if path.stem!='car' and not path.stem.startswith('car_'):continue
        stock=ftu.decode(Path(baseline)/'ui'/path.name).data;doc=ftu.decode(path)
        # OEM video uses the stock plane/backdrop; do not paint theme gradients
        # behind it. Keep all vehicle controls, IDs, positions and callbacks.
        for key in ('backgroundPic','backgroundColor'):
            if key in stock:doc.data[key]=stock[key]
            else:doc.data.pop(key,None)
        path.write_bytes(ftu.encode(doc));restored.append(path.name)
    return dict(rotary_frame='active-slide coordinates; header-only frame',back_glyph_size=[96,96],
        shortcut='connected CarPlay/Android Auto only; touch and existing navigation iDrive entry',
        stock_video_backdrop_restored=restored,device_verified=False)
