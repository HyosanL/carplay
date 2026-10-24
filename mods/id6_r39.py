"""Independent connected shortcut in the existing six-item iDrive ring.

Keep G.menu=1 while the extra shortcut is selected. Direction-aware native
state inserts it between navigation and communication, without changing any
submenu's item indices or swallowing the original navigation action.
"""
import struct
from capstone import Cs,CS_ARCH_ARM,CS_MODE_ARM
from mods.elf32 import Elf
from mods.menu_port import Block,b_word
from mods.menu_anchors import find_anchors,widget_offsets
from mods.id6_grid import TABLES
from mods.id6_home_polish import patch as focus_patch


def target(word,at):
    n=word&0xffffff
    return at+8+(n-(1<<24) if n&0x800000 else n)*4


def patch(data,pristine,dispatch,*,focus_overlay=False):
    data,focus=focus_patch(data,pristine,dispatch,independent=True,focus_overlay=focus_overlay)
    e=Elf(data);old=Elf(pristine);anc=find_anchors(old);_,_,off=widget_offsets(old)
    base=e.load_end();b=Block();ext=dict(dispatch=dispatch,G=anc.G,activity=anc.G+off,
        checked=e.plt_stub('_ZN12ZKRadioGroup12setCheckedIDEi'),exit=anc.common_exit)
    for i in range(6):
        ext[f'grid{i}']=target(e.u32(TABLES[0]+4*i),TABLES[0]+4*i)
        assert all(target(e.u32(t+4*i),t+4*i)==ext[f'grid{i}'] for t in TABLES)
    for direction in range(2):
        for i in range(8):
            name=f'rotate{direction}_{i}';b.L(name);b.I('push {r0-r12, lr}')
            b.G(1,'activity');b.I('ldr r1, [r1]');b.I(f'mov r0, #{50+direction*8+i}')
            b.I('bl #@dispatch');b.I('cmp r0, #6');b.I('beq #@shortcut')
            for j in range(6):b.I(f'cmp r0, #{j}');b.I(f'beq #@select{j}')
            # Not on the home page: preserve the original per-direction target.
            ext[f'fallback{direction}_{i}']=target(e.u32(TABLES[direction]+4*i),TABLES[direction]+4*i)
            b.I('pop {r0-r12, lr}');b.I(f'b #@fallback{direction}_{i}')
    for i in range(6):
        b.L(f'select{i}');b.G(4,'G');b.I(f'mov r0, #{i}');b.I(f'str r0, [r4, #{anc.menu_field_off}]')
        b.I('pop {r0-r12, lr}');b.I(f'b #@grid{i}')
    b.L('shortcut');b.G(4,'G');b.I('mov r0, #1');b.I(f'str r0, [r4, #{anc.menu_field_off}]')
    b.I('ldr r0, [r4, #0x7c]');b.I('movw r1, #22011');b.I('bl #@checked')
    b.I('pop {r0-r12, lr}');b.I('b #@exit')
    # The original selector already distinguishes submenus. Check the new
    # logical shortcut first; normal navigation continues through that selector.
    ext['selector']=target(e.u32(anc.chain_load),anc.chain_load)
    b.L('press');b.I('push {r0-r12, lr}');b.G(1,'activity');b.I('ldr r1, [r1]')
    b.I('mov r0, #44');b.I('bl #@dispatch');b.I('cmp r0, #0');b.I('pop {r0-r12, lr}')
    b.I('bne #@exit');b.I('b #@selector')
    # Touching any slide item cancels the separate jog shortcut, never hijacks it.
    entry=old.sym('_ZN12mainActivity16onSlideItemClickEP13ZKSlideWindowi')
    ins=next(Cs(CS_ARCH_ARM,CS_MODE_ARM).disasm(old.data[entry:entry+4],entry))
    assert ins.mnemonic=='push' and e.u32(entry)==old.u32(entry)
    b.L('touch');b.I('push {r0-r12, lr}');b.I('mov r1, r0');b.I('mov r0, #43');b.I('bl #@dispatch')
    b.I('pop {r0-r12, lr}');b.I(ins.mnemonic+' '+ins.op_str);ext['touch_body']=entry+4;b.I('b #@touch_body')
    blob,labels=b.build(base,ext);out=bytearray(data+blob)
    for direction,t in enumerate(TABLES):
        for i in range(8):struct.pack_into('<I',out,t+4*i,b_word(14,t+4*i,labels[f'rotate{direction%2}_{i}']))
    struct.pack_into('<I',out,anc.chain_load,b_word(14,anc.chain_load,labels['press']))
    struct.pack_into('<I',out,entry,b_word(14,entry,labels['touch']))
    i,p=next((i,p) for i,p in enumerate(e.phdrs()) if p[0]==1 and p[1]+p[4]==len(data))
    struct.pack_into('<II',out,e.u32(0x1c)+i*struct.unpack_from('<H',data,0x2a)[0]+16,p[4]+len(blob),p[5]+len(blob))
    return bytes(out),dict(labels,**{k:v for k,v in focus.items() if k.startswith('checked')})
