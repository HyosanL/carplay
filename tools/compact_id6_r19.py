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
    # r20 uses card-MODEL pictures; full Hero duplicates are source/selector cache only.
    # Guard on compiled marker so historical r19 dynamic backgrounds stay protected.
    if any(marker in binaries for marker in (b'ID6-R20-VEHICLES-1',b'ID6-R21-CARD-LAYOUT-1',b'ID6-R22-INTERNAL-VEHICLE-1',b'ID6-R23-RUNTIME-COLOR-1',b'ID6-R24-MODEL-COLOR-1',b'ID6-R25-MODEL-COLOR-1',b'ID6-R26-OEM-ONLY-1',b'ID6-R27-SAVE-REBOOT-1')):
        from mods.id6_vehicle_catalog import MODELS
        for model in MODELS:
            for name in (model+'.png','bg-'+model+'.png'):
                p=ui/'id6/vehicles'/name
                if p.is_file() and p.relative_to(ui).as_posix() not in layouts:
                    removed.append(p.relative_to(tree).as_posix())
    if any(marker in binaries for marker in (b'ID6-R21-CARD-LAYOUT-1',b'ID6-R22-INTERNAL-VEHICLE-1',b'ID6-R23-RUNTIME-COLOR-1',b'ID6-R24-MODEL-COLOR-1',b'ID6-R25-MODEL-COLOR-1',b'ID6-R26-OEM-ONLY-1',b'ID6-R27-SAVE-REBOOT-1')):
        for p in (ui/'id6/r19').glob('*.png'):
            if p.name.startswith(('model-','home-home_icon_carinfo_')) and p.relative_to(ui).as_posix() not in layouts and p.name.encode() not in binaries:
                removed.append(p.relative_to(tree).as_posix())
    return set(removed)
