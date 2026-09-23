"""Restore ignored inputs from tracked firmware and artwork on a fresh clone.

Run from the repository root: python -m tools.bootstrap_workspace
Existing directories are kept (including any local edits); use a clean clone if
they are partial/corrupt. No network, flashing, deletion or VM setup is performed.
"""
from pathlib import Path
import shutil
from zkfw.image import unpack

ROOT = Path(__file__).resolve().parent.parent
INPUTS = (
    ('references/Original Version 260309.img', 'references/ext_orig'),
    ('references/User Configurated Version(UI).img', 'references/ext_ui'),
    ('references/firmwares/update2607latestOTA.img', 'build/base_ota'),
)


def prepare(root=ROOT):
    root = Path(root)
    for source, target in INPUTS:
        src, dst = root/source, root/target
        if not src.is_file(): raise FileNotFoundError(src)
        if dst.exists():
            if not (dst/'lib/libzkgui.so').is_file():
                raise RuntimeError(f'Incomplete existing tree, inspect manually: {dst}')
            print(f'KEEP {target}')
        else:
            print(f'UNPACK {source} -> {target}', flush=True)
            unpack(src, dst)
    tiles = root/'build/tree/ui/HomePage'
    tiles.mkdir(parents=True, exist_ok=True)
    for name in ('home_icon_carinfo_n.png','home_icon_carinfo_s.png'):
        src, dst = root/'assets/legacy-car-info'/name, tiles/name
        if not src.is_file(): raise FileNotFoundError(src)
        if dst.exists(): print(f'KEEP {dst.relative_to(root)}')
        else: shutil.copyfile(src, dst)
    print('WORKSPACE_READY: original/community/OTA inputs and legacy tiles restored')


if __name__ == '__main__': prepare()
