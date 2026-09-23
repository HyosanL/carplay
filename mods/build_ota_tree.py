#!/usr/bin/env python3
"""Build a flashable file tree from the OTA-latest vendor image plus OUR changes.

    python mods/build_ota_tree.py [--diag] [--community] [dest]

Starts from the vendor's unmodified OTA image (references/firmwares/update2607latestOTA.img,
app T113-01-02-20260910-01). Default (dest build/tree-ota) changes exactly three files:

  * lib/libzkgui.so                    -- the screen-off patch (mods/patch_screenoff.py);
                                          `--diag` adds the markers + USB-runner (see docs/usb-runner.md)
  * ui/HomePage/home_icon_carinfo_n.png
  * ui/HomePage/home_icon_carinfo_s.png -- the user's own "my car" tile art

`--community` (default dest build/tree-ota-ui) also brings over the community "User Configurated"
UI on top of the vendor's newer build:

  * ui/main.ftu   -- three-way merge (original 2603 / community / vendor OTA) of the decoded
                     layout; where both changed the same tile list the community layout wins,
                     every other vendor change is kept (mods/ftu_merge.py);
  * ui/**.png     -- every image the community replaced (home icons, wallpapers);
  * lib/libzkgui.so also gets the community menu logic (mods/menu_port.py), re-created for
    this build's own addresses, since the community's own patch cannot be copied.

The result is a plain directory: build the SquashFS from it with `mksquashfs` in the VM
(`bash ~/Shared/vm_build.sh tree_ota out_ota.sqfs`) and wrap it with `python -m zkfw wrap`.
"""
from __future__ import annotations

import shutil
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO))
from mods import patch_screenoff as ps          # noqa: E402
from mods.ftu_merge import merge3               # noqa: E402

OTA_IMG = REPO / "references/firmwares/update2607latestOTA.img"
OTA_TREE = REPO / "build/base_ota"                # cached, unmodified unpack of the vendor image
TILES_SRC = REPO / "build/tree/ui/HomePage"       # the user's own carinfo tiles (425x620)
TILES = ("home_icon_carinfo_n.png", "home_icon_carinfo_s.png")
DEFAULT_DEST = REPO / "build/tree-ota"
COMMUNITY_DEST = REPO / "build/tree-ota-ui"
ORIG_2603 = REPO / "references/ext_orig"          # the pristine 2603 tree the community started from
COMMUNITY_UI = REPO / "references/ext_ui"         # "User Configurated" tree (2603 + community changes)


def ensure_base() -> Path:
    """The unmodified vendor tree, unpacked once and cached."""
    if not (OTA_TREE / "lib/libzkgui.so").exists():
        from zkfw import image
        image.unpack(OTA_IMG, OTA_TREE)
    return OTA_TREE


def community_assets() -> list[str]:
    """Relative paths of every non-code, non-layout file the community replaced (ui/**.png ...)."""
    import hashlib

    def h(p): return hashlib.sha1(p.read_bytes()).hexdigest()
    out = []
    for p in sorted((COMMUNITY_UI).rglob("*")):
        if not p.is_file():
            continue
        rel = p.relative_to(COMMUNITY_UI).as_posix()
        if rel in ("lib/libzkgui.so", "ui/main.ftu") or rel.startswith("."):
            continue
        o = ORIG_2603 / rel
        if o.exists() and h(o) != h(p):
            out.append(rel)
    return out


def merged_main_ftu(vendor_tree: Path):
    """(bytes, conflicts): the community layout merged onto the vendor's newer main.ftu."""
    from zkfw import ftu
    base = ftu.decode((ORIG_2603 / "ui/main.ftu").read_bytes())
    ours = ftu.decode((COMMUNITY_UI / "ui/main.ftu").read_bytes())
    theirs = ftu.decode((vendor_tree / "ui/main.ftu").read_bytes())
    assert base.trailer == ours.trailer == theirs.trailer
    res = merge3(base.data, ours.data, theirs.data, prefer="ours")
    theirs.data = res.value
    return ftu.encode(theirs), res.conflicts


def build_tree(dest: Path, diag: bool = False, community: bool = False) -> list[str]:
    """Write the tree to `dest` (replaced if it exists); returns the files changed vs vendor."""
    base = ensure_base()
    dest = Path(dest)
    if dest.exists():
        shutil.rmtree(dest)
    shutil.copytree(base, dest)
    (dest / ".zkfw-meta.json").unlink(missing_ok=True)   # zkfw bookkeeping, must not be flashed

    changed = ["lib/libzkgui.so"]
    if community:
        for rel in community_assets():
            if (base / rel).exists():
                shutil.copyfile(COMMUNITY_UI / rel, dest / rel)
                changed.append(rel)
        data, _conflicts = merged_main_ftu(base)
        (dest / "ui/main.ftu").write_bytes(data)
        changed.append("ui/main.ftu")

    for name in TILES:                                    # the user's own art wins over everything
        shutil.copyfile(TILES_SRC / name, dest / "ui/HomePage" / name)
        rel = f"ui/HomePage/{name}"
        if rel not in changed:
            changed.append(rel)

    vendor_so = (base / "lib/libzkgui.so").read_bytes()
    (dest / "lib/libzkgui.so").write_bytes(ps.build(vendor_so, diag=diag, menu=community).data)
    return changed


def main() -> None:
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    diag = "--diag" in sys.argv[1:]
    community = "--community" in sys.argv[1:]
    dest = Path(args[0]) if args else (COMMUNITY_DEST if community else DEFAULT_DEST)
    changed = build_tree(dest, diag=diag, community=community)
    n = sum(1 for p in dest.rglob("*") if p.is_file())
    print(f"{'DIAG' if diag else 'release'}{' + community UI' if community else ''} tree -> {dest}  ({n} files)")
    print(f"  changed vs vendor: {len(changed)} files")
    for c in changed[:6] + (["..."] if len(changed) > 6 else []):
        print("   ", c)


if __name__ == "__main__":
    main()
