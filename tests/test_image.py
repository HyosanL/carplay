import hashlib
import json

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
