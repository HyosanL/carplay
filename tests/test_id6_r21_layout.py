"""Validate the latest generated candidate, including widget parent/visibility paths."""
from pathlib import Path
import pytest
from zkfw import ftu
from mods.id6_theme import walk
from mods.id6_vehicle_catalog import MODELS

trees=[*Path('build').glob('id6-r21-*/candidate-tree'),*Path('build').glob('id6-r22-*/candidate-tree')]
pytestmark=pytest.mark.skipif(not trees,reason='Local OEM candidate unavailable')

def test_vehicle_tiles_travel_with_native_slide_items():
    tree=max(trees,key=lambda p:p.parent.name)
    for path in (tree/'ui').glob('main*.ftu'):
        nodes=list(walk(ftu.decode(path).data))
        assert not any(n.get('id')==800040 for n in nodes)
        slide=next(n for n in nodes if n.get('id')==30001)
        model=path.stem.split('-')[-1] if '-' in path.stem else 'F20'
        assert model in MODELS
        assert slide['items'][0]['picTab']=={'pic0':f'id6/vehicles/tile-{model}-n.jpg','pic1':f'id6/vehicles/tile-{model}-s.jpg'}
        assert all((tree/'ui'/rel).is_file() for rel in slide['items'][0]['picTab'].values())

def test_settings_buttons_belong_to_system_controls_and_precede_modals():
    tree=max(trees,key=lambda p:p.parent.name)
    for path in (tree/'ui').glob('settings*.ftu'):
        data=ftu.decode(path).data;scale=data['position']['width']/1920
        system=next(n for n in walk(data) if n.get('caption')=='CameraWnd')
        keys=list(system)
        for wid,x,w in ((800020,40,276),(800021,342,276),(800022,644,578)):
            key=f'button__{wid}';b=system[key]
            assert b['visible'] and b['touchable']
            assert b['position']==dict(left=round(x*scale),top=round(410*scale),width=round(w*scale),height=round(65*scale))
            assert key not in data
            assert all(keys.index(key)<keys.index(k) for k in keys if k.startswith('window__'))
        assert system['textview__800031']['position']['top']==round(485*scale)
