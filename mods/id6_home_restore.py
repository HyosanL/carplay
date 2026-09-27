"""Restore the user-selected v4 home; remove decorative back navigation."""
from zkfw import ftu
from mods.id6_theme import walk
from mods.id6_v4 import LABELS,card
from mods.id6_approved import background


def restore_home(tree):
    ui=tree/'ui'
    for stem in LABELS:
        for state in ('n','s'):
            # Keep the earlier request to avoid model-specific text.
            lines=('차량 정보','차량 상태 보기') if stem=='home_icon_carinfo' else None
            card(stem,state=='s',lines=lines).save(ui/'HomePage'/f'{stem}_{state}.png')
    background().save(ui/'id6/background.png')
    background().save(ui/'id6/home-power.png')
    doc=ftu.decode(ui/'main.ftu')
    for n in walk(doc.data):
        if n.get('caption')=='HomeBgWindow':n['backgroundPic']='/id6/background.png'
    (ui/'main.ftu').write_bytes(ftu.encode(doc))


def hide_back_buttons(tree):
    hidden=[]
    for p in (tree/'ui').glob('*.ftu'):
        doc=ftu.decode(p);changed=False
        for n in walk(doc.data):
            if n.get('caption','').lower().endswith('backbutton'):
                n['visible']=False;n['touchable']=False
                hidden.append((p.name,n.get('id')));changed=True
        if changed:p.write_bytes(ftu.encode(doc))
    return hidden
