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


def test_uses_fragments_like_the_vendor(tmp_path):
    # many small files + a file with a sub-block tail -> fragments must be produced
    dirs = {"/d"}
    files = {f"/d/f{i}.txt": (b"payload-%d\n" % i) * 20 for i in range(50)}
    files["/d/withtail.bin"] = b"Q" * (131072 + 4321)
    image_bytes = sw.build_squashfs(dirs, files, mod_time=1)
    sb = sr.parse_superblock(image_bytes)
    assert sb.frag_count > 0
    assert sb.flags == 0xC0
    entries = {e.path: e for e in sr.read_image(image_bytes, sb)}
    for p, c in files.items():
        assert sr.read_file(image_bytes, sb, entries[p]) == c


@pytest.mark.slow
def test_orig_repack_matches_vendor_structure(orig_img, tmp_path):
    hdr, payload = container.parse(orig_img)
    fixed = sr.reconstruct_superblock(
        payload, inode_count=hdr.inode_count, mod_time=hdr.mod_time,
        block_size=hdr.block_size)
    vsb = sr.parse_superblock(fixed)
    entries = sr.read_image(fixed, vsb)
    dirs = {e.path for e in entries if e.is_dir}
    files = {e.path: sr.read_file(fixed, vsb, e) for e in entries if not e.is_dir}

    built = sw.build_squashfs(dirs, files, mod_time=hdr.mod_time)
    bsb = sr.parse_superblock(built)
    assert bsb.flags == vsb.flags == 0xC0
    assert bsb.comp_id == 4 and bsb.block_log == 17 and bsb.version == (4, 0)
    assert bsb.frag_count > 0                          # vendor fragments -> we fragment
    assert bsb.inode_table < bsb.dir_table < bsb.frag_table < bsb.export_table < bsb.id_table
    # with dedup + fragments the repack lands close to the vendor's own payload_len
    # (19_329_024) and always well under the known-good UI size.
    assert len(built) < 21_307_392


def test_deduplicates_identical_files():
    shared = b"A" * 250_000  # > frag block but a partial second block -> block+tail
    files = {"/a.bin": shared, "/b.bin": shared, "/c.bin": shared, "/uniq.bin": b"B" * 250_000}
    built = sw.build_squashfs(set(), files, mod_time=1)
    # 3 copies of `shared` + 1 unique ~= 2 distinct payloads, not 4
    two = sw.build_squashfs(set(), {"/x.bin": shared, "/uniq.bin": b"B" * 250_000}, mod_time=1)
    assert abs(len(built) - len(two)) < 4096  # only inode/dir overhead differs
    bsb = sr.parse_superblock(built)
    got = {e.path: sr.read_file(built, bsb, e) for e in sr.read_image(built, bsb) if not e.is_dir}
    assert got == files
