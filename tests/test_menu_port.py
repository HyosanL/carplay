"""Behavioural check of the community home-menu port (mods/menu_port.py) in an ARM emulator.

Ground truth is the REAL community libzkgui.so (references/ext_ui, 2603 + its 942-byte patch).
The same scenarios are run on
  * "community"  the real community build                       <- the reference behaviour
  * "port2603"   the pristine 2603 build + our port              <- must match it exactly
  * "portota"    the pristine OTA-latest build + our port       <- must match it (semantically)
and their event traces are compared: widget show/hide, radio selection, activities opened,
the original case body / label that was reached, and the final page-state word.

Widgets are fake pointers (FAKE + widget id) so traces name them by id, which is what makes the
2603 and OTA builds (whose member offsets differ) comparable.
"""
import struct
from pathlib import Path

import pytest
from unicorn import UcError

from emu.arm_so import BASE, STACK_BASE, SoCore
from mods import menu_anchors as ma
from mods import menu_port as mp
from mods import patch_screenoff as ps
from mods.elf32 import Elf

REPO = Path(__file__).resolve().parent.parent
PRISTINE_2603 = REPO / "references/ext_orig/lib/libzkgui.so"
COMMUNITY = REPO / "references/ext_ui/lib/libzkgui.so"
OTA_IMG = REPO / "references/firmwares/update2607latestOTA.img"
OTA_TREE = REPO / "build/base_ota"

FAKE = 0x60000000
SCRATCH = STACK_BASE + 0x8000          # mapped, zeroed: target for un-relocated GOT slots


def _need(p: Path) -> bytes:
    if not p.exists():
        pytest.skip(f"{p} not present")
    return p.read_bytes()


def _ota() -> bytes:
    so = OTA_TREE / "lib/libzkgui.so"
    if not so.exists():
        if not OTA_IMG.exists():
            pytest.skip("OTA image not present")
        from zkfw import image
        image.unpack(OTA_IMG, OTA_TREE)
    return so.read_bytes()


@pytest.fixture(scope="module")
def pristine():
    return {"2603": _need(PRISTINE_2603), "ota": _ota()}


@pytest.fixture(scope="module")
def anchors(pristine):
    return {k: ma.find_anchors(Elf(v)) for k, v in pristine.items()}


@pytest.fixture(scope="module")
def images(pristine):
    """name -> (image bytes to execute, which pristine build's anchors describe it)."""
    return {
        "community": (_need(COMMUNITY), "2603"),
        "port2603": (ps.build(pristine["2603"], menu=True).data, "2603"),
        "portota": (ps.build(pristine["ota"], menu=True).data, "ota"),
    }


# ------------------------------------------------------------------------------ rig
class Rig:
    def __init__(self, image: bytes, anc: ma.Anchors, pristine_bytes: bytes):
        self.anc = anc
        self.core = SoCore(image)
        self.vis: dict[int, bool] = {}
        self.lylink = 0
        elf = anc.elf
        c = self.core
        # widget pointers (fake, keyed by id) in the mainActivity global block
        for wid, off in anc.widget_off.items():
            c.write_u32(anc.G + off, FAKE + wid)
        # un-relocated GOT slots would be dereferenced as NULL: point them at scratch memory
        for sec in (".got", ".got.plt"):
            if sec in elf.sections:
                a, _o, sz = elf.sections[sec]
                c.fill_zero_words(a, a + sz, SCRATCH)
        # every import returns 0 unless modelled below
        model = {
            "_ZN6ZKBase10setVisibleEb": ("vis", None),
            "_ZNK6ZKBase9isVisibleEv": ("isvis", lambda r0, r1, r2: int(self.vis.get(r0 - FAKE, False))),
            "_ZN12ZKRadioGroup12setCheckedIDEi": ("chk", None),
            "_ZN13EasyUIContext12openActivityEPKcP6Intent": ("open", None),
        }
        for name, va in elf.plt().items():
            nm, fn = model.get(name, ("ignore", None))
            c.stub(va, nm, ret=0, fn=fn)
        c.stub(elf.sym("_ZN12mainActivity17registerUserTimerEii"), "timer", ret=0)
        c.stub(elf.sym("_ZN2lk15get_lylink_typeEv"), "lylink", fn=lambda *_: self.lylink)
        # markers on the ORIGINAL case bodies (semantic id = table index of the original body)
        for fi, f in enumerate(anc.tile_funcs):
            for j, t in enumerate(f.targets):
                c.mark(t, f"body{fi}.{j}")
        self._pristine = pristine_bytes

    # -- helpers --------------------------------------------------------------------
    def _cstr(self, ptr: int) -> str:
        raw = self.core.read_bytes(ptr - BASE, 40)
        return raw.split(bytes(1))[0].decode("ascii", "replace")

    def events(self) -> list:
        out = []
        for name, r0, r1, r2 in self.core.calls:
            if name == "vis":
                out.append(("vis", r0 - FAKE, r1 & 0xFF))
            elif name == "chk":
                out.append(("chk", r0 - FAKE, r1))
            elif name == "open":
                out.append(("open", self._cstr(r1)))
            elif name == "timer":
                out.append(("timer", r1, r2))
            elif name.startswith("body"):
                out.append((name,))
        return out

    def _run(self, start: int, exits: dict[int, str], **regs):
        c = self.core
        for va, name in exits.items():
            c.exit_at(va, name)
        try:
            c.call(start, max_insns=5000, **regs)
            end = c.passthrough[0] if c.passthrough else "RET"
        except UcError as e:
            end = f"CRASH({e.errno})"
        return end

    # -- scenarios ----------------------------------------------------------------------
    def tile(self, fi: int, case: int, lylink: int):
        """Click tile `case` of handler F<fi>."""
        self.lylink = lylink
        f = self.anc.tile_funcs[fi]
        so = self._pristine
        lo = ma._func_entry(so, f.func)
        # leaving the handler through a tail call = the end of the modelled behaviour
        exits = {}
        end = f.func + 0x1A0
        for a in range(lo, end, 4):
            w = struct.unpack_from("<I", so, a)[0]
            if (w >> 25) & 7 == 5 and (w >> 24) != 0xEB:            # b / bcc (not bl)
                t = ma._bdst(so, a)
                if t is not None and not (lo <= t < end) and t not in self.anc.elf.plt().values() \
                        and t not in exits and t not in (self.anc.elf.plt().get('_ZN13EasyUIContext12openActivityEPKcP6Intent'),):
                    j0 = max((j for j, tt in enumerate(f.targets) if tt <= a), default=0)
                    exits[t] = f"tail{fi}.{j0}"
        r = self._run(lo, exits, r0=0x1234, r1=case)
        return self.events() + [("end", r)]

    def chain(self, k: int, visible=()):
        """iDrive: current menu item `k` on page 5 with the given sub-pages visible."""
        a = self.anc
        self.vis = {w: True for w in visible}
        self.core.write_u32(a.G + a.menu_field_off, k)
        exits = {a.common_exit: "EXIT"}
        for kk, t in a.chain_targets.items():
            exits.setdefault(t, f"L{kk}")
        for j, t in enumerate(a.page_switch.targets[:5]):
            exits.setdefault(t, "LAND" if j == 0 else f"P{j}")
        r = self._run(a.page_switch.targets[5], exits)
        return self.events() + [("end", r)]

    def press(self, body: int):
        a = self.anc
        p = a.press_bodies[body]
        r = self._run(p["start"], {a.common_exit: "EXIT"})
        page = self.core.read_u32(a.page_field)
        return self.events() + [("end", r), ("page", page)]


def rig(images, pristine, kind):
    img, base = images[kind]
    return Rig(img, ma.find_anchors(Elf(pristine[base])), pristine[base])


# ------------------------------------------------------------------------------ anchors
def test_anchor_counts(anchors):
    for k, a in anchors.items():
        assert len(a.tile_funcs) == 4 and len(a.press_bodies) == 3, k
        assert a.common_exit and a.page_switch.n == 4, k
    assert len(anchors["2603"].chain_targets) == 8
    assert len(anchors["ota"].chain_targets) == 9          # OTA: one more tile ("transmit")


def test_open_helpers_match_the_community_choice_on_2603(pristine):
    e = Elf(pristine["2603"])
    got = {h: ma.find_open_helper(e, act, needs_access=acc) for h, (act, acc) in mp.HELPERS.items()}
    assert got == {"music": 0x1EDBB8, "btsetting": 0x1EDBFC, "video": 0x1EDC40, "settings": 0x1F95D8}


def test_widget_offsets_differ_but_ids_match(anchors):
    a, b = anchors["2603"], anchors["ota"]
    assert set(a.widget_off) == set(b.widget_off)
    assert a.widget_off != b.widget_off                     # the offsets really moved
    assert a.page_field != b.page_field


# ------------------------------------------------------------------------------ behaviour
def _tile_cases(anchors, fi):
    return [(fi, c) for c in range(anchors["2603"].tile_funcs[fi].n + 2)]


def wiring(trace):
    """What the port is responsible for: the events up to the moment an ORIGINAL case body is
    entered (the body's own code is the vendor's and legitimately differs between builds)."""
    out = []
    for e in trace:
        out.append(e)
        if e[0].startswith("body"):
            break
    else:
        return out
    return out


@pytest.mark.parametrize("fi", range(4))
@pytest.mark.parametrize("lylink", [0, 1, 3])
def test_tile_handlers_match_community(images, pristine, anchors, fi, lylink):
    n = anchors["2603"].tile_funcs[fi].n
    for case in range(n + 2):
        ref = rig(images, pristine, "community").tile(fi, case, lylink)
        # 2603 + port must be indistinguishable from the real community build
        assert rig(images, pristine, "port2603").tile(fi, case, lylink) == ref, (fi, case, lylink)
        # OTA + port: same wiring (which body / which routine each tile reaches)
        pota = rig(images, pristine, "portota").tile(fi, case, lylink)
        assert wiring(pota) == wiring(ref), (fi, case, lylink, pota, ref)


VIS_STATES = [(), (mp.APP_NP,), (mp.APP_CN,), (mp.APP_CNNP,), (mp.APP_NP, mp.APP_CN),
              (mp.APP_NP, mp.APP_CN, mp.APP_CNNP)]


@pytest.mark.parametrize("vis", VIS_STATES)
def test_idrive_chain_matches_community(images, pristine, vis):
    for k in range(8):
        ref = rig(images, pristine, "community").chain(k, vis)
        assert rig(images, pristine, "port2603").chain(k, vis) == ref, (k, vis, "port2603")
        assert rig(images, pristine, "portota").chain(k, vis) == ref, (k, vis, "portota")


def test_ota_transmit_tile_keeps_vendor_behaviour(images, pristine):
    """OTA has a 9th chain entry (k=8, the new tile). With no sub-page open it must still reach
    the vendor's handler; the community layout has no such tile so nothing rewires it."""
    t = rig(images, pristine, "portota").chain(8, ())
    assert t[-1] == ("end", "L8")


@pytest.mark.parametrize("body", range(3))
def test_press_bodies_go_to_page5(images, pristine, body):
    ref = rig(images, pristine, "community").press(body)
    assert ref[-1] == ("page", 5)
    assert rig(images, pristine, "port2603").press(body) == ref
    assert rig(images, pristine, "portota").press(body) == ref
