#!/usr/bin/env python3
"""libzkgui.so patch: long-press the top-left corner of the home screen -> backlight
off; touch anywhere -> wake.

The corner is HomeButton's box (0,6,154x92 in main.ftu) -- the button itself sits in
the hidden headWindow on the home screen, so there is nothing drawn there and no
layout change is needed.

ARM hooks (each replaces one 4-byte insn with `b cave`):
  mainActivity::onTouchEvent @0x1ee878  (push {r4,r5,lr}) -- a global touch listener:
      returning true intercepts the event before any control sees it
  mainActivity::onTimer      @0x1fad48  (mov r0, r1)
A new RWX PT_LOAD (repurposed PT_GNU_STACK slot) holds cave_touch, cave_timer
and a 4-byte state word g_state.

FlyThings MotionEvent = {mActionStatus, mX, mY, ...}; NONE=0 DOWN=1 UP=2 MOVE=3
CANCEL=4 (from lylinkviewActivity::onTouchEvent: `cmp #1` -> "E_ACTION_DOWN").

  g_state 0 normal:  DOWN in corner -> resetTimer(id, 700ms); MOVE out of the corner,
                     UP or CANCEL -> unregisterTimer(id). Touch passes through.
  timer fires:       if g_state==0 -> g_state=1 + backlightOff. Returns false (one-shot).
  g_state 1 blank:   every touch swallowed; a DOWN -> backlightOn, unregisterTimer,
                     g_state=2.
  g_state 2 waking:  swallow the rest of that touch; UP/CANCEL -> g_state=0.

`build(clean)` returns the patched bytes (tested in tests/test_screenoff_patch.py);
running the script writes build/tree/lib/libzkgui.so.
"""
from __future__ import annotations

import struct
from dataclasses import dataclass
from pathlib import Path

from keystone import KS_ARCH_ARM, KS_MODE_ARM, KS_MODE_LITTLE_ENDIAN, Ks

REPO  = Path(__file__).resolve().parent.parent
CLEAN = REPO / 'references/ext_ui/lib/libzkgui.so'
DST   = REPO / 'build/tree/lib/libzkgui.so'
BAK   = REPO / 'build/libzkgui.so.orig'

ONTOUCH, ONTOUCH_C = 0x1ee878, 0x1ee87c
ONTIMER, ONTIMER_C = 0x1fad48, 0x1fad4c
PLT_getInstance  = 0xc3c88
PLT_backlightOn  = 0xc35a4
PLT_backlightOff = 0xc41c8
RESET_TIMER = 0x1f11a0     # mainActivity::resetUserTimer(this, id, ms)
UNREG_TIMER = 0x1f0d00     # mainActivity::unregisterUserTimer(this, id)
TIMER_ID    = 0x2B67       # framework uses 20-27; this is clear
HB_W, HB_H  = 160, 100     # corner hitbox: x < 160, y < 100
LONG_MS     = 700
ACT = dict(DOWN=1, UP=2, MOVE=3, CANCEL=4)
PA = 0x1000

ks = Ks(KS_ARCH_ARM, KS_MODE_ARM | KS_MODE_LITTLE_ENDIAN)


@dataclass
class Patched:
    data: bytes
    cave_va: int
    cave_size: int
    touch_va: int
    timer_va: int
    gstate_va: int


# --- assembler: one insn per line, `NAME:` lines are labels usable as {NAME} ---
def labels(lines, start_va):
    out, va = {}, start_va
    for ln in lines:
        if ln.endswith(':'):
            out[ln[:-1]] = va
        else:
            va += 4
    return out, va - start_va


def A(lines, start_va, syms):
    out = bytearray(); va = start_va
    for ln in lines:
        if ln.endswith(':'):
            continue
        s = ln.format(**syms)
        b, _ = ks.asm(s, va)
        b = bytes(b)
        if len(b) != 4:
            raise SystemExit(f"bad insn {s!r} @0x{va:x} -> {b.hex()}")
        out += b; va += 4
    return bytes(out)

TOUCH = [
    "stmfd sp!, {{r0,r1,r2,r3,r4,lr}}",
    "GS_PC:",
    "add r4, pc, #{D_GS}",                       # r4 = &g_state
    "ldr r3, [r4]",
    "ldr r1, [sp, #4]",                          # MotionEvent&
    "ldr r2, [r1]",                              # action
    "cmp r3, #0",
    "beq #{NORMAL}",
    "cmp r3, #1",
    "bne #{WAKING}",
    # BLANK: only a fresh DOWN wakes; everything else is swallowed
    "cmp r2, #{DOWN}",
    "bne #{CONSUME}",
    "mov r3, #2",
    "str r3, [r4]",                              # g_state = 2
    "ldr r0, [sp]",
    "movw r1, #{TID}",
    "bl #{UNREG}",                               # the timer must never re-blank
    "bl #{GI}",
    "bl #{BON}",
    "b #{CONSUME}",
    "WAKING:",                                   # swallow the rest of the waking touch
    "cmp r2, #{UP}",
    "cmpne r2, #{CANCEL}",
    "moveq r3, #0",
    "streq r3, [r4]",                            # released -> g_state = 0
    "b #{CONSUME}",
    "NORMAL:",
    "ldr r3, [r1, #4]",                          # x
    "ldr r1, [r1, #8]",                          # y
    "cmp r2, #{DOWN}",
    "beq #{ARM}",
    "cmp r2, #{MOVE}",
    "bne #{DISARM}",                             # UP / CANCEL
    "cmp r3, #{HW}",                             # MOVE: keep only while in the corner
    "bcs #{DISARM}",
    "cmp r1, #{HH}",
    "bcc #{DONE}",
    "DISARM:",
    "ldr r0, [sp]",
    "movw r1, #{TID}",
    "bl #{UNREG}",
    "b #{DONE}",
    "ARM:",
    "cmp r3, #{HW}",
    "bcs #{DONE}",
    "cmp r1, #{HH}",
    "bcs #{DONE}",
    "ldr r0, [sp]",
    "movw r1, #{TID}",
    "movw r2, #{MS}",
    "bl #{RESET}",
    "DONE:",
    "ldmfd sp!, {{r0,r1,r2,r3,r4,lr}}",
    "stmfd sp!, {{r4,r5,lr}}",                   # displaced push
    "b #{CONT}",
    "CONSUME:",
    "ldmfd sp!, {{r0,r1,r2,r3,r4,lr}}",
    "mov r0, #1",                                # true = intercepted
    "bx lr",
]
TIMER = [
    "movw r2, #{TID}",
    "cmp r1, r2",
    "bne #{TORIG}",
    "stmfd sp!, {{r4,lr}}",
    "GS_PC:",
    "add r4, pc, #{D_GS}",
    "ldr r2, [r4]",
    "cmp r2, #0",
    "bne #{TRET}",                               # already blank / waking
    "mov r2, #1",
    "str r2, [r4]",                              # g_state = 1
    "bl #{GI}",
    "bl #{BOFF}",
    "TRET:",
    "mov r0, #0",                                # false = stop this timer (one-shot)
    "ldmfd sp!, {{r4,pc}}",
    "TORIG:",
    "mov r0, r1",                                # displaced
    "b #{TCONT}",
]


def build(clean: bytes) -> Patched:
    SO = bytearray(clean)
    orig_len = len(SO)

    e_phoff     = struct.unpack_from('<I', SO, 0x1c)[0]
    e_phnum     = struct.unpack_from('<H', SO, 0x2c)[0]
    e_phentsize = struct.unpack_from('<H', SO, 0x2a)[0]
    phdrs = [list(struct.unpack_from('<IIIIIIII', SO, e_phoff + i*e_phentsize)) for i in range(e_phnum)]
    gnu_stack = next(i for i, p in enumerate(phdrs) if p[0] == 0x6474e551)

    cave_off = orig_len
    cave_va = 0x680000 + (cave_off % PA)
    assert cave_va % PA == cave_off % PA

    TOUCH_VA = cave_va
    l_touch, touch_len = labels(TOUCH, TOUCH_VA)
    TIMER_VA = TOUCH_VA + touch_len
    l_timer, timer_len = labels(TIMER, TIMER_VA)
    GSTATE_VA = (TIMER_VA + timer_len + 3) & ~3
    CAVE_SIZE = ((GSTATE_VA + 4) - cave_va + 0xF) & ~0xF

    common = dict(GI=PLT_getInstance, TID=TIMER_ID, **ACT)
    sd_touch = dict(common, **l_touch,
        D_GS = GSTATE_VA - (l_touch['GS_PC'] + 8),
        BON = PLT_backlightOn, RESET = RESET_TIMER, UNREG = UNREG_TIMER,
        CONT = ONTOUCH_C, HW = HB_W, HH = HB_H, MS = LONG_MS,
    )
    sd_timer = dict(common, **l_timer,
        D_GS = GSTATE_VA - (l_timer['GS_PC'] + 8),
        BOFF = PLT_backlightOff, TCONT = ONTIMER_C,
    )
    assert sd_touch['D_GS'] > 0 and sd_timer['D_GS'] > 0   # keystone rejects unencodable imms

    tb = A(TOUCH, TOUCH_VA, sd_touch)
    mb = A(TIMER, TIMER_VA, sd_timer)
    cave = bytearray(CAVE_SIZE)
    cave[0:len(tb)] = tb
    cave[touch_len:touch_len+len(mb)] = mb       # g_state stays 0

    # --- hooks ---
    def hook(at, target):
        b, _ = ks.asm(f"b #{target}", at); b = bytes(b)
        assert len(b) == 4
        old = bytes(SO[at:at+4]); SO[at:at+4] = b
        return old
    old_touch = hook(ONTOUCH, TOUCH_VA)
    old_timer = hook(ONTIMER, TIMER_VA)
    assert old_touch == bytes.fromhex('30402de9'), old_touch.hex()   # push {r4,r5,lr}
    assert old_timer == bytes.fromhex('0100a0e1'), old_timer.hex()   # mov r0, r1

    # --- append cave, convert GNU_STACK -> PT_LOAD ---
    SO += cave
    p = phdrs[gnu_stack]
    p[0], p[1], p[2], p[3] = 1, cave_off, cave_va, cave_va
    p[4] = p[5] = CAVE_SIZE
    p[6], p[7] = 7, PA
    struct.pack_into('<IIIIIIII', SO, e_phoff + gnu_stack*e_phentsize, *p)

    return Patched(bytes(SO), cave_va, CAVE_SIZE, TOUCH_VA, TIMER_VA, GSTATE_VA)


def main():
    from capstone import CS_ARCH_ARM, CS_MODE_ARM, Cs
    cs = Cs(CS_ARCH_ARM, CS_MODE_ARM)

    clean = CLEAN.read_bytes()             # always patch a pristine copy
    if not BAK.exists():
        BAK.write_bytes(clean)
    p = build(clean)
    DST.write_bytes(p.data)

    print(f"cave va=0x{p.cave_va:x} off=0x{len(clean):x} size=0x{p.cave_size:x}  g_state@0x{p.gstate_va:x}")
    print(f"file {len(clean)} -> {len(p.data)}  (+{len(p.data)-len(clean)})")
    for tag, at in (("onTouchEvent", ONTOUCH), ("onTimer", ONTIMER)):
        print(f"\n[{tag} hook @0x{at:x}]")
        for ins in cs.disasm(p.data[at:at+8], at):
            print(f"  0x{ins.address:x}: {ins.mnemonic} {ins.op_str}")
    off = len(clean)
    for tag, va, end in (("cave_touch", p.touch_va, p.timer_va),
                         ("cave_timer", p.timer_va, p.gstate_va)):
        print(f"\n[{tag} @0x{va:x}]")
        body = p.data[off + (va - p.cave_va): off + (end - p.cave_va)]
        for ins in cs.disasm(body, va):
            print(f"  0x{ins.address:x}: {ins.mnemonic} {ins.op_str}")


if __name__ == '__main__':
    main()
