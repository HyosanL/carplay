"""Run the screen-off code caves of the patched libzkgui.so in Unicorn.

FlyThings MotionEvent: {int mActionStatus; int mX; int mY; ...} with
NONE=0 DOWN=1 UP=2 MOVE=3 CANCEL=4 -- the enum is taken from the binary itself
(lylinkviewActivity::onTouchEvent logs "E_ACTION_DOWN" on `cmp r6,#1`, MOVE on
#3), deliberately NOT from the patcher, so a wrong enum in the cave fails here.
"""
import struct

import pytest

from emu.arm_so import SoCore
from mods import patch_screenoff as ps

DOWN, UP, MOVE, CANCEL = 1, 2, 3, 4
THIS = 0x12340000
BRIGHTNESS = 0x0BB00000


@pytest.fixture(scope="module")
def patched():
    if not ps.CLEAN.exists():
        pytest.skip("references/ext_ui/lib/libzkgui.so not present")
    return ps.build(ps.CLEAN.read_bytes())


@pytest.fixture
def rig(patched):
    core = SoCore(patched.data)
    core.stub(ps.PLT_getInstance, "getInstance", ret=BRIGHTNESS)
    core.stub(ps.PLT_backlightOn, "backlightOn")
    core.stub(ps.PLT_backlightOff, "backlightOff")
    core.stub(ps.RESET_TIMER, "resetTimer")
    core.stub(ps.UNREG_TIMER, "unregisterTimer")
    core.exit_at(ps.ONTOUCH_C, "onTouchEvent")
    core.exit_at(ps.ONTIMER_C, "onTimer")
    return core


def touch(core, action, x, y):
    ev = core.write_scratch(struct.pack("<5i", action, x, y, 0, 0))
    return core.call(ps.ONTOUCH, r0=THIS, r1=ev)


def timer(core, tid):
    return core.call(ps.ONTIMER, r0=THIS, r1=tid)


def names(core):
    return [c[0] for c in core.calls]


def state(core, patched):
    return core.read_u32(patched.gstate_va)


# --- normal state: long-press detection --------------------------------------
def test_down_in_corner_arms_timer(rig, patched):
    touch(rig, DOWN, 50, 40)
    assert ("resetTimer", THIS, ps.TIMER_ID, ps.LONG_MS) in rig.calls
    assert rig.passthrough[0] == "onTouchEvent"          # tiles still get the touch
    assert state(rig, patched) == 0


def test_down_elsewhere_does_not_arm(rig):
    touch(rig, DOWN, 900, 400)
    assert "resetTimer" not in names(rig)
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
    b_touch = core.read_bytes(ps.ONTOUCH, 4)
    b_timer = core.read_bytes(ps.ONTIMER, 4)
    assert b_touch[3] == 0xEA and b_timer[3] == 0xEA       # unconditional `b`
    off = struct.unpack("<i", b_touch[:3] + (b"\xff" if b_touch[2] & 0x80 else b"\0"))[0]
    assert ps.ONTOUCH + 8 + off * 4 == patched.touch_va
    off = struct.unpack("<i", b_timer[:3] + (b"\xff" if b_timer[2] & 0x80 else b"\0"))[0]
    assert ps.ONTIMER + 8 + off * 4 == patched.timer_va
