from pathlib import Path

import pytest

REPO = Path(__file__).resolve().parent.parent
REFS = REPO / "references"


@pytest.fixture(scope="session")
def orig_img() -> bytes:
    return (REFS / "Original Version 260309.img").read_bytes()


@pytest.fixture(scope="session")
def ui_img() -> bytes:
    return (REFS / "User Configurated Version(UI).img").read_bytes()
