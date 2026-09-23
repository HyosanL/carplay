"""The OTA-latest image with OUR changes applied: exactly three files differ from the vendor tree."""
import hashlib
from pathlib import Path

import pytest

from mods import build_ota_tree as bo
from mods import patch_screenoff as ps


def _digest(root: Path) -> dict:
    return {p.relative_to(root).as_posix(): hashlib.sha1(p.read_bytes()).hexdigest()
            for p in root.rglob("*") if p.is_file() and p.name != ".zkfw-meta.json"}


@pytest.fixture(scope="module")
def built(tmp_path_factory):
    if not bo.OTA_IMG.exists() or not bo.TILES_SRC.exists():
        pytest.skip("OTA image or the user's carinfo tiles not present")
    dst = tmp_path_factory.mktemp("tree_ota") / "tree"
    bo.build_tree(dst)
    return dst


def test_only_our_three_files_differ_from_vendor(built):
    base, ours = _digest(bo.ensure_base()), _digest(built)
    assert set(ours) == set(base)                              # nothing added or removed
    changed = sorted(k for k in ours if ours[k] != base[k])
    assert changed == ["lib/libzkgui.so",
                       "ui/HomePage/home_icon_carinfo_n.png",
                       "ui/HomePage/home_icon_carinfo_s.png"]


def test_libzkgui_is_the_screenoff_patch_of_the_vendor_one(built):
    vendor = (bo.ensure_base() / "lib/libzkgui.so").read_bytes()
    assert (built / "lib/libzkgui.so").read_bytes() == ps.build(vendor).data


def test_no_zkfw_meta_leaks_into_the_vm_tree(built):
    assert not (built / ".zkfw-meta.json").exists()


# --- the community UI on top of the OTA build -------------------------------------------------
import json

from zkfw import ftu


@pytest.fixture(scope="module")
def community(tmp_path_factory):
    if not (bo.OTA_IMG.exists() and bo.TILES_SRC.exists() and bo.COMMUNITY_UI.exists()):
        pytest.skip("OTA image / community tree / carinfo tiles not present")
    dst = tmp_path_factory.mktemp("tree_ota_ui") / "tree"
    changed = bo.build_tree(dst, community=True)
    return dst, changed


def test_community_tree_changes_exactly_the_expected_files(community):
    dst, changed = community
    base, ours = _digest(bo.ensure_base()), _digest(dst)
    assert set(ours) == set(base)
    actual = {k for k in ours if ours[k] != base[k]}
    expected = ({"lib/libzkgui.so", "ui/main.ftu"} | set(bo.community_assets())
                | {f"ui/HomePage/{n}" for n in bo.TILES})
    assert actual == expected and set(changed) == expected


def test_merged_layout_has_community_tiles_and_vendor_changes(community):
    dst, _ = community
    merged = ftu.decode((dst / "ui/main.ftu").read_bytes())
    blob = json.dumps(merged.data)
    for label in ("My BMW", "Navigation", "Connected Drive", "Dash Board", "Style", "Settings", "Back"):
        assert f'"text": "{label}"' in blob, label              # community tile labels
    assert "home_icon_transmit_n.png" in blob                    # the vendor's new tile survived
    sw = merged.data["slidewindow__75"]["position"]
    assert (sw["left"], sw["top"], sw["width"]) == (20, 70, 1880)   # community geometry
    assert ftu.decode(ftu.encode(merged)).data == merged.data       # re-encodable


def _png_refs(main_ftu: Path) -> set:
    refs = set()

    def walk(o):
        if isinstance(o, dict):
            for v in o.values():
                walk(v)
        elif isinstance(o, list):
            for v in o:
                walk(v)
        elif isinstance(o, str) and o.lower().endswith(".png"):
            refs.add(o)
    walk(ftu.decode(main_ftu.read_bytes()).data)
    return refs


def _missing(tree: Path) -> set:
    return {r for r in _png_refs(tree / "ui/main.ftu") if not (tree / "ui" / r.lstrip("/")).exists()}


def test_merge_introduces_no_new_dangling_image_references(community):
    """The vendor's own main.ftu already points at a few images that are not shipped
    (popbag.png, status/*.png ...); the merge must not add any to that list."""
    dst, _ = community
    assert _png_refs(dst / "ui/main.ftu")
    assert _missing(dst) <= _missing(bo.ensure_base())


def test_community_libzkgui_carries_the_menu_port(community):
    dst, _ = community
    vendor = (bo.ensure_base() / "lib/libzkgui.so").read_bytes()
    assert (dst / "lib/libzkgui.so").read_bytes() == ps.build(vendor, menu=True).data


def test_user_carinfo_tiles_win_over_the_community_ones(community):
    dst, _ = community
    for n in bo.TILES:
        assert (dst / "ui/HomePage" / n).read_bytes() == (bo.TILES_SRC / n).read_bytes()
