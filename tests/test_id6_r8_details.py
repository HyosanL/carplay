import shutil
import pytest
from PIL import Image
from zkfw import ftu
from mods.id6_v4 import OTA_TREE,restore_bluetooth
from mods.id6_r8_details import apply,KINDS,connection_card
from mods.id6_theme import walk


@pytest.fixture(scope='module')
def themed(tmp_path_factory):
    root=tmp_path_factory.mktemp('r8');shutil.copytree(OTA_TREE/'ui',root/'ui')
    (root/'ui/id6').mkdir(exist_ok=True);restore_bluetooth(root)
    before={p.name:ftu.decode(p).data for p in (root/'ui').glob('*.ftu')}
    apply(root);return root,before


def test_all_bluetooth_behavior_geometry_and_states_unchanged(themed):
    root,before=themed
    def behavior(x):
        if isinstance(x,dict):return {k:behavior(v) for k,v in x.items() if k not in ('picTab','backgroundPic','iconPosition')}
        if isinstance(x,list):return [behavior(v) for v in x]
        return x
    names=[n for n in before if n.lower().startswith(('bt','calling'))]
    assert len(names)==32
    for name in names:
        assert behavior(before[name])==behavior(ftu.decode(root/'ui'/name).data),name


def test_service_images_differ_and_keep_titles(themed):
    root,_=themed;pixels=[]
    for stem in KINDS:
        actual=Image.open(root/'ui/HomePage'/f'{stem}_n.png').convert('RGBA')
        assert actual.size==(320,470)
        assert actual.tobytes()==connection_card(stem).tobytes()
        pixels.append(actual.tobytes())
    assert len(set(pixels))==5


def test_back_card_unmodified(themed):
    root,_=themed
    for state in ('n','s'):
        rel=f'ui/HomePage/home_icon_hicar_{state}.png'
        assert (root/rel).read_bytes()==(OTA_TREE/rel).read_bytes()


def test_settings_shift_only_parent_positions(themed):
    root,before=themed
    prior={n.get('caption'):n for n in walk(before['settings.ftu']) if n.get('caption')}
    after={n.get('caption'):n for n in walk(ftu.decode(root/'ui/settings.ftu').data) if n.get('caption')}
    assert after['Menu1Window']['position']['left']==60
    assert after['soundWnd']['position']['left']==prior['soundWnd']['position']['left']-100
    for cap in ('BrightnessSeekBar','VolumeSeekBar'):
        assert after[cap]==prior[cap]
