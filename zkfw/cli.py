"""zkfw command-line entry point."""
from __future__ import annotations

import argparse
import sys

from . import image


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="zkfw")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_unpack = sub.add_parser("unpack", help="extract a .img to a directory")
    p_unpack.add_argument("img")
    p_unpack.add_argument("out_dir")

    p_pack = sub.add_parser("pack", help="build a .img from a directory")
    p_pack.add_argument("in_dir")
    p_pack.add_argument("img")

    p_verify = sub.add_parser("verify", help="round-trip check a .img")
    p_verify.add_argument("img")

    args = parser.parse_args(argv)
    if args.cmd == "unpack":
        image.unpack(args.img, args.out_dir)
        print(f"unpacked {args.img} -> {args.out_dir}")
        return 0
    if args.cmd == "pack":
        image.pack(args.in_dir, args.img)
        print(f"packed {args.in_dir} -> {args.img}")
        return 0
    if args.cmd == "verify":
        report = image.verify(args.img)
        print(f"OK: {report['files']} files, {report['dirs']} dirs, "
              f"{report['size_in']} -> {report['size_out']} bytes, content identical")
        return 0
    return 2


if __name__ == "__main__":
    sys.exit(main())
