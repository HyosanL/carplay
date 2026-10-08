import copy
import json
from pathlib import Path

import pytest
from mods.id6_psdz_port import semantics
from mods.id6_theme import walk
from zkfw import ftu

OLD=Path('build/id6-r16-review-final-tree')
NEW=Path('build/id6-r18-three-tree')


@pytest.mark.skipif(not NEW.exists(),reason='Local OEM candidate not bundled')
def test_three_column_candidate_keeps_all_routes_and_non_home_functional_fields():
    for p in (OLD/'ui').glob('*.ftu'):
        a=semantics(ftu.decode(p).data)
        b=semantics(ftu.decode(NEW/'ui'/p.name).data)
        if p.stem.startswith('main'):
            by_id={n['id']:n for n in walk(a) if 'id' in n}
            for n in walk(b):
                if n.get('id')==30001:
                    assert n['cols']==3
                    assert len(n['items'])==8
                    for key in ('cols','position','iconSize'):n[key]=copy.deepcopy(by_id[n['id']][key])
                elif n.get('id')==94001:
                    old=by_id[94001]
                    n['position']=copy.deepcopy(old['position'])
                    for x,y in zip(n['radiobuttons'],old['radiobuttons'],strict=True):
                        x['position']=copy.deepcopy(y['position'])
                elif n.get('caption')=='hoverWindow':
                    n['position']=copy.deepcopy(by_id[n['id']]['position'])
        assert a==b,p.name
    for p in (OLD/'lib').glob('*'):
        if p.is_file() and p.name!='libzkgui.so':assert p.read_bytes()==(NEW/'lib'/p.name).read_bytes()


@pytest.mark.skipif(not NEW.exists(),reason='Local OEM candidate not bundled')
def test_three_pages_and_provenance_manifest():
    out=Path('build/id6-r18-three')
    m=json.loads((out/'manifest.json').read_text(encoding='utf-8'))
    assert m['main_layout'].startswith('3+3+2')
    assert len(m['resources']['layouts'])==134
    assert (out/'02b-home-page3.png').is_file()
    assert {x['file'] for x in m['resources']['generated_art']}=={'android-auto.png','airplay.png'}
    assert not m['device_tested']
