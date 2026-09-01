from pathlib import Path

from PIL import Image

from mods import make_car_tab

CAR = Path(__file__).resolve().parent.parent / "references" / "car reference.jpg"


def test_builds_two_425x620_pngs(tmp_path):
    n, s = make_car_tab.build(CAR, tmp_path)
    for p in (n, s):
        im = Image.open(p)
        assert im.size == (425, 620)
        assert im.mode == "RGBA"
        assert p.read_bytes()[:8] == b"\x89PNG\r\n\x1a\n"


def test_selected_variant_is_brighter(tmp_path):
    n, s = make_car_tab.build(CAR, tmp_path)
    ln = sum(Image.open(n).convert("L").getdata())
    ls = sum(Image.open(s).convert("L").getdata())
    assert ls > ln * 1.3


def test_background_is_pure_black_at_the_corners(tmp_path):
    n, _ = make_car_tab.build(CAR, tmp_path)
    im = Image.open(n).convert("RGB")
    for xy in [(3, 3), (421, 3), (3, 616), (421, 616)]:
        assert max(im.getpixel(xy)) < 8


def test_no_caption_by_default_but_caption_is_drawn_when_asked(tmp_path):
    strip = (90, 520, 335, 565)  # where a bottom-centre caption lands (y = H - 92)
    plain = Image.open(make_car_tab.build(CAR, tmp_path / "a")[0]).convert("L").crop(strip)
    labelled = Image.open(
        make_car_tab.build(CAR, tmp_path / "b", caption="1 Series")[0]
    ).convert("L").crop(strip)
    assert max(plain.getdata()) < 40
    assert max(labelled.getdata()) > 140
