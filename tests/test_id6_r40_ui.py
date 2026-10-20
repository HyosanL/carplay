import hashlib
from pathlib import Path
import shutil
from PIL import Image,ImageChops
import pytest
from mods.id6_r40_ui import back_cards


@pytest.fixture
def cards(tmp_path):
    base=Path('build/id6-r39-20261020-202157-11d53e/pack-tree/ui/HomePage')
    if not base.exists():pytest.skip('Retained r39 source pack required')
    dest=tmp_path/'ui/HomePage';dest.mkdir(parents=True)
    for state in ('n','s'):shutil.copyfile(base/f'home_icon_hicar_{state}.png',dest/f'home_icon_hicar_{state}.png')
    return tmp_path,base


def test_original_community_metal_no_generated_or_recolored_art(cards):
    tree,_=cards;r=back_cards(tree)
    assert r['sha256']=='ac2513cc435d44a3e93c984cc5e24b939403ba548555c5cc1394f100cbd1f599'
    assert not r['generated'] and not r['recolored'] and not r['enlarged']
    assert r['viewport']==[259,255]


@pytest.mark.parametrize('state',('n','s'))
def test_card_header_text_and_geometry_preserved(cards,state):
    tree,base=cards;back_cards(tree)
    before=Image.open(base/f'home_icon_hicar_{state}.png').convert('RGBA')
    after=Image.open(tree/f'ui/HomePage/home_icon_hicar_{state}.png').convert('RGBA')
    assert after.size==before.size==(420,470)
    assert not ImageChops.difference(before.crop((0,0,420,174)),after.crop((0,0,420,174))).getbbox()
    assert after.crop((12,174,408,459)).tobytes()!=before.crop((12,174,408,459)).tobytes()


def test_only_existing_two_back_images_change(cards):
    tree,_=cards;back_cards(tree)
    assert sorted(p.name for p in tree.rglob('*') if p.is_file())==['home_icon_hicar_n.png','home_icon_hicar_s.png']
