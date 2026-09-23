"""Stage 1: run straight into the 0x32E patch cave with a fake CAN frame.

No boot, no peripherals -- proves the threshold / hysteresis / control flow of
the real assembled bytes in build/mce-origdate/can_tk668_bmw.mce.
"""
import pytest

from emu.stm32 import STATE_ADDR, SRAM_BASE, Stm32Core

FRAME = SRAM_BASE + 0x400          # scratch: fake CAN frame record
RET_PATCH = 0x08000856            # dispatcher re-entry; stubbed to `bx lr` for the test


def _rig(patched_mce):
    core = Stm32Core()
    core.load_mce(patched_mce)
    core.write_mem(RET_PATCH, bytes.fromhex("7047"))   # bx lr
    return core


def _decode(core, can_id: int, byte0: int, seed_ill: int) -> int:
    core.write_mem(STATE_ADDR + 2, bytes([seed_ill]))
    rec = bytearray(0x20)
    rec[0:4] = can_id.to_bytes(4, "little")
    rec[0xB] = byte0
    core.write_mem(FRAME, bytes(rec))
    core.call(0x08000852, r4=FRAME)
    return core.read_mem(STATE_ADDR + 2, 1)[0]


@pytest.mark.parametrize("b0,expect", [(0, 1), (1, 1), (2, 1), (4, 0), (10, 0), (16, 0)])
def test_0x32E_threshold(patched_mce, b0, expect):
    seed = 0 if expect else 1     # seed the opposite so a real write is observable
    assert _decode(_rig(patched_mce), 0x32E, b0, seed_ill=seed) == expect


@pytest.mark.parametrize("seed", [0, 1])
def test_0x32E_hold_at_3(patched_mce, seed):
    assert _decode(_rig(patched_mce), 0x32E, 3, seed_ill=seed) == seed


def test_non_0x32E_falls_through(patched_mce):
    # id 0x202 must NOT be decoded by the cave (its own arm is NOP'd elsewhere)
    assert _decode(_rig(patched_mce), 0x202, 0x00, seed_ill=0) == 0
    assert _decode(_rig(patched_mce), 0x202, 0x00, seed_ill=1) == 1


def test_patched_bytes_present(patched_mce):
    core = Stm32Core()
    core.load_mce(patched_mce)
    assert core.read_mem(0x080008C0, 2) == bytes.fromhex("00bf")       # nop (killed 0x202 arm)
    assert core.read_mem(0x08000852, 4) == bytes.fromhex("0bf0dbb8")   # b.w 0x0800ba0c
    # cave literal = STATE_ADDR
    assert core.read_mem(0x0800BA34, 4) == (STATE_ADDR).to_bytes(4, "little")
