"""OTA-specific iDrive highlight/page synchronization for the five-column home.

Patch only verified rotation switch entries; leave selection, BT and CAN code alone.
"""
import struct
from mods.elf32 import Elf
from mods.menu_port import Block, b_word
from mods.menu_anchors import find_anchors

# Four native rotation tables (two vehicle variants, both directions).
TABLES = (0x22abb8, 0x22dd6c, 0x22c620, 0x22cf80)
EXPECTED = (
    (0x22dd48,0x22dd30,0x22dd18,0x22dd00,0x22dcdc,0x22dcc4,0x22dcac,0x22db9c),
    (0x22dd8c,0x22de34,0x22de1c,0x22de04,0x22ddec,0x22ddd4,0x22ddbc,0x22dda4),
    (0x22cf50,0x22cf38,0x22cf20,0x22d380,0x22d368,0x22d350,0x22d338,0x22d29c),
    (0x22d0d0,0x22d0b8,0x22d0a0,0x22d088,0x22d070,0x22d058,0x22d040,0x22d028),
)
RADIOS=(22001,22002,22003,22004,22009,22010,22011,22012)


def patch_grid(data, pristine):
    e=Elf(data); original=Elf(pristine); anc=find_anchors(original)
    assert anc.widget_off[30001]==0x90 and anc.widget_off[94001]==0x7c
    for table,targets in zip(TABLES,EXPECTED):
        for i,target in enumerate(targets):
            assert e.u32(table+4*i)==original.u32(table+4*i)==b_word(14,table+4*i,target)
    loads=[(i,p) for i,p in enumerate(e.phdrs()) if p[0]==1 and p[1]+p[4]==len(data)]
    assert len(loads)==1, 'Expected an existing mapped v3 code segment at EOF'
    index,p=loads[0]
    assert p[4]==p[5] and p[6]&1
    base=p[2]+p[4]
    assert base%4==0
    block=Block()
    for i,radio in enumerate(RADIOS):
        block.L(f'item{i}')
        block.I('push {r4, lr}')
        block.G(4,'G')
        block.I('ldr r0, [r4, #0x90]')
        block.I('bl #@getpage')
        block.I(f'cmp r0, #{i//5}')
        block.I(f'beq #@select{i}')
        block.I('ldr r0, [r4, #0x90]')
        block.I('mov r1, #0')
        block.I('bl #@'+('next' if i>=5 else 'prev'))
        block.L(f'select{i}')
        block.I('ldr r0, [r4, #0x7c]')
        block.I(f'movw r1, #{radio}')
        block.I('bl #@check')
        block.I('pop {r4, lr}')
        block.I('b #@exit')
    ext=dict(G=anc.G, getpage=e.plt_stub('_ZNK13ZKSlideWindow14getCurrentPageEv'),
             next=e.plt_stub('_ZN13ZKSlideWindow14turnToNextPageEb'),
             prev=e.plt_stub('_ZN13ZKSlideWindow14turnToPrevPageEb'),
             check=e.plt_stub('_ZN12ZKRadioGroup12setCheckedIDEi'),exit=0x22a30c)
    blob,labels=block.build(base,ext)
    out=bytearray(data+blob)
    for table in TABLES:
        for i in range(8):
            struct.pack_into('<I',out,table+4*i,b_word(14,table+4*i,labels[f'item{i}']))
    phoff=struct.unpack_from('<I',out,0x1c)[0]
    entsize=struct.unpack_from('<H',out,0x2a)[0]
    struct.pack_into('<II',out,phoff+index*entsize+16,p[4]+len(blob),p[5]+len(blob))
    return bytes(out)
