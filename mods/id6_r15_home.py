"""Four-column resource candidate; retain source colors, not palette compression.

This improves layout/resampling only. It cannot recover detail missing in an atlas.
It does not claim to fix the reported hardware logging/wake failures.
"""
from mods.id6_v4 import home_layout, LABELS, card
from mods.id6_r9_finish import card as connection_card, KINDS

COLS=4
WIDTH=400
PITCH=456
POSITION=dict(left=48,top=130,width=1824,height=470)


def apply(tree):
    home_layout(tree,cols=COLS,width=WIDTH,pitch=PITCH,position=POSITION)
    for stem in LABELS:
        lines=('차량 정보','차량 상태 보기') if stem=='home_icon_carinfo' else None
        for state in ('n','s'):
            im=(connection_card(stem,state=='s',width=WIDTH) if stem in KINDS
                else card(stem,state=='s',lines=lines,width=WIDTH))
            # PNG optimize is lossless. Do not run pngquant on these final cards.
            im.save(tree/'ui/HomePage'/f'{stem}_{state}.png',optimize=True)
