"""Unicorn ARM (A-profile, ARM mode) rig for running code caves in a patched
``libzkgui.so`` -- no Android, no framework.

The ELF's PT_LOAD segments are mapped at ``BASE + p_vaddr``: unicorn on Windows
segfaults on low-address maps, and every branch / literal in the caves is
PC-relative, so the rebase is transparent. Addresses passed to this API are
always *link* addresses (as in the ELF / disassembly).

Framework calls are replaced by named stubs that record their arguments and
return; ``exit_at`` marks a jump back into original code as a "pass-through"
and ends the run there.
"""
from __future__ import annotations

import struct

from unicorn import UC_ARCH_ARM, UC_HOOK_CODE, UC_MODE_ARM, Uc
from unicorn.arm_const import (
    UC_ARM_REG_LR,
    UC_ARM_REG_PC,
    UC_ARM_REG_R0,
    UC_ARM_REG_R1,
    UC_ARM_REG_R2,
    UC_ARM_REG_R3,
    UC_ARM_REG_SP,
)

BASE = 0x10000000
STACK_BASE = 0x70000000
STACK_SIZE = 0x10000
SENTINEL = STACK_BASE + 0x100      # LR for call(); emu_start stops here
SCRATCH = STACK_BASE + 0x1000      # free memory for argument structs
PAGE = 0x1000

_REGS = {"r0": UC_ARM_REG_R0, "r1": UC_ARM_REG_R1, "r2": UC_ARM_REG_R2,
         "r3": UC_ARM_REG_R3, "sp": UC_ARM_REG_SP, "lr": UC_ARM_REG_LR,
         "pc": UC_ARM_REG_PC}


class SoCore:
    def __init__(self, elf: bytes) -> None:
        self.uc = Uc(UC_ARCH_ARM, UC_MODE_ARM)
        self.calls: list[tuple[str, int, int, int]] = []
        self.passthrough: tuple[str, int, int] | None = None

        phoff = struct.unpack_from("<I", elf, 0x1C)[0]
        phentsize, phnum = struct.unpack_from("<HH", elf, 0x2A)
        loads = []
        for i in range(phnum):
            p_type, off, vaddr, _, filesz, memsz, _, _ = struct.unpack_from(
                "<8I", elf, phoff + i * phentsize)
            if p_type == 1:
                loads.append((off, vaddr, filesz, memsz))

        spans = sorted(((BASE + v) & ~(PAGE - 1),
                        (BASE + v + m + PAGE - 1) & ~(PAGE - 1))
                       for _, v, _, m in loads)
        merged: list[list[int]] = []
        for lo, hi in spans:
            if merged and lo <= merged[-1][1]:
                merged[-1][1] = max(merged[-1][1], hi)
            else:
                merged.append([lo, hi])
        for lo, hi in merged:
            self.uc.mem_map(lo, hi - lo)
        for off, vaddr, filesz, _ in loads:
            self.uc.mem_write(BASE + vaddr, elf[off:off + filesz])
        self.uc.mem_map(STACK_BASE, STACK_SIZE)

    # --- memory -----------------------------------------------------------
    def read_u32(self, va: int) -> int:
        return struct.unpack("<I", self.uc.mem_read(BASE + va, 4))[0]

    def write_u32(self, va: int, val: int) -> None:
        self.uc.mem_write(BASE + va, struct.pack("<I", val & 0xFFFFFFFF))

    def read_bytes(self, va: int, n: int) -> bytes:
        return bytes(self.uc.mem_read(BASE + va, n))

    def write_scratch(self, data: bytes) -> int:
        """Write `data` to scratch memory; returns its absolute address."""
        self.uc.mem_write(SCRATCH, bytes(data))
        return SCRATCH

    # --- stubs ------------------------------------------------------------
    def stub(self, va: int, name: str, ret: int | None = None, fn=None) -> None:
        """At link address `va`: record (name, r0, r1, r2), set r0 to `ret` (or to `fn(r0, r1, r2)`
        when a callable is given), return."""
        def hook(uc, address, size, user):
            args = tuple(uc.reg_read(_REGS[r]) for r in ("r0", "r1", "r2"))
            self.calls.append((name, *args))
            if fn is not None:
                r = fn(*args)
                if r is not None:
                    uc.reg_write(UC_ARM_REG_R0, r & 0xFFFFFFFF)
            elif ret is not None:
                uc.reg_write(UC_ARM_REG_R0, ret)
            uc.reg_write(UC_ARM_REG_PC, uc.reg_read(UC_ARM_REG_LR))
        self.uc.hook_add(UC_HOOK_CODE, hook, begin=BASE + va, end=BASE + va)

    def mark(self, va: int, name: str) -> None:
        """Record reaching link address `va` (as a call event) and keep running."""
        def hook(uc, address, size, user):
            self.calls.append((name, uc.reg_read(UC_ARM_REG_R0), uc.reg_read(UC_ARM_REG_R1), 0))
        self.uc.hook_add(UC_HOOK_CODE, hook, begin=BASE + va, end=BASE + va)

    def fill_zero_words(self, lo: int, hi: int, value: int) -> None:
        """Give every zero 32-bit word in link range [lo,hi) `value` -- e.g. un-relocated GOT slots
        that would otherwise be dereferenced as NULL."""
        blob = bytearray(self.uc.mem_read(BASE + lo, hi - lo))
        for i in range(0, len(blob), 4):
            if blob[i:i + 4] == bytes(4):
                blob[i:i + 4] = struct.pack("<I", value)
        self.uc.mem_write(BASE + lo, bytes(blob))

    def exit_at(self, va: int, name: str) -> None:
        """Reaching link address `va` = pass-through into original code; stop."""
        def hook(uc, address, size, user):
            self.passthrough = (name, uc.reg_read(UC_ARM_REG_R0), uc.reg_read(UC_ARM_REG_R1))
            uc.emu_stop()
        self.uc.hook_add(UC_HOOK_CODE, hook, begin=BASE + va, end=BASE + va)

    # --- execution ----------------------------------------------------------
    def call(self, va: int, max_insns: int = 10_000, **regs: int) -> int:
        """Run from link address `va` until it returns (or passes through); r0."""
        self.calls.clear()
        self.passthrough = None
        self.uc.reg_write(UC_ARM_REG_SP, STACK_BASE + STACK_SIZE - 0x100)
        self.uc.reg_write(UC_ARM_REG_LR, SENTINEL)
        for name, val in regs.items():
            self.uc.reg_write(_REGS[name], val & 0xFFFFFFFF)
        self.uc.emu_start(BASE + va, SENTINEL, count=max_insns)
        return self.uc.reg_read(UC_ARM_REG_R0)
