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
def test_repack_seals_prefix_with_fresh_md5(orig_img, tmp_path):
    """The 16-byte prefix must be a fresh MD5 over *our* payload, not the vendor's
    stale bytes — the device recomputes it and rejects a mismatch with
    'upgrade package format error'."""
    from zkfw import container

    src = tmp_path / "orig.img"
    src.write_bytes(orig_img)
    tree = tmp_path / "tree"
    image.unpack(src, tree)
    out = tmp_path / "out.img"
    image.pack(tree, out, mod_time=1772618559)
    data = out.read_bytes()

    assert data[0x23C:0x23C + 4] != b"hsqs"           # sealed, not a raw superblock
    assert data[0x23C:0x23C + 16] != orig_img[0x23C:0x23C + 16]  # not the stale seal
    # container.parse re-runs the exact CRC + MD5 check the device does:
    hdr, payload = container.parse(data)              # raises if the seal is wrong
    assert container.prefix_matches(
        payload, inode_count=hdr.inode_count, mod_time=hdr.mod_time,
        block_size=hdr.block_size)


@pytest.mark.slow
def test_vendor_images_pass_the_device_seal_check(orig_img, ui_img):
    """Sanity: the real images the device already accepts satisfy container.parse's
    CRC + MD5 gate."""
    from zkfw import container

    for img in (orig_img, ui_img):
        container.parse(img)  # must not raise


@pytest.mark.slow
def test_wrap_sqfs_seals_and_reparses(orig_img, tmp_path):
    """`zkfw wrap` takes an external .sqfs (here: our own writer's output stands in
    for mksquashfs) and produces a .img that passes the device seal check."""
    from zkfw import container, squashfs_write as sw

    dirs, files, _ = image._read_tree_bytes(orig_img)

    sqfs = tmp_path / "ext.sqfs"
    sqfs.write_bytes(sw.build_squashfs(dirs, files, mod_time=1772618559))

    out = tmp_path / "wrapped.img"
    report = image.wrap_sqfs(sqfs, out, mod_time=1772618559)
    assert report["files"] == 958
    hdr, _ = container.parse(out.read_bytes())        # raises on a bad seal
    assert hdr.block_size == 131072


def test_wrap_sqfs_rejects_wrong_block_size(tmp_path):
    import struct

    from zkfw.errors import ZkfwError

    bad = bytearray(4096)
    bad[0:16] = struct.pack("<IIII", 0x73717368, 1, 0, 4096)  # 4K block size
    p = tmp_path / "bad.sqfs"
    p.write_bytes(bytes(bad))
    with pytest.raises(ZkfwError):
        image.wrap_sqfs(p, tmp_path / "x.img")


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
