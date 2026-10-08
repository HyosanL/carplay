"""Verified OTA call-site adapter to the freestanding native helper."""
import struct
from mods.elf32 import Elf
from mods.menu_port import Block,b_word


def apply(data,pristine,screen):
    e=Elf(data);old=Elf(pristine)
    i,p=next((i,p) for i,p in enumerate(e.phdrs()) if p[0]==1 and p[1]+p[4]==len(data))
    base=p[2]+p[4];b=Block()
    for name,action in [('start',1),('stop',2),('blank',4),('wake',5)]:
        b.L(name)
        b.I('mov r1, r0' if action>=4 else 'mov r1, #0')
        b.I(f'mov r0, #{action}');b.I('b #@dispatch')
    b.L('dispatch');b.I('push {r0-r8, lr}');b.I('sub sp, sp, #416')
    b.I('mov r4, r0');b.I('mov r5, r1');b.G(6,'cache');b.I('ldr r8, [r6]')
    b.I('cmp r8, #0');b.I('bne #@invoke')
    b.I('mov r0, #0');b.G(1,'dladdr_name');b.I('bl #@dlsym')
    b.I('cmp r0, #0');b.I('beq #@fail');b.I('mov r7, r0')
    b.G(0,'owner');b.I('mov r1, sp');b.I('blx r7')
    b.I('cmp r0, #0');b.I('beq #@fail');b.I('ldr r1, [sp]')
    b.I('add r0, sp, #32');b.I('mov r2, #0');b.I('mov r3, #0')
    b.L('copy_owner');b.I('cmp r2, #352');b.I('bhs #@fail')
    b.I('ldrb r7, [r1, r2]');b.I('strb r7, [r0, r2]')
    b.I('cmp r7, #0');b.I('beq #@basename');b.I('cmp r7, #47')
    b.I('addeq r3, r2, #1');b.I('add r2, r2, #1');b.I('b #@copy_owner')
    b.L('basename');b.I('cmp r3, #0');b.I('beq #@fail');b.I('add r0, r0, r3')
    b.G(1,'helper');b.I('mov r2, #0')
    b.L('copy_name');b.I('ldrb r3, [r1, r2]');b.I('strb r3, [r0, r2]')
    b.I('add r2, r2, #1');b.I('cmp r3, #0');b.I('bne #@copy_name')
    b.I('add r0, sp, #32');b.I('mov r1, #2');b.I('bl #@dlopen')
    b.I('cmp r0, #0');b.I('beq #@fail');b.G(1,'entry');b.I('bl #@dlsym')
    b.I('cmp r0, #0');b.I('beq #@fail');b.I('mov r8, r0');b.I('str r8, [r6]')
    b.L('invoke');b.I('mov r0, r4');b.I('mov r1, r5');b.G(2,'dlsym')
    b.I('blx r8');b.I('b #@ret')
    b.L('fail');b.G(0,'failure');b.G(1,'wb');b.I('bl #@fopen')
    b.I('cmp r0, #0');b.I('beq #@zero');b.I('mov r7, r0')
    b.I('mov r3, r0');b.G(0,'error');b.I('mov r1, #1');b.I('mov r2, #29')
    b.I('bl #@fwrite');b.I('mov r0, r7');b.I('bl #@fclose')
    b.L('zero');b.I('mov r0, #0')
    b.L('ret');b.I('str r0, [sp, #416]');b.I('add sp, sp, #416');b.I('pop {r0-r8, pc}')
    ext={n:e.plt_stub(n) for n in ('dlsym','dlopen','fopen','fwrite','fclose')}
    ext['owner']=old.sym('_Z13parseProtocoliPKhj')
    strings=dict(dladdr_name=b'dladdr\0',helper=b'libid6native.so\0',entry=b'id6_native\0',
                 failure=b'/tmp/id6-native-load.status\0',wb=b'wb\0',error=b'ERROR: native helper load failed\n\0',cache=bytes(4))
    probe,_=b.build(base,{**ext,**{k:base for k in strings}});tail=bytearray()
    for k,v in strings.items():
        tail+=bytes(-len(tail)%4);ext[k]=base+len(probe)+len(tail);tail+=v
    blob,labels=b.build(base,ext);blob+=tail;blob+=bytes(-len(blob)%4)
    out=bytearray(data+blob)
    # All original factory command call sites, not arbitrary system() calls.
    for original,name in [(b'logcat -v time > /tmp/t113.log\0','start'),
                          (b'cp /tmp/t113.log /mnt/usbotg/\0','stop')]:
        hits=old.find_all(original);assert len(hits)==1
        refs=old.pc_refs(hits[0]);assert refs
        for ldr,add,reg in refs:
            assert reg==0
            sites=[at for at in range(add+4,add+16,4) if
                   old.u32(at) in (b_word(14,at,old.plt_stub('system')),
                                   b_word(14,at,old.plt_stub('system'))|0x01000000)]
            assert len(sites)==1
            at=sites[0];assert e.u32(at)==old.u32(at)
            struct.pack_into('<I',out,at,b_word(14,at,labels[name])|(old.u32(at)&0x01000000))
    rewired=[]
    for at in range(len(pristine),len(pristine)+screen.cave_size,4):
        for target,name in [(screen.addr.backlight_off,'blank'),(screen.addr.backlight_on,'wake')]:
            va=screen.cave_va+at-len(pristine)
            if e.u32(at)==b_word(14,va,target)|0x01000000:
                struct.pack_into('<I',out,at,b_word(14,va,labels[name])|0x01000000)
                rewired.append(name)
    assert sorted(rewired)==['blank','wake'],rewired
    phoff=struct.unpack_from('<I',out,0x1c)[0];size=struct.unpack_from('<H',out,0x2a)[0]
    struct.pack_into('<II',out,phoff+i*size+16,p[4]+len(blob),p[5]+len(blob))
    labels['cache']=ext['cache'];return bytes(out),labels
