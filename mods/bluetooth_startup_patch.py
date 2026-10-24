"""Narrow BT startup/retry diagnostics over pinned OTA instructions.

No fake power state/ACK, raw device opens or service resets. Original worker gets
10s instead of 2.5s to find its own serial node; explicit retry is native-gated
on a previously observed worker failure. Every hook preserves flags/VFP/errno.
"""
import struct
from mods.elf32 import Elf
from mods.menu_port import Block,b_word


def patch(data,pristine,dispatch):
    e=Elf(data);old=Elf(pristine);base=e.load_end();b=Block()
    ext=dict(dispatch=dispatch,errno=e.plt_stub('__errno_location'),fd=0x356248,state=0x6c0a98,
             btinit=old.sym('_ZN2bt4initEv'))
    sites=[(0x13b724,70,'worker_start'),(0x13b9a4,71,'worker_exit'),
           (0x138634,72,'thread_create_failed'),(0x19d1e4,73,'power_click'),
           (0x139a08,74,'serial_write_result'),(0x13e464,75,'power_is'),
           (0x13dc70,76,'power_st'),(0x1399dc,77,'send_entry'),
           (0x13b974,78,'serial_wait_timeout'),(0x13b9b8,79,'serial_open_failed')]
    expected={0x13b724:0xe59f32e4,0x13b9a4:0xe8bd81f0,0x138634:b_word(14,0x138634,ext['errno'])|0x1000000,
              0x19d1e4:0xe59f2038,0x139a08:0xe0440000,0x13e464:0xe545319b,
              0x13dc70:0xe5c31001,0x1399dc:0xe59f303c,
              0x13b974:0xe59f20d0,0x13b9b8:b_word(14,0x13b9b8,ext['errno'])|0x1000000}
    for at,action,label in sites:
        assert e.u32(at)==old.u32(at)==expected[at],(hex(at),hex(e.u32(at)),hex(expected[at]))
        b.L(label);b.I('vpush {d0-d7}');b.I('push {r0-r12, lr}')
        b.I('mrs r12, cpsr');b.I('sub sp, sp, #40');b.I('str r12, [sp]')
        b.I('vmrs r12, fpscr');b.I('str r12, [sp, #4]')
        b.I('bl #@errno');b.I('str r0, [sp, #8]');b.I('ldr r1, [r0]');b.I('str r1, [sp, #12]');b.I('str r1, [sp, #32]')
        b.G(0,'fd');b.I('ldr r0, [r0]');b.I('str r0, [sp, #16]')
        b.G(0,'state');b.I('ldrb r0, [r0, #1]');b.I('str r0, [sp, #20]')
        b.I('ldr r0, [sp, #40]');b.I('str r0, [sp, #24]')
        b.I('ldr r0, [sp, #44]' if action==77 else 'ldr r0, [sp, #56]');b.I('str r0, [sp, #28]')
        b.I(f'mov r0, #{action}');b.I('add r1, sp, #16');b.I('bl #@dispatch')
        if action==73:b.I('cmp r0, #2');b.I('bleq #@btinit')
        b.I('ldr r0, [sp, #8]');b.I('ldr r1, [sp, #12]');b.I('str r1, [r0]')
        b.I('ldr r12, [sp, #4]');b.I('vmsr fpscr, r12');b.I('ldr r12, [sp]');b.I('msr cpsr_f, r12')
        b.I('add sp, sp, #40');b.I('pop {r0-r12, lr}');b.I('vpop {d0-d7}')
        if action in (70,73,77,78):
            register={70:3,73:2,77:3,78:2}[action];imm=old.u32(at)&0xfff;literal=old.u32(at+8+imm)
            b.I(f'movw r{register}, #{literal&65535}');b.I(f'movt r{register}, #{literal>>16}')
        elif action==71:b.I('pop {r4-r8, pc}')
        elif action in (72,79):b.I('bl #@errno');b.G(14,label+'_resume')
        elif action==74:b.I('sub r0, r4, r0')
        elif action==75:b.I('strb r3, [r5, #-411]')
        elif action==76:b.I('strb r1, [r3, #1]')
        if action!=71:ext[label+'_resume']=at+4;b.I('b #@'+label+'_resume')
    blob,labels=b.build(base,ext);out=bytearray(data+blob)
    for at,action,label in sites:struct.pack_into('<I',out,at,b_word(14,at,labels[label]))
    # Original compare is count >499; keep its exact control flow and poll5ms.
    assert e.u32(0x13b894)==old.u32(0x13b894)==0xe30061f3
    from keystone import Ks,KS_ARCH_ARM,KS_MODE_ARM
    instruction,_=Ks(KS_ARCH_ARM,KS_MODE_ARM).asm('movw r6, #1999',0x13b894)
    out[0x13b894:0x13b898]=bytes(instruction)
    i,p=next((i,p) for i,p in enumerate(e.phdrs()) if p[0]==1 and p[1]+p[4]==len(data))
    struct.pack_into('<II',out,e.u32(0x1c)+i*struct.unpack_from('<H',data,0x2a)[0]+16,p[4]+len(blob),p[5]+len(blob))
    return bytes(out),dict(labels,sites=sites,wait_ms=10000)
