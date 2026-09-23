import hashlib

import pytest

from zkfw import container, squashfs_read as sr

pysq = pytest.importorskip("PySquashfsImage")


@pytest.fixture(scope="module")
def orig_payload(orig_img):
    hdr, payload = container.parse(orig_img)
    fixed = sr.reconstruct_superblock(
        payload, inode_count=hdr.inode_count, mod_time=hdr.mod_time,
        block_size=hdr.block_size,
    )
    return fixed


@pytest.fixture(scope="module")
def orig_sb(orig_payload):
    return sr.parse_superblock(orig_payload)


def test_superblock(orig_sb):
    assert orig_sb.inode_count == 983
    assert orig_sb.block_size == 131072
    assert orig_sb.comp_id == 4
    assert orig_sb.block_log == 17
    assert orig_sb.flags == 0xC0
    assert orig_sb.id_count == 1
    assert orig_sb.version == (4, 0)


def test_tree_shape(orig_payload, orig_sb):
    entries = sr.read_image(orig_payload, orig_sb)
    dirs = [e for e in entries if e.is_dir]
    files = [e for e in entries if not e.is_dir]
    assert len(dirs) == 24  # root inode is not listed
    assert len(files) == 958
    assert all(e.uid == 1000 and e.gid == 1000 for e in entries)
    by_path = {e.path: e for e in entries}
    assert by_path["/lib/libzkgui.so"].size == 3221732
    assert "/ui/HomePage/home_icon_carinfo_n.png" in by_path


def test_file_contents_match_independent_reader(orig_payload, orig_sb, tmp_path):
    entries = sr.read_image(orig_payload, orig_sb)
    mine = {
        e.path: hashlib.sha256(sr.read_file(orig_payload, orig_sb, e)).hexdigest()
        for e in entries if not e.is_dir
    }
    p = tmp_path / "recon.sqfs"
    p.write_bytes(orig_payload)
    img = pysq.SquashFsImage.from_file(str(p))
    ref = {
        f.path: hashlib.sha256(b"".join(f.iter_bytes())).hexdigest()
        for f in img if f.is_file
    }
    img.close()
    assert mine == ref


def test_third_image_parses(old_update_img):
    """A third independent ZKSWEV image validates the format understanding."""
    hdr, payload = container.parse(old_update_img)
    assert hdr.header_len == 0x23C
    fixed = sr.reconstruct_superblock(
        payload, inode_count=hdr.inode_count, mod_time=hdr.mod_time,
        block_size=hdr.block_size)
    sb = sr.parse_superblock(fixed)
    assert sb.comp_id == 4 and sb.block_log == 17 and sb.flags == 0xC0
    entries = sr.read_image(fixed, sb)
    dirs = sum(e.is_dir for e in entries)
    files = sum(not e.is_dir for e in entries)
    assert dirs + files + 1 == sb.inode_count  # +1 implicit root
    lib = next(e for e in entries if e.path == "/lib/libzkgui.so")
    assert sr.read_file(fixed, sb, lib)[:4] == b"\x7fELF"


def test_ui_image_reads(ui_img, tmp_path):
    hdr, payload = container.parse(ui_img)
    fixed = sr.reconstruct_superblock(
        payload, inode_count=hdr.inode_count, mod_time=hdr.mod_time,
        block_size=hdr.block_size,
    )
    sb = sr.parse_superblock(fixed)
    entries = sr.read_image(fixed, sb)
    assert len([e for e in entries if not e.is_dir]) == 958
    car = next(e for e in entries if e.path == "/ui/HomePage/home_icon_carinfo_s.png")
    blob = sr.read_file(fixed, sb, car)
    assert blob[:8] == b"\x89PNG\r\n\x1a\n"
