import shutil
from pathlib import Path
import pytest
from PIL import Image
from zkfw import ftu
from mods.build_ota_tree import OTA_TREE
from mods.id6_approved import semantic, theme
from mods.id6_v4 import home_layout, restore_bluetooth
from mods.id6_v5_theme import apply, card, KINDS
from mods.id6_theme import walk


@pytest.fixture(scope='module')
def themed(tmp_path_factory):
    root=tmp_path_factory.mktemp('id6-v5-theme')
    shutil.copytree(OTA_TREE/'ui',root/'ui')
    theme(root);home_layout(root)
    before={p.name:ftu.decode(p).data for p in (root/'ui').glob('*.ftu')}
    apply(root)
    return root,before


def test_native_widget_semantics_unchanged(themed):
    root,before=themed
    for name,doc in before.items():
        assert semantic(doc)==semantic(ftu.decode(root/'ui'/name).data),name


def test_no_power_decoration(themed):
    root,_=themed
    doc=ftu.decode(root/'ui/main.ftu').data
    bg=next(n for n in walk(doc) if n.get('caption')=='HomeBgWindow')
    assert bg['backgroundPic']=='/id6/background.png'
    assert (root/'ui/id6/background.png').read_bytes()==(root/'ui/id6/home-power.png').read_bytes()


def test_all_card_assets_are_new_native_reconstruction(themed):
    root,_=themed
    for stem in KINDS:
        for s in ('n','s'):
            im=Image.open(root/'ui/HomePage'/f'{stem}_{s}.png').convert('RGBA')
            assert im.tobytes()==card(stem,s=='s').tobytes()
    source=Path('mods/id6_v5_theme.py').read_text(encoding='utf-8')
    assert 'oem-inspired-atlas.png' not in source
    assert 'BMW 1시리즈' not in source


def test_bluetooth_is_restorable_after_new_theme(themed):
    root,before=themed
    from test_id6_v4 import denamespace
    for name in restore_bluetooth(root):
        assert denamespace(ftu.decode(root/'ui'/name).data)==ftu.decode(OTA_TREE/'ui'/name).data


def test_slider_ranges_and_thumb_remain_safe(themed):
    root,before=themed
    for page in ('settings.ftu','eq.ftu'):
        old={n.get('caption'):n for n in walk(before[page]) if 'thumb' in n}
        for n in walk(ftu.decode(root/'ui'/page).data):
            if 'thumb' not in n:continue
            assert n['thumb']['size']==old[n['caption']]['thumb']['size']
            assert isinstance(n['progressPic'],str)
            assert (root/'ui'/n['progressPic']).is_file()
