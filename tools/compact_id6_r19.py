"""Omit obsolete generated artwork, never dynamic gauges/vehicle assets."""
from pathlib import Path
from zkfw import ftu

def omissions(tree):
    tree=Path(tree);ui=tree/'ui'
    layouts='\n'.join(str(ftu.decode(p).data) for p in ui.glob('*.ftu'))
    binaries=b''.join(p.read_bytes() for folder in ('lib','bin') for p in (tree/folder).glob('*') if p.is_file())
    candidates=[*(ui/'id6').glob('*.png'),*(ui/'id6/psdz').glob('*.png'),*(ui/'HomePage').glob('*.png')]
    removed=[]
    for p in candidates:
        relative=p.relative_to(ui).as_posix()
        if relative not in layouts and p.name.encode() not in binaries:
            removed.append(p.relative_to(tree).as_posix())
    # Dynamic /id6/vehicles/bg-MODEL.png and gauges intentionally NOT considered.
    return set(removed)
