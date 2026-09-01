from zkfw.cli import main


def test_cli_unpack(orig_img, tmp_path, capsys):
    src = tmp_path / "orig.img"
    src.write_bytes(orig_img)
    rc = main(["unpack", str(src), str(tmp_path / "out")])
    assert rc == 0
    assert (tmp_path / "out" / "etc" / "EasyUI.cfg").is_file()
