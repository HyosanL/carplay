import os
from pathlib import Path

import pytest

# Keep the test suite fast: xz preset only affects output size, not correctness or
# structure (props byte / dict size are fixed by dict_size=131072). Set before any
# zkfw import so the module-level filter picks it up.
os.environ.setdefault("ZKFW_XZ_PRESET", "1")

REPO = Path(__file__).resolve().parent.parent
REFS = REPO / "references"


@pytest.fixture(scope="session")
def orig_img() -> bytes:
    return (REFS / "Original Version 260309.img").read_bytes()


@pytest.fixture(scope="session")
def ui_img() -> bytes:
    return (REFS / "User Configurated Version(UI).img").read_bytes()


@pytest.fixture(scope="session")
def old_update_img() -> bytes:
    """Third real ZKSWEV image (2024-11-07), bundled inside the old-version FW zip."""
    import zipfile

    zp = REFS / "old version 20241107BM113.zip"
    if not zp.exists():
        pytest.skip("old-version FW zip not present")
    with zipfile.ZipFile(zp) as z:
        return z.read("20241107BM113/update.img")
