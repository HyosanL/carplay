from pathlib import Path

from PIL import Image

from sim import menu, render
from zkfw import image

REFS = Path(__file__).resolve().parent.parent / "references"


def _tree(tmp):
    d = tmp / "tree"
    image.unpack(REFS / "User Configurated Version(UI).img", d)
    return d


def test_render_produces_1920x720_png(tmp_path):
    out = render.render(_tree(tmp_path), tmp_path / "home.png", page="1", selected=0)
    im = Image.open(out)
    assert im.size == (1920, 720)
    assert max(im.convert("L").getdata()) > 180  # not a blank frame


def test_page1_matches_the_configured_menu(tmp_path):
    labels = [lbl for lbl, _art, _sub in menu.PAGE1]
    assert labels == ["My BMW", "Navigation", "Connected Drive", "Dash Board"]
    out = render.render(_tree(tmp_path), tmp_path / "p1.png", page="1")
    assert Image.open(out).size == (1920, 720)


def test_night_is_darker_than_day(tmp_path):
    tree = _tree(tmp_path)
    day = Image.open(render.render(tree, tmp_path / "d.png", mode="day")).convert("L")
    night = Image.open(render.render(tree, tmp_path / "n.png", mode="night")).convert("L")
    assert sum(night.getdata()) < sum(day.getdata())
