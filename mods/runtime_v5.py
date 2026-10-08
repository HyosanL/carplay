"""Bounded native RX file capture and a narrowly scoped low-brightness taper."""
import struct
from mods.elf32 import Elf
from mods.menu_port import Block, b_word


def apply(data, *, native_dispatch=None):
    e=Elf(data)
    parser=e.sym('_Z13parseProtocoliPKhj'); hook=parser+0x1dc
    assert e.u32(hook)==(b_word(14,hook,e.plt_stub('__android_log_print'))|0x01000000)
    assert e.u32(0x121550)==0xe1a01005, 'Unknown physical brightness callsite'
    i,p=next((i,p) for i,p in enumerate(e.phdrs()) if p[0]==1 and p[1]+p[4]==len(data))
    assert p[4]==p[5]
    base=p[2]+p[4]
    b=Block()
    b.L('rx'); b.I('push {r0-r8, lr}')
    b.I('bl #@androidlog')
    b.I('cmp r9, #4096'); b.I('bhi #@done')
    if native_dispatch is None:
        b.G(0,'enabled');b.I('mov r1, #0');b.I('bl #@access')
        b.I('cmp r0, #0');b.I('bne #@done')
    else:
        b.I('mov r0, #3');b.I('mov r1, #0');b.I('bl #@native_dispatch')
        b.I('cmp r0, #0');b.I('beq #@done')
    b.G(0,'path');b.G(1,'mode');b.I('bl #@fopen')
    b.I('cmp r0, #0');b.I('beq #@done');b.I('mov r5, r0')
    b.I('mov r1, #0');b.I('mov r2, #2');b.I('bl #@fseek')
    b.I('cmp r0, #0');b.I('bne #@close')
    b.I('mov r0, r5');b.I('bl #@ftell')
    b.I('cmp r0, #0');b.I('blt #@close')
    b.I('add r7, r9, r9, lsl #1')
    # Reserve 32 bytes for an epoch timestamp, tag and newline (bounded uint32).
    b.I('add r0, r0, r7');b.I('add r0, r0, #32')
    b.I('cmp r0, #0x400000');b.I('bhi #@close')
    b.I('mov r0, #0');b.I('bl #@time');b.I('mov r2, r0')
    b.I('mov r0, r5');b.G(1,'timestamp');b.I('bl #@fprintf')
    b.I('ldr r0, [sp, #12]');b.I('mov r1, #1');b.I('mov r2, r7');b.I('mov r3, r5')
    b.I('bl #@fwrite')
    b.G(0,'newline');b.I('mov r1, #1');b.I('mov r2, #1');b.I('mov r3, r5');b.I('bl #@fwrite')
    b.L('close');b.I('mov r0, r5');b.I('bl #@fclose')
    b.L('done');b.I('pop {r0-r8, pc}')
    b.L('dim');b.I('mov r1, r5');b.I('cmp r5, #40');b.I('moveq r1, #38')
    b.I('cmp r5, #41');b.I('moveq r1, #40');b.I('b #@dimreturn')
    ext={n:e.plt_stub(n) for n in ('access','fopen','fseek','ftell','fwrite','fclose','time','fprintf')}
    ext.update(androidlog=e.plt_stub('__android_log_print'),dimreturn=0x121554)
    if native_dispatch is not None:ext['native_dispatch']=native_dispatch
    strings={'enabled':b'/tmp/id6-rx-enabled\0','path':b'/tmp/id6-rx.log\0','mode':b'ab\0','newline':b'\n\0',
             'timestamp':b'[%u] zkgui: \0'}
    # Determine block length; literal values do not affect its size.
    probe,_=b.build(base,{**ext,**{k:base for k in strings}})
    tail=bytearray()
    for k,v in strings.items(): ext[k]=base+len(probe)+len(tail);tail.extend(v)
    blob,labels=b.build(base,ext);blob+=tail
    blob+=bytes(-len(blob)%4)
    out=bytearray(data+blob)
    struct.pack_into('<I',out,hook,b_word(14,hook,labels['rx'])|0x01000000)
    struct.pack_into('<I',out,0x121550,b_word(14,0x121550,labels['dim']))
    phoff=struct.unpack_from('<I',out,0x1c)[0];entsize=struct.unpack_from('<H',out,0x2a)[0]
    struct.pack_into('<II',out,phoff+i*entsize+16,p[4]+len(blob),p[5]+len(blob))
    return bytes(out),labels
