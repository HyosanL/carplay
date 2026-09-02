#!/usr/bin/env python3
"""libzkgui.so patch: long-press the home icon -> backlight off; tap -> wake.

ARM hooks (each replaces one 4-byte insn with `b cave`):
  mainActivity::onTouchEvent @0x1ee878  (push {r4,r5,lr})
  mainActivity::onTimer      @0x1fad48  (mov r0, r1)
A new RWX PT_LOAD (repurposed PT_GNU_STACK slot) holds cave_touch, cave_timer
and a 4-byte state word g_state.

  g_state 0 = normal, 1 = blanked by long-press.
  long-press: ACTION_DOWN in HomeButton box (x<160,y<100) -> resetTimer(id,700ms);
              ACTION_UP/CANCEL -> unregisterTimer(id); timer fires -> g_state=1 + backlightOff.
  wake: while g_state!=0 every touch is swallowed; an ACTION_DOWN also clears
        g_state and calls backlightOn.
"""
import os, struct, shutil
from keystone import Ks, KS_ARCH_ARM, KS_MODE_ARM, KS_MODE_LITTLE_ENDIAN
from capstone import Cs, CS_ARCH_ARM, CS_MODE_ARM

CLEAN = r'references/ext_ui/lib/libzkgui.so'
DST   = r'build/tree/lib/libzkgui.so'
BAK   = r'build/libzkgui.so.orig'

ONTOUCH, ONTOUCH_C = 0x1ee878, 0x1ee87c
ONTIMER, ONTIMER_C = 0x1fad48, 0x1fad4c
PLT_getInstance  = 0xc3c88
PLT_backlightOn  = 0xc35a4
PLT_backlightOff = 0xc41c8
RESET_TIMER = 0x1f11a0     # mainActivity::resetUserTimer(this, id, ms)
UNREG_TIMER = 0x1f0d00     # mainActivity::unregisterUserTimer(this, id)
TIMER_ID    = 0x2B67       # framework uses 20-27; this is clear
HB_W, HB_H  = 160, 100
LONG_MS     = 700
RET_CONSUME = 3            # value other Activities return for "handled"

ks = Ks(KS_ARCH_ARM, KS_MODE_ARM | KS_MODE_LITTLE_ENDIAN)
cs = Cs(CS_ARCH_ARM, CS_MODE_ARM)

shutil.copy(CLEAN, DST)                 # always patch a pristine copy
if not os.path.exists(BAK):
    shutil.copy(CLEAN, BAK)
SO = bytearray(open(DST, 'rb').read())
orig_len = len(SO)

e_phoff     = struct.unpack_from('<I', SO, 0x1c)[0]
e_phnum     = struct.unpack_from('<H', SO, 0x2c)[0]
e_phentsize = struct.unpack_from('<H', SO, 0x2a)[0]
phdrs = [list(struct.unpack_from('<IIIIIIII', SO, e_phoff + i*e_phentsize)) for i in range(e_phnum)]
gnu_stack = next(i for i, p in enumerate(phdrs) if p[0] == 0x6474e551)

cave_off = orig_len
PA = 0x1000
cave_va = 0x680000 + (cave_off % PA)
assert cave_va % PA == cave_off % PA

# --- assemble instruction-by-instruction so every branch offset is exact ---
def A(lines, start_va, syms):
    out = bytearray(); va = start_va
    for ln in lines:
        s = ln.format(**syms)
        b, n = ks.asm(s, va)
        b = bytes(b)
        if len(b) != 4:
            raise SystemExit(f"bad insn {s!r} @0x{va:x} -> {b.hex()}")
        out += b; va += 4
    return bytes(out)

TOUCH = [
    "stmfd sp!, {{r0,r1,r2,r3,r4,lr}}",          # 0
    "add r4, pc, #{D_GS}",                       # 1  r4 = &g_state
    "ldr r3, [r4]",                              # 2
    "cmp r3, #0",                                # 3
    "beq #{NORMAL}",                             # 4
    "ldr r0, [sp, #4]",                          # 5  MotionEvent&
    "ldr r0, [r0]",                             # 6  action
    "cmp r0, #0",                               # 7
    "bne #{CONSUME}",                            # 8
    "mov r3, #0",                                # 9
    "str r3, [r4]",                             # 10 g_state = 0
    "bl #{GI}",                                  # 11 getInstance
    "bl #{BON}",                                 # 12 backlightOn
    "b #{CONSUME}",                              # 13
    # NORMAL:
    "ldr r1, [sp, #4]",                          # 14
    "ldr r2, [r1]",                             # 15 action
    "ldr r3, [r1, #4]",                         # 16 x
    "ldr r1, [r1, #8]",                         # 17 y
    "cmp r2, #0",                               # 18
    "bne #{UP}",                                 # 19
    "cmp r3, #{HW}",                             # 20
    "bcs #{DONE}",                               # 21
    "cmp r1, #{HH}",                             # 22
    "bcs #{DONE}",                               # 23
    "ldr r0, [sp]",                             # 24 this
    "movw r1, #{TID}",                           # 25
    "movw r2, #{MS}",                            # 26
    "bl #{RESET}",                               # 27
    "b #{DONE}",                                 # 28
    # UP:
    "cmp r2, #2",                                # 29 MOVE -> keep timer
    "beq #{DONE}",                               # 30
    "ldr r0, [sp]",                             # 31
    "movw r1, #{TID}",                           # 32
    "bl #{UNREG}",                               # 33
    # DONE:
    "ldmfd sp!, {{r0,r1,r2,r3,r4,lr}}",          # 34
    "stmfd sp!, {{r4,r5,lr}}",                   # 35 displaced push
    "b #{CONT}",                                 # 36
    # CONSUME:
    "ldmfd sp!, {{r0,r1,r2,r3,r4,lr}}",          # 37
    "movw r0, #{RC}",                            # 38
    "bx lr",                                     # 39
]
TIMER = [
    "movw r2, #{TID}",                           # 0
    "cmp r1, r2",                                # 1
    "bne #{TORIG}",                              # 2
    "stmfd sp!, {{r0,r1,r4,lr}}",                # 3  (4 regs keep SP 8-byte aligned)
    "mov r1, r2",                                # 4
    "bl #{UNREG}",                               # 5  unregisterTimer(this,id)
    "add r4, pc, #{D_GS2}",                      # 6
    "mov r2, #1",                               # 7
    "str r2, [r4]",                             # 8  g_state = 1
    "bl #{GI}",                                  # 9
    "bl #{BOFF}",                                # 10
    "ldmfd sp!, {{r0,r1,r4,lr}}",                # 11
    "bx lr",                                     # 12
    # TORIG:
    "mov r0, r1",                                # 13 displaced
    "b #{TCONT}",                                # 14
]

TOUCH_VA = cave_va
TIMER_VA = cave_va + len(TOUCH)*4
GSTATE_VA = ((TIMER_VA + len(TIMER)*4) + 3) & ~3
CAVE_SIZE = ((GSTATE_VA + 4) - cave_va + 0xF) & ~0xF

def iva(base, i): return base + i*4
sd_touch = dict(
    D_GS   = GSTATE_VA - (iva(TOUCH_VA,1) + 8),
    NORMAL = iva(TOUCH_VA,14), CONSUME = iva(TOUCH_VA,37),
    UP = iva(TOUCH_VA,29), DONE = iva(TOUCH_VA,34),
    GI = PLT_getInstance, BON = PLT_backlightOn,
    RESET = RESET_TIMER, UNREG = UNREG_TIMER, CONT = ONTOUCH_C,
    HW = HB_W, HH = HB_H, TID = TIMER_ID, MS = LONG_MS, RC = RET_CONSUME,
)
sd_timer = dict(
    D_GS2 = GSTATE_VA - (iva(TIMER_VA,6) + 8),
    TORIG = iva(TIMER_VA,13), UNREG = UNREG_TIMER,
    GI = PLT_getInstance, BOFF = PLT_backlightOff, TCONT = ONTIMER_C, TID = TIMER_ID,
)
assert sd_touch['D_GS'] > 0 and sd_timer['D_GS2'] > 0

tb = A(TOUCH, TOUCH_VA, sd_touch)
mb = A(TIMER, TIMER_VA, sd_timer)
cave = bytearray(CAVE_SIZE)
cave[0:len(tb)] = tb
cave[len(TOUCH)*4:len(TOUCH)*4+len(mb)] = mb   # g_state stays 0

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

open(DST, 'wb').write(SO)

print(f"cave va=0x{cave_va:x} off=0x{cave_off:x} size=0x{CAVE_SIZE:x}  g_state@0x{GSTATE_VA:x}")
print(f"file {orig_len} -> {len(SO)}  (+{len(SO)-orig_len})")
for tag, at, n in (("onTouchEvent", ONTOUCH, 8), ("onTimer", ONTIMER, 8)):
    print(f"\n[{tag} hook @0x{at:x}]")
    for ins in cs.disasm(bytes(SO[at:at+n]), at):
        print(f"  0x{ins.address:x}: {ins.mnemonic} {ins.op_str}")
print(f"\n[cave_touch @0x{TOUCH_VA:x}]")
for ins in cs.disasm(tb, TOUCH_VA):
    print(f"  0x{ins.address:x}: {ins.mnemonic} {ins.op_str}")
print(f"\n[cave_timer @0x{TIMER_VA:x}]")
for ins in cs.disasm(mb, TIMER_VA):
    print(f"  0x{ins.address:x}: {ins.mnemonic} {ins.op_str}")
