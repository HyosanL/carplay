import json

import pytest

from zkfw import container, ftu, squashfs_read as sr


@pytest.fixture(scope="module")
def ui_tree(ui_img):
    hdr, payload = container.parse(ui_img)
    fixed = sr.reconstruct_superblock(
        payload, inode_count=hdr.inode_count, mod_time=hdr.mod_time,
        block_size=hdr.block_size)
    sb = sr.parse_superblock(fixed)
    return {e.path: sr.read_file(fixed, sb, e)
            for e in sr.read_image(fixed, sb) if not e.is_dir}


def test_decode_main_ftu(ui_tree):
    f = ftu.decode(ui_tree["/ui/main.ftu"])
    assert f.data["resolution"] == {"height": 720, "width": 1920}
    assert f.trailer == bytes.fromhex("55aa5a4b5357")


def test_decode_every_ftu_in_image(ui_tree):
    ftus = [p for p in ui_tree if p.endswith(".ftu")]
    assert len(ftus) == 117
    for p in ftus:
        f = ftu.decode(ui_tree[p])
        assert isinstance(f.data, dict)


def test_decode_finds_bmw_windows(ui_tree):
    blob = json.dumps(ftu.decode(ui_tree["/ui/main.ftu"]).data)
    assert "bwmWindow" in blob
    assert "home_icon_carinfo_n.png" in blob


def test_encode_roundtrip_is_byte_identical_for_all_117(ui_tree):
    total = byte_identical = 0
    for p, raw in ui_tree.items():
        if not p.endswith(".ftu"):
            continue
        total += 1
        re_encoded = ftu.encode(ftu.decode(raw))
        assert ftu.decode(re_encoded).data == ftu.decode(raw).data  # semantic
        if re_encoded == raw:
            byte_identical += 1
    assert total == 117
    assert byte_identical == 117  # Python zlib level 6 == the vendor's compressor


def test_encode_json_serialisation_is_compact():
    assert ftu.json_dumps_ftu({"a": 1, "b": [1, 2]}) == '{"a":1,"b":[1,2]}'
