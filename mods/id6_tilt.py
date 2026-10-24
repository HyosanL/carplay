"""Horizontal iDrive tilt, after each original active-activity/transition gate.

Archived 0x267 byte3 8x -> key43(left), 2x -> key44(right). These are NOT
rotation keys46/47. Native action85 validates kind/phase and suppresses holds.
"""
import struct
from mods.elf32 import Elf
from mods.menu_port import Block,b_word
from mods.menu_anchors import find_anchors,widget_offsets
from mods.id6_settings_jog import global_base


def patch(data,pristine,dispatch,*,left_home=False):
    e=Elf(data);old=Elf(pristine);base=e.load_end();b=Block()
    anc=find_anchors(old);_,_,activity_off=widget_offsets(old);g=global_base(old)
    ext={'dispatch':dispatch,'sg':g,'mg':anc.G,'ma':anc.G+activity_off,
         's_done':0x26b290,'s_enter':0x26bb84,'s_back':0x26bc38,'s_home':0x26de14,
         'm_done':anc.common_exit,'check':e.plt_stub('_ZN12ZKRadioGroup12setCheckedIDEi')}
    sites=[(0x26b300,'s','r6',0xe5d6900c),(0x22aa70,'m','r4',0xe5d4600c)]

    def save():
        b.I('vpush {d0-d7}');b.I('push {r0-r12, lr}');b.I('mrs r12, cpsr')
        b.I('sub sp, sp, #24');b.I('str r12, [sp]');b.I('vmrs r12, fpscr');b.I('str r12, [sp, #4]')

    def restore():
        b.I('ldr r12, [sp, #4]');b.I('vmsr fpscr, r12');b.I('ldr r12, [sp]');b.I('msr cpsr_f, r12')
        b.I('add sp, sp, #24');b.I('pop {r0-r12, lr}');b.I('vpop {d0-d7}')

    for at,kind,proto,expected in sites:
        assert e.u32(at)==old.u32(at)==expected,(hex(at),hex(e.u32(at)))
        b.L(kind);save()
        if kind=='s':b.G(3,'sg');b.I('ldr r1, [r3, #0x460]')
        else:b.G(1,'ma');b.I('ldr r1, [r1]')
        b.I('str r1, [sp, #8]');b.I(f'str {proto}, [sp, #12]')
        b.I(f'mov r2, #{1 if kind=="s" else 0}');b.I('str r2, [sp, #16]')
        b.I('mov r0, #85');b.I('add r1, sp, #8');b.I('bl #@dispatch')
        b.I('cmp r0, #0');b.I('beq #@'+kind+'_fallback')
        b.I('cmp r0, #2');b.I('beq #@'+kind+'_done_local')
        if kind=='s':
            b.G(3,'sg');b.I('ldrb r2, [r3, #0x385]');b.I('cmp r0, #1')
            b.I('bne #@s_left');b.I('cmp r2, #0');b.I('bne #@s_done_local')
            restore();b.G(3,'sg');b.I('b #@s_enter')
            b.L('s_left');b.I('cmp r2, #0');b.I('beq #@'+('s_home_local' if left_home else 's_done_local'))
            restore();b.I('b #@s_back')
            if left_home:
                b.L('s_home_local');restore();b.G(3,'sg');b.I('mov r2, #0');b.I('b #@s_home')
        else:
            b.I('cmp r0, #1');b.I('moveq r0, #31');b.I('movne r0, #30')
            b.I('str r0, [sp, #20]');b.I('ldr r1, [sp, #8]');b.I('bl #@dispatch')
            b.I('cmp r0, #0');b.I('beq #@m_done_local')
            b.I('ldr r2, [sp, #20]');b.I('cmp r2, #31');b.I('moveq r2, #3');b.I('movne r2, #0')
            b.G(3,'mg');b.I('str r2, [r3, #220]')
            b.I('add r2, r2, #22016');b.I('sub r2, r2, #15') # 22001 + index
            b.I('str r2, [sp, #12]');b.I('mov r0, #45');b.I('add r1, sp, #8');b.I('bl #@dispatch')
            b.G(3,'mg');b.I('ldr r0, [r3, #0x7c]');b.I('ldr r1, [sp, #12]');b.I('bl #@check')
        b.L(kind+'_done_local');restore();b.I('b #@'+kind+'_done')
        b.L(kind+'_fallback');restore()
        b.I(f'ldrb {"sb" if kind=="s" else "r6"}, [{proto}, #0xc]')
        ext[kind+'_resume']=at+4;b.I('b #@'+kind+'_resume')
    blob,labels=b.build(base,ext);out=bytearray(data+blob)
    for at,kind,_,_ in sites:struct.pack_into('<I',out,at,b_word(14,at,labels[kind]))
    i,p=next((i,p) for i,p in enumerate(e.phdrs()) if p[0]==1 and p[1]+p[4]==len(data))
    struct.pack_into('<II',out,e.u32(0x1c)+i*struct.unpack_from('<H',data,0x2a)[0]+16,p[4]+len(blob),p[5]+len(blob))
    return bytes(out),dict(labels,settings_global=g,main_global=anc.G,sites=sites)
