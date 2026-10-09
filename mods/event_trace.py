"""Passive ARM diagnostic hooks. No protocol/brightness behavior changes."""
import struct
from mods.elf32 import Elf
from mods.menu_port import Block, b_word


def apply(data, dispatch):
    e = Elf(data)
    i, p = next((i,p) for i,p in enumerate(e.phdrs()) if p[0]==1 and p[1]+p[4]==len(data))
    assert p[4] == p[5]
    base=p[2]+p[4]; b=Block(); ext={'dispatch':dispatch}; hooks=[]
    targets=[('__android_log_print',23,0),
             ('_ZN16BrightnessHelper13setBrightnessEi',26,1),
             ('_ZN3sys7setting14set_brightnessEi',26,2),
             ('_ZN2lk19set_link_night_modeEb',26,3),
             ('_ZN16BrightnessHelper9screenOffEv',26,4),
             ('_ZN16BrightnessHelper8screenOnEv',26,5),
             ('_ZN16BrightnessHelper12backlightOffEv',26,6),
             ('_ZN16BrightnessHelper11backlightOnEv',26,7),
             ('fopen',26,8),('access',26,9),
             ('_ZN7BaseApp13registerTimerEii',26,10),
             ('_ZN10ZKTextView9setTextTrEPKc',26,11),
             ('_ZN7BaseApp15unregisterTimerEi',26,12)]
    for index,(name,action,code) in enumerate(targets):
        target=e.plt().get(name) or e.sym(name); label=f'call_{index}'; ext[f'original_{index}']=target
        sites=[]
        for _,seg in enumerate(e.phdrs()):
            if seg[0]!=1 or not seg[6]&1: continue
            # The original executable LOAD also contains non-code tables and
            # rodata. Never rewrite a coincidental branch word in those bytes.
            if seg[1]==0:
                _,start,size=e.sections['.text'];stop=start+size
            else:start,stop=seg[1],seg[1]+seg[4]
            for off in range(start,stop-3,4):
                va=seg[2]+off-seg[1]
                if struct.unpack_from('<I',data,off)[0]==(b_word(14,va,target)|0x01000000):sites.append((off,va))
        b.L(label)
        if action==23:
            # Saved r3 directly precedes caller stack args: a contiguous ARM va_list.
            b.I('push {r3}');b.I('push {r0-r2, r4-r12, lr}');b.I('sub sp, sp, #16')
            for offset in (0,4,8):
                b.I(f'ldr r4, [sp, #{16+offset}]');b.I(f'str r4, [sp, #{offset}]')
            b.I('add r4, sp, #68');b.I('str r4, [sp, #12]')
            b.I('mov r0, #23');b.I('mov r1, sp');b.I('bl #@dispatch')
            b.I('add sp, sp, #16');b.I('pop {r0-r2, r4-r12, lr}');b.I('pop {r3}')
        else:
            b.I('push {r0-r12, lr}');b.I('sub sp, sp, #8')
            b.I(f'mov r4, #{code}');b.I('str r4, [sp]');b.I('mov r0, #26');b.I('mov r1, sp');b.I('bl #@dispatch')
            b.I('add sp, sp, #8');b.I('pop {r0-r12, lr}')
        b.I(f'b #@original_{index}')
        hooks.extend((off,va,label) for off,va in sites)
    for name,action,label in [('_Z13parseProtocoliPKhj',25,'rx_entry'),('_Z14sendProtocolToihPKht',24,'tx_entry'),('_ZN11UartContext4sendEPKhj',29,'wire_entry')]:
        va=e.sym(name); first=e.u32(va)
        b.L(label);b.I('push {r0-r12, lr}');b.I(f'mov r0, #{action}');b.I('mov r1, sp');b.I('bl #@dispatch');b.I('pop {r0-r12, lr}')
        if action==25:
            assert first==0xe3500005; b.I('cmp r0, #5')
        elif action==24:
            assert first==0xe59fc0d4
            value=e.u32(va+8+0xd4)
            b.I(f'movw r12, #{value & 65535}');b.I(f'movt r12, #{value >> 16}')
        else:
            assert va==0x1189d4 and first==0xe92d4070
            b.I('push {r4-r6, lr}')
        ext[f'{label}_return']=va+4;b.I(f'b #@{label}_return')
        hooks.append((va,va,label)) # verified text VA equals file offset
    # Audited OTA CAN file selection/open/read/size and start branches. Exclude
    # the byte-copy loop: tracing every firmware byte would perturb timing.
    sites=[0x1189e4,0x1189f8,0x267f8c,0x267fa0,0x267fb8,0x267fd0,0x2680bc,0x2680d8,
           0x268174,0x268230,0x268254,0x268364,
           0x269c0c,0x269cb0,0x269cc8,0x2754c4,0x2754d8,
           0x275068,0x27507c,0x2756dc,0x2756f0,
           0x26b51c,0x26b654,0x26b660]
    for va in sites:
        word=e.u32(va);assert word&0x0f000000==0x0a000000 and word>>28<14,(hex(va),hex(word))
        displacement=word&0xffffff
        if displacement&0x800000:displacement-=0x1000000
        target=va+8+displacement*4;label=f'branch_{va:x}'
        b.L(label);b.I('vpush {d0-d7}');b.I('push {r0-r12, lr}');b.I('mrs r12, CPSR');b.I('sub sp, sp, #16');b.I('str r12, [sp, #4]')
        b.I('vmrs r12, FPSCR');b.I('str r12, [sp, #8]')
        b.I(f'movw r12, #{va&65535}');b.I(f'movt r12, #{va>>16}');b.I('str r12, [sp]')
        b.I('mov r0, #27');b.I('mov r1, sp');b.I('bl #@dispatch')
        b.I('ldr r12, [sp, #8]');b.I('vmsr FPSCR, r12');b.I('ldr r12, [sp, #4]');b.I('msr CPSR_f, r12');b.I('add sp, sp, #16');b.I('pop {r0-r12, lr}');b.I('vpop {d0-d7}')
        conditions=['eq','ne','hs','lo','mi','pl','vs','vc','hi','ls','ge','lt','gt','le']
        ext[label+'_target']=target;ext[label+'_fallthrough']=va+4
        b.I(f'b{conditions[word>>28]} #@{label}_target');b.I(f'b #@{label}_fallthrough')
        hooks.append((va,va,label))
    # settings onTimer's first instruction is position independent.
    va=e.sym('_ZN16settingsActivity7onTimerEi');assert e.u32(va)==0xe1a00001
    b.L('timer_entry');b.I('push {r0-r12, lr}');b.I('mov r0, #28');b.I('mov r1, sp');b.I('bl #@dispatch');b.I('pop {r0-r12, lr}')
    b.I('mov r0, r1');ext['timer_return']=va+4;b.I('b #@timer_return');hooks.append((va,va,'timer_entry'))
    blob,labels=b.build(base,ext);blob+=bytes(-len(blob)%4);out=bytearray(data+blob)
    for off,va,label in hooks:
        link=0 if label.endswith('_entry') or label.startswith('branch_') else 0x01000000
        struct.pack_into('<I',out,off,b_word(14,va,labels[label])|link)
    phoff=struct.unpack_from('<I',out,0x1c)[0];entsize=struct.unpack_from('<H',out,0x2a)[0]
    struct.pack_into('<II',out,phoff+i*entsize+16,p[4]+len(blob),p[5]+len(blob))
    return bytes(out),labels
