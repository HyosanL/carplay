"""Minimal Unicorn Cortex-M3 core for running can_tk668 / mcuUpdate firmware.

Stage 1 (this file's initial scope): map memory, load a `.mce`, `call()` a
function, and log every access to an unmodelled peripheral. Peripheral models
(bxCAN, USART, SysTick, NVIC) are added in Task 4, trace-driven from
``unhandled_mmio``.
"""
from __future__ import annotations

import struct
from pathlib import Path

from unicorn import (
    UC_ARCH_ARM,
    UC_HOOK_MEM_READ,
    UC_HOOK_MEM_WRITE,
    UC_MODE_THUMB,
    Uc,
)
from unicorn.arm_const import (
    UC_ARM_REG_LR,
    UC_ARM_REG_PC,
    UC_ARM_REG_R0,
    UC_ARM_REG_R1,
    UC_ARM_REG_R2,
    UC_ARM_REG_R3,
    UC_ARM_REG_R4,
    UC_ARM_REG_R5,
    UC_ARM_REG_R6,
    UC_ARM_REG_R7,
    UC_ARM_REG_R8,
    UC_ARM_REG_R9,
    UC_ARM_REG_R10,
    UC_ARM_REG_R11,
    UC_ARM_REG_R12,
    UC_ARM_REG_SP,
)

FLASH_BASE = 0x08000000
FLASH_SIZE = 0x00040000            # 256 KiB, covers every .mce we have
SRAM_BASE = 0x20000000
SRAM_SIZE = 0x00010000             # 64 KiB (STM32F105/107)
PERIPH_BASE = 0x40000000
PERIPH_SIZE = 0x00030000           # 0x40000000..0x40030000
CORE_PERIPH_BASE = 0xE0000000
CORE_PERIPH_SIZE = 0x00100000
STATE_ADDR = 0x20002B6C            # decoded vehicle-state struct; +2 = Ill_Status

# call() sets LR here and stops emu_start when PC reaches it. High SRAM, well
# above the firmware's stack (SP = 0x20002FE8), so nothing else touches it.
_SENTINEL = SRAM_BASE + SRAM_SIZE - 0x100

_REGS = {
    "r0": UC_ARM_REG_R0, "r1": UC_ARM_REG_R1, "r2": UC_ARM_REG_R2, "r3": UC_ARM_REG_R3,
    "r4": UC_ARM_REG_R4, "r5": UC_ARM_REG_R5, "r6": UC_ARM_REG_R6, "r7": UC_ARM_REG_R7,
    "r8": UC_ARM_REG_R8, "r9": UC_ARM_REG_R9, "r10": UC_ARM_REG_R10, "r11": UC_ARM_REG_R11,
    "r12": UC_ARM_REG_R12, "sp": UC_ARM_REG_SP, "lr": UC_ARM_REG_LR, "pc": UC_ARM_REG_PC,
}


class Stm32Core:
    def __init__(self) -> None:
        self.uc = Uc(UC_ARCH_ARM, UC_MODE_THUMB)
        self.uc.mem_map(FLASH_BASE, FLASH_SIZE)
        self.uc.mem_map(SRAM_BASE, SRAM_SIZE)
        self.uc.mem_map(PERIPH_BASE, PERIPH_SIZE)
        self.uc.mem_map(CORE_PERIPH_BASE, CORE_PERIPH_SIZE)

        self.unhandled_mmio: list[tuple[str, int, int, int]] = []
        self._mmio_read: dict[int, callable] = {}
        self._mmio_write: dict[int, callable] = {}
        for begin, size in ((PERIPH_BASE, PERIPH_SIZE),
                            (CORE_PERIPH_BASE, CORE_PERIPH_SIZE)):
            self.uc.hook_add(UC_HOOK_MEM_READ, self._on_read,
                             begin=begin, end=begin + size)
            self.uc.hook_add(UC_HOOK_MEM_WRITE, self._on_write,
                             begin=begin, end=begin + size)

    # --- memory / regs ------------------------------------------------------
    def load_mce(self, path: str | Path) -> None:
        blob = Path(path).read_bytes()
        self.uc.mem_write(FLASH_BASE, blob[0x80:])

    def write_mem(self, addr: int, data: bytes) -> None:
        self.uc.mem_write(addr, bytes(data))

    def read_mem(self, addr: int, size: int) -> bytes:
        return bytes(self.uc.mem_read(addr, size))

    def set_reg(self, name: str, val: int) -> None:
        self.uc.reg_write(_REGS[name], val & 0xFFFFFFFF)

    def get_reg(self, name: str) -> int:
        return self.uc.reg_read(_REGS[name]) & 0xFFFFFFFF

    # --- MMIO -------------------------------------------------------------
    def on_mmio_read(self, addr: int, fn) -> None:
        """Register `fn() -> int` to serve 32-bit reads at word address `addr`."""
        self._mmio_read[addr] = fn

    def on_mmio_write(self, addr: int, fn) -> None:
        """Register `fn(value: int)` for writes at word address `addr`."""
        self._mmio_write[addr] = fn

    def _on_read(self, uc, access, address, size, value, user):
        base = address & ~0x3
        fn = self._mmio_read.get(base)
        if fn is not None:
            uc.mem_write(base, struct.pack("<I", fn() & 0xFFFFFFFF))
        else:
            self.unhandled_mmio.append(("r", address, size, self.get_reg("pc")))

    def _on_write(self, uc, access, address, size, value, user):
        base = address & ~0x3
        fn = self._mmio_write.get(base)
        if fn is not None:
            fn(value & 0xFFFFFFFF)
        else:
            self.unhandled_mmio.append(("w", address, size, self.get_reg("pc")))

    # --- execution ------------------------------------------------------
    def call(self, addr: int, *, stack_top=0x20002FE8, max_insns=100_000,
             **regs: int) -> int:
        """Run the function at `addr` to the SRAM sentinel, return r0.

        `regs` seeds any registers by name (``r0=…``, ``r4=…``, …); everything
        not named is left as-is. SP is set to `stack_top`, LR to the sentinel.
        """
        self.set_reg("sp", stack_top)
        self.set_reg("lr", _SENTINEL | 1)
        for name, val in regs.items():
            self.set_reg(name, val)
        self.uc.emu_start(addr | 1, _SENTINEL, count=max_insns)
        return self.get_reg("r0")
