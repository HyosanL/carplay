"""Keep the shared rotary frame on the active slide; use existing link routes."""
import struct
from capstone import Cs,CS_ARCH_ARM,CS_MODE_ARM
from mods.elf32 import Elf
from mods.menu_port import Block,b_word
from mods.menu_anchors import find_anchors,widget_offsets


def patch(data,pristine,dispatch,*,independent=False,focus_overlay=False):
    e=Elf(data);old=Elf(pristine);anc=find_anchors(old);_,_,activity_off=widget_offsets(old)
    base=e.load_end();b=Block();ext={'dispatch':dispatch,'G':anc.G,'activity':anc.G+activity_off,
        'checked':e.plt_stub('_ZN12ZKRadioGroup12setCheckedIDEi'),
        'getid':e.plt_stub('_ZNK6ZKBase5getIDEv'),'exit':anc.common_exit}
    # Before every existing hover-selection call, repair its coordinate space.
    # Preserve all original args/flags/VFP and the original return address.
    b.L('checked_hook');b.I('push {r0-r12, lr}');b.I('vpush {d0-d7}')
    frame=16 if focus_overlay else 8
    b.I('mrs r12, cpsr');b.I(f'sub sp, sp, #{frame}');b.I('str r12, [sp]')
    b.I('vmrs r12, fpscr');b.I('str r12, [sp, #4]')
    b.G(4,'G');b.I('ldr r4, [r4, #0x7c]');b.I('cmp r4, #0');b.I('beq #@checked_done')
    b.I('cmp r0, r4');b.I('bne #@checked_done');b.G(1,'activity');b.I('ldr r1, [r1]')
    if focus_overlay:
        # Native action45 receives {activity, requested checkedID}; do NOT
        # rediscover an internal RadioButton as a stand-alone ZKBase control.
        b.I('str r1, [sp, #8]');b.I('ldr r2, [sp, #84]');b.I('str r2, [sp, #12]')
        b.I('add r1, sp, #8');b.I('mov r0, #45');b.I('bl #@dispatch')
    else:
        b.I('mov r0, #42');b.I('bl #@dispatch')
    b.L('checked_done');b.I('ldr r12, [sp, #4]');b.I('vmsr fpscr, r12')
    b.I('ldr r12, [sp]');b.I('msr cpsr_f, r12');b.I(f'add sp, sp, #{frame}')
    b.I('vpop {d0-d7}');b.I('pop {r0-r12, lr}');b.I('b #@checked')
    # The visible navigation tile is itself a direct connected-link entry.
    entry=old.sym('_ZN12mainActivity16onSlideItemClickEP13ZKSlideWindowi')
    assert e.u32(entry)==old.u32(entry)
    ins=next(Cs(CS_ARCH_ARM,CS_MODE_ARM).disasm(old.data[entry:entry+4],entry))
    assert ins.mnemonic=='push'
    b.L('tile_hook');b.I('push {r0-r4, lr}');b.I('cmp r2, #1');b.I('bne #@tile_original')
    b.I('mov r0, r1');b.I('bl #@getid');b.I('movw r1, #30001');b.I('cmp r0, r1')
    b.I('bne #@tile_original');b.I('ldr r1, [sp]');b.I('mov r0, #41');b.I('bl #@dispatch')
    b.I('cmp r0, #0');b.I('beq #@tile_original');b.I('pop {r0-r4, pc}')
    b.L('tile_original');b.I('pop {r0-r4, lr}');b.I(ins.mnemonic+' '+ins.op_str)
    ext['tile_body']=entry+4;b.I('b #@tile_body')
    # iDrive navigation selection follows the same gate; disconnected retains
    # the exact pre-existing submenu branch, including the conditional branch.
    at=next(at for index,at in anc.chain if index==1);word=e.u32(at)
    assert word>>28==0 and (word>>25)&7==5
    imm=word&0xffffff;imm=imm-(1<<24) if imm&0x800000 else imm
    ext['old_navigation']=at+8+imm*4
    b.L('idrive_navigation');b.I('push {r0-r12, lr}');b.G(1,'activity');b.I('ldr r1, [r1]')
    b.I('mov r0, #41');b.I('bl #@dispatch');b.I('cmp r0, #0');b.I('beq #@idrive_original')
    b.I('pop {r0-r12, lr}');b.I('b #@exit')
    b.L('idrive_original');b.I('pop {r0-r12, lr}');b.I('b #@old_navigation')
    blob,labels=b.build(base,ext);out=bytearray(data+blob)
    sites=[]
    for seg in e.phdrs():
        if seg[0]!=1 or not seg[6]&1:continue
        for off in range(seg[1],seg[1]+seg[4]-3,4):
            va=seg[2]+off-seg[1]
            if not (0x220000<=va<0x230000 or off>=len(pristine)):continue
            if struct.unpack_from('<I',data,off)[0]==(b_word(14,va,ext['checked'])|0x1000000):
                struct.pack_into('<I',out,off,b_word(14,va,labels['checked_hook'])|0x1000000);sites.append(va)
    assert sites
    if not independent:
        struct.pack_into('<I',out,entry,b_word(14,entry,labels['tile_hook']))
        struct.pack_into('<I',out,at,b_word(0,at,labels['idrive_navigation']))
    i,p=next((i,p) for i,p in enumerate(e.phdrs()) if p[0]==1 and p[1]+p[4]==len(data))
    struct.pack_into('<II',out,e.u32(0x1c)+i*struct.unpack_from('<H',data,0x2a)[0]+16,p[4]+len(blob),p[5]+len(blob))
    return bytes(out),dict(labels,checked_call_sites=sites)
