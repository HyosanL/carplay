"""Verified OEM textures plus retained community illustrations; not an OEM port.

J29 assets are often alpha masks used with shaders, NOT complete BMW screens.
Do not substitute a Supra vehicle image for an F20 or enlarge a small source.
"""
import hashlib
import json
import shutil
from pathlib import Path
from PIL import Image, ImageDraw, ImageOps
from zkfw import ftu
from mods.id6_theme import walk
from mods.id6_v4 import LABELS, card, label
from mods.id6_r15_home import WIDTH
from mods.id6_community_visuals import SOURCE
from mods.id6_open_surfaces import MODALS

NOTE='assetDB/Domains/Entertainment/DefaultCover/DefaultCover_Musicalnote/320x320_musicalnote.png'
FOCUS='widgetasset/cursor/CursorBG/bitmaps/cursor_bg_glow_reading_extended.png'
PAGES={'settings','eq','factory','bg','linkhelp','wifisetting','music','video',
       'btsetting','btMusic','btDial','btContacts','btRecords','btOutgoing',
       'btIncoming','btCalling','calling','btConnect','btPhonebook'}


def apply(tree,source):
    ui=tree/'ui';source=Path(source)
    provenance=json.loads((source/'provenance.json').read_text(encoding='utf-8'))
    expected={entry['path']:entry['sha256'] for entry in provenance['files']}
    def original(relative):
        path=source/relative
        if hashlib.sha256(path.read_bytes()).hexdigest()!=expected[relative]:
            raise ValueError('OEM resource hash mismatch: '+relative)
        target=ui/'id6/oem'/relative
        target.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(path,target)
        return Image.open(target).convert('RGBA')
    note=original(NOTE);cursor=original(FOCUS)
    # Retain original bytes separately; resized/composited output is an adaptation.
    note.save(ui/'MusicPlayer/music_defaultcover.png',optimize=True)
    community=[]
    for stem in LABELS:
        if stem=='home_icon_carinfo':continue  # approved F20, never J29 substitution
        path=SOURCE/(stem+'_n.png')
        if not path.exists():continue
        raw=Image.open(path).convert('RGBA')
        if raw.size!=(425,620):raise ValueError('Unexpected community geometry')
        bottom=517 if stem in ('home_icon_zlink','home_icon_dashboard') else 598
        hero=raw.crop((2,115,423,bottom))
        hero=ImageOps.fit(hero,(WIDTH-2,400),Image.Resampling.LANCZOS,centering=(.5,1))
        for state in ('n','s'):
            im=card(stem,state=='s',width=WIDTH)
            # Full replacement of the old generated body, including its blurred
            # floor. No alpha keying/recolouring of original community artwork.
            body=Image.new('RGBA',(WIDTH-2,400),(8,10,12))
            if stem in ('carlife','za_home_icon_music'):
                visual=note.copy();visual.thumbnail((260,260),Image.Resampling.LANCZOS)
            else:visual=hero
            body.alpha_composite(visual,((body.width-visual.width)//2,400-visual.height))
            # Dark translucent text scrim rather than an inset rectangular art box.
            scrim=Image.new('RGBA',body.size);sd=ImageDraw.Draw(scrim)
            for y in range(115):sd.line((0,y,body.width,y),fill=(8,10,12,round(210*(1-y/115))))
            body.alpha_composite(scrim)
            im.alpha_composite(body,(1,70))
            _,line1,line2=LABELS[stem]
            label(im,line1,18,91,25,WIDTH-36);label(im,line2,18,129,22,WIDTH-36)
            ImageDraw.Draw(im).rectangle((0,69,WIDTH-1,469),outline=(84,90,93))
            im.save(ui/'HomePage'/f'{stem}_{state}.png',optimize=True)
        community.append(stem)
    themed=[]
    for path in sorted(ui.glob('*.ftu')):
        page=path.stem.split('_')[0]
        if page not in PAGES and not page.lower().startswith(('bt','calling')):continue
        doc=ftu.decode(path)
        for n in walk(doc.data):
            cap=n.get('caption','');p=n.get('position',{})
            w,h=p.get('width',0),p.get('height',0)
            if not w or not h:continue
            # Strip decorative panel fills on auxiliary Bluetooth screens too.
            # Preserve actual modal windows and all widget IDs/hitboxes/routes.
            if (110000<=n.get('id',0)<120000 and cap!='headWindow'
                    and cap not in MODALS and not n.get('modal')):
                if cap.endswith(('BgWindow','Window','Wnd')):
                    n['backgroundPic']='';n['backgroundColor']=-1
            if n.get('picTab') and n.get('text') and 'Button' in cap:
                # Only text rows already restyled by our prior skin, never real
                # transport icons, thumbnail selectors or keypad pictures.
                if all(not v or v.startswith('id6/bt-row-') for v in n['picTab'].values()):
                    for key,value in n['picTab'].items():
                        if not value:continue
                        rel=f'id6/oem-row-{w}-{h}-{key}.png'
                        im=Image.new('RGBA',(w,h))
                        if key!='pic0':im.alpha_composite(cursor.resize((w,h),Image.Resampling.LANCZOS))
                        im.save(ui/rel,optimize=True);n['picTab'][key]=rel
            if page=='music' and cap=='picTextView':
                # OEM file is 280x280 despite its 320x320 filename. Do not upscale.
                n['position']=dict(left=1335,top=190,width=note.width,height=note.height)
        path.write_bytes(ftu.encode(doc));themed.append(path.name)
    return dict(upstream=provenance['repository'],commit=provenance['commit'],
                exact_copied_resources=[NOTE,FOCUS],adapted_layouts=themed,
                community_illustrations=community,vehicle='approved F20 LCI artwork retained',
                limitations=['J29/Supra extraction, not a complete BMW asset library',
                             '3D scene formats not decoded; not an identical OEM HMI',
                             'vehicle selection not wired; no verified multi-model assets'])
