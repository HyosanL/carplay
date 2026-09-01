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

    args = parser.parse_args(argv)
    if args.cmd == "unpack":
        image.unpack(args.img, args.out_dir)
        print(f"unpacked {args.img} -> {args.out_dir}")
        return 0
    return 2


if __name__ == "__main__":
    sys.exit(main())
