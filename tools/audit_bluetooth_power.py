"""Audit the actual BT power-switch path in published GUIs, without hardware.

The click dispatcher, power command and serial write run as original ARM code.
Framework/storage/libc calls are stubs; diagnostic wrappers are bypassed. This
does NOT test physical touch delivery, daemon startup, RF power or recovery.
"""
from __future__ import annotations

import json
import struct
from pathlib import Path

from unicorn.arm_const import UC_ARM_REG_PC

from emu.arm_so import BASE, SCRATCH, SENTINEL, SoCore
from mods.elf32 import Elf


TREES = {
    "r36": Path("build/id6-r36-20261010-152330-dfbdfe/pack-tree"),
    "r41": Path("build/id6-r41-20261021-074241-d42c16/pack-tree"),
}
STATE = 0x6C0A98
SERIAL_FD = 0x356248
CLICK = 0x1A3E24
SWITCH_CALLBACK = 0x19D1E4


def read_va(elf, va, count):
    # Writable LOAD has a 64KiB offset bias; VA is NOT a file offset here.
    for kind, off, addr, _, files, _, _, _ in elf.phdrs():
        if kind == 1 and addr <= va and va + count <= addr + files:
            return elf.data[off + va - addr:off + va - addr + count]
    raise ValueError("Unmapped file address " + hex(va))


def branch_target(elf, site):
    word = elf.u32(site)
    assert word & 0xFF000000 == 0xEB000000
    imm = word & 0xFFFFFF
    if imm & 0x800000:
        imm -= 0x1000000
    return site + 8 + 4 * imm


def switch_case(tree, *, on=False, fd=7, write_result=None):
    """Call real activity onClick with getID=20011 and mocked BT serial FD."""
    elf = Elf((Path(tree) / "lib/libzkgui.so").read_bytes())
    core = SoCore(elf.data)
    writes, stored = [], []

    def cstring(ptr):
        result = bytearray()
        for i in range(512):
            byte = core.uc.mem_read(ptr + i, 1)[0]
            if not byte:
                return bytes(result)
            result.append(byte)
        raise AssertionError("Unterminated fixture string")

    def save_bool(ptr, value, unused):
        text = struct.unpack("<I", core.uc.mem_read(ptr, 4))[0]
        stored.append([cstring(text).decode(), value])
        return 0

    def sprintf(dest, fmt, arg):
        assert cstring(fmt) == b"AT#%s\r\n"
        text = b"AT#" + cstring(arg) + b"\r\n"
        core.uc.mem_write(dest, text + b"\0")
        return len(text)

    def serial_write(actual_fd, data, size):
        writes.append([actual_fd, bytes(core.uc.mem_read(data, size)).decode()])
        return size if write_result is None else write_result

    for name in ("_ZN5Mutex4lockEv", "_ZN5Mutex6unlockEv", "_ZdlPv"):
        core.stub(elf.plt_stub(name), name, ret=0)
    core.stub(elf.plt_stub("_ZNK6ZKBase5getIDEv"), "getID", ret=20011)
    core.stub(0xDD0BC, "base_onClick", ret=0)
    core.stub(elf.sym("_ZN7storage8put_boolERKNSt7__cxx1112basic_stringIcSt11char_traitsIcESaIcEEEb"),
              "save_bool", fn=save_bool)
    core.stub(elf.plt_stub("sprintf"), "sprintf", fn=sprintf)
    core.stub(elf.plt_stub("strlen"), "strlen", fn=lambda p, _b, _c: len(cstring(p)))
    core.stub(elf.plt_stub("write"), "serial_write", fn=serial_write)
    # Deliberately exclude the native diagnostic helper from this control test.
    for site in (0x19D1FC, 0x139A9C):
        core.stub(branch_target(elf, site), "diagnostic_log_bypassed", ret=0)

    # Runtime constructor fixture: empty listener tree, stack canary and BT state.
    core.uc.mem_write(BASE + STATE + 1, bytes([int(on)]))
    core.write_u32(SERIAL_FD, fd)
    core.write_u32(STATE + 0x19C + 8, BASE + STATE + 0x19C)
    got = 0x13A010 + elf.u32(0x13A11C)
    core.write_u32(got + elf.u32(0x13A120), SCRATCH + 1024)

    # Simulate loader relocation of the actual activity click table only.
    table = 0x1A3E40 + elf.u32(0x1A3E90) + 0xD0
    entries = [struct.unpack("<II", read_va(elf, table + 8 * i, 8)) for i in range(37)]
    assert [callback for ident, callback in entries if ident == 20011] == [SWITCH_CALLBACK]
    for i, (_, callback) in enumerate(entries):
        core.write_u32(table + 8 * i + 4, BASE + callback)

    core.call(CLICK, r0=SCRATCH + 100, r1=SCRATCH + 200, max_insns=20000)
    if core.uc.reg_read(UC_ARM_REG_PC) != SENTINEL:
        raise AssertionError("BT power-switch ARM path did not return")
    return {
        "button_id": 20011,
        "initial_on": on,
        "serial_fd": fd,
        "stored": stored,
        "writes": writes,
        "on_after_no_response": bool(core.read_bytes(STATE + 1, 1)[0]),
        "physical_touch_verified": False,
        "daemon_or_radio_verified": False,
    }


def audit():
    return {
        "revisions": {rev: [switch_case(tree, on=on, fd=fd)
                            for on, fd in ((False, 7), (True, 7), (False, -1))]
                      for rev, tree in TREES.items()},
        "device_failure_cause_proven": False,
        "r42_bluetooth_switch_recovery_verified": False,
    }


if __name__ == "__main__":
    print(json.dumps(audit(), ensure_ascii=False, indent=2))
