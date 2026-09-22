"""Locate, by STRUCTURE (not by address), the pieces of mainActivity's home-menu logic that the
community "User Configurated" UI patches -- in any libzkgui build (2603 or OTA).

What the community patch edits (see docs/ota-integration.md):
  * four tile-click handlers  F1..F4: `switch (index)` jump tables that open eq/car/dash/bg
    activities or start a phone link;
  * the iDrive selection code in mainActivity's protocol-data handler: a `cmp rN,#k ; beq L_k`
    chain on the "current menu item" field, fed by a page-state switch;
  * three iDrive "press" case bodies that set the page-state field and select a radio button.

Everything returned here is read from the binary being patched; nothing is hard-coded per build.
"""
from __future__ import annotations

import struct
from dataclasses import dataclass, field

from capstone import CS_ARCH_ARM, CS_MODE_ARM, Cs

from mods.elf32 import Elf

_cs = Cs(CS_ARCH_ARM, CS_MODE_ARM)
_cs.detail = False


def _bdst(so: bytes, a: int) -> int | None:
    """Target of the `b`/`bl` at `a` (any condition), else None."""
    w = struct.unpack_from('<I', so, a)[0]
    if (w >> 25) & 7 != 5:
        return None
    imm = w & 0xFFFFFF
    imm = imm - (1 << 24) if imm & 0x800000 else imm
    return a + 8 + imm * 4


def _pc_lit(so: bytes, a: int) -> tuple[int, int] | None:
    """(register, literal-word address) if the word at `a` is `ldr rN,[pc,#+-imm]`, else None."""
    w = struct.unpack_from('<I', so, a)[0]
    if (w & 0x0F7F0000) != 0x051F0000 or (w >> 28) != 0xE:
        return None
    imm = w & 0xFFF
    return (w >> 12) & 0xF, a + 8 + (imm if (w >> 23) & 1 else -imm)


def _is_uncond_b(so: bytes, a: int) -> bool:
    return (struct.unpack_from('<I', so, a)[0] >> 24) == 0xEA


@dataclass
class SwitchTable:
    func: int                # function start (the `push {..,lr}`)
    cmp_at: int              # address of `cmp r1,#N`
    n: int                   # N (cases 0..N)
    targets: list[int]       # N+2 branch targets: [0] = default (index > N), [1+c] = case c
    table_at: int = 0        # address of targets[0] (the word after `addls pc,pc,rN,lsl #2`)


@dataclass
class Anchors:
    elf: Elf
    widget_off: dict[int, int]            # widget id -> offset inside the global block G
    G: int                                # the mainActivity widget/global block
    tile_funcs: list[SwitchTable]         # F1..F4 in address order
    page_field: int                       # address of the page-state word (the "[X+0x18]")
    page_switch: SwitchTable              # `sub r3,#1 ; cmp r3,#4 ; addls pc` (5 pages)
    menu_field_off: int                   # offset of the "current menu item" field inside G
    chain_load: int                       # address of the `ldr rN,[rM,#off]` that starts the chain
    chain_reg: int                        # register the chain compares
    chain: list[tuple[int, int]]          # [(k, beq_addr)] in order, plus their targets below
    chain_targets: dict[int, int]         # k -> label
    press_bodies: list[dict] = field(default_factory=list)   # the three iDrive press bodies
    common_exit: int = 0


# ------------------------------------------------------------------------------ widgets
def widget_offsets(elf: Elf) -> tuple[int, dict[int, int], int]:
    """(G, id -> offset in G, offset of mActivityPtr) from mainActivity::onCreate."""
    so = elf.data
    va = elf.sym('_ZN12mainActivity8onCreateEv')
    sz = elf.symbols()['_ZN12mainActivity8onCreateEv'][1]
    find = elf.plt_stub('_ZN7BaseApp15findControlByIDEi')
    G, pend = None, {}
    cur_id = awaiting = None
    out: dict[int, int] = {}
    this_off = None
    for i in _cs.disasm(so[va:va + sz], va):
        w = struct.unpack_from('<I', so, i.address)[0]
        lit = _pc_lit(so, i.address)
        if lit:
            pend[lit[0]] = struct.unpack_from('<I', so, lit[1])[0]
        if (w >> 20) == 0xE08 and ((w >> 16) & 0xF) == 0xF and (w & 0xF) in pend and ((w >> 12) & 0xF) == (w & 0xF):
            g = (i.address + 8 + pend[w & 0xF]) & 0xFFFFFFFF
            G = G or g
        if i.mnemonic == 'movw' and i.op_str.startswith('r1,'):
            cur_id = int(i.op_str.split('#')[1], 16)
        elif i.mnemonic == 'movt' and i.op_str.startswith('r1,') and cur_id is not None:
            cur_id |= int(i.op_str.split('#')[1], 16) << 16
        elif i.mnemonic == 'bl' and int(i.op_str[1:], 16) == find:
            awaiting = cur_id
        elif i.mnemonic == 'str' and i.op_str.startswith('r0, [r') and '#' in i.op_str \
                and 'sp' not in i.op_str and awaiting is not None:
            out[awaiting] = int(i.op_str.split('#')[1].rstrip(']'), 16)
            awaiting = None
        elif i.mnemonic == 'str' and i.op_str.startswith('r4, [r') and '#' in i.op_str and 'sp' not in i.op_str:
            this_off = int(i.op_str.split('#')[1].rstrip(']'), 16)
    assert G is not None and this_off is not None
    return G, out, this_off


# ------------------------------------------------------------------------------ switch tables
def _prologues(so: bytes, lo: int, hi: int) -> list[int]:
    out = []
    for a in range(lo, hi, 4):
        w = struct.unpack_from('<I', so, a)[0]
        if (w & 0xFFFF0000) == 0xE92D0000 and (w & 0x4000):
            out.append(a)
    return out


def switch_tables(elf: Elf, lo: int, hi: int) -> list[SwitchTable]:
    """Every `cmp rX,#N ; ... addls pc,pc,rX,lsl #2` jump table in [lo,hi)."""
    so = elf.data
    pro = _prologues(so, lo, hi)
    res = []
    for a in range(lo, hi - 16, 4):
        w = struct.unpack_from('<I', so, a)[0]
        if (w & 0xFFF0F000) != 0xE3500000:
            continue
        rn, n = (w >> 16) & 0xF, w & 0xFF
        for k in (1, 2, 3):
            x = struct.unpack_from('<I', so, a + 4 * k)[0]
            if (x & 0xFFFFFFF0) == 0x908FF100 and (x & 0xF) == rn:      # addls pc,pc,rN,lsl #2
                tb = a + 4 * k + 4
                tg = []
                for j in range(n + 2):
                    if not _is_uncond_b(so, tb + 4 * j):
                        break
                    tg.append(_bdst(so, tb + 4 * j))
                if len(tg) == n + 2:
                    func = max((p for p in pro if p <= a), default=a)
                    res.append(SwitchTable(func, a, n, tg, tb))
                break
    return res


def mainactivity_region(elf: Elf) -> tuple[int, int]:
    s = elf.symbols()
    return (s['_ZN12mainActivity17videoLoopPlaybackEP11ZKVideoViewij'][0],
            s['_ZN12mainActivity8onCreateEv'][0])


def _strings_of(elf: Elf, lo: int, hi: int) -> set[str]:
    so = elf.data
    out, pend = set(), {}
    for a in range(lo, hi, 4):
        w = struct.unpack_from('<I', so, a)[0]
        lit = _pc_lit(so, a)
        if lit:
            if 0 <= lit[1] and lit[1] + 4 <= len(so):
                pend[lit[0]] = struct.unpack_from('<I', so, lit[1])[0]
        elif (w >> 20) == 0xE08 and ((w >> 16) & 0xF) == 0xF and (w & 0xF) in pend and ((w >> 12) & 0xF) == (w & 0xF):
            t = (a + 8 + pend[w & 0xF]) & 0xFFFFFFFF
            if 0 < t < len(so) - 4:
                try:
                    out.add(so[t:so.index(b'\0', t)].decode('ascii'))
                except Exception:
                    pass
    return out


def find_tile_funcs(elf: Elf) -> list[SwitchTable]:
    """The four tile-click handlers: small functions whose jump table reaches the eq/car/dash/bg
    activities."""
    lo, hi = mainactivity_region(elf)
    want = {'eqActivity', 'carActivity', 'dashActivity', 'bgActivity'}
    out = []
    for t in switch_tables(elf, lo, hi):
        end = min([p for p in _prologues(elf.data, t.func + 4, hi)] or [hi])
        if (want <= _strings_of(elf, t.func, end)) and end - t.func < 0x400:
            out.append(t)
    return out


# ------------------------------------------------------------------------------ page switch + chain
def _pc_global(so: bytes, at: int, reg: int, window: int = 6) -> int | None:
    """Address that `ldr reg,[pc,#x] ... add reg,pc,reg` (in the `window` insns before `at`)
    puts in `reg`."""
    pend = None
    for a in range(at - 4 * window, at, 4):
        w = struct.unpack_from('<I', so, a)[0]
        lit = _pc_lit(so, a)
        if lit and lit[0] == reg:
            pend = struct.unpack_from('<I', so, lit[1])[0]
        elif (w >> 20) == 0xE08 and ((w >> 16) & 0xF) == 0xF and (w & 0xF) == reg \
                and ((w >> 12) & 0xF) == reg and pend is not None:
            return (a + 8 + pend) & 0xFFFFFFFF
    return None


def find_page_switch(elf: Elf) -> tuple[SwitchTable, int]:
    """`ldr r3,[X+0x18] ; sub r3,r3,#1 ; cmp r3,#4 ; addls pc,pc,r3,lsl #2` -> (table, X+0x18)."""
    so = elf.data
    lo, hi = mainactivity_region(elf)
    hits = []
    for t in switch_tables(elf, lo, hi):
        if t.n != 4:
            continue
        # sub r3,r3,#1 right before the cmp, and an `ldr r3,[r3,#0x18]` before that
        if struct.unpack_from('<I', so, t.cmp_at - 4)[0] != 0xE2433001:
            continue
        w = struct.unpack_from('<I', so, t.cmp_at - 8)[0]
        if (w & 0xFFFFF000) != 0xE5933000 or (w & 0xFFF) != 0x18:
            continue
        x = _pc_global(so, t.cmp_at - 8, 3)
        if x is not None:
            hits.append((t, x + 0x18))
    assert len(hits) == 1, f"expected exactly one page-state switch, found {len(hits)}"
    return hits[0]


def find_chain(elf: Elf, page_sw: SwitchTable, G: int) -> dict:
    """The iDrive selection chain that the page-5 case falls into:
        ldr r3,[pc..]; add r3,pc,r3 ; ldr rC,[r3,#OFF] ; (cmp rC,#k ; beq L_k)*"""
    so = elf.data
    start = page_sw.targets[-1]                 # page 5 = the last table entry
    a = start
    g = _pc_global(so, a + 8, 3)
    assert g == G, f"chain base {g and hex(g)} is not the widget block {G:#x}"
    ldr_at = a + 8
    w = struct.unpack_from('<I', so, ldr_at)[0]
    assert (w & 0xFFFF0000) == 0xE5930000, hex(w)              # ldr rC,[r3,#off]
    rc, off = (w >> 12) & 0xF, w & 0xFFF
    chain, targets = [], {}
    p = ldr_at + 4
    k = 0
    while True:
        c = struct.unpack_from('<I', so, p)[0]
        b = struct.unpack_from('<I', so, p + 4)[0]
        if (c & 0xFFF0F000) != 0xE3500000 or ((c >> 16) & 0xF) != rc or (c & 0xFF) != k or (b >> 24) != 0x0A:
            break
        chain.append((k, p + 4)); targets[k] = _bdst(so, p + 4)
        p += 8; k += 1
    assert k >= 8, f"chain too short ({k})"
    return dict(load=ldr_at, reg=rc, off=off, chain=chain, targets=targets, after=p)


def find_press_bodies(elf: Elf, page_field: int, G: int, offs: dict[int, int]) -> list[dict]:
    """The iDrive 'press' bodies:  setVisible(LEFT,1) ; page = P ; setChecked(LEFT,id) ; b exit."""
    so = elf.data
    lo, hi = mainactivity_region(elf)
    setchk = elf.plt_stub('_ZN12ZKRadioGroup12setCheckedIDEi')
    out = []
    for a in range(lo, hi, 4):
        w = struct.unpack_from('<I', so, a)[0]
        if (w & 0xFFF00000) == 0xE3000000 and (w >> 12) & 0xF == 1:             # movw r1,#imm
            rid = ((w >> 4) & 0xF000) | (w & 0xFFF)
            if rid not in (0x55F8, 0x55F5):
                continue
            # mov r3,#P ; str r3,[rX,#0x18] ; bl setCheckedID   within the next 3 insns
            seq = [struct.unpack_from('<I', so, a + 4 * j)[0] for j in range(1, 4)]
            P = next((s & 0xFF for s in seq if (s & 0xFFFFF000) == 0xE3A03000), None)
            has_str = any((s & 0xFFF0FFFF) == 0xE5803018 for s in seq)
            bl_at = next((a + 4 * (j + 1) for j, s in enumerate(seq) if (s >> 24) == 0xEB and _bdst(so, a + 4 * (j + 1)) == setchk), None)
            if P is None or not has_str or bl_at is None:
                continue
            # body start = instruction after the preceding unconditional `b`
            s = a - 4
            while not _is_uncond_b(so, s):
                s -= 4
            start = s + 4
            # body end: the `b common_exit` after the bl (allow one setVisible in between, as in body 2)
            e = bl_at + 4
            for _ in range(4):
                if _is_uncond_b(so, e):
                    break
                e += 4
            out.append(dict(start=start, radio=rid, page=P, bl=bl_at, exit_b=e, exit=_bdst(so, e)))
    return out


def find_anchors(elf: Elf) -> Anchors:
    G, offs, _ = widget_offsets(elf)
    tiles = find_tile_funcs(elf)
    assert len(tiles) == 4, len(tiles)
    psw, pfield = find_page_switch(elf)
    ch = find_chain(elf, psw, G)
    presses = find_press_bodies(elf, pfield, G, offs)
    exits = {p['exit'] for p in presses}
    return Anchors(elf=elf, widget_off=offs, G=G, tile_funcs=tiles, page_field=pfield,
                   page_switch=psw, menu_field_off=ch['off'], chain_load=ch['load'],
                   chain_reg=ch['reg'], chain=ch['chain'], chain_targets=ch['targets'],
                   press_bodies=presses, common_exit=exits.pop() if len(exits) == 1 else 0)


# ------------------------------------------------------------------------------ open-activity helpers
def _func_entry(so: bytes, push_at: int) -> int:
    """GCC hoists up to three `ldr`/`mov` before the `push {..,lr}`: walk back to the true entry."""
    a = push_at
    for _ in range(4):
        prev = struct.unpack_from('<I', so, a - 4)[0]
        term = ((prev >> 24) == 0xEA                                  # b
                or (prev & 0xFFFF0000) == 0xE8BD0000 and prev & 0x8000  # pop {..pc}
                or prev == 0xE12FFF1E)                                # bx lr
        if term or (prev >> 28) != 0xE:
            break
        a -= 4
    return a


def find_open_helper(elf: Elf, activity: str, *, needs_access: bool = False) -> int:
    """Entry of the small static helper `log(); [access(..);] EasyUIContext::getInstance()
    .openActivity(activity)` -- what the community stubs call for Media / Video / ...

    The menu has several buttons per tile (one per scroll-window variant); each has its own copy
    of the helper that differs only in its log text. The copy with the LOWEST address is the one
    the community patch uses in 2603, so the same rule is applied to every build."""
    so = elf.data
    open_act = elf.plt_stub('_ZN13EasyUIContext12openActivityEPKcP6Intent')
    logp = elf.plt_stub('__android_log_print')
    acc = elf.plt_stub('access') if needs_access else None
    needle = bytes(1) + activity.encode() + bytes(1)
    found = set()
    for hit in elf.find_all(needle):
        for ldr, add, rn in elf.pc_refs(hit + 1):
            end = ldr
            while end - ldr <= 0x60:
                end += 4
                w = struct.unpack_from('<I', so, end)[0]
                if (w & 0xFFFF0000) == 0xE8BD0000 and w & 0x8000:      # pop {..,pc}
                    break
            else:
                continue
            start = ldr
            while start > ldr - 0x80 and not ((struct.unpack_from('<I', so, start)[0] & 0xFFFF0000) == 0xE92D0000
                                                and struct.unpack_from('<I', so, start)[0] & 0x4000):
                start -= 4
            else:
                if start <= ldr - 0x80:
                    continue
            entry = _func_entry(so, start)
            calls = {_bdst(so, a) for a in range(entry, end + 4, 4)
                     if (struct.unpack_from('<I', so, a)[0] >> 24) in (0xEB, 0xEA)}
            if open_act in calls and logp in calls and (not needs_access or acc in calls):
                found.add(entry)
    assert found, f"no helper opens {activity!r}"
    return min(found)
