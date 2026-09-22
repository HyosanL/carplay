"""Run the screen-off code caves of the patched libzkgui.so in Unicorn.

FlyThings MotionEvent: {int mActionStatus; int mX; int mY; ...} with
NONE=0 DOWN=1 UP=2 MOVE=3 CANCEL=4 -- the enum is taken from the binary itself
(lylinkviewActivity::onTouchEvent logs "E_ACTION_DOWN" on `cmp r6,#1`, MOVE on
#3), deliberately NOT from the patcher, so a wrong enum in the cave fails here.
"""
import shutil
import struct
import subprocess
import time
from pathlib import Path

import pytest
from unicorn.arm_const import UC_ARM_REG_SP

from emu.arm_so import BASE, STACK_BASE, STACK_SIZE, SoCore
from mods import patch_screenoff as ps
from mods.elf32 import Elf

DOWN, UP, MOVE, CANCEL = 1, 2, 3, 4
THIS = 0x12340000
BRIGHTNESS = 0x0BB00000
ORIG_2582 = "cp /tmp/t113.log /mnt/usbotg/"

REPO = Path(__file__).resolve().parent.parent
OTA_IMG = REPO / "references/firmwares/update2607latestOTA.img"
OTA_TREE = REPO / "build/base_ota"                       # cached unpack of the OTA image

# Symbols the expectations below come from -- read straight from the binary with `Elf`, never
# from the patcher, so a wrong primitive/address in the cave fails here.
#  * The framework arms a touch-driven timer with registerUserTimer(this, id, ms) and cancels it
#    with unregisterUserTimer(this, id) (carActivity::onTouchEvent: DOWN registers id 0x19, UP
#    unregisters it). resetUserTimer has ZERO callers and is not known to create a timer that was
#    never registered, so the cave must not use it.
SYM_REGISTER = "_ZN12mainActivity17registerUserTimerEii"
SYM_RESET = "_ZN12mainActivity14resetUserTimerEii"


def _ota_libzkgui() -> bytes:
    so = OTA_TREE / "lib/libzkgui.so"
    if not so.exists():
        if not OTA_IMG.exists():
            pytest.skip("references/firmwares/update2607latestOTA.img not present")
        from zkfw import image
        image.unpack(OTA_IMG, OTA_TREE)
    return so.read_bytes()


def _clean_2603() -> bytes:
    if not ps.CLEAN.exists():
        pytest.skip("references/ext_ui/lib/libzkgui.so not present")
    return ps.CLEAN.read_bytes()


@pytest.fixture(scope="module", params=["2603", "ota"])
def clean(request):
    """The pristine libzkgui.so the patch is applied to (each test runs on both bases)."""
    return _clean_2603() if request.param == "2603" else _ota_libzkgui()


@pytest.fixture(scope="module")
def elf(clean):
    return Elf(clean)


@pytest.fixture(scope="module")
def patched(clean):
    return ps.build(clean)


def make_rig(patched, elf):
    a = patched.addr
    core = SoCore(patched.data)
    core.addr = a
    core.stub(a.getinstance, "getInstance", ret=BRIGHTNESS)
    core.stub(a.backlight_on, "backlightOn")
    core.stub(a.backlight_off, "backlightOff")
    core.stub(elf.sym(SYM_REGISTER), "registerTimer")
    core.stub(elf.sym(SYM_RESET), "resetTimer")
    core.stub(a.unreg_timer, "unregisterTimer")
    core.stub(elf.plt_stub("system"), "system")
    core.exit_at(a.on_touch + 4, "onTouchEvent")
    core.exit_at(a.on_timer + 4, "onTimer")
    return core


@pytest.fixture
def rig(patched, elf):
    return make_rig(patched, elf)


def touch(core, action, x, y):
    ev = core.write_scratch(struct.pack("<5i", action, x, y, 0, 0))
    return core.call(core.addr.on_touch, r0=THIS, r1=ev)


def timer(core, tid):
    return core.call(core.addr.on_timer, r0=THIS, r1=tid)


def names(core):
    return [c[0] for c in core.calls]


def state(core, patched):
    return core.read_u32(patched.gstate_va)


# --- normal state: long-press detection --------------------------------------
def test_down_in_corner_arms_timer(rig, patched):
    touch(rig, DOWN, 50, 40)
    assert ("registerTimer", THIS, ps.TIMER_ID, ps.LONG_MS) in rig.calls
    assert "resetTimer" not in names(rig)
    assert rig.passthrough[0] == "onTouchEvent"          # tiles still get the touch
    assert state(rig, patched) == 0


def test_down_elsewhere_does_not_arm(rig):
    touch(rig, DOWN, 900, 400)
    assert "registerTimer" not in names(rig)
    assert rig.passthrough[0] == "onTouchEvent"


def test_move_inside_corner_keeps_timer(rig):
    touch(rig, MOVE, 60, 50)
    assert "unregisterTimer" not in names(rig)
    assert rig.passthrough[0] == "onTouchEvent"


def test_move_out_of_corner_cancels(rig):
    touch(rig, MOVE, 400, 50)
    assert ("unregisterTimer", THIS, ps.TIMER_ID) == rig.calls[-1][:3]
    assert rig.passthrough[0] == "onTouchEvent"


@pytest.mark.parametrize("action", [UP, CANCEL])
def test_release_cancels(rig, action):
    touch(rig, action, 50, 40)
    assert ("unregisterTimer", THIS, ps.TIMER_ID) == rig.calls[-1][:3]
    assert rig.passthrough[0] == "onTouchEvent"


# --- timer ---------------------------------------------------------------------
def test_timer_fire_blanks_and_stops(rig, patched):
    r0 = timer(rig, ps.TIMER_ID)
    assert names(rig) == ["getInstance", "backlightOff"]
    assert rig.calls[1][1] == BRIGHTNESS                  # backlightOff(this=instance)
    assert r0 == 0                                        # false = stop this timer
    assert rig.passthrough is None
    assert state(rig, patched) == 1


def test_other_timer_passes_through(rig):
    timer(rig, 5)
    assert rig.passthrough == ("onTimer", 5, 5)           # displaced `mov r0, r1`
    assert rig.calls == []


def test_timer_ignored_unless_normal(rig, patched):
    rig.write_u32(patched.gstate_va, 2)
    assert timer(rig, ps.TIMER_ID) == 0
    assert "backlightOff" not in names(rig)
    assert state(rig, patched) == 2


# --- blanked: wake ---------------------------------------------------------------
def test_wake_sequence(rig, patched):
    rig.write_u32(patched.gstate_va, 1)

    # the long-press finger lifting / sliding must not wake or reach the tiles
    for action in (MOVE, UP):
        assert touch(rig, action, 50, 40) != 0
        assert rig.passthrough is None and rig.calls == []
        assert state(rig, patched) == 1

    # new touch anywhere: backlight on, swallowed, timer killed defensively
    assert touch(rig, DOWN, 900, 400) != 0
    assert rig.passthrough is None
    assert "backlightOn" in names(rig)
    assert ("unregisterTimer", THIS, ps.TIMER_ID) in [c[:3] for c in rig.calls]
    assert state(rig, patched) == 2

    # rest of the waking touch is swallowed too, so no tile gets pressed
    assert touch(rig, MOVE, 910, 400) != 0
    assert rig.passthrough is None and state(rig, patched) == 2
    assert touch(rig, UP, 910, 400) != 0
    assert rig.passthrough is None and state(rig, patched) == 0

    # back to normal
    touch(rig, DOWN, 900, 400)
    assert rig.passthrough[0] == "onTouchEvent"


# --- ELF plumbing -----------------------------------------------------------------
def test_hooks_and_segment(patched):
    core = SoCore(patched.data)
    on_touch, on_timer = patched.addr.on_touch, patched.addr.on_timer
    b_touch = core.read_bytes(on_touch, 4)
    b_timer = core.read_bytes(on_timer, 4)
    assert b_touch[3] == 0xEA and b_timer[3] == 0xEA       # unconditional `b`
    off = struct.unpack("<i", b_touch[:3] + (b"\xff" if b_touch[2] & 0x80 else b"\0"))[0]
    assert on_touch + 8 + off * 4 == patched.touch_va
    off = struct.unpack("<i", b_timer[:3] + (b"\xff" if b_timer[2] & 0x80 else b"\0"))[0]
    assert on_timer + 8 + off * 4 == patched.timer_va


# --- diagnostic build ------------------------------------------------------------
# The release build must not call system() anywhere (test_timer_fire_blanks_and_stops
# pins the exact call list). The diag build adds observability only: a marker line per
# stage in /tmp/so.log, and a 2582 that copies to every mount point plus a diagnostics file.
def cstr(core, addr):
    out, a = b"", addr - BASE
    while True:
        chunk = core.read_bytes(a, 16)
        if b"\0" in chunk:
            return (out + chunk.split(b"\0")[0]).decode()
        out, a = out + chunk, a + 16


def sys_cmds(core):
    return [cstr(core, c[1]) for c in core.calls if c[0] == "system"]


@pytest.fixture(scope="module")
def diag_patched(clean):
    return ps.build(clean, diag=True)


@pytest.fixture
def drig(diag_patched, elf):
    return make_rig(diag_patched, elf)


def test_diag_marks_arm(drig):
    touch(drig, DOWN, 50, 40)
    assert names(drig) == ["registerTimer", "system"]
    assert sys_cmds(drig) == ["echo arm >> /tmp/so.log"]
    assert drig.passthrough[0] == "onTouchEvent"


def test_diag_no_marker_outside_corner(drig):
    touch(drig, DOWN, 900, 400)
    assert names(drig) == []


def test_diag_marks_fire_and_off(drig, diag_patched):
    assert timer(drig, ps.TIMER_ID) == 0
    assert names(drig) == ["system", "getInstance", "backlightOff", "system"]
    assert sys_cmds(drig) == ["echo fire >> /tmp/so.log", "echo off >> /tmp/so.log"]
    assert state(drig, diag_patched) == 1


def test_diag_other_timer_untouched(drig):
    timer(drig, 5)
    assert drig.passthrough == ("onTimer", 5, 5) and drig.calls == []


def test_diag_marks_wake(drig, diag_patched):
    drig.write_u32(diag_patched.gstate_va, 1)
    touch(drig, DOWN, 900, 400)
    assert names(drig)[-2:] == ["backlightOn", "system"]
    assert sys_cmds(drig) == ["echo wake >> /tmp/so.log"]
    assert state(drig, diag_patched) == 2


def run_2582(patched, elf, ldr):
    """Run one `system(<2582 command>)` call site; returns the commands it issued."""
    core = make_rig(patched, elf)
    core.exit_at(ldr + 12, "after2582")                   # ldr, add, bl system -> returns here
    core.call(ldr)
    assert core.passthrough[0] == "after2582"             # falls back into the original code
    return sys_cmds(core)


def test_diag_2582_copies_everywhere(diag_patched, elf):
    assert diag_patched.addr.sites_2582
    for ldr in diag_patched.addr.sites_2582:
        (cmd,) = run_2582(diag_patched, elf, ldr)
        for needle in ("/tmp/t113.log", "/tmp/so.log", "/mnt/usbotg", "/mnt/usb1", "/mnt/extsd",
                       "/proc/mounts", "ls -l /tmp", "logcat", "dmesg", "sync",
                       "run.sh", "run.out", "mce"):
            assert needle in cmd, needle


def test_release_2582_unchanged(patched, elf):
    assert patched.addr.sites_2582
    for ldr in patched.addr.sites_2582:
        assert run_2582(patched, elf, ldr) == [ORIG_2582]


def cave_phdr(elf_bytes, cave_off):
    """Offset of the PT_LOAD program header whose p_offset is the appended cave."""
    phoff = struct.unpack_from("<I", elf_bytes, 0x1C)[0]
    phnum = struct.unpack_from("<H", elf_bytes, 0x2C)[0]
    for i in range(phnum):
        at = phoff + i * 32
        if struct.unpack_from("<II", elf_bytes, at)[0:2] == (1, cave_off):
            return at
    raise AssertionError("no PT_LOAD for the cave")


def test_diag_changes_only_what_it_should(patched, diag_patched):
    """Diag vs release: only the cave, the two 2582 literal words, the onTimer branch (the
    timer cave sits later in the bigger diag cave) and the cave's ELF phdr sizes may differ."""
    rel, dia = patched.data, diag_patched.data
    cave_lo = len(rel) - patched.cave_size                # the cave is appended at the end
    slot = cave_phdr(rel, cave_lo)
    rel_data = patched.data
    literals = tuple(sorted(literal_word(diag_patched.addr, rel_data, i)
                            for i in range(len(diag_patched.addr.sites_2582))))
    allowed = ([(l, l + 4) for l in literals]
               + [(patched.addr.on_timer, patched.addr.on_timer + 4)]   # `b timer_cave`
               + [(slot, slot + 32)])                     # cave PT_LOAD entry
    diff = [i for i in range(cave_lo) if rel[i] != dia[i]]
    assert [i for i in diff if not any(lo <= i < hi for lo, hi in allowed)] == []
    assert {i - i % 4 for i in diff} >= set(literals)     # ...and the literals really moved


def test_diag_2582_command_is_sane_shell():
    """The command is what the device's /bin/sh will parse: it must be valid shell, run in the
    background (system() would otherwise freeze the UI thread during the filesystem search),
    only touch *mounted* mount points, and only run a script that is on the stick."""
    cmd = ps.CMD_2582
    assert cmd.rstrip().endswith("&")
    assert "/proc/mounts" in cmd and "continue" in cmd      # skips unmounted mount points
    assert "[ -f $d/run.sh ]" in cmd                        # runs run.sh only if present
    assert "*.mce" in cmd and "-size" in cmd                # hunts stored firmware, skips junk
    sh = shutil.which("bash") or shutil.which("sh")
    if sh is None:
        pytest.skip("no shell to syntax-check with")
    r = subprocess.run([sh, "-n"], input=cmd.encode(), capture_output=True)
    assert r.returncode == 0, r.stderr.decode()


def test_diag_2582_command_behaviour_in_sandbox(tmp_path):
    """Really run the command (paths redirected into tmp_path): only the *mounted* mount point
    gets output, run.sh on the stick is executed, a small stored .mce is copied out, junk-sized
    ones are not, and it returns immediately (backgrounded)."""
    sh = shutil.which("bash")
    if sh is None:
        pytest.skip("no bash for a behavioural run")
    root = tmp_path.as_posix()
    for d in ("usbotg", "usb1", "extsd/temp", "fsroot/data"):
        (tmp_path / d).mkdir(parents=True, exist_ok=True)
    (tmp_path / "mounts").write_text(f"/dev/sda1 {root}/usb1 vfat rw 0 0\n")   # only usb1 mounted
    (tmp_path / "usb1" / "run.sh").write_text("echo RUNNER-OK\n")
    (tmp_path / "extsd/temp/can_tk668_bmw.mce").write_bytes(bytes(30_000))    # plausible firmware
    (tmp_path / "fsroot/data/junk.mce").write_bytes(bytes(2_500_000))          # 322MB-junk stand-in

    cmd = (ps.CMD_2582
           .replace("/proc/mounts", f"{root}/mounts")
           .replace("/mnt/usbotg", f"{root}/usbotg")
           .replace("/mnt/usb1", f"{root}/usb1")
           .replace("/mnt/extsd", f"{root}/extsd")
           .replace("find / /data ", f"find {root}/fsroot "))
    t0 = time.time()
    subprocess.run([sh, "-c", cmd], check=True, timeout=20)
    assert time.time() - t0 < 5                                   # returned without waiting

    stick = tmp_path / "usb1"
    for _ in range(100):                                          # the job finishes in the background
        if ((stick / "run.out").exists() and (stick / "run.out").stat().st_size > 0
                and (stick / "can_tk668_bmw.mce").exists()):
            break
        time.sleep(0.1)
    assert (stick / "run.out").read_text().strip() == "RUNNER-OK"
    assert (stick / "t113_diag.txt").exists()
    assert "== mounts" in (stick / "t113_diag.txt").read_text()
    assert (stick / "can_tk668_bmw.mce").stat().st_size == 30_000
    assert not (stick / "junk.mce").exists()                      # too big to be firmware
    assert list((tmp_path / "usbotg").iterdir()) == []            # unmounted -> untouched


# --- address resolution & the OTA base -------------------------------------------------
def literal_word(addr, rel_data, i):
    """File offset of the literal word behind the i-th 2582 `ldr r0,[pc,#imm]`."""
    ldr = addr.sites_2582[i]
    return ldr + 8 + (struct.unpack_from("<I", rel_data, ldr)[0] & 0xFFF)


def test_resolver_matches_hand_derived_2603():
    """The resolver must reproduce, from the ELF alone, the addresses that were originally
    derived by hand (disassembly) for the 2603 build -- this is what makes it trustworthy on
    the OTA build."""
    a = ps.resolve(Elf(_clean_2603()))
    assert (a.on_touch, a.on_timer) == (0x1ee878, 0x1fad48)
    assert (a.reg_timer, a.unreg_timer) == (0x1efdb0, 0x1f0d00)
    assert (a.getinstance, a.backlight_on, a.backlight_off, a.system) == (0xc3c88, 0xc35a4, 0xc41c8, 0xc4a68)
    assert a.sites_2582 == (0x1c74c8, 0x1c8168) and a.str_2582 == 0x2c76ac


def test_cave_is_beyond_every_load_segment(clean, patched):
    """The OTA image has a bigger .bss than 2603; a cave at a fixed 0x680000 would overlap it."""
    assert patched.cave_va >= Elf(clean).load_end()


def test_displaced_first_insn_runs(clean, patched, elf, rig):
    """The hook overwrites onTouchEvent's first instruction (a `push` whose register list
    differs between builds); the cave must execute that very instruction before continuing."""
    w = struct.unpack_from("<I", clean, patched.addr.on_touch)[0]
    assert w & 0xFFFF0000 == 0xE92D0000                    # stmfd sp!, {...}
    npush = bin(w & 0xFFFF).count("1")
    touch(rig, DOWN, 900, 400)                             # normal state, outside the corner
    assert rig.passthrough[0] == "onTouchEvent"
    sp0 = STACK_BASE + STACK_SIZE - 0x100
    assert rig.uc.reg_read(UC_ARM_REG_SP) == sp0 - 4 * npush
