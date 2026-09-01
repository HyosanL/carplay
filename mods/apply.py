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


def car_swap(src_img: Path, out_img: Path, car_jpg: Path, *,
             caption: str | None = None, blur_plate: bool = True) -> dict:
    src_img, out_img, car_jpg = Path(src_img), Path(out_img), Path(car_jpg)
    out_img.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as td:
        tree = Path(td) / "tree"
        image.unpack(src_img, tree)
        before = _hashes(tree)
        make_car_tab.build(car_jpg, tree / "ui" / "HomePage",
                           caption=caption, blur_plate=blur_plate)
        after = _hashes(tree)
        changed = sorted(k for k in after if after[k] != before.get(k))
        extra = set(changed) - set(_CAR_TAB)
        if extra:
            raise ZkfwError(f"unexpected files changed: {sorted(extra)}")
        image.pack(tree, out_img)
    report = image.verify(out_img)
    report["changed"] = changed
    return report


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="mods.apply")
    sub = ap.add_subparsers(dest="cmd", required=True)
    cs = sub.add_parser("car-swap", help="replace the 'my car' home-tab art")
    cs.add_argument("src_img")
    cs.add_argument("out_img")
    cs.add_argument("--car", default="references/car reference.jpg")
    cs.add_argument("--caption", default="1 Series",
                    help='model name baked at the bottom like the stock tile; "" for none')
    cs.add_argument("--keep-plate", action="store_true", help="do not blur the plate")
    args = ap.parse_args(argv)
    if args.cmd == "car-swap":
        rep = car_swap(args.src_img, args.out_img, args.car,
                       caption=args.caption, blur_plate=not args.keep_plate)
        print(f"OK  {args.out_img}  ({rep['size_out']} bytes)")
        print(f"    changed: {rep['changed']}")
        return 0
    return 2


if __name__ == "__main__":
    sys.exit(main())
