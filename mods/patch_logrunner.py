#!/usr/bin/env python3
"""Make the factory 2580/2582 log controls report useful diagnostics on USB.

This patch only redirects the existing shell-command strings in libzkgui.so. It
does not install the screen-off hooks or alter the UI/menu code.
"""
from __future__ import annotations

import argparse
import struct
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))
from mods.elf32 import Elf
from mods.patch_screenoff import CMD_2582, ORIG_2582

ORIG_2580 = b"logcat -v time > /tmp/t113.log"
CMD_2580 = "( echo '2580 requested' > /tmp/id6-log.status; date >> /tmp/id6-log.status; " \
           "if ! command -v logcat >> /tmp/id6-log.status 2>&1; then " \
           "echo 'ERROR: logcat unavailable' >> /tmp/id6-log.status; " \
           "else echo 'capture started' >> /tmp/id6-log.status; " \
           "logcat -v time > /tmp/t113.log 2>> /tmp/id6-log.status; " \
           "echo \"capture ended rc=$?\" >> /tmp/id6-log.status; fi )"


def _command_refs(elf: Elf, needle: bytes, system_va: int | None) -> tuple[int, list[tuple[int, int]]]:
    matches = elf.find_all(needle + b"\0")
    if len(matches) != 1:
        raise ValueError(f"expected one {needle!r} string, found {len(matches)}")
    sites = []
    for ldr, add, rn in elf.pc_refs(matches[0]):
        call = elf.u32(ldr + 8)
        disp = ((call & 0xFFFFFF) ^ 0x800000) - 0x800000
        target = (ldr + 16 + disp * 4) & 0xFFFFFFFF
        if rn == 0 and (system_va is None or (add == ldr + 4 and
                                               (call >> 24) == 0xEB and target == system_va)):
            sites.append((ldr, add))
    if not sites:
        raise ValueError(f"no matching code references to {needle!r}")
    return matches[0], sites


def patch(data: bytes) -> bytes:
    elf = Elf(data)
    system_va = elf.plt_stub("system")
    # 2580 hands the string to its existing worker-thread helper (not a direct
    # system() call); 2582 calls system() directly from each OK-button path.
    _s2580, refs2580 = _command_refs(elf, ORIG_2580, None)
    _s2582, refs2582 = _command_refs(elf, ORIG_2582, system_va)

    phoff = struct.unpack_from("<I", data, 0x1C)[0]
    entsize, phnum = struct.unpack_from("<HH", data, 0x2A)
    phdrs = [list(struct.unpack_from("<8I", data, phoff + i * entsize)) for i in range(phnum)]
    stack_i = next((i for i, p in enumerate(phdrs) if p[0] == 0x6474E551), None)
    if stack_i is None:
        raise ValueError("PT_GNU_STACK header not found")

    pa = 0x1000
    cave_off = (len(data) + pa - 1) & ~(pa - 1)
    cave_va = max(0x680000, (elf.load_end() + pa - 1) & ~(pa - 1))
    cmd0 = CMD_2580.encode() + b"\0"
    cmd2 = CMD_2582.encode() + b"\0"
    blob = bytearray(cmd0)
    blob += b"\0" * ((-len(blob)) & 3)
    cmd0_va = cave_va
    cmd2_va = cave_va + len(blob)
    blob += cmd2

    out = bytearray(data)
    out += b"\0" * (cave_off - len(out))
    out += blob

    for refs, target in ((refs2580, cmd0_va), (refs2582, cmd2_va)):
        for _ldr, add in refs:
            lit = _ldr + 8 + (elf.u32(_ldr) & 0xFFF)
            value = (target - (add + 8)) & 0xFFFFFFFF
            struct.pack_into("<I", out, lit, value)

    p = phdrs[stack_i]
    p[0], p[1], p[2], p[3] = 1, cave_off, cave_va, cave_va
    p[4] = p[5] = len(blob)
    p[6], p[7] = 7, pa
    struct.pack_into("<8I", out, phoff + stack_i * entsize, *p)
    return bytes(out)


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("input", type=Path, help="pristine libzkgui.so")
    ap.add_argument("output", type=Path, help="patched libzkgui.so")
    args = ap.parse_args()
    original = args.input.read_bytes()
    patched = patch(original)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_bytes(patched)
    print(f"2580/2582 diagnostics patched: {args.output} ({len(original)} -> {len(patched)} bytes)")


if __name__ == "__main__":
    main()
