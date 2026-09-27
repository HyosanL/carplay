"""zkfw command-line entry point."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import ftu as _ftu, image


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

    p_wrap = sub.add_parser(
        "wrap", help="wrap a real mksquashfs .sqfs into a device .img (MD5 seal + header)")
    p_wrap.add_argument("sqfs")
    p_wrap.add_argument("img")
    p_wrap.add_argument("--mod-time", type=int, default=None,
                        help="override the squashfs mod_time (default: keep it)")
    p_wrap.add_argument("--max-bytes", type=int, default=None,
                        help="refuse to write an image larger than this many bytes")

    p_sqfs = sub.add_parser(
        "sqfs", help="dump a .img's payload as a plain mountable .sqfs (VM sanity checks)")
    p_sqfs.add_argument("img")
    p_sqfs.add_argument("sqfs")

    p_ftu = sub.add_parser("ftu", help="decode/encode .ftu layout files")
    ftu_sub = p_ftu.add_subparsers(dest="ftu_cmd", required=True)
    p_fd = ftu_sub.add_parser("decode")
    p_fd.add_argument("ftu_file")
    p_fd.add_argument("json_out", nargs="?")
    p_fe = ftu_sub.add_parser("encode")
    p_fe.add_argument("json_in")
    p_fe.add_argument("ftu_out")
    p_fe.add_argument("--template", required=True,
                      help="original .ftu whose opaque header fields are reused")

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
    if args.cmd == "wrap":
        report = image.wrap_sqfs(args.sqfs, args.img, mod_time=args.mod_time,
                                 max_bytes=args.max_bytes)
        print(f"wrapped {args.sqfs} -> {args.img}  "
              f"({report['files']} files, {report['dirs']} dirs, "
              f"{report['size_out']} bytes, inode_count={report['inode_count']})")
        return 0
    if args.cmd == "sqfs":
        report = image.extract_sqfs(args.img, args.sqfs)
        print(f"{args.img} -> {args.sqfs}  ({report['size']} bytes, "
              f"inode_count={report['inode_count']}, block_size={report['block_size']})")
        return 0
    if args.cmd == "ftu" and args.ftu_cmd == "decode":
        text = json.dumps(_ftu.decode(args.ftu_file).data, indent=2, ensure_ascii=False)
        if args.json_out:
            Path(args.json_out).write_text(text, encoding="utf-8")
        else:
            # layout JSON contains CJK; don't crash on a non-UTF-8 console
            sys.stdout.buffer.write(text.encode("utf-8") + b"\n")
        return 0
    if args.cmd == "ftu" and args.ftu_cmd == "encode":
        tmpl = _ftu.decode(args.template)
        obj = json.loads(Path(args.json_in).read_text(encoding="utf-8"))
        out = _ftu.encode(_ftu.FtuFile(obj, tmpl.f12, tmpl.region, tmpl.trailer))
        Path(args.ftu_out).write_bytes(out)
        print(f"encoded {args.json_in} -> {args.ftu_out}")
        return 0
    return 2


if __name__ == "__main__":
    sys.exit(main())
