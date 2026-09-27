"""Use the approved brightness-page surface across native subpages.

Remove decorative container fills, not controls or real modal surfaces. Widget
IDs, positions, visibility and native state/callback metadata are untouched.
"""
from PIL import Image,ImageDraw
from zkfw import ftu
from mods.id6_theme import walk
from mods.id6_community_visuals import backdrop

PAGES={'settings','eq','factory','bg','linkhelp','wifisetting','btsetting','btMusic','music','video'}
MODALS={'WindowSet','WindowDisconnect','WindowMenuMore','WindowPasswordError',
        'resetRemindWindow','McuUpdateWindow','McuUpdateErrorWindow','factorySaveWindow',
        'FactoryFileUpdateWindow','UpdateRebootRemindWindow','scaningWindow','errorWindow'}


def apply(tree):
    ui=tree/'ui';changed=[]
    for path in ui.glob('*.ftu'):
        page=path.stem.split('_')[0]
        if page not in PAGES:continue
        doc=ftu.decode(path);res=doc.data['position'];size=(res['width'],res['height'])
        rel=f'id6/open-surface-{size[0]}-{size[1]}.png'
        backdrop(size,sub=True).save(ui/rel)
        doc.data['backgroundPic']=rel;doc.data['backgroundColor']=0x080a0c
        for n in walk(doc.data):
            cap=n.get('caption','');p=n.get('position',{});w=p.get('width',0);h=p.get('height',0)
            if not cap or not w or not h:continue
            if cap in MODALS:
                # Genuine popups must obscure controls behind them.
                surface=Image.new('RGBA',(w,h),(15,20,23));d=ImageDraw.Draw(surface)
                d.line((0,0,w-1,0),fill=(115,125,131));d.line((0,h-1,w-1,h-1),fill=(66,76,82))
                modal=f'id6/open-modal-{w}-{h}.png';surface.save(ui/modal)
                n['backgroundPic']=modal;n['backgroundColor']=-1
            elif 110000<=n.get('id',0)<120000 and cap!='headWindow':
                # Only window containers: labels, lists, sliders, buttons unaffected.
                n['backgroundPic']='';n['backgroundColor']=-1;changed.append((path.name,cap))
        path.write_bytes(ftu.encode(doc))
    return changed
