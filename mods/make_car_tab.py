"""Build the home-screen 'my car' tab art (425x620) from a photo of the car.

Replaces ui/HomePage/home_icon_carinfo_{n,s}.png. The stock community art is a BMW
"4 Series Gran Coupe" studio render on black inside a thin blue-grey card frame with
a bright horizontal accent line; this reproduces that treatment from
`references/car reference.jpg` so the new car blends into the same theme.

Measured from the community originals:
  * card frame: ~2 px blue-grey #41484F around a pure-black interior
  * accent line: full width, y~112, colour ~#7A8087
  * car: desaturated graphite, ~92% width, vertical centre ~57%
  * "_s" (selected) variant = the "_n" image brightened ~1.9x (mean luminance 18 -> 35)
"""
from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageEnhance, ImageFilter, ImageFont

W, H = 425, 620
FRAME = (65, 72, 80)          # #41484F card border
ACCENT_Y = 112
ACCENT = (122, 128, 135)      # #7A8087

# Fraction of the source image to keep (left, top, right, bottom). Tuned for
# references/car reference.jpg (car bbox ~x0.11-0.83, y0.40-0.77).
CROP = (0.085, 0.37, 0.865, 0.795)
# Car band inside the 425x620 canvas.
CAR_TOP, CAR_BOTTOM = 232, 500
# Licence-plate box within the cropped image (fraction), blurred for privacy.
PLATE = (0.17, 0.55, 0.42, 0.72)


def _load_font(size: int):
    for name in ("DejaVuSans-Bold.ttf", "DejaVuSans.ttf", "arialbd.ttf", "arial.ttf"):
        try:
            return ImageFont.truetype(name, size)
        except OSError:
            continue
    return ImageFont.load_default()


def _to_graphite(img: Image.Image) -> Image.Image:
    """Tone a bright photo down to the theme's dark, near-monochrome, slightly cool look."""
    img = ImageEnhance.Color(img).enhance(0.28)
    img = ImageEnhance.Contrast(img).enhance(1.05)
    img = ImageEnhance.Brightness(img).enhance(0.56)
    # roll off the blown-out highlights (headlights) so nothing is pure white
    img = img.point(lambda v: v if v < 205 else 205 + (v - 205) // 3)
    r, g, b = img.split()[:3]
    b = b.point(lambda v: min(255, int(v * 1.06) + 3))   # faint cool cast
    return Image.merge("RGB", (r, g, b))


def _crush_black(img: Image.Image, floor: int = 30) -> Image.Image:
    lut = [0] * floor + [round((v - floor) * 255 / (255 - floor)) for v in range(floor, 256)]
    return img.point(lut * 3)


def _feather(img: Image.Image, edge: int = 60) -> Image.Image:
    w, h = img.size
    mask = Image.new("L", (w, h), 255)
    d = ImageDraw.Draw(mask)
    for i in range(edge):
        a = int(255 * i / edge)
        d.line([(0, i), (w, i)], fill=a)
        d.line([(i, 0), (i, h)], fill=a)
        d.line([(w - 1 - i, 0), (w - 1 - i, h)], fill=a)
        d.line([(0, h - 1 - i), (w, h - 1 - i)], fill=a)
    mask = mask.filter(ImageFilter.GaussianBlur(edge / 3))
    out = img.convert("RGBA")
    out.putalpha(mask)
    return out


def _compose(car_jpg: Path, caption: str | None, blur_plate: bool) -> Image.Image:
    src = Image.open(car_jpg).convert("RGB")
    sw, sh = src.size
    box = (int(sw * CROP[0]), int(sh * CROP[1]), int(sw * CROP[2]), int(sh * CROP[3]))
    car = src.crop(box)

    if blur_plate:
        cw, ch = car.size
        pb = (int(cw * PLATE[0]), int(ch * PLATE[1]), int(cw * PLATE[2]), int(ch * PLATE[3]))
        car.paste(car.crop(pb).filter(ImageFilter.GaussianBlur(7)), pb)

    car = _crush_black(_to_graphite(car))

    canvas = Image.new("RGBA", (W, H), (0, 0, 0, 255))

    # soft radial glow behind where the car sits (matches the stock render's light pool)
    glow = Image.new("L", (W, H), 0)
    ImageDraw.Draw(glow).ellipse([20, 300, W - 20, 540], fill=70)
    glow = glow.filter(ImageFilter.GaussianBlur(70))
    canvas.alpha_composite(Image.merge("RGBA", (glow, glow, glow, glow)))

    band_w = W - 8
    scale = band_w / car.width
    car = car.resize((band_w, max(1, round(car.height * scale))), Image.LANCZOS)
    car = _feather(car)
    cy = CAR_TOP + (CAR_BOTTOM - CAR_TOP - car.height) // 2
    canvas.alpha_composite(car, (4, cy))

    d = ImageDraw.Draw(canvas)
    d.rectangle([0, 0, W - 1, H - 1], outline=FRAME, width=2)
    d.line([(14, ACCENT_Y), (W - 14, ACCENT_Y)], fill=ACCENT, width=2)

    if caption:
        font = _load_font(30)
        tb = d.textbbox((0, 0), caption, font=font)
        d.text(((W - (tb[2] - tb[0])) / 2, H - 58), caption, font=font, fill=(238, 238, 238, 255))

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
