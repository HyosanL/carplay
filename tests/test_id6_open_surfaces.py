import copy
import shutil
from pathlib import Path
import pytest
from zkfw import ftu
from mods.id6_open_surfaces import apply,PAGES,MODALS
from mods.id6_theme import walk


def without_surface(x):
    if isinstance(x,dict):return {k:without_surface(v) for k,v in x.items() if k not in ('backgroundPic','backgroundColor')}
    if isinstance(x,list):return [without_surface(v) for v in x]
    return x


def test_open_surfaces_change_only_backgrounds(tmp_path):
    source=Path('build/id6-v5-r9-verified-tree/ui')
    if not source.exists():pytest.skip('comparison tree unavailable')
    shutil.copytree(source,tmp_path/'ui')
    before={p.name:ftu.decode(p).data for p in (tmp_path/'ui').glob('*.ftu')}
    changes=apply(tmp_path);assert changes
    for name,old in before.items():
        new=ftu.decode(tmp_path/'ui'/name).data
        assert without_surface(old)==without_surface(new),name
        if name.split('_')[0].removesuffix('.ftu') not in PAGES:continue
        for n in walk(new):
            cap=n.get('caption','')
            if 110000<=n.get('id',0)<120000 and cap!='headWindow' and cap not in MODALS:
                assert not n.get('backgroundPic'),(name,cap)
                assert n.get('backgroundColor')==-1
            if cap in MODALS:assert n.get('backgroundPic','').startswith('id6/open-modal-')
