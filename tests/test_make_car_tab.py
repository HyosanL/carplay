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


def test_theme_frame_and_accent_line_present(tmp_path):
    n, _ = make_car_tab.build(CAR, tmp_path)
    im = Image.open(n).convert("RGB")
    # ~2 px blue-grey card border, bluish and clearly lighter than the interior
    edge = im.getpixel((1, 300))
    assert edge[2] > edge[0] >= 40
    assert sum(edge) > sum(im.getpixel((60, 40))) + 60   # far brighter than the top interior
    # bright horizontal accent line near y=112
    row_lum = [sum(im.getpixel((x, 112))) / 3 for x in range(30, 395)]
    above = [sum(im.getpixel((x, 90))) / 3 for x in range(30, 395)]
    assert (sum(row_lum) / len(row_lum)) > (sum(above) / len(above)) + 20


def test_no_caption_by_default_but_caption_is_drawn_when_asked(tmp_path):
    strip = (90, 548, 335, 588)   # bottom-centre, where a caption lands (y = H - 58)
    plain = Image.open(make_car_tab.build(CAR, tmp_path / "a")[0]).convert("L").crop(strip)
    labelled = Image.open(
        make_car_tab.build(CAR, tmp_path / "b", caption="1 Series")[0]
    ).convert("L").crop(strip)
    assert max(plain.getdata()) < 45
    assert max(labelled.getdata()) > 150
