"""Drive zkfw unpack -> mod -> pack -> verify for a named modification."""
from __future__ import annotations

import argparse
import hashlib
import sys
import tempfile
from pathlib import Path

from zkfw import image
from zkfw.errors import ZkfwError

from . import make_car_tab

_CAR_TAB = ("ui/HomePage/home_icon_carinfo_n.png", "ui/HomePage/home_icon_carinfo_s.png")


def _hashes(root: Path) -> dict[str, str]:
    return {
        p.relative_to(root).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in root.rglob("*") if p.is_file() and p.name != ".zkfw-meta.json"
    }


def _pack_with_carinfo(src_img: Path, out_img: Path,
                       make_pngs) -> dict:
    """Shared: unpack, let `make_pngs(homepage_dir)` write the two carinfo PNGs,
    assert only those changed, pack + verify."""
    src_img, out_img = Path(src_img), Path(out_img)
    out_img.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as td:
        tree = Path(td) / "tree"
        image.unpack(src_img, tree)
        before = _hashes(tree)
        make_pngs(tree / "ui" / "HomePage")
        after = _hashes(tree)
        changed = sorted(k for k in after if after[k] != before.get(k))
        extra = set(changed) - set(_CAR_TAB)
        if extra:
            raise ZkfwError(f"unexpected files changed: {sorted(extra)}")
        image.pack(tree, out_img)
    report = image.verify(out_img)
    report["changed"] = changed
    return report


def car_swap(src_img: Path, out_img: Path, car_jpg: Path, *,
             caption: str | None = None, blur_plate: bool = True) -> dict:
    """Build the carinfo tiles from a photo (mods.make_car_tab), then pack."""
    car_jpg = Path(car_jpg)
    return _pack_with_carinfo(
        src_img, out_img,
        lambda hp: make_car_tab.build(car_jpg, hp, caption=caption, blur_plate=blur_plate),
    )


def car_swap_files(src_img: Path, out_img: Path, *,
                   n_png: Path, s_png: Path | None = None) -> dict:
    """Use user-supplied finished tiles. `n_png` is the unselected 425x620 image;
    `s_png` optional — if omitted it's `n_png` brightened 1.9x (matches the stock cue)."""
    from PIL import Image, ImageEnhance

    n_img = Image.open(n_png).convert("RGBA")
    if n_img.size != (425, 620):
        raise ZkfwError(f"{n_png} must be 425x620, got {n_img.size}")
    if s_png is not None:
        s_img = Image.open(s_png).convert("RGBA")
        if s_img.size != (425, 620):
            raise ZkfwError(f"{s_png} must be 425x620, got {s_img.size}")
    else:
        s_img = ImageEnhance.Brightness(n_img).enhance(1.9)

    def write(hp: Path) -> None:
        n_img.save(hp / "home_icon_carinfo_n.png")
        s_img.save(hp / "home_icon_carinfo_s.png")

    return _pack_with_carinfo(src_img, out_img, write)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="mods.apply")
    sub = ap.add_subparsers(dest="cmd", required=True)
    cs = sub.add_parser("car-swap", help="replace the 'my car' home-tab art from a photo")
    cs.add_argument("src_img")
    cs.add_argument("out_img")
    cs.add_argument("--car", default="references/car reference.jpg")
    cs.add_argument("--caption", default="1 Series",
                    help='model name baked at the bottom like the stock tile; "" for none')
    cs.add_argument("--keep-plate", action="store_true", help="do not blur the plate")

    cf = sub.add_parser("car-swap-files",
                        help="replace the tile art with finished 425x620 PNGs")
    cf.add_argument("src_img")
    cf.add_argument("out_img")
    cf.add_argument("n_png", help="unselected tile (425x620)")
    cf.add_argument("s_png", nargs="?", help="selected tile; omit to auto-brighten n_png")

    args = ap.parse_args(argv)
    if args.cmd == "car-swap":
        rep = car_swap(args.src_img, args.out_img, args.car,
                       caption=args.caption, blur_plate=not args.keep_plate)
    elif args.cmd == "car-swap-files":
        rep = car_swap_files(args.src_img, args.out_img,
                             n_png=args.n_png, s_png=args.s_png)
    else:
        return 2
    print(f"OK  {args.out_img}  ({rep['size_out']} bytes)")
    print(f"    changed: {rep['changed']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
