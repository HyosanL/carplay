"""Build detail-polished ID6 and bounded diagnostics from the pristine OTA."""
import argparse
import hashlib
import json
from pathlib import Path
from mods.build_ota_tree import build_tree, OTA_TREE, OTA_IMG
from mods.id6_approved import theme
from mods.id6_details import apply
from mods.patch_screenoff import build as patch
from mods.diagnostics_v3 import commands
from mods.canbus_diagnostics import enable_rx_log
from sim.id6_approved_render import export
from sim.id6_render import native


def build(dest,out):
    if dest.exists() or out.exists(): raise FileExistsError('Use new output paths')
    build_tree(dest,diag=True,community=True)
    data=patch((OTA_TREE/'lib/libzkgui.so').read_bytes(),diag=True,menu=True,diagnostic_commands=commands()).data
    (dest/'lib/libzkgui.so').write_bytes(enable_rx_log(data))
    theme(dest);apply(dest);export(dest,out)
    for stem,panel in [('21-bluetooth-settings','btSettingWindow'),('22-bluetooth-dial','DialWindow'),('23-bluetooth-contacts','BtContactWindow'),('24-bluetooth-calls','BtRecardWindow')]:
        native(dest,'btsetting',panel).save(out/(stem+'.png'))
    native(dest,'btMusic','BtMusicWindow').save(out/'25-bluetooth-audio.png')
    manifest={'revision':'ID6-v3','base_app_version':'T113-01-02-20260910-01',
              'base_sha256':hashlib.sha256(OTA_IMG.read_bytes()).hexdigest(),
              'CAN_version_bypass':False,'ambient_fix':False,'device_tested':False,
              'tree_sha256':{p.relative_to(dest).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in sorted(dest.rglob('*')) if p.is_file()}}
    (out/'manifest.json').write_text(json.dumps(manifest,indent=2),encoding='utf-8')
    print(f'ID6 v3: {len(manifest["tree_sha256"])} files')


if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('dest',type=Path);ap.add_argument('out',type=Path)
    a=ap.parse_args();build(a.dest,a.out)
