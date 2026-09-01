from pathlib import Path

import pytest
from PIL import Image

from sim import render
from zkfw import image

REFS = Path(__file__).resolve().parent.parent / "references"


@pytest.fixture(scope="module")
def tree(tmp_path_factory):
    d = tmp_path_factory.mktemp("tree")
    image.unpack(REFS / "User Configurated Version(UI).img", d)
    return d


def test_render_produces_1920x720_png(tree, tmp_path):
    out = render.render(tree, tmp_path / "home.png")
    im = Image.open(out)
    assert im.size == (1920, 720)
    # not a blank frame: the car-tab art contributes bright pixels
    assert max(im.convert("L").getdata()) > 180


def test_night_is_darker_than_day(tree, tmp_path):
    day = Image.open(render.render(tree, tmp_path / "d.png", mode="day")).convert("L")
    night = Image.open(render.render(tree, tmp_path / "n.png", mode="night")).convert("L")
    day_mean = sum(day.getdata()) / (day.width * day.height)
    night_mean = sum(night.getdata()) / (night.width * night.height)
    assert night_mean < day_mean
