import shutil
import json
import pytest
from PIL import Image
from zkfw import ftu
from mods.build_ota_tree import OTA_TREE
from mods.id6_theme import walk
from mods.id6_r15_home import apply,COLS,WIDTH,PITCH,POSITION
from mods.id6_v4 import LABELS


def test_four_cards_and_lossless_resources_preserve_routes(tmp_path):
    shutil.copytree(OTA_TREE/'ui',tmp_path/'ui')
    before=ftu.decode(tmp_path/'ui/main.ftu').data
    apply(tmp_path)
    after=ftu.decode(tmp_path/'ui/main.ftu').data
    a={n['id']:n for n in walk(before) if 'id' in n}
    b={n['id']:n for n in walk(after) if 'id' in n}
    assert a.keys()==b.keys()
    for wid in (30001,30002,30003,30004):
        assert b[wid]['cols']==COLS==4
        assert b[wid]['position']==POSITION
        assert b[wid]['iconSize']==dict(width=WIDTH,height=470)
        for old,new in zip(a[wid]['items'],b[wid]['items'],strict=True):
            assert {k:v for k,v in old.items() if k!='text'}=={k:v for k,v in new.items() if k!='text'}
    for i,n in enumerate(b[94001]['radiobuttons']):
        assert n['position']['left']==28+(i%4)*PITCH
        assert n['position']['left']+WIDTH<=POSITION['width']
    for stem in LABELS:
        for state in ('n','s'):
            im=Image.open(tmp_path/'ui/HomePage'/f'{stem}_{state}.png')
            assert im.size==(400,470)
            assert im.mode=='RGBA'  # No 256-color palette or lossy quantization.


def test_ui_candidate_cannot_be_staged_for_installation(tmp_path):
    from tools.stage_id6_v5 import stage
    preview=tmp_path/'preview';preview.mkdir()
    (preview/'manifest.json').write_text(json.dumps(dict(
        release_blockers=['wake reboots device'],tree_sha256={})))
    dest=tmp_path/'stage'
    with pytest.raises(ValueError,match='cannot be staged'):
        stage(tmp_path/'tree',preview,dest)
    assert not dest.exists()
