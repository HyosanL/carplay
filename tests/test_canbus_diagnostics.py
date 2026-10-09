import zipfile
from pathlib import Path

import pytest
from unicorn.arm_const import UC_ARM_REG_R6

from emu.arm_so import SoCore
from emu.frames import encode
from mods.canbus_diagnostics import PARSER, analyze_rx, enable_rx_log, inspect_mce, rx_bytes
from mods.elf32 import Elf

ROOT = Path(__file__).resolve().parent.parent

def test_device_rx_twos_complement_checksum_and_no_false_can_ack():
    raw=bytes.fromhex('AA 55 00 04 DE 00 00 1E')
    text='[123] zkgui: '+raw.hex(' ')+'\n'
    result=analyze_rx(rx_bytes(text))
    assert result['valid_frames']==1 and result['checksum_mode']=='twos-complement'
    assert result['can_events']==[] and result['daynight_events']==[]

def test_twos_complement_can_refusal_and_daynight_are_decoded():
    def rx(kind,payload):
        raw=bytearray(encode(kind,payload));raw[-1]=(-raw[-1])&255;return bytes(raw)
    result=analyze_rx(rx(0xDE,b'\x10\x04\x02')+rx(0x8D,b'\x01'))
    assert result['valid_frames']==2
    assert result['can_events'][0]['event']=='refused'
    assert result['daynight_events'][0]['value']==1


@pytest.fixture(params=["references/ext_ui/lib/libzkgui.so", "build/base_ota/lib/libzkgui.so"])
def library(request):
    return (ROOT / request.param).read_bytes()


@pytest.mark.parametrize("flag", [0, 1])
def test_native_logging_branch_and_original_parser_are_preserved(library, flag):
    start = Elf(library).sym(PARSER)
    patched = enable_rx_log(library)
    assert len(library) == len(patched)
    assert [i for i, (a, b) in enumerate(zip(library, patched)) if a != b] == [start + 0x3F]
    for data, expected in [(library, "logger" if flag else "parser"), (patched, "logger")]:
        core = SoCore(data)
        core.exit_at(start + 0x1A8, "logger")
        core.exit_at(start + 0x40, "parser")
        core.call(start + 0x38, r3=flag)
        assert core.passthrough[0] == expected
    # The existing log block still branches back into the unmodified parser.
    core = SoCore(patched)
    core.exit_at(start + 0x40, "parser")
    core.call(start + 0x1E8)
    assert core.passthrough[0] == "parser"


def test_patch_rejects_unknown_and_double_patching(library):
    with pytest.raises(ValueError):
        enable_rx_log(enable_rx_log(library))
    changed = bytearray(library)
    changed[Elf(library).sym(PARSER) + 0x34] ^= 1
    with pytest.raises(ValueError):
        enable_rx_log(bytes(changed))


def test_stock_integrity_and_invalid_payload():
    with zipfile.ZipFile(ROOT / "references/old version 20241107BM113.zip") as z:
        stock = z.read("20241107BM113/can_tk668_bmw.mce")
    info = inspect_mce(stock)
    assert info["matches_archived_stock"]
    assert (info["build_stamp"], info["version"], info["board_field"]) == ("202410310947", 20, 138)
    bad = bytearray(stock)
    bad[-1] ^= 1
    with pytest.raises(ValueError, match="checksum"):
        inspect_mce(bad)
    with pytest.raises(ValueError, match="length"):
        inspect_mce(stock[:-1])
    with pytest.raises(ValueError, match="header"):
        inspect_mce(b"junk")


def test_all_ack_statuses_and_other_target_are_distinguished():
    for status in range(256):
        raw = encode(0xDE, bytes([0x10, 4, status]))
        report = analyze_rx(raw)
        assert report["can_events"][0]["event"] == ("refused" if status else "accepted")
        assert report["can_events"][0]["status"] == status
    assert analyze_rx(encode(0xDE, b"\x10\x03\x01"))["can_events"] == []


def test_split_native_log_frames_corruption_and_version():
    ack = encode(0xDE, b"\x10\x04\x02")
    version = encode(0xDE, b"\x13\x04can-bm-00-bm113-hd44")
    text = (f"09-23 11:12:13 D/zkgui(123): {ack[:4].hex(' ')}\n"
            "09-23 11:12:13 D/unrelated(123): de ad be ef\n"
            "09-23 11:12:13 D/zkgui(123): checksum error 02\n"
            f"09-23 11:12:13 D/zkgui(123): {ack[4:].hex(' ')}\n{version.hex(' ')}\n")
    report = analyze_rx(rx_bytes(text))
    assert report["valid_frames"] == 2
    assert report["can_events"][0]["event"] == "refused"
    assert report["can_events"][1]["text"] == "can-bm-00-bm113-hd44"
    bad = bytearray(ack)
    bad[-1] ^= 1
    report = analyze_rx(bytes(bad) + encode(0x8D, b"\x01"))
    assert report["valid_frames"] == 1
    assert report["can_events"] == []
    assert "inconclusive" in report["note"]


@pytest.mark.parametrize("status", [0, 1, 2, 255])
def test_vendor_binary_silently_drops_nonzero_can_ack(status):
    """Execute the actual 2603 update listener, not a reimplementation of it."""
    data = (ROOT / "references/ext_orig/lib/libzkgui.so").read_bytes()
    # Anchors from this exact build; avoid silently testing the wrong routine.
    assert data[0x232300:0x23230C] == bytes.fromhex("0c90d6e5000059e30affff1a")
    core = SoCore(data)
    packet = bytearray(16)
    packet[0xB] = 4
    packet[0xC] = status
    core.uc.reg_write(UC_ARM_REG_R6, core.write_scratch(packet))
    core.exit_at(0x23230C, "accept")
    core.exit_at(0x231F38, "silent-return")
    core.call(0x2322EC)
    assert core.passthrough[0] == ("accept" if status == 0 else "silent-return")
