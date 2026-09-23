import shutil

import pytest
from PIL import Image

from mods.build_ota_tree import OTA_TREE, merged_main_ftu
from mods.id6_approved import ASSETS, CARDS, MAIN_POS, SIZE, build, card, semantic, theme
from mods.id6_theme import walk
from zkfw import ftu


@pytest.fixture(scope='module')
def skin(tmp_path_factory):
    dest=tmp_path_factory.mktemp('approved-id6')
    shutil.copytree(OTA_TREE/'ui',dest/'ui')
    (dest/'ui/main.ftu').write_bytes(merged_main_ftu(OTA_TREE)[0])
    before={p.name:ftu.decode(p).data for p in (dest/'ui').glob('*.ftu')}
    theme(dest)
    return dest,before


def test_all_routes_and_state_survive(skin):
    tree,before=skin
    for name,data in before.items():
        after=ftu.decode(tree/'ui'/name).data
        assert semantic(data)==semantic(after),name


def test_main_touch_and_idrive_alignment(skin):
    tree,_=skin
    main=ftu.decode(tree/'ui/main.ftu').data
    slides=[n for n in walk(main) if n.get('id') in (30001,30002,30003,30004)]
    hover=next(n for n in walk(main) if n.get('id')==94001)
    for n in slides:
        assert n['position']==MAIN_POS
        assert n['iconSize']=={'width':425,'height':500}
        assert n['cols']==4 and n['rows']==1
        assert n['iconTextAlignment']==36
        for i,b in enumerate(hover['radiobuttons']):
            assert b['position']['left']==15+(i%4)*455
            assert b['position']['height']==500
        for item in n['items']:
            for rel in item['picTab'].values(): assert Image.open(tree/'ui'/rel).size==SIZE


def test_focus_does_not_hide_title_or_cover_art(skin):
    tree,_=skin
    im=Image.open(tree/'ui/HomePage/home_right_biao.png').convert('RGBA')
    assert im.getpixel((100,35))[3]<=100
    assert im.getpixel((100,250))[3]==0


@pytest.mark.parametrize('stem',list(CARDS))
def test_header_selection_only_and_body_unchanged(stem):
    normal,selected=card(stem),card(stem,True)
    assert normal.size==selected.size==SIZE
    assert normal.getpixel((100,40))!=selected.getpixel((100,40))
    assert normal.crop((0,84,425,500)).tobytes()==selected.crop((0,84,425,500)).tobytes()


def test_safety_colors_and_pictures_preserved(skin):
    tree,before=skin
    for name,data in before.items():
        if not name.startswith(('backcarwindow','dash','doorDisplay','airControl','car')): continue
        after=ftu.decode(tree/'ui'/name).data
        assert [n.get('colorTab') for n in walk(data)]==[n.get('colorTab') for n in walk(after)]
        assert [n.get('picTab') for n in walk(data)]==[n.get('picTab') for n in walk(after)]
    for folder in ('dash','door','back','aircontrol'):
        for p in (OTA_TREE/'ui'/folder).glob('*.png'):
            assert p.read_bytes()==(tree/'ui'/folder/p.name).read_bytes()


def test_settings_six_entries_and_slider_bounds(skin):
    tree,_=skin
    doc=ftu.decode(tree/'ui/settings.ftu').data
    menu=next(n for n in walk(doc) if n.get('caption')=='SettingListView')
    assert menu['rows']==6
    for name in ('lightWnd','soundWnd'):
        panel=next(n for n in walk(doc) if n.get('caption')==name)
        assert panel['position']['left']==580
        for n in walk(panel):
            if n.get('id',0)//1000==91:
                assert n['position']['left']==600 and n['position']['width']==560
                assert n['max']>0


def test_new_asset_references_resolve(skin):
    tree,_=skin
    for p in (tree/'ui').glob('*.ftu'):
        for n in walk(ftu.decode(p).data):
            path=n.get('backgroundPic','')
            if path.startswith('/id6/'):
                assert (tree/'ui'/path.lstrip('/')).is_file()


def test_approved_art_is_retained_in_workspace():
    for name in ('main-approved.png','secondary-atlas.png','connectivity-atlas.png','settings-reference.png'):
        assert Image.open(ASSETS/name).size==(2048,768)


def test_existing_build_not_overwritten(tmp_path):
    p=tmp_path/'user.txt'; p.write_text('preserve')
    with pytest.raises(FileExistsError): build(tmp_path,tmp_path/'preview')
    assert p.read_text()=='preserve'
