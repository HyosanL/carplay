import struct
from pathlib import Path

import pytest

from emu.stm32 import Stm32Core, FLASH_BASE, SRAM_BASE

MCE = Path("build/mce-origdate/can_tk668_bmw.mce")


@pytest.mark.skipif(not MCE.exists(), reason="run mods/patch_canbus.py first")
def test_load_mce_maps_vector_table():
    core = Stm32Core()
    core.load_mce(MCE)
    sp, reset = struct.unpack("<II", core.read_mem(FLASH_BASE, 8))
    assert sp == 0x20002FE8
    assert reset == 0x08002169  # raw word; thumb bit not stripped here


def test_call_runs_a_thumb_stub_and_returns_r0():
    core = Stm32Core()
    # movs r0, #42 ; bx lr   ->  2a20 7047
    core.write_mem(SRAM_BASE + 0x100, bytes.fromhex("2a207047"))
    out = core.call(SRAM_BASE + 0x100 + 1)  # +1 = thumb
    assert out == 42


def test_unhandled_mmio_is_logged_not_fatal():
    core = Stm32Core()
    # ldr r0,[r1] ; bx lr   ->  0868 7047
    core.write_mem(SRAM_BASE + 0x200, bytes.fromhex("08687047"))
    core.call(SRAM_BASE + 0x200 + 1, r1=0x40006800)  # CAN2 base, unmodelled in stage 1
    assert any(e[1] == 0x40006800 for e in core.unhandled_mmio)
