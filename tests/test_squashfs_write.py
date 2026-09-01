import hashlib

import pytest

from zkfw import container, squashfs_read as sr, squashfs_write as sw

pysq = pytest.importorskip("PySquashfsImage")


def _reextract(image_bytes, tmp_path):
    p = tmp_path / "built.sqfs"
    p.write_bytes(image_bytes)
    img = pysq.SquashFsImage.from_file(str(p))
    files = {f.path: hashlib.sha256(b"".join(f.iter_bytes())).hexdigest()
             for f in img if f.is_file}
    dirs = {(f.path or "/") for f in img if f.is_dir}
    img.close()
    return dirs, files


def test_small_tree_roundtrip(tmp_path):
    dirs = {"/a", "/a/b"}
    files = {"/a/hello.txt": b"hello\n", "/a/b/big.bin": b"Z" * 300000, "/empty": b""}
    image_bytes = sw.build_squashfs(dirs, files, mod_time=1_700_000_000)
    assert len(image_bytes) % 4096 == 0
    gdirs, gfiles = _reextract(image_bytes, tmp_path)
    assert {"/a", "/a/b"} <= gdirs
    assert gfiles == {p: hashlib.sha256(c).hexdigest() for p, c in files.items()}


def test_full_orig_roundtrip(orig_img, tmp_path):
    hdr, payload = container.parse(orig_img)
    fixed = sr.reconstruct_superblock(
        payload, inode_count=hdr.inode_count, mod_time=hdr.mod_time,
        block_size=hdr.block_size)
    sb = sr.parse_superblock(fixed)
    entries = sr.read_image(fixed, sb)
    dirs = {e.path for e in entries if e.is_dir}
    files = {e.path: sr.read_file(fixed, sb, e) for e in entries if not e.is_dir}

    image_bytes = sw.build_squashfs(dirs, files, mod_time=hdr.mod_time)

    gdirs, gfiles = _reextract(image_bytes, tmp_path)
    assert gdirs >= dirs
    want = {p: hashlib.sha256(c).hexdigest() for p, c in files.items()}
    assert gfiles == want


def test_writer_output_reads_with_our_reader(tmp_path):
    dirs = {"/x"}
    files = {"/x/a.bin": b"A" * 200000, "/x/b.txt": b"hello world"}
    image_bytes = sw.build_squashfs(dirs, files, mod_time=123)
    sb = sr.parse_superblock(image_bytes)
    entries = {e.path: e for e in sr.read_image(image_bytes, sb)}
    assert sr.read_file(image_bytes, sb, entries["/x/a.bin"]) == files["/x/a.bin"]
    assert sr.read_file(image_bytes, sb, entries["/x/b.txt"]) == files["/x/b.txt"]
