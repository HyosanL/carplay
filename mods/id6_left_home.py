"""Use main's already-registered protocol listener for native-page left home.

main::onCreate registers it; onPause only removes the global touch listener,
NOT this protocol callback. Handle only native whitelist pages, never phone
projection, calls, camera, password/keyboards or factory/update activities.
"""
import struct
from mods.elf32 import Elf
from mods.menu_port import Block,b_word
from mods.menu_anchors import find_anchors,widget_offsets


def patch(data,pristine,dispatch):
    e=Elf(data);old=Elf(pristine);anc=find_anchors(old);_,_,off=widget_offsets(old)
    at=0x22a2f0;instance=e.plt_stub('_ZN13EasyUIContext11getInstanceEv')
    assert old.u32(at)==e.u32(at)==b_word(14,at,instance)|0x1000000
    b=Block();base=e.load_end();ext={'dispatch':dispatch,'ma':anc.G+off,'done':anc.common_exit,
        'original':instance,'resume':at+4,'find':e.plt_stub('_ZN7BaseApp15findControlByIDEi'),
        'click':e.sym('_ZN12mainActivity16onSlideItemClickEP13ZKSlideWindowi')}
    b.L('entry');b.I('vpush {d0-d7}');b.I('push {r0-r12, lr}');b.I('mrs r12, cpsr')
    b.I('sub sp, sp, #24');b.I('str r12, [sp]');b.I('vmrs r12, fpscr');b.I('str r12, [sp, #4]')
    b.G(1,'ma');b.I('ldr r1, [r1]');b.I('str r1, [sp, #8]');b.I('str r4, [sp, #12]')
    b.I('mov r0, #87');b.I('add r1, sp, #8');b.I('bl #@dispatch');b.I('cmp r0, #0');b.I('beq #@fallback')
    b.I('cmp r0, #1');b.I('beq #@handled')
    b.I('str r0, [sp, #16]');b.I('mov r1, r0');b.I('ldr r0, [sp, #8]');b.I('bl #@find')
    b.I('cmp r0, #0');b.I('beq #@handled');b.I('mov r1, r0');b.I('ldr r0, [sp, #8]')
    b.I('ldr r2, [sp, #16]');b.I('movw r3, #30002');b.I('cmp r2, r3');b.I('moveq r2, #3');b.I('movne r2, #2');b.I('bl #@click')
    def restore():
        b.I('ldr r12, [sp, #4]');b.I('vmsr fpscr, r12');b.I('ldr r12, [sp]');b.I('msr cpsr_f, r12')
        b.I('add sp, sp, #24');b.I('pop {r0-r12, lr}');b.I('vpop {d0-d7}')
    b.L('handled');restore();b.I('b #@done')
    b.L('fallback');restore();b.I('bl #@original');b.I('b #@resume')
    blob,labels=b.build(base,ext);out=bytearray(data+blob);struct.pack_into('<I',out,at,b_word(14,at,labels['entry']))
    i,p=next((i,p) for i,p in enumerate(e.phdrs()) if p[0]==1 and p[1]+p[4]==len(data))
    struct.pack_into('<II',out,e.u32(0x1c)+i*struct.unpack_from('<H',data,0x2a)[0]+16,p[4]+len(blob),p[5]+len(blob))
    return bytes(out),dict(labels,site=at)
