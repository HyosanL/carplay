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


def patch_grid(data, pristine, *, cols=5, item_count=8):
    if cols not in (3, 4, 5):
        raise ValueError('Only 3/4/5-column layouts are supported')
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
    if item_count not in (6,8):raise ValueError('Unsupported menu count')
    for i,radio in enumerate(RADIOS):
        block.L(f'item{i}')
        block.I('push {r4, lr}')
        block.G(4,'G')
        block.I('ldr r0, [r4, #0x90]')
        block.I('bl #@getpage')
        if cols == 3:
            # Three pages: jumping from page 0 to 2 requires two turns.
            # Branch on the initial page instead of assuming turn is synchronous.
            for current in range(3):
                block.I(f'cmp r0, #{current}')
                block.I(f'beq #@from{i}_{current}')
            block.I(f'b #@select{i}')
            for current in range(3):
                block.L(f'from{i}_{current}')
                for _ in range(abs(i//cols-current)):
                    block.I('ldr r0, [r4, #0x90]')
                    block.I('mov r1, #0')
                    block.I('bl #@'+('next' if i//cols>current else 'prev'))
                block.I(f'b #@select{i}')
        else:
            block.I(f'cmp r0, #{i//cols}')
            block.I(f'beq #@select{i}')
            block.I('ldr r0, [r4, #0x90]')
            block.I('mov r1, #0')
            block.I('bl #@'+('next' if i>=cols else 'prev'))
        block.L(f'select{i}')
        block.I('ldr r0, [r4, #0x7c]')
        block.I(f'movw r1, #{radio}')
        block.I('bl #@check')
        block.I('pop {r4, lr}')
        block.I('b #@exit')
    if item_count==6:
        for target in (0,5):
            block.L(f'wrap{target}')
            block.I('push {r4, lr}');block.G(4,'G')
            block.I(f'mov r0, #{target}')
            block.I(f'str r0, [r4, #{anc.menu_field_off}]')
            block.I('pop {r4, lr}');block.I(f'b #@item{target}')
    ext=dict(G=anc.G, getpage=e.plt_stub('_ZNK13ZKSlideWindow14getCurrentPageEv'),
             next=e.plt_stub('_ZN13ZKSlideWindow14turnToNextPageEb'),
             prev=e.plt_stub('_ZN13ZKSlideWindow14turnToPrevPageEb'),
             check=e.plt_stub('_ZN12ZKRadioGroup12setCheckedIDEi'),exit=0x22a30c)
    blob,labels=block.build(base,ext)
    out=bytearray(data+blob)
    for direction,table in enumerate(TABLES):
        for i in range(8):
            name=(f'wrap{5 if direction%2==0 else 0}' if item_count==6 and i>=6 else f'item{i}')
            struct.pack_into('<I',out,table+4*i,b_word(14,table+4*i,labels[name]))
    phoff=struct.unpack_from('<I',out,0x1c)[0]
    entsize=struct.unpack_from('<H',out,0x2a)[0]
    struct.pack_into('<II',out,phoff+index*entsize+16,p[4]+len(blob),p[5]+len(blob))
    return bytes(out)
