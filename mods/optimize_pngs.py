"""Reduce changed UI PNG sizes before building a flashable SquashFS image.

This uses libimagequant through the `imagequant` Python package. Unchanged files
can be preserved byte-for-byte by supplying the vendor tree as `--baseline`.
"""
from __future__ import annotations

import argparse
from io import BytesIO
from pathlib import Path


def optimize_tree(root: str | Path, *, baseline: str | Path | None = None,
                  min_quality: int = 80, max_quality: int = 92, paths=None) -> dict[str, int]:
    from PIL import Image
    import imagequant

    tree = Path(root)
    reference = Path(baseline) if baseline is not None else None
    updated = skipped = bytes_before = bytes_after = 0

    for path in sorted(tree.rglob("*.png") if paths is None else paths):
        original = path.read_bytes()
        if reference is not None:
            original_path = reference / path.relative_to(tree)
            if original_path.exists() and original_path.read_bytes() == original:
                skipped += 1
                continue

        try:
            with Image.open(BytesIO(original)) as source:
                rgba = source.convert("RGBA")
                indexed = imagequant.quantize_pil_image(
                    rgba,
                    dithering_level=1.0,
                    max_colors=256,
                    min_quality=min_quality,
                    max_quality=max_quality,
                )
                optimized = BytesIO()
                indexed.save(optimized, format="PNG", optimize=True, compress_level=9)
        except RuntimeError:
            # Keep the original if the requested minimum visual quality cannot be met.
            skipped += 1
            continue

        result = optimized.getvalue()
        if len(result) >= len(original):
            skipped += 1
            continue

        path.write_bytes(result)
        updated += 1
        bytes_before += len(original)
        bytes_after += len(result)

    return {
        "updated": updated,
        "skipped": skipped,
        "bytes_before": bytes_before,
        "bytes_after": bytes_after,
        "bytes_saved": bytes_before - bytes_after,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("tree", help="unpacked image tree to optimize in place")
    parser.add_argument("--baseline", help="vendor tree; byte-identical PNGs are left untouched")
    parser.add_argument("--min-quality", type=int, default=80)
    parser.add_argument("--max-quality", type=int, default=92)
    args = parser.parse_args(argv)

    if not 0 <= args.min_quality <= args.max_quality <= 100:
        parser.error("quality must satisfy 0 <= --min-quality <= --max-quality <= 100")

    report = optimize_tree(args.tree, baseline=args.baseline,
                           min_quality=args.min_quality, max_quality=args.max_quality)
    print(f"PNG 최적화: {report['updated']}개 변경, {report['bytes_saved']}바이트 절감 "
          f"({report['bytes_before']} -> {report['bytes_after']}바이트); "
          f"{report['skipped']}개 유지")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
