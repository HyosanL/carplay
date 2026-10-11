"""Passive, bounded iAP2 location-handler probes; no protocol modifications.

ARM call state/flags preserved; only request IDs and mask/rate are recorded.
No coordinates, sentences, identifiers, or authentication bytes are copied.
"""
import hashlib
import struct
from mods.elf32 import Elf
from mods.menu_port import Block, b_word

SITES = ((0x13fa8, 1), (0x1407c, 2), (0x1409c, 3))
ROUTE_SITES = ((0x140ec, 7), (0x10864, 8), (0x109b0, 9),
               (0x109b4, 10), (0x11644, 11), (0x6b48, 12),
               (0x1043c, 13), (0x1097c, 14), (0x38dc,15),
               (0x10a70,16),(0x10a90,17),(0x10a94,18))
SESSION_SITES = ((0x65cc,19),(0x14064,20),(0x6880,21),
                 (0x6ec4,22),(0x109a0,23))


def apply(data, *, callback_trace=False, route_trace=False, session_trace=False, speed_runtime=False):
    e = Elf(data)
    assert data[0x13fa8:0x13fac] == bytes.fromhex('f0472de9')
    assert e.u32(0x1407c) == 0xe594300c
    assert e.u32(0x1409c) == 0xe5943010
    assert b'iAP2Session/ControlSession/iAP2Location.c' in data
    sites = SITES
    if route_trace and not callback_trace:
        raise ValueError('Route diagnostics require callback diagnostics')
    if session_trace and not (callback_trace and route_trace):
        raise ValueError('Session diagnostics require existing route/callback diagnostics')
    if callback_trace:
        # Distinguish the pre-check branch from a real non-null call and return.
        assert e.u32(0x14080) == 0xe3530000  # cmp r3, #0
        assert e.u32(0x14088) == 0xe5942014  # ldr r2, [r4, #20]
        assert e.u32(0x14098) == b_word(14, 0x14098, 0x14028)
        sites += ((0x14080, 4), (0x14088, 5), (0x14098, 6))
    if route_trace:
        expected=(0xe92d4070,0xe92d47f3,0xe12fff34,0xe1a04000,
                  0xe92d47f3,0xe92d4073,0xe92d4ff0,0xe3540000,
                  0xe92d47f0,0xe3540000,0xe12fff34,0xe1a04000)
        for (site,_),word in zip(ROUTE_SITES,expected):
            assert e.u32(site)==word,(hex(site),hex(e.u32(site)))
        sites += ROUTE_SITES
    if session_trace:
        assert hashlib.sha256(data).hexdigest() == '6b76c3ff0a020c8fa91870c40282fb4307565860e100090e0c84301a94eea541'
        for (site,_),word in zip(SESSION_SITES,(0xe594311c,0xe2502000,0xe5943008,0xe284500c,0xe5d52020)):
            assert e.u32(site)==word,(hex(site),hex(e.u32(site)))
        sites += SESSION_SITES
    if speed_runtime:
        # Runtime wrapper owns the actual call/return pair; leave every other
        # passive probe unchanged. Default r36 remains byte-identical.
        sites=tuple((site,tag) for site,tag in sites if tag not in (9,10))
    index, ph = max(((i, p) for i, p in enumerate(e.phdrs()) if p[0] == 1),
                    key=lambda item: item[1][1] + item[1][4])
    # Do not collide with the original segment's BSS: materialize it first.
    padding = bytes(max(0, ph[5] - ph[4]))
    end = ph[1] + ph[4]
    prefix = bytearray(data[:end] + padding + data[end:])
    old_shoff = e.u32(0x20)
    shentsize, shnum = struct.unpack_from('<HH', data, 0x2e)
    new_shoff = old_shoff + len(padding) if old_shoff >= end else old_shoff
    struct.pack_into('<I', prefix, 0x20, new_shoff)
    for i in range(shnum):
        at = new_shoff + i * shentsize
        section_type, section_offset = struct.unpack_from('<I', prefix, at + 4)[0], struct.unpack_from('<I', prefix, at + 16)[0]
        if section_type != 8 and section_offset >= end:
            struct.pack_into('<I', prefix, at + 16, section_offset + len(padding))
    base = ph[2] + len(prefix) - ph[1]
    b = Block()
    for site, tag in sites:
        b.L(f'site{tag}')
        b.I('push {r0-r12, lr}'); b.I('mrs r8, cpsr'); b.I('sub sp, sp, #32')
        b.I(f'mov r6, #{tag}'); b.I('str r6, [sp, #4]')
        if tag == 1:
            b.I('str r0, [sp, #8]'); b.I('mov r6, #0')
        elif tag == 2:
            b.I('ldrh r6, [r4]'); b.I('str r6, [sp, #8]')
            b.I('ldrh r6, [r4, #2]')
        elif tag == 4:
            b.I('cmp r3, #0'); b.I('mov r6, #0'); b.I('movne r6, #1')
            b.I('str r6, [sp, #8]'); b.I('mov r6, #0')
        elif tag in (7,11):
            b.I('str r0, [sp, #8]'); b.I('mov r6, r2')
        elif tag == 8:
            b.I('str r1, [sp, #8]'); b.I('cmp r2, #0')
            b.I('mov r6, #0'); b.I('movne r6, #1')
        elif tag == 9:
            b.I('ldr r6, [sp, #64]'); b.I('str r6, [sp, #8]'); b.I('mov r6, r1')
        elif tag == 10:
            b.I('ldr r6, [sp, #64]'); b.I('str r6, [sp, #8]'); b.I('mov r6, r0')
        elif tag == 12:
            b.I('str r2, [sp, #8]'); b.I('cmp r1, #0')
            b.I('mov r6, #0'); b.I('movne r6, #1')
        elif tag == 13:
            b.I('str r1, [sp, #8]'); b.I('mov r6, r3')
        elif tag == 14:
            b.I('ldr r6, [sp, #64]'); b.I('str r6, [sp, #8]'); b.I('cmp r4, #0')
            b.I('mov r6, #0'); b.I('movne r6, #1')
        elif tag == 15:
            b.I('str r2, [sp, #8]'); b.I('cmp r1, #0')
            b.I('mov r6, #0'); b.I('movne r6, #1')
        elif tag == 16:
            b.I('str r7, [sp, #8]'); b.I('cmp r4, #0')
            b.I('mov r6, #0'); b.I('movne r6, #1')
        elif tag == 17:
            b.I('str r1, [sp, #8]'); b.I('mov r6, #0')
        elif tag == 18:
            b.I('str r7, [sp, #8]'); b.I('mov r6, r0')
        elif tag in (19,21,22):
            b.I('ldr r6, [r4, #272]' if tag==19 else 'ldr r6, [r4, #232]')
            b.I('cmp r6, #4'); b.I('movhi r6, #255'); b.I('str r6, [sp, #8]')
            b.I('ldr r6, [r4, #280]' if tag==19 else 'ldr r6, [r4, #236]')
            b.I('cmp r6, #0'); b.I('mov r6, #0'); b.I('movne r6, #1')
        elif tag==20:
            b.I('ldr r7, [r4, #24]'); b.I('cmp r7, #0')
            b.I('mov r6, #255'); b.I(f'beq #@parent_missing{tag}')
            b.I('ldrb r6, [r7, #32]'); b.L(f'parent_missing{tag}')
            b.I('str r6, [sp, #8]'); b.I('mov r6, #0')
            b.I('cmp r7, #0'); b.I(f'beq #@parent_done{tag}')
            b.I('ldr r7, [r7, #72]'); b.I('cmp r7, #0'); b.I('movne r6, #1')
            b.L(f'parent_done{tag}')
        elif tag==23:
            b.I('ldr r6, [sp, #64]'); b.I('str r6, [sp, #8]'); b.I('ldrb r6, [r5, #32]')
        else:
            b.I('mov r6, #0'); b.I('str r6, [sp, #8]')
        b.I('str r6, [sp, #12]'); b.G(6, 'magic'); b.I('ldr r6, [r6]'); b.I('str r6, [sp]')
        # Restrict generic builders to identification/location only. No payload,
        # coordinates, strings, callback pointers or authentication bytes read.
        if tag in (8,9,10,14,23):
            b.I('ldr r6, [sp, #8]'); b.I('movw r7, #0x1d00'); b.I('sub r6, r6, r7')
            b.I('cmp r6, #5'); b.I(f'bls #@emit{tag}')
            b.I('ldr r6, [sp, #8]'); b.I('movw r7, #0xfffa'); b.I('sub r6, r6, r7')
            b.I('cmp r6, #2'); b.I(f'bhi #@skip{tag}'); b.L(f'emit{tag}')
        if tag == 13:
            b.G(6,'ident_lo'); b.I('cmp lr, r6'); b.I(f'blo #@skip{tag}')
            b.G(6,'ident_hi'); b.I('cmp lr, r6'); b.I(f'bhs #@skip{tag}')
            b.I('cmp r1, #34'); b.I(f'bhi #@skip{tag}')
        b.I('bl #@observe'); b.L(f'skip{tag}')
        b.I('add sp, sp, #32'); b.I('msr cpsr_f, r8')
        b.I('pop {r0-r12, lr}')
        if tag == 1: b.I('push {r4, r5, r6, r7, r8, sb, sl, lr}')
        elif tag == 2: b.I('ldr r3, [r4, #12]')
        elif tag == 3: b.I('ldr r3, [r4, #16]')
        elif tag == 4: b.I('cmp r3, #0')
        elif tag == 5: b.I('ldr r2, [r4, #20]')
        elif tag == 7: b.I('push {r4, r5, r6, lr}')
        elif tag in (8,11): b.I('push {r0, r1, r4, r5, r6, r7, r8, sb, sl, lr}')
        elif tag == 9: b.I('blx r4')
        elif tag == 10: b.I('mov r4, r0')
        elif tag == 12: b.I('push {r0, r1, r4, r5, r6, lr}')
        elif tag == 13: b.I('push {r4, r5, r6, r7, r8, sb, sl, fp, lr}')
        elif tag == 14: b.I('cmp r4, #0')
        elif tag == 15: b.I('push {r4, r5, r6, r7, r8, sb, sl, lr}')
        elif tag == 16: b.I('cmp r4, #0')
        elif tag == 17: b.I('blx r4')
        elif tag == 18: b.I('mov r4, r0')
        elif tag == 19: b.I('ldr r3, [r4, #284]')
        elif tag == 20: b.I('subs r2, r0, #0')
        elif tag == 21: b.I('ldr r3, [r4, #8]')
        elif tag == 22: b.I('add r5, r4, #12')
        elif tag == 23: b.I('ldrb r2, [r5, #32]')
        # Replay the original unconditional branch at the callback return site.
        b.I(f'b #@resume{tag}')
    b.L('observe'); b.I('push {r4-r7, r9, lr}')
    b.I('bl #@errno'); b.I('str r0, [sp, #48]'); b.I('ldr r4, [r0]'); b.I('str r4, [sp, #44]')
    b.G(7, 'lock')
    b.I('ldrex r4, [r7]'); b.I('cmp r4, #0'); b.I('bne #@out')
    b.I('mov r4, #1'); b.I('strex r5, r4, [r7]'); b.I('cmp r5, #0'); b.I('bne #@out')
    b.G(0, 'gate'); b.I('mov r1, #0x20000'); b.I('bl #@open'); b.I('cmp r0, #0'); b.I('blt #@unlock')
    b.I('mov r9, r0'); b.I('add r1, sp, #40'); b.I('mov r2, #4'); b.I('bl #@read')
    b.I('mov r5, r0'); b.I('mov r0, r9'); b.I('bl #@close'); b.I('cmp r5, #4'); b.I('bne #@unlock')
    b.G(4, 'token'); b.I('ldr r5, [sp, #40]'); b.I('ldr r6, [r4]'); b.I('cmp r5, r6')
    b.I('strne r5, [r4]'); b.G(4, 'count'); b.I('movne r5, #0'); b.I('strne r5, [r4]')
    b.G(4,'route_count'); b.I('strne r5, [r4]')
    if session_trace:
        b.G(4,'session_count'); b.I('strne r5, [r4]')
        b.I('ldr r6, [sp, #28]'); b.I('cmp r6, #19'); b.I('blo #@non_session_quota')
        b.I('ldr r5, [r4]'); b.I('cmp r5, #128'); b.I('b #@quota_check')
        b.L('non_session_quota'); b.G(4,'route_count')
    b.I('ldr r6, [sp, #28]'); b.I('cmp r6, #7'); b.I('blo #@location_quota')
    b.I('ldr r5, [r4]'); b.I('cmp r5, #256'); b.I('b #@quota_check')
    b.L('location_quota'); b.G(4,'count'); b.I('ldr r5, [r4]'); b.I('cmp r5, #1024')
    b.L('quota_check'); b.I('bhs #@unlock')
    # ARM O_WRONLY|O_APPEND|O_NOFOLLOW. File must already exist; never create.
    b.G(0, 'log'); b.I('movw r1, #1025'); b.I('movt r1, #2'); b.I('bl #@open')
    b.I('cmp r0, #0'); b.I('blt #@unlock'); b.I('mov r9, r0')
    b.I('add r1, sp, #24'); b.I('mov r2, #16'); b.I('bl #@write')
    b.I('add r5, r5, #1'); b.I('str r5, [r4]'); b.I('mov r0, r9'); b.I('bl #@close')
    b.L('unlock'); b.I('mov r4, #0'); b.I('dmb ish'); b.I('str r4, [r7]')
    b.L('out'); b.I('clrex'); b.I('ldr r4, [sp, #44]'); b.I('ldr r5, [sp, #48]'); b.I('str r4, [r5]'); b.I('pop {r4-r7, r9, pc}')
    ext = {name: e.plt_stub(name) for name in ('open', 'read', 'write', 'close')}
    ext['errno'] = e.plt_stub('__errno_location')
    ext.update({f'resume{tag}': 0x14028 if tag == 6 else site + 4 for site, tag in sites})
    ext.update(ident_lo=0x11c24,ident_hi=0x13de4)
    strings = {'gate': b'/tmp/id6-link.capture\0', 'log': b'/tmp/id6-location.bin\0',
               'magic': b'LCP1', 'count': bytes(4), 'route_count':bytes(4), 'token': bytes(4), 'lock': bytes(4)}
    if session_trace: strings['session_count']=bytes(4)
    probe, _ = b.build(base, {**ext, **{k: base for k in strings}})
    tail = bytearray()
    for key, value in strings.items():
        tail += bytes(-len(tail) % 4); ext[key] = base + len(probe) + len(tail); tail += value
    blob, labels = b.build(base, ext); blob += tail
    out = bytearray(prefix + blob)
    for site, tag in sites: struct.pack_into('<I', out, site, b_word(14, site, labels[f'site{tag}']))
    phoff = e.u32(0x1c); entsize = struct.unpack_from('<H', data, 0x2a)[0]
    struct.pack_into('<II', out, phoff + index * entsize + 16,
                     len(out) - ph[1], len(out) - ph[1])
    struct.pack_into('<I', out, phoff + index * entsize + 24, ph[6] | 1)
    return bytes(out), {**labels, **{k: ext[k] for k in ('count', 'token', 'lock')},
                       **({'session_count':ext['session_count']} if session_trace else {}),
                       'route_count':ext['route_count'], 'original_sha256': hashlib.sha256(data).hexdigest()}
