import hashlib
from pathlib import Path

import pytest
from PIL import Image

from mods import apply
from zkfw import image

REFS = Path(__file__).resolve().parent.parent / "references"
CAR = REFS / "car reference.jpg"


def _tree_hashes(root):
    return {p.relative_to(root).as_posix(): hashlib.sha256(p.read_bytes()).hexdigest()
            for p in root.rglob("*") if p.is_file() and p.name != ".zkfw-meta.json"}


@pytest.mark.slow
def test_car_swap_files_with_supplied_pngs(tmp_path):
    from PIL import Image

    src = tmp_path / "src.img"
    src.write_bytes((REFS / "User Configurated Version(UI).img").read_bytes())
    n = tmp_path / "n.png"
    Image.new("RGBA", (425, 620), (10, 20, 30, 255)).save(n)

    out = tmp_path / "swap.img"
    report = apply.car_swap_files(src, out, n_png=n)   # s auto-generated
    assert set(report["changed"]) == {
        "ui/HomePage/home_icon_carinfo_n.png",
        "ui/HomePage/home_icon_carinfo_s.png",
    }
    after = tmp_path / "after"
    image.unpack(out, after)
    assert Image.open(after / "ui/HomePage/home_icon_carinfo_n.png").size == (425, 620)


@pytest.mark.slow
def test_car_swap_changes_only_the_two_pngs(tmp_path):
    src = tmp_path / "src.img"
    src.write_bytes((REFS / "User Configurated Version(UI).img").read_bytes())

    before_dir = tmp_path / "before"
    image.unpack(src, before_dir)
    before = _tree_hashes(before_dir)

    out = tmp_path / "carswap.img"
    report = apply.car_swap(src, out, CAR)
    assert report["content_identical"] is True
    assert set(report["changed"]) == {
        "ui/HomePage/home_icon_carinfo_n.png",
        "ui/HomePage/home_icon_carinfo_s.png",
    }

    after_dir = tmp_path / "after"
    image.unpack(out, after_dir)
    after = _tree_hashes(after_dir)
    assert {k for k in after if after[k] != before.get(k)} == set(report["changed"])
    im = Image.open(after_dir / "ui/HomePage/home_icon_carinfo_n.png")
    assert im.size == (425, 620)
