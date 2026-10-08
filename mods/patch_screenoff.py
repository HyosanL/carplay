#!/usr/bin/env python3
"""libzkgui.so patch: long-press the top-left corner of the home screen -> backlight
off; touch anywhere -> wake.

The corner is HomeButton's box (0,6,154x92 in main.ftu) -- the button itself sits in
the hidden headWindow on the home screen, so there is nothing drawn there and no
layout change is needed.

ARM hooks (each replaces one 4-byte insn with `b cave`; the displaced insn is copied from the
original bytes and executed in the cave, so it works on any build):
  mainActivity::onTouchEvent  (a `push {..,lr}`) -- a global touch listener:
      returning true intercepts the event before any control sees it
  mainActivity::onTimer       (mov r0, r1)
Every address (hooks, timer primitives, PLT stubs, the 2582 call sites) is resolved from the
ELF by symbol / import name (`mods/elf32.py`), so the same patch applies to the 2603 build and
to the OTA builds; tests/test_screenoff_patch.py runs on both.
A new RWX PT_LOAD (repurposed PT_GNU_STACK slot), placed after the last PT_LOAD/.bss of the
image, holds cave_touch, cave_timer and a 4-byte state word g_state.

FlyThings MotionEvent = {mActionStatus, mX, mY, ...}; NONE=0 DOWN=1 UP=2 MOVE=3
CANCEL=4 (from lylinkviewActivity::onTouchEvent: `cmp #1` -> "E_ACTION_DOWN").

  g_state 0 normal:  DOWN in corner -> registerUserTimer(id, 700ms); MOVE out of the corner,
                     UP or CANCEL -> unregisterTimer(id). Touch passes through.
  timer fires:       if g_state==0 -> g_state=1 + backlightOff. Returns false (one-shot).
  g_state 1 blank:   every touch swallowed; a DOWN -> backlightOn, unregisterTimer,
                     g_state=2.
  g_state 2 waking:  swallow the rest of that touch; UP/CANCEL -> g_state=0.

`build(clean)` returns the patched bytes (tested in tests/test_screenoff_patch.py);
running the script writes build/tree/lib/libzkgui.so.

`build(clean, diag=True)` (script: `--diag`) adds observability ONLY, no behaviour change:
  * a marker line in /tmp/so.log at each stage (arm / fire / off / wake) via system();
  * factory code 2582 -- which silently did nothing on the device -- becomes a USB "runner":
    for every mounted USB/SD mount point it copies /tmp/t113.log + /tmp/so.log, writes
    t113_diag.txt (mounts, /tmp, /mnt/extsd/temp, firmware-looking files, logcat?, dmesg, ps),
    copies any small stored *.mce, and runs <stick>/run.sh (output -> run.out) if present.
    The command string lives in the cave and the two `ldr r0,[pc,..]` literals that pointed at
    the original string are re-aimed at it.
"""
from __future__ import annotations

import struct
import sys
from dataclasses import dataclass, replace
from pathlib import Path

from keystone import KS_ARCH_ARM, KS_MODE_ARM, KS_MODE_LITTLE_ENDIAN, Ks

REPO  = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))                 # so `python mods/patch_screenoff.py` finds mods.elf32
from mods.elf32 import Elf                    # noqa: E402

CLEAN = REPO / 'references/ext_ui/lib/libzkgui.so'
DST   = REPO / 'build/tree/lib/libzkgui.so'
BAK   = REPO / 'build/libzkgui.so.orig'

# Same primitives carActivity::onTouchEvent uses for its touch-armed timer (DOWN registers
# id 0x19, UP unregisters). resetUserTimer is NOT used: nothing in libzkgui.so calls it, and
# it isn't known to create a timer that was never registered.
SYM_TOUCH   = '_ZN12mainActivity12onTouchEventERK11MotionEvent'
SYM_TIMER   = '_ZN12mainActivity7onTimerEi'
SYM_REG     = '_ZN12mainActivity17registerUserTimerEii'      # (this, id, ms)
SYM_UNREG   = '_ZN12mainActivity19unregisterUserTimerEi'     # (this, id)
PLT_GI      = '_ZN16BrightnessHelper11getInstanceEv'
PLT_BON     = '_ZN16BrightnessHelper11backlightOnEv'
PLT_BOFF    = '_ZN16BrightnessHelper12backlightOffEv'
TIMER_ID    = 0x2B67       # framework uses 20-27, the vendor's touch timer uses 100; this is clear
HB_W, HB_H  = 160, 100     # corner hitbox: x < 160, y < 100
LONG_MS     = 700
ACT = dict(DOWN=1, UP=2, MOVE=3, CANCEL=4)
PA = 0x1000

# --- diag build ---------------------------------------------------------------------
# code 2582 runs system("cp /tmp/t113.log /mnt/usbotg/") in factoryActivity's OK paths (touch
# button + iDrive key). Each call site is `ldr r0,[pc,#x]; add r0,pc,r0; bl system`.
ORIG_2582 = b"cp /tmp/t113.log /mnt/usbotg/"
MARKS = {f"MARK_{n}": f"echo {n.lower()} >> /tmp/so.log"
         for n in ("ARM", "WAKE", "FIRE", "OFF")}
CMD_2582 = " ".join([
    # Runs in the background (system() would freeze the UI thread while `find` walks the
    # filesystem). For every *mounted* USB/SD mount point: copy the logs, write a diagnostics
    # file, copy any small stored .mce firmware, and run <stick>/run.sh if the stick has one.
    "( sync;",
    "for d in /mnt/usbotg /mnt/usb1 /mnt/extsd; do",
    'grep -q " $d " /proc/mounts || continue;',
    "cp /tmp/t113.log /tmp/so.log $d/ 2>/dev/null;",
    "( echo '== date'; date; echo '== mounts'; cat /proc/mounts; echo '== tmp'; ls -l /tmp;",
    "echo '== extsd/temp'; ls -l /mnt/extsd/temp; echo '== logcat?'; command -v logcat;",
    "echo '== firmware-looking files';",
    'for e in mce bin img; do find / /data /mnt/extsd -xdev -size +20k -name "*.$e"; done;',
    "echo '== backlight'; ls /sys/class/backlight /sys/class/disp;",
    "echo '== dmesg'; dmesg | tail -n 300; echo '== ps'; ps ) > $d/t113_diag.txt 2>&1;",
    'find / /data /mnt/extsd -xdev -size +20k -size -2000k -name "*.mce"'
    ' | while read f; do cp "$f" $d/; done;',
    "[ -f $d/run.sh ] && sh $d/run.sh > $d/run.out 2>&1;",
    "done; sync ) > /dev/null 2>&1 &",
])

ks = Ks(KS_ARCH_ARM, KS_MODE_ARM | KS_MODE_LITTLE_ENDIAN)


@dataclass(frozen=True)
class Addrs:
    """Everything the patch needs to know about ONE libzkgui build."""
    on_touch: int            # mainActivity::onTouchEvent (hook = first insn)
    on_timer: int            # mainActivity::onTimer      (hook = first insn)
    reg_timer: int           # mainActivity::registerUserTimer
    unreg_timer: int         # mainActivity::unregisterUserTimer
    getinstance: int         # PLT: BrightnessHelper::getInstance
    backlight_on: int        # PLT: BrightnessHelper::backlightOn
    backlight_off: int       # PLT: BrightnessHelper::backlightOff
    system: int              # PLT: system
    sites_2582: tuple = ()   # `ldr r0,[pc,..]` of each system("cp /tmp/t113.log ...") call
    str_2582: int = 0        # address of that command string


@dataclass
class Patched:
    data: bytes
    cave_va: int
    cave_size: int
    touch_va: int
    timer_va: int
    gstate_va: int
    addr: Addrs
    menu: object = None          # mods.menu_port.MenuPatch when built with menu=True


def resolve(elf: Elf) -> Addrs:
    """Find every address by symbol / import name. Raises if the build doesn't fit the patch."""
    plt = elf.plt_stub
    a = dict(
        on_touch=elf.sym(SYM_TOUCH), on_timer=elf.sym(SYM_TIMER),
        reg_timer=elf.sym(SYM_REG), unreg_timer=elf.sym(SYM_UNREG),
        getinstance=plt(PLT_GI), backlight_on=plt(PLT_BON), backlight_off=plt(PLT_BOFF),
        system=plt('system'),
    )
    strs = elf.find_all(ORIG_2582 + bytes(1))
    if len(strs) == 1:
        sites = []
        for ldr, add, rn in elf.pc_refs(strs[0]):
            w = elf.u32(ldr + 8)
            is_bl_system = (w >> 24) == 0xEB and \
                ldr + 16 + (((w & 0xFFFFFF) ^ 0x800000) - 0x800000) * 4 == a['system']
            if rn == 0 and add == ldr + 4 and is_bl_system:
                sites.append(ldr)
        a.update(sites_2582=tuple(sites), str_2582=strs[0])
    return Addrs(**a)


# --- assembler: one insn per line, `NAME:` lines are labels usable as {NAME} ---
def labels(lines, start_va):
    out, va = {}, start_va
    for ln in lines:
        if ln.endswith(':'):
            out[ln[:-1]] = va
        else:
            va += 4
    return out, va - start_va


def expand(lines, diag):
    """`@MARK_X` slots: three insns (`add r0, pc, #str; bl system`) in a diag build, else nothing."""
    out = []
    for ln in lines:
        if not ln.startswith('@'):
            out.append(ln)
        elif diag:
            name = ln[1:]
            out += [f"{name}_PC:", f"add r0, pc, #{{D_{name}}}", "bl #{SYS}"]
    return out


def arm_imm_ok(v):
    """Can `v` be an ARM data-processing immediate (8 bits rotated by an even amount)?"""
    return any((((v << r) | (v >> (32 - r))) & 0xFFFFFFFF) < 256 for r in range(0, 32, 2))


def A(lines, start_va, syms):
    out = bytearray(); va = start_va
    for ln in lines:
        if ln.endswith(':'):
            continue
        s = ln.format(**syms)
        if s.startswith('.word '):                   # raw word (the displaced original insn)
            out += struct.pack('<I', int(s.split()[1], 0)); va += 4
            continue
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
    "@MARK_WAKE",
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
    "bl #{REG}",
    "@MARK_ARM",
    "DONE:",
    "ldmfd sp!, {{r0,r1,r2,r3,r4,lr}}",
    ".word {DISP_TOUCH}",                        # displaced original first insn (a push)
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
    "@MARK_FIRE",
    "bl #{GI}",
    "bl #{BOFF}",
    "@MARK_OFF",
    "TRET:",
    "mov r0, #0",                                # false = stop this timer (one-shot)
    "ldmfd sp!, {{r4,pc}}",
    "TORIG:",
    ".word {DISP_TIMER}",                        # displaced original first insn (mov r0, r1)
    "b #{TCONT}",
]


def build(clean: bytes, diag: bool = False, menu: bool = False, *, diagnostic_commands=None, screen_v5=False, screen_native=False, main_indices=None) -> Patched:
    SO = bytearray(clean)
    orig_len = len(SO)

    e_phoff     = struct.unpack_from('<I', SO, 0x1c)[0]
    e_phnum     = struct.unpack_from('<H', SO, 0x2c)[0]
    e_phentsize = struct.unpack_from('<H', SO, 0x2a)[0]
    phdrs = [list(struct.unpack_from('<IIIIIIII', SO, e_phoff + i*e_phentsize)) for i in range(e_phnum)]
    gnu_stack = next(i for i, p in enumerate(phdrs) if p[0] == 0x6474e551)

    elf = Elf(clean)
    addr = resolve(elf)
    if screen_v5:
        addr=replace(addr,backlight_on=elf.plt_stub('_ZN16BrightnessHelper8screenOnEv'),
                     backlight_off=elf.plt_stub('_ZN16BrightnessHelper9screenOffEv'))
    if diag and not addr.sites_2582:
        raise SystemExit("diag build needs the factory 2582 call sites, none found in this build")

    # the two hooked instructions: keep the originals, they are executed inside the cave
    disp_touch = struct.unpack_from('<I', clean, addr.on_touch)[0]
    disp_timer = struct.unpack_from('<I', clean, addr.on_timer)[0]
    assert disp_touch & 0xFFFF0000 == 0xE92D0000 and disp_touch & 0x4000, hex(disp_touch)  # stmfd sp!,{..,lr}
    assert disp_timer == 0xE1A00001, hex(disp_timer)                                       # mov r0, r1
    assert (struct.unpack_from('<I', clean, addr.on_timer + 4)[0] >> 24) == 0xEA           # b onUI_Timer

    cave_off = orig_len
    # after the last PT_LOAD (its .bss included); never below the historical 0x680000
    cave_base = max(0x680000, (elf.load_end() + PA - 1) & ~(PA - 1))
    cave_va = cave_base + (cave_off % PA)
    assert cave_va % PA == cave_off % PA

    if screen_v5:
        from mods.screenoff_v5 import sources
        touch_lines,timer_lines=sources(native=screen_native)
    else:
        touch_lines,timer_lines=TOUCH,TIMER
    touch_src = expand(touch_lines, diag)
    timer_src = expand(timer_lines, diag)
    TOUCH_VA = cave_va
    l_touch, touch_len = labels(touch_src, TOUCH_VA)
    TIMER_VA = TOUCH_VA + touch_len
    l_timer, timer_len = labels(timer_src, TIMER_VA)
    GSTATE_VA = (TIMER_VA + timer_len + 3) & ~3

    # diag strings sit right after g_state (4-aligned, so `add r0, pc, #imm` reaches them)
    strings, STR_VA, end = {}, {}, GSTATE_VA + 4
    if diag:
        for name, text in {**MARKS, "CMD": CMD_2582, **(diagnostic_commands or {})}.items():
            strings[name] = text.encode() + bytes(1)
            STR_VA[name] = end
            end = (end + len(strings[name]) + 3) & ~3

    # optional: the community home-menu logic (mods/menu_port.py) shares this cave
    mp = None
    if menu:
        from mods import menu_port
        mp = menu_port.build(elf, end,main_indices=main_indices)
        end = (end + len(mp.blob) + 3) & ~3
    CAVE_SIZE = (end - cave_va + 0xF) & ~0xF

    common = dict(GI=addr.getinstance, TID=TIMER_ID, SYS=addr.system, **ACT)
    sd_touch = dict(common, **l_touch,
        D_GS = GSTATE_VA - (l_touch['GS_PC'] + 8),
        BON = addr.backlight_on, BOFF=addr.backlight_off, REG = addr.reg_timer, UNREG = addr.unreg_timer,
        CONT = addr.on_touch + 4, HW = HB_W, HH = HB_H, MS = LONG_MS,
        DISP_TOUCH = disp_touch,
    )
    sd_timer = dict(common, **l_timer,
        D_GS = GSTATE_VA - (l_timer['GS_PC'] + 8),
        BOFF = addr.backlight_off, BON=addr.backlight_on, TCONT = addr.on_timer + 4,
        DISP_TIMER = disp_timer,
    )
    for labs, sd in ((l_touch, sd_touch), (l_timer, sd_timer)):
        for lab, at in labs.items():
            if lab.startswith('MARK_'):
                sd['D_' + lab[:-3]] = STR_VA[lab[:-3]] - (at + 8)
    assert sd_touch['D_GS'] > 0 and sd_timer['D_GS'] > 0   # keystone rejects unencodable imms
    assert all(arm_imm_ok(v) for sd in (sd_touch, sd_timer)
               for k, v in sd.items() if k.startswith('D_'))

    tb = A(touch_src, TOUCH_VA, sd_touch)
    mb = A(timer_src, TIMER_VA, sd_timer)
    cave = bytearray(CAVE_SIZE)
    cave[0:len(tb)] = tb
    cave[touch_len:touch_len+len(mb)] = mb       # g_state stays 0
    for name, blob in strings.items():
        at = STR_VA[name] - cave_va
        cave[at:at+len(blob)] = blob
    if mp is not None:
        cave[mp.base - cave_va:mp.base - cave_va + len(mp.blob)] = mp.blob

    # --- hooks ---
    def hook(at, target):
        b, _ = ks.asm(f"b #{target}", at); b = bytes(b)
        assert len(b) == 4
        old = bytes(SO[at:at+4]); SO[at:at+4] = b
        return old
    hook(addr.on_touch, TOUCH_VA)
    hook(addr.on_timer, TIMER_VA)

    # --- diag: re-aim the two 2582 `cp` literals at the cave's command string ---
    if diag:
        for ldr in addr.sites_2582:
            w = struct.unpack_from('<I', SO, ldr)[0]
            assert w & 0xFFFFF000 == 0xE59F0000, hex(w)                  # ldr r0, [pc, #imm]
            lit, add = ldr + 8 + (w & 0xFFF), ldr + 4
            assert struct.unpack_from('<I', SO, add)[0] == 0xE08F0000    # add r0, pc, r0
            old = (add + 8 + struct.unpack_from('<I', SO, lit)[0]) & 0xFFFFFFFF
            assert old == addr.str_2582, hex(old)
            struct.pack_into('<I', SO, lit, (STR_VA['CMD'] - (add + 8)) & 0xFFFFFFFF)

        if diagnostic_commands and 'START' in diagnostic_commands:
            original = b'logcat -v time > /tmp/t113.log'
            hits = elf.find_all(original + b'\0')
            assert len(hits) == 1, 'Unexpected native log command'
            refs = elf.pc_refs(hits[0])
            assert len(refs) == 1, 'Unexpected native log-start references'
            ldr, add, reg = refs[0]
            assert reg == 0 and elf.u32(add) == 0xE08F0000
            lit = ldr + 8 + (elf.u32(ldr) & 0xFFF)
            struct.pack_into('<I', SO, lit, (STR_VA['START'] - (add + 8)) & 0xFFFFFFFF)

    # --- menu port: overwrite the re-wired words of the original code ---
    if mp is not None:
        for at, word in mp.edits:
            struct.pack_into('<I', SO, at, word)

    # --- append cave, convert GNU_STACK -> PT_LOAD ---
    SO += cave
    p = phdrs[gnu_stack]
    p[0], p[1], p[2], p[3] = 1, cave_off, cave_va, cave_va
    p[4] = p[5] = CAVE_SIZE
    p[6], p[7] = 7, PA
    struct.pack_into('<IIIIIIII', SO, e_phoff + gnu_stack*e_phentsize, *p)

    return Patched(bytes(SO), cave_va, CAVE_SIZE, TOUCH_VA, TIMER_VA, GSTATE_VA, addr, mp)


def main():
    from capstone import CS_ARCH_ARM, CS_MODE_ARM, Cs
    cs = Cs(CS_ARCH_ARM, CS_MODE_ARM)

    clean = CLEAN.read_bytes()             # always patch a pristine copy
    if not BAK.exists():
        BAK.write_bytes(clean)
    diag = '--diag' in sys.argv[1:]
    p = build(clean, diag=diag, menu='--menu' in sys.argv[1:])
    DST.write_bytes(p.data)
    print("DIAG build (markers + robust 2582)" if diag else "release build")

    print(f"cave va=0x{p.cave_va:x} off=0x{len(clean):x} size=0x{p.cave_size:x}  g_state@0x{p.gstate_va:x}")
    print(f"file {len(clean)} -> {len(p.data)}  (+{len(p.data)-len(clean)})")
    for tag, at in (("onTouchEvent", p.addr.on_touch), ("onTimer", p.addr.on_timer)):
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
