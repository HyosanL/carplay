"""Embed import-free PIC runtime and audited ARM hooks in pinned libiap.

No new ELF dependencies/exports, guessed live pointers, or authentication edits.
The original application's CarPlay queue and iAP callback are retained.
"""
import struct
from mods.elf32 import Elf
from mods.menu_port import Block,b_word

def apply(data,runtime):
    e=Elf(data);r=Elf(runtime)
    assert '.rel.dyn' not in r.sections and '.rel.plt' not in r.sections
    loads=[p for p in r.phdrs() if p[0]==1]
    assert loads[0][2]==0 and all(p[2]%4==0 for p in loads)
    image=bytearray(max(p[2]+p[5] for p in loads))
    for p in loads:image[p[2]:p[2]+p[4]]=runtime[p[1]:p[1]+p[4]]
    i,p=max(((i,p) for i,p in enumerate(e.phdrs()) if p[0]==1),key=lambda x:x[1][1]+x[1][4])
    assert p[4]==p[5] and p[1]+p[4]==len(data), 'Apply passive trace first'
    pad=bytes(-len(data)%4);base=p[2]+len(data)+len(pad)-p[1]
    image+=bytes(-len(image)%4);cave=base+len(image);b=Block()
    ext={n:base+r.sym('id6_runtime_'+n) for n in ('identity','identity_done','request','tick','close','wait')}
    ext.update(active=base+r.local_sym('id6_runtime_active'),context=base+r.local_sym('context'))
    hooks=[]
    def guard(label,body,kind):
        """Preserve state; do not allocate C/2KiB identity stack for BT."""
        b.L(label);b.I('push {r0-r3, r12, lr}');b.I('mrs r0, cpsr')
        if kind=='identity':
            b.I('cmp r1, #6');b.I('blo #@'+label+'_skip')
            b.I('cmp r6, #0');b.I('beq #@'+label+'_skip')
            b.I('ldrh r1, [r6, #4]');b.I('movw r2, #0x011d');b.I('cmp r1, r2');b.I('bne #@'+label+'_skip')
            b.I('cmp r5, #0');b.I('beq #@'+label+'_skip');b.I('ldr r1, [r5]')
            b.I('cmp r1, #0');b.I('beq #@'+label+'_skip');b.I('ldr r2, [r1, #0xe8]')
            b.I('cmp r2, #3');b.I('bne #@'+label+'_skip')
            b.I('ldr r2, [r1, #0xec]');b.I('cmp r2, #0');b.I('beq #@'+label+'_skip')
            b.I('ldr r2, [r1, #0x104]');b.I('cmp r2, r5');b.I('bne #@'+label+'_skip')
        elif kind=='close':
            b.G(1,'context');b.I('ldr r1, [r1]');b.I('ldr r2, [sp]')
            b.I('cmp r1, #0');b.I('beq #@'+label+'_skip');b.I('cmp r1, r2');b.I('bne #@'+label+'_skip')
        else:
            b.G(1,'active');b.I('ldr r1, [r1]');b.I('cmp r1, #0');b.I('beq #@'+label+'_skip')
            if kind=='request':
                b.G(1,'context');b.I('ldr r1, [r1]');b.I('cmp r1, r3');b.I('bne #@'+label+'_skip')
        b.I('msr cpsr_f, r0');b.I('pop {r0-r3, r12, lr}');b.I('b #@'+body)
        b.L(label+'_skip');b.I('msr cpsr_f, r0');b.I('pop {r0-r3, r12, lr}')
        if kind=='identity':
            b.I('blx r4');b.G(14,'identity_resume');b.I('b #@identity_resume')
        elif kind=='wait':b.I('b #@original_wait')
        else:
            b.I({'request':'mov r8, r1','tick':'cmp r5, #0','close':'push {r4-r6, lr}'}[kind])
            b.I('b #@'+body+'_resume')
    def preserve(label,call,setup,replay,site,expected):
        assert e.u32(site)==expected,(hex(site),hex(e.u32(site)))
        b.L(label);b.I('vpush {d0-d7}');b.I('push {r0-r12, lr}')
        b.I('mrs r12, cpsr');b.I('sub sp, sp, #8');b.I('str r12, [sp]')
        b.I('vmrs r12, fpscr');b.I('str r12, [sp, #4]')
        for ins in setup:b.I(ins)
        b.I('bl #@'+call);b.I('ldr r12, [sp, #4]');b.I('vmsr fpscr, r12')
        b.I('ldr r12, [sp]');b.I('msr cpsr_f, r12');b.I('add sp, sp, #8')
        b.I('pop {r0-r12, lr}');b.I('vpop {d0-d7}');b.I(replay)
        ext[label+'_resume']=site+4;b.I('b #@'+label+'_resume');hooks.append((site,label,False))
    preserve('request_hook','request',[], 'mov r8, r1',0x13fac,0xe1a08001)
    preserve('tick_hook','tick',[], 'cmp r5, #0',0xbbfc,0xe3550000)
    preserve('close_hook','close',[], 'push {r4-r6, lr}',0x10254,0xe92d4070)
    assert e.u32(0x109b0)==0xe12fff34
    # Caller packet/args in r0-r3, context r5, callback r4, flag at original sp.
    b.L('identity_hook');b.I('push {r0-r12, lr}');b.I('sub sp, sp, #2048');b.I('sub sp, sp, #32')
    b.I('mrs r12, cpsr');b.I('str r12, [sp, #16]')
    b.I('ldr r12, [sp, #2136]');b.I('str r12, [sp]') # original stack flag
    b.I('vpush {d0-d7}');b.I('mov r0, r5');b.I('mov r1, r6')
    b.I('ldr r2, [sp, #2148]');b.I('add r3, sp, #96') # saved incoming r1
    b.I('bl #@identity');b.I('vpop {d0-d7}');b.I('str r0, [sp, #8]')
    b.I('cmp r0, #0');b.I('movne r1, r0');b.I('addne r0, sp, #32')
    b.I('ldreq r0, [sp, #2080]');b.I('ldreq r1, [sp, #2084]')
    b.I('ldr r2, [sp, #2088]');b.I('ldr r3, [sp, #2092]')
    b.I('ldr r12, [sp, #16]');b.I('msr cpsr_f, r12');b.I('blx r4')
    b.I('str r0, [sp, #12]');b.I('vpush {d0-d7}');b.I('mrs r12, cpsr');b.I('str r12, [sp, #80]')
    b.I('mov r1, r0');b.I('mov r0, r5');b.I('ldr r2, [sp, #72]');b.I('bl #@identity_done')
    b.I('ldr r12, [sp, #80]');b.I('msr cpsr_f, r12');b.I('vpop {d0-d7}')
    b.I('ldr r0, [sp, #12]');b.I('str r0, [sp, #2080]')
    b.I('add sp, sp, #2048');b.I('add sp, sp, #32');b.I('pop {r0-r12, lr}')
    b.G(14,'identity_resume');b.I('b #@identity_resume');ext['identity_resume']=0x109b4
    hooks.append((0x109b0,'identity_hook',False))
    assert e.u32(0x4530)==b_word(14,0x4530,e.plt_stub('pthread_cond_wait'))|0x01000000
    b.L('wait_hook');b.I('push {r4, lr}');b.I('sub sp, sp, #8')
    b.G(12,'original_wait');b.I('str r12, [sp]')
    b.G(12,'original_timed_wait');b.I('str r12, [sp, #4]')
    b.I('mov r2, r4');b.I('mov r3, sp');b.I('bl #@wait')
    b.I('add sp, sp, #8');b.I('pop {r4, pc}')
    hooks.append((0x4530,'wait_hook',True))
    ext['original_wait']=e.plt_stub('pthread_cond_wait')
    ext['original_timed_wait']=e.plt_stub('pthread_cond_timedwait')
    for site,label,_ in list(hooks):
        kind={'request_hook':'request','tick_hook':'tick','close_hook':'close','identity_hook':'identity','wait_hook':'wait'}[label]
        guard(label+'_guard',label,kind)
    hooks=[(site,label+'_guard',link) for site,label,link in hooks]
    code,labels=b.build(cave,ext)
    code+=bytes(-len(code)%4);out=bytearray(data+pad+image+code)
    for site,label,link in hooks:
        struct.pack_into('<I',out,site,b_word(14,site,labels[label])|(0x01000000 if link else 0))
    phoff=e.u32(0x1c);ent=struct.unpack_from('<H',data,0x2a)[0]
    struct.pack_into('<II',out,phoff+i*ent+16,len(out)-p[1],len(out)-p[1])
    struct.pack_into('<I',out,phoff+i*ent+24,p[6]|1)
    return bytes(out),{**labels,**ext,'runtime_base':base,'hooks':hooks}
