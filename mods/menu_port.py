"""Port of the community "User Configurated" home-menu logic onto any libzkgui build.

The community UI (references/ext_ui) changes 942 bytes of libzkgui.so. Instead of copying those
bytes -- impossible on a rebuilt binary -- this module re-creates the same behaviour from a small
specification and applies it to whatever build it is given, locating every anchor by structure
(`mods/menu_anchors.py`) and re-assembling the new routines against that build's own widget
offsets, register roles and helper functions.

What the community changed (all in mainActivity):

* Four tile-click handlers F1..F4 (`switch (tile) { open eq/car/dash/bg ... }`): the jump tables
  are re-wired (TILE_WIRING) so the tiles of the new layout do what their labels say --
  open Media / Video / Bluetooth-settings / Settings, start Android Auto / CarPlay -- and open or
  close the app-tile sub-pages by showing/hiding the appSlideWindow variants.
* The iDrive selection code (page-5 case of the page-state switch): a `cmp rC,#k ; beq L_k` chain
  on the current menu item, re-wired (CHAIN_WIRING), plus a *selector* that runs before the chain
  and, while one of the app sub-pages is visible, maps the item index to that page's entries.
* Three iDrive "press" bodies that used to pick page 4 / 1 now all jump to page 5 with the hover
  radio group selected (PAGE5).

`build(elf, base)` returns the new code block plus the words to overwrite;
`mods/patch_screenoff.py` places the block in its cave segment.
"""
from __future__ import annotations

import re
import struct
from dataclasses import dataclass, field

from keystone import KS_ARCH_ARM, KS_MODE_ARM, KS_MODE_LITTLE_ENDIAN, Ks

from mods import menu_anchors as ma
from mods.elf32 import Elf

_ks = Ks(KS_ARCH_ARM, KS_MODE_ARM | KS_MODE_LITTLE_ENDIAN)

# widget ids (main.ftu) the community logic toggles
APP, APP_CN, APP_NP, APP_CNNP = 30001, 30002, 30003, 30004     # app tile slide windows
HOVER, LEFT = 94001, 94002                                     # hover / left-menu radio groups
PAGE5_RADIO = 0x55F1                                           # radio id selected on page 5
SUBPAGE = {'np': APP_NP, 'cn': APP_CN, 'cnnp': APP_CNNP}       # the three sub-page windows

# Tile handlers: table index -> what it does in the community layout.
#   ('orig', j)   the ORIGINAL body that table index j had (same handler, moved to another tile)
#   ('cave', n)   a re-assembled show/hide routine below
#   ('call', h)   `bl <open-activity helper> ; pop {r4,pc}`
# (index 0 = default, index 1+c = case c; F1..F4 in address order)
TILE_WIRING = {
    0: {1: ('orig', 4), 2: ('orig', 3), 3: ('cave', 'back_np')},
    1: {2: ('cave', 'show_np'), 3: ('cave', 'show_cn'), 4: ('orig', 2), 5: ('cave', 'show_cnnp'),
        6: ('orig', 6), 7: ('orig', 5), 8: ('call', 'settings')},
    2: {1: ('call', 'btsetting'), 2: ('orig', 7), 3: ('orig', 8), 4: ('cave', 'back_cn')},
    3: {1: ('call', 'music'), 2: ('call', 'video'), 3: ('cave', 'back_cnnp')},
}
# open-activity helpers: name -> (activity, needs access() call)
HELPERS = {'music': ('musicActivity', False), 'btsetting': ('btsettingActivity', False),
           'video': ('videoActivity', False), 'settings': ('settingsActivity', True)}

# iDrive chain: k -> where `beq` goes now (unlisted k keep their original target)
CHAIN_WIRING = {1: ('land_show', 'np'), 2: ('land_show', 'cn'), 3: ('chain', 1),
                4: ('land_show', 'cnnp'), 6: ('chain', 4), 7: ('page', 4)}


# ---------------------------------------------------------------------------- tiny assembler
class Block:
    """Position-dependent code block. Ops: ('L',name) label; ('I',text) one insn, `@name` is
    replaced by that label's/external address; ('G',reg,value) loads an absolute address the way
    GCC does (`ldr r,[pc,#x]; add r,pc,r` + a pool word)."""

    def __init__(self):
        self.ops: list[tuple] = []

    def L(self, name): self.ops.append(('L', name))
    def I(self, text): self.ops.append(('I', text))
    def G(self, reg, sym): self.ops.append(('G', reg, sym))

    def build(self, base: int, ext: dict[str, int]) -> tuple[bytes, dict[str, int]]:
        labels, pc, npool = {}, base, 0
        for op in self.ops:
            if op[0] == 'L': labels[op[1]] = pc
            elif op[0] == 'I': pc += 4
            else: pc += 8; npool += 1
        pool_at = pc
        env = {**ext, **labels}
        out = bytearray()
        pool = []
        pc = base
        for op in self.ops:
            if op[0] == 'L':
                continue
            if op[0] == 'I':
                text = re.sub(r'@(\w+)', lambda m: str(env[m.group(1)]), op[1])
                b, _ = _ks.asm(text, pc)
                b = bytes(b)
                assert len(b) == 4, (text, b.hex())
                out += b
                pc += 4
            else:
                _, reg, sym = op
                slot = pool_at + 4 * len(pool)
                imm = slot - (pc + 8)
                assert 0 <= imm < 4096, imm
                out += struct.pack('<I', 0xE59F0000 | (reg << 12) | imm)          # ldr rN,[pc,#imm]
                out += struct.pack('<I', 0xE08F0000 | (reg << 12) | reg)           # add rN,pc,rN
                pool.append((env[sym] - (pc + 4 + 8)) & 0xFFFFFFFF)
                pc += 8
        for w in pool:
            out += struct.pack('<I', w)
        return bytes(out), labels


def b_word(cond: int, at: int, target: int) -> int:
    """Encode `b<cond> target` placed at `at`."""
    off = (target - (at + 8)) >> 2
    assert -(1 << 23) <= off < (1 << 23), hex(target)
    return (cond << 28) | 0x0A000000 | (off & 0xFFFFFF)


@dataclass
class MenuPatch:
    blob: bytes                     # code + literal pool to place at `base`
    base: int
    labels: dict[str, int]
    edits: list[tuple[int, int]]    # (address, new 32-bit word) in the ORIGINAL code
    anchors: ma.Anchors = field(repr=False, default=None)


# ---------------------------------------------------------------------------- the port
def build_block(anc: ma.Anchors, helpers: dict[str, int], main_indices=None) -> Block:
    off = anc.widget_off
    for w in (APP, APP_CN, APP_NP, APP_CNNP, HOVER, LEFT):
        assert w in off, f"widget {w} not found in mainActivity::onCreate"
    rc = anc.chain_reg
    blk = Block()

    def vis(w, flag, base='r4'):
        blk.I(f"ldr r0, [{base}, #{off[w]}]")
        blk.I(f"mov r1, #{flag}")
        blk.I("bl #@setvis")

    # -- tile handlers: entered from F's jump table, F pushed {r4,lr} -> end with pop {r4,pc} --
    for n, w in SUBPAGE.items():
        blk.L(f'show_{n}')                       # open the sub-page: hide app tiles + hover, show it
        blk.G(4, 'G')
        vis(APP, 0); vis(HOVER, 0); vis(w, 1)
        blk.I("pop {r4, pc}")
    for n, w in SUBPAGE.items():
        blk.L(f'back_{n}')                       # "Back": hide the sub-page, show app tiles + hover
        blk.G(4, 'G')
        vis(w, 0); vis(APP, 1); vis(HOVER, 1)
        blk.I("pop {r4, pc}")
    for h in HELPERS:
        blk.L(f'call_{h}')
        blk.I(f"bl #@h_{h}")
        blk.I("pop {r4, pc}")

    # -- iDrive press bodies (inside the giant handler; its epilogue restores r4..fp) --
    blk.L('page5')
    blk.G(4, 'G')
    blk.G(5, 'PAGE')
    blk.I("mov r3, #5")
    blk.I("str r3, [r5]")                        # page-state = 5
    blk.I(f"ldr r0, [r4, #{off[HOVER]}]")
    blk.I(f"movw r1, #{PAGE5_RADIO}")
    blk.I("bl #@setchk")
    vis(LEFT, 0)
    vis(HOVER, 1)
    blk.I("b #@common_exit")

    # -- iDrive chain landings: r4 is dead here (LAND reloads it) --
    for n, w in SUBPAGE.items():
        blk.L(f'land_show_{n}')
        blk.G(4, 'G')
        vis(APP, 0); vis(w, 1)
        blk.I("b #@LAND")
    blk.L('land_app')
    blk.G(4, 'G')
    vis(APP, 1)
    blk.I("b #@LAND")
    for n, w in SUBPAGE.items():
        blk.L(f'land_hide_{n}')
        blk.G(4, 'G')
        vis(w, 0)
        blk.I("b #@land_app")

    # -- selector: replaces `ldr rC,[G+menu_field]` at the head of the chain --
    R = f"r{rc}"
    blk.L('selector')
    blk.G(rc, 'G')
    for n, w in SUBPAGE.items():
        blk.I(f"ldr r0, [{R}, #{off[w]}]")
        blk.I("bl #@isvis")
        blk.I("cmp r0, #0")
        blk.I(f"bne #@sel_{n}")
    blk.I(f"ldr {R}, [{R}, #{anc.menu_field_off}]")
    if main_indices is not None:
        for index,original in enumerate(main_indices):
            blk.I(f'cmp {R}, #{index}')
            blk.I(f'beq #@remap{index}')
        blk.I('b #@LAND')
        for index,original in enumerate(main_indices):
            blk.L(f'remap{index}');blk.I(f'mov {R}, #{original}');blk.I('b #@chain0')
    blk.I("b #@chain0")
    plan = {'np': [(0, 'Lk3'), (1, 'Lk2')],
            'cn': [(0, 'PT2'), (1, 'Lk6'), (2, 'Lk7')],
            'cnnp': [(0, 'PT1'), (1, 'PT3')]}
    for n, cases in plan.items():
        blk.L(f'sel_{n}')
        blk.I(f"ldr {R}, [{R}, #{anc.menu_field_off}]")
        for k, dst in cases:
            blk.I(f"cmp {R}, #{k}")
            blk.I(f"beq #@{dst}")
        blk.I(f"b #@land_hide_{n}")
    return blk


def context(elf: Elf):
    """Anchors, helper entries and the external-symbol table for `elf` (pristine libzkgui.so)."""
    anc = ma.find_anchors(elf)
    assert len(anc.tile_funcs) == 4 and len(anc.press_bodies) == 3 and anc.common_exit
    assert len(anc.chain_targets) >= 8
    helpers = {h: ma.find_open_helper(elf, act, needs_access=acc) for h, (act, acc) in HELPERS.items()}

    ext = dict(
        G=anc.G, PAGE=anc.page_field,
        setvis=elf.plt_stub('_ZN6ZKBase10setVisibleEb'),
        isvis=elf.plt_stub('_ZNK6ZKBase9isVisibleEv'),
        setchk=elf.plt_stub('_ZN12ZKRadioGroup12setCheckedIDEi'),
        common_exit=anc.common_exit,
        LAND=anc.page_switch.targets[0],
        chain0=anc.chain_load + 4,
        **{f'h_{h}': a for h, a in helpers.items()},
        **{f'PT{j}': t for j, t in enumerate(anc.page_switch.targets)},
        **{f'Lk{k}': t for k, t in anc.chain_targets.items()},
    )
    return ext, anc, helpers


def plan_edits(anc: ma.Anchors, labels: dict[str, int]) -> list[tuple[int, int]]:
    """The words of the original code to overwrite, given the block's label addresses."""
    edits: list[tuple[int, int]] = []
    # tile handlers
    for fi, wiring in TILE_WIRING.items():
        f = anc.tile_funcs[fi]
        for j, (kind, arg) in wiring.items():
            at = f.table_at + 4 * j
            if kind == 'orig':
                tgt = f.targets[arg]
            elif kind == 'cave':
                tgt = labels[arg]
            else:
                tgt = labels[f'call_{arg}']
            edits.append((at, b_word(0xE, at, tgt)))
    # iDrive chain
    for k, (kk, at) in enumerate(anc.chain):
        assert kk == k
        if k not in CHAIN_WIRING:
            continue
        kind, arg = CHAIN_WIRING[k]
        if kind == 'land_show':
            tgt = labels[f'land_show_{arg}']
        elif kind == 'chain':
            tgt = anc.chain_targets[arg]
        else:
            tgt = anc.page_switch.targets[arg]
        edits.append((at, b_word(0x0, at, tgt)))          # beq
    # chain head -> selector; press bodies -> page 5
    edits.append((anc.chain_load, b_word(0xE, anc.chain_load, labels['selector'])))
    for p in anc.press_bodies:
        edits.append((p['start'], b_word(0xE, p['start'], labels['page5'])))
    return edits


def build(elf: Elf, base: int, *, main_indices=None) -> MenuPatch:
    """Assemble the port for `elf` at virtual address `base` (inside the caller's cave)."""
    ext, anc, helpers = context(elf)
    blk = build_block(anc, helpers,main_indices)
    blob, labels = blk.build(base, ext)
    edits=plan_edits(anc,labels)
    if main_indices is not None:
        f=anc.tile_funcs[1]
        old=dict(edits)
        for index,original in enumerate(main_indices):
            at=f.table_at+4*(index+1);source=f.table_at+4*(original+1)
            word=old.get(source,elf.u32(source))
            imm=word&0xffffff;imm=imm-(1<<24) if imm&(1<<23) else imm
            target=source+8+imm*4
            edits=[x for x in edits if x[0]!=at]+[(at,b_word(14,at,target))]
    return MenuPatch(blob, base, labels, edits, anc)
