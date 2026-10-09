"""Validate the latest generated candidate, including widget parent/visibility paths."""
from pathlib import Path
import pytest
from zkfw import ftu
from mods.id6_theme import walk
from mods.id6_vehicle_catalog import MODELS

trees=[tree for r in range(21,29) for tree in Path('build').glob(f'id6-r{r}-*/candidate-tree')]
pytestmark=pytest.mark.skipif(not trees,reason='Local OEM candidate unavailable')

def test_vehicle_tiles_travel_with_native_slide_items():
    tree=max(trees,key=lambda p:p.parent.name)
    for path in (tree/'ui').glob('main*.ftu'):
        nodes=list(walk(ftu.decode(path).data))
        assert not any(n.get('id')==800040 for n in nodes)
        slide=next(n for n in nodes if n.get('id')==30001)
        if tree.parent.name.startswith(('id6-r26-','id6-r27-','id6-r28-')):assert not path.stem.endswith('-color')
        if path.stem.endswith('-color'):
            assert slide['items'][0]['picTab']=={'pic0':'/tmp/id6-color-n.png','pic1':'/tmp/id6-color-s.png'}
            continue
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
        is_color=(tree/'ui/id6/r24').is_dir()
        if (tree/'ui/id6/r25').is_dir() or tree.parent.name.startswith(('id6-r26-','id6-r27-','id6-r28-')):
            assert not any(n.get('id')==800023 or n.get('caption')=='ID6ColorChoose' for n in walk(data))
        entries=((800020,40,276),(800023,342,276),(800021,644,276),(800022,946,276)) if is_color else ((800020,40,276),(800021,342,276),(800022,644,578))
        for wid,x,w in entries:
            key=f'button__{wid}';b=system[key]
            assert b['visible'] and b['touchable']
            assert b['position']==dict(left=round(x*scale),top=round(410*scale),width=round(w*scale),height=round(65*scale))
            assert key not in data
            assert all(keys.index(key)<keys.index(k) for k in keys if k.startswith('window__'))
        assert system['textview__800031']['position']['top']==round(485*scale)

def test_color_palette_belongs_below_vehicle_list_and_is_visible():
    tree=max(trees,key=lambda p:p.parent.name)
    if tree.parent.name.startswith(('id6-r26-','id6-r27-','id6-r28-')):
        for path in (tree/'ui').glob('bg*.ftu'):
            nodes=list(walk(ftu.decode(path).data))
            assert not any(n.get('id') in (*range(800060,800070),800072,800073,800023) for n in nodes)
            if tree.parent.name.startswith(('id6-r27-','id6-r28-')):
                container=next(n for n in nodes if n.get('caption')=='BBgWindow')
                button=container['button__800080'];assert button['visible'] and button['touchable']
                scale=ftu.decode(path).data['position']['width']/1920
                assert button['text']=='저장 및 재부팅'
                assert button['position']['top']==round(565*scale)
        assert not list(tree.rglob('paint-*.mask'))
        assert b'id6-color' not in (tree/'lib/libid6native.so').read_bytes()
        return
    if not any((tree/f'ui/id6/r{r}').is_dir() for r in (24,25)):pytest.skip('Earlier build')
    for path in (tree/'ui').glob('bg*.ftu'):
        data=ftu.decode(path).data
        container=next(n for n in walk(data) if n.get('caption')=='BBgWindow')
        assert not any(n.get('id') in (800058,800059) for n in walk(data))
        panel=container['window__800072'];assert panel['visible'] is True
        models=next(n for n in walk(container) if n.get('caption')=='BgWindow')
        assert models['position']['top']+models['position']['height']<=panel['position']['top']
        for i in range(10):
            button=panel[f'button__{800060+i}'];pos=button['position']
            assert button['touchable']
            assert button['colorTab']['color0']==16777215
            assert pos['left']+pos['width']<=panel['position']['width']
            assert pos['top']+pos['height']<=panel['position']['height']
            assert all((tree/'ui'/p).is_file() for p in button['picTab'].values())
