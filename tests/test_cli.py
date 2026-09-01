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
