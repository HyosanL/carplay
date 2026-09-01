"""Build the home-screen 'my car' tab art (425x620) from a photo of the car.

Replaces ui/HomePage/home_icon_carinfo_{n,s}.png. The stock community art is a BMW
"4 Series Gran Coupe" studio render on black with the model name baked in; this
reproduces that composition from `references/car reference.jpg` (a white BMW F20
1 Series, 3/4 front, dark background) with **no baked text** by default.

Selection cue (measured from the community originals): the `_s` (selected) image is
the `_n` image brightened ~1.9x (mean luminance 18 -> 35).
"""
from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

W, H = 425, 620

# Fraction of the source image to keep, as (left, top, right, bottom). Tuned for
# references/car reference.jpg (car bbox ~x0.11-0.83, y0.40-0.77) so it fills the
# frame edge-to-edge like the stock "4 Series Gran Coupe" art.
CROP = (0.07, 0.34, 0.87, 0.80)

# Where the car sits in the 425x620 canvas (black headroom above, model-name room below).
PLACE = (2, 210, W - 2, 500)  # left, top, right, bottom

# License-plate box within the *cropped* image (fraction), blurred for privacy.
PLATE = (0.17, 0.55, 0.40, 0.70)


def _load_font(size: int):
    for name in ("DejaVuSans.ttf", "arial.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default()


def _feather_edges(img: Image.Image, edge: int = 55) -> Image.Image:
    """Feather the top/left/right edges into transparency so the art melts into the
    black canvas with no visible rectangle (the bottom stays crisp — the car sits on
    the 'ground')."""
    w, h = img.size
    mask = Image.new("L", (w, h), 255)
    d = ImageDraw.Draw(mask)
    for i in range(edge):
        a = int(255 * i / edge)
        d.line([(0, i), (w, i)], fill=a)          # top
        d.line([(i, 0), (i, h)], fill=a)          # left
        d.line([(w - 1 - i, 0), (w - 1 - i, h)], fill=a)  # right
    mask = mask.filter(ImageFilter.GaussianBlur(edge / 3))
    out = img.copy()
    out.putalpha(mask)
    return out


def _crush_black(img: Image.Image, floor: int = 26) -> Image.Image:
    """Map near-black pixels to pure black so the photo's background merges with the
    black canvas (no visible rectangle around the car)."""
    rgb = img.convert("RGB")
    lut = [0] * floor + [round((v - floor) * 255 / (255 - floor)) for v in range(floor, 256)]
    return Image.merge("RGBA", (*rgb.point(lut * 3).split(), img.getchannel("A")))


def _compose(car_jpg: Path, caption: str | None, blur_plate: bool) -> Image.Image:
    src = Image.open(car_jpg).convert("RGBA")
    sw, sh = src.size
    box = (int(sw * CROP[0]), int(sh * CROP[1]), int(sw * CROP[2]), int(sh * CROP[3]))
    car = _crush_black(src.crop(box))

    if blur_plate:
        cw, ch = car.size
        pb = (int(cw * PLATE[0]), int(ch * PLATE[1]), int(cw * PLATE[2]), int(ch * PLATE[3]))
        region = car.crop(pb).filter(ImageFilter.GaussianBlur(6))
        car.paste(region, pb)

    pw, ph = PLACE[2] - PLACE[0], PLACE[3] - PLACE[1]
    # fill the width; a bit of vertical overflow is fine (feathered into black below)
    scale = pw / car.width
    car = car.resize((pw, max(1, round(car.height * scale))), Image.LANCZOS)
    car = _feather_edges(car)

    canvas = Image.new("RGBA", (W, H), (0, 0, 0, 255))
    x = PLACE[0]
    y = PLACE[1] + (ph - car.height) // 2
    canvas.alpha_composite(car, (x, y))

    if caption:
        d = ImageDraw.Draw(canvas)
        font = _load_font(30)
        tb = d.textbbox((0, 0), caption, font=font)
        d.text(((W - (tb[2] - tb[0])) / 2, H - 92), caption, font=font,
               fill=(255, 255, 255, 255))
    return canvas


def build(car_jpg: Path, out_dir: Path, *, caption: str | None = None,
          blur_plate: bool = True) -> tuple[Path, Path]:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)

    base = _compose(Path(car_jpg), caption, blur_plate)
    selected = ImageEnhance.Brightness(base).enhance(1.9)

    n_path = out_dir / "home_icon_carinfo_n.png"
    s_path = out_dir / "home_icon_carinfo_s.png"
    base.save(n_path)
    selected.save(s_path)
    return n_path, s_path


if __name__ == "__main__":
    import sys

    build(Path(sys.argv[1]), Path(sys.argv[2] if len(sys.argv) > 2 else "build/cartab"))
