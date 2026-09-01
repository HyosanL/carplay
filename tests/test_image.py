import hashlib
import json

import pytest

from zkfw import image


def _hash_tree(root):
    return {
        str(p.relative_to(root)).replace("\\", "/"): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in root.rglob("*") if p.is_file() and p.name != ".zkfw-meta.json"
    }


def test_unpack_orig(orig_img, tmp_path):
    src = tmp_path / "orig.img"
    src.write_bytes(orig_img)
    out = tmp_path / "tree"
    image.unpack(src, out)
    files = [p for p in out.rglob("*") if p.is_file() and p.name != ".zkfw-meta.json"]
    assert len(files) == 958
    assert (out / "lib" / "libzkgui.so").stat().st_size == 3221732
    meta = json.loads((out / ".zkfw-meta.json").read_text())
    assert meta["inode_count"] == 983
    assert meta["block_size"] == 131072


@pytest.mark.slow
def test_pack_roundtrip_preserves_every_file(orig_img, tmp_path):
    src = tmp_path / "orig.img"
    src.write_bytes(orig_img)
    tree = tmp_path / "tree"
    image.unpack(src, tree)
    before = _hash_tree(tree)

    repacked = tmp_path / "repacked.img"
    image.pack(tree, repacked)

    tree2 = tmp_path / "tree2"
    image.unpack(repacked, tree2)
    assert _hash_tree(tree2) == before


def test_verify_orig(orig_img, tmp_path):
    src = tmp_path / "orig.img"
    src.write_bytes(orig_img)
    report = image.verify(src)
    assert report["files"] == 958
    assert report["content_identical"] is True


@pytest.mark.slow
def test_verify_ui(ui_img, tmp_path):
    src = tmp_path / "ui.img"
    src.write_bytes(ui_img)
    assert image.verify(src)["files"] == 958


@pytest.mark.slow
def test_repack_replicates_blanked_superblock_prefix(orig_img, tmp_path):
    src = tmp_path / "orig.img"
    src.write_bytes(orig_img)
    tree = tmp_path / "tree"
    image.unpack(src, tree)
    out = tmp_path / "out.img"
    image.pack(tree, out, mod_time=1772618559)
    data = out.read_bytes()
    # payload starts at 0x23C; its first 16 bytes must match the vendor's blanked bytes,
    # NOT a valid "hsqs" magic.
    assert data[0x23C:0x23C + 16] == orig_img[0x23C:0x23C + 16]
    assert data[0x23C:0x23C + 4] != b"hsqs"


@pytest.mark.slow
def test_pack_detects_swapped_png(orig_img, tmp_path):
    src = tmp_path / "orig.img"
    src.write_bytes(orig_img)
    tree = tmp_path / "tree"
    image.unpack(src, tree)
    before = _hash_tree(tree)
    (tree / "ui" / "HomePage" / "home_icon_carinfo_n.png").write_bytes(
        b"\x89PNG\r\n\x1a\n" + b"x" * 5000)
    out = tmp_path / "modded.img"
    image.pack(tree, out)          # must succeed
    tree3 = tmp_path / "tree3"
    image.unpack(out, tree3)
    changed = [k for k, v in _hash_tree(tree3).items() if v != before.get(k)]
    assert changed == ["ui/HomePage/home_icon_carinfo_n.png"]
