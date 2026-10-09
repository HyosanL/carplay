"""Offline CAN update diagnostics; never sends data to a device.

The optional ELF patch enables the vendor's existing RX hex logger. It does not
change update acceptance, protocol parsing, or the CAN firmware itself.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import re
import shutil
import struct
from pathlib import Path

from emu.frames import decode
from mods.elf32 import Elf

PARSER = "_Z13parseProtocoliPKhj"
STOCK_SHA256 = "00b52ca39cb46c80e39d884571b3226df135aa10a2b0b5e5ae7efc54db5f9f6e"
ROOT = Path(__file__).resolve().parent.parent


def inspect_mce(data: bytes) -> dict:
    if len(data) < 128 or data[:8] != bytes.fromhex("0400000055aa55aa"):
        raise ValueError("not a supported 128-byte-header MCE file")
    length = struct.unpack_from("<I", data, 8)[0]
    if length != len(data) - 128:
        raise ValueError("payload length does not match file size")
    expected = struct.unpack_from("<I", data, 0x74)[0]
    actual = sum(data[128:]) & 0xFFFFFFFF
    if expected != actual:
        raise ValueError(f"payload checksum mismatch: {expected:08x} != {actual:08x}")
    digest = hashlib.sha256(data).hexdigest()
    return dict(size=len(data), sha256=digest, matches_archived_stock=digest == STOCK_SHA256,
                model=data[12:44].split(b"\0")[0].decode("ascii", "replace"),
                build_stamp=data[0x34:0x40].decode("ascii", "replace"),
                version=struct.unpack_from("<H", data, 0x44)[0],
                board_field=struct.unpack_from("<H", data, 0x46)[0],
                checksum=f"{actual:08x}",
                note="Integrity is valid; device compatibility and update acceptance are unknown.")


def enable_rx_log(data: bytes) -> bytes:
    """Enable the already-present raw RX logger on the verified parser layout.

    2603 and 20260910 use the same control flow. Require exact instruction
    anchors, a 560-byte symbol and logging-to-parser return, failing closed on
    unknown layouts. The only edit is BNE -> B at parser+0x3c (one byte).
    """
    elf = Elf(data)
    start, size = elf.symbols()[PARSER]
    anchors = {
        0x00: 0xE3500005,  # cmp r0, #5 (UART channel check remains)
        0x34: 0xE5D33055,  # ldrb r3, [r3, #0x55] (debug flag)
        0x38: 0xE3530000,  # cmp r3, #0
        0x3C: 0x1A000059,  # bne parser+0x1a8 (existing log block)
        0x40: 0xE3590005,  # cmp sb, #5 (normal parsing)
        0x1A8: 0xE1A00109, # lsl r0, sb, #2 (allocate hex buffer)
        0x1E8: 0xEAFFFF94, # b parser+0x40 (resume normal parsing)
    }
    if size != 560 or any(elf.u32(start + off) != word for off, word in anchors.items()):
        raise ValueError("unsupported or already-patched parseProtocol layout")
    # Verify the log block actually calls the vendor logger through its PLT.
    call = start + 0x1DC
    word = elf.u32(call)
    displacement = (word & 0xFFFFFF) << 2
    if displacement & 0x2000000:
        displacement -= 0x4000000
    if word >> 24 != 0xEB or call + 8 + displacement != elf.plt_stub("__android_log_print"):
        raise ValueError("RX log destination does not match __android_log_print")
    out = bytearray(data)
    struct.pack_into("<I", out, start + 0x3C, 0xEA000059)
    return bytes(out)


def rx_bytes(text: str) -> bytes:
    """Native RX hex-only log messages, including UART chunks split across lines.

    Ignore other tags and prose; no heuristic extraction from diagnostic text.
    Pure hex lines are also accepted for copied RX dumps.
    """
    chunks = []
    for line in text.splitlines():
        line = line.strip()
        prefix, sep, message = line.rpartition(": ")
        if not sep:
            message = line
        elif "zkgui" not in prefix.lower():
            continue
        if re.fullmatch(r"[0-9A-Fa-f]{2}(?:\s+[0-9A-Fa-f]{2})*", message.strip()):
            chunks.append(bytes.fromhex(message))
    return b"".join(chunks)


def analyze_rx(data: bytes) -> dict:
    # MCE-emulated TX uses additive checksum; observed native device RX uses
    # two's complement. Select the evidenced convention; emulator stays intact.
    additive=decode(data);complement=decode(data,checksum='twos-complement')
    mode='twos-complement' if len(complement)>len(additive) else 'additive'
    frames=complement if mode=='twos-complement' else additive
    events = []
    for frame in frames:
        p = frame.payload
        if frame.type != 0xDE or len(p) < 2 or p[1] != 4:
            continue
        if p[0] == 0x10 and len(p) >= 3:
            events.append(dict(event="accepted" if p[2] == 0 else "refused",
                               status=p[2], payload=p.hex(" ")))
        elif p[0] == 0x13:
            events.append(dict(event="version", raw=p[2:].hex(" "),
                               text=p[2:].decode("ascii", "replace").rstrip("\0")))
        else:
            events.append(dict(event="other_can_update_reply", payload=p.hex(" ")))
    night=[dict(value=f.payload[0],raw=f.payload.hex(' ')) for f in frames if f.type==0x8D and f.payload]
    histogram={f'0x{t:02x}':sum(f.type==t for f in frames) for t in sorted({f.type for f in frames})}
    return dict(valid_frames=len(frames), checksum_mode=mode, can_events=events, daynight_events=night, frame_types=histogram,
                note="No acceptance/refusal observed is inconclusive: capture may be incomplete, "
                     "logging may be unavailable, or the device may not have replied. "
                     "An acceptance reply alone does not prove a completed flash.")


def stage_tree(destination: Path) -> dict:
    """New 2603 community-UI tree with the user's tiles and diagnostic library.

    Keep the app version from the last recorded on-device test; do not also
    migrate to OTA during diagnosis. copytree refuses existing destinations.
    """
    from mods.patch_screenoff import build
    base = ROOT / "references/ext_ui"
    tiles = ROOT / "build/tree/ui/HomePage"
    library = enable_rx_log(build((base / "lib/libzkgui.so").read_bytes(), diag=True).data)
    tile_data = {name: (tiles / name).read_bytes() for name in
                 ("home_icon_carinfo_n.png", "home_icon_carinfo_s.png")}
    shutil.copytree(base, destination, ignore=shutil.ignore_patterns(".zkfw-meta.json"))
    (destination / "lib/libzkgui.so").write_bytes(library)
    for name, data in tile_data.items():
        (destination / "ui/HomePage" / name).write_bytes(data)
    return dict(tree=str(destination), app_base="2603 community UI",
                library_sha256=hashlib.sha256(library).hexdigest(),
                note="Stage only. Build with real mksquashfs and wrap with zkfw; "
                     "no CAN firmware is included or flashed.")


def main(argv=None) -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    for name in ("mce", "log"):
        cmd = sub.add_parser(name)
        cmd.add_argument("input", type=Path)
    patch = sub.add_parser("enable-rx-log")
    patch.add_argument("input", type=Path)
    patch.add_argument("output", type=Path)
    stage = sub.add_parser("stage")
    stage.add_argument("destination", type=Path)
    args = parser.parse_args(argv)
    if args.command == "mce":
        result = inspect_mce(args.input.read_bytes())
    elif args.command == "log":
        result = analyze_rx(rx_bytes(args.input.read_text(encoding="utf-8", errors="replace")))
    elif args.command == "stage":
        result = stage_tree(args.destination)
    else:
        data = enable_rx_log(args.input.read_bytes())
        with args.output.open("xb") as stream:  # never overwrite a library or an existing result
            stream.write(data)
        result = dict(output=str(args.output), sha256=hashlib.sha256(data).hexdigest(),
                      note="Diagnostic-only library. Repack with real mksquashfs; not a flashable image.")
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
