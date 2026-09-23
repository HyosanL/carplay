import pytest

from zkfw.cli import main


def test_cli_unpack(orig_img, tmp_path, capsys):
    src = tmp_path / "orig.img"
    src.write_bytes(orig_img)
    rc = main(["unpack", str(src), str(tmp_path / "out")])
    assert rc == 0
    assert (tmp_path / "out" / "etc" / "EasyUI.cfg").is_file()


def test_cli_verify(orig_img, tmp_path, capsys):
    src = tmp_path / "orig.img"
    src.write_bytes(orig_img)
    assert main(["verify", str(src)]) == 0
    assert "958" in capsys.readouterr().out


@pytest.mark.slow
def test_cli_pack(orig_img, tmp_path):
    src = tmp_path / "orig.img"
    src.write_bytes(orig_img)
    main(["unpack", str(src), str(tmp_path / "t")])
    assert main(["pack", str(tmp_path / "t"), str(tmp_path / "out.img")]) == 0
    assert (tmp_path / "out.img").stat().st_size % 4096 == 572 % 4096


def test_cli_ftu_decode_and_encode(ui_img, tmp_path):
    from zkfw import ftu, image
    src = tmp_path / "ui.img"
    src.write_bytes(ui_img)
    image.unpack(src, tmp_path / "t")
    orig = tmp_path / "t" / "ui" / "main.ftu"
    assert main(["ftu", "decode", str(orig), str(tmp_path / "m.json")]) == 0
    assert '"width": 1920' in (tmp_path / "m.json").read_text(encoding="utf-8")
    rc = main(["ftu", "encode", str(tmp_path / "m.json"), str(tmp_path / "m.ftu"),
               "--template", str(orig)])
    assert rc == 0
    assert ftu.decode(tmp_path / "m.ftu").data == ftu.decode(orig).data
