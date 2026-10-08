import shutil
import pytest
from pathlib import Path

from PIL import Image
from mods.id6_v4 import restore_bluetooth, home_layout, COLS, WIDTH, HEIGHT, PITCH
from mods.build_ota_tree import OTA_TREE
from mods.id6_theme import walk
from zkfw import ftu
from mods.id6_grid import patch_grid, TABLES, RADIOS
from mods.patch_screenoff import build as patch
from mods.menu_anchors import find_anchors
from mods.elf32 import Elf
from emu.arm_so import SoCore


def denamespace(v):
    if isinstance(v,dict): return {k:denamespace(x) for k,x in v.items()}
    if isinstance(v,list): return [denamespace(x) for x in v]
    if isinstance(v,str): return v.replace('bt-stock/','')
    return v


def test_bluetooth_rollback_preserves_every_native_property(tmp_path):
    (tmp_path/'ui').mkdir()
    names=restore_bluetooth(tmp_path)
    assert 'btsetting.ftu' in names and 'btMusic.ftu' in names
    for name in names:
        assert denamespace(ftu.decode(tmp_path/'ui'/name).data)==ftu.decode(OTA_TREE/'ui'/name).data
    for folder in ('bt','bt-stock'):
        for p in (tmp_path/'ui'/folder).rglob('*'):
            if p.is_file():
                original=OTA_TREE/'ui'/p.relative_to(tmp_path/'ui')
                if folder=='bt-stock': original=OTA_TREE/'ui'/p.relative_to(tmp_path/'ui'/'bt-stock')
                assert p.read_bytes()==original.read_bytes()


def test_five_column_geometry_keeps_ids_and_routes(tmp_path):
    # The stock source has the same widget structure; item routing remains index based.
    shutil.copytree(OTA_TREE/'ui',tmp_path/'ui')
    before=ftu.decode(tmp_path/'ui/main.ftu').data
    home_layout(tmp_path)
    after=ftu.decode(tmp_path/'ui/main.ftu').data
    bn={n['id']:n for n in walk(before) if 'id' in n}
    an={n['id']:n for n in walk(after) if 'id' in n}
    assert bn.keys()==an.keys()
    for wid in (30001,30002,30003,30004):
        assert an[wid]['cols']==COLS
        for old,new in zip(bn[wid]['items'],an[wid]['items'],strict=True):
            assert {k:v for k,v in old.items() if k!='text'}=={k:v for k,v in new.items() if k!='text'}
            assert new['text']==''
    for i,b in enumerate(an[94001]['radiobuttons']):
        assert b['id']==bn[94001]['radiobuttons'][i]['id']
        assert b['position']['left']==23+(i%5)*PITCH
        assert b['position']['left']+WIDTH<=1830
    assert PITCH-WIDTH==46
    assert Image.open(tmp_path/'ui/HomePage/home_icon_carinfo_n.png').size==(WIDTH,HEIGHT)


@pytest.fixture(scope='module',params=(3,4,5))
def grid_binary(request):
    stock=(OTA_TREE/'lib/libzkgui.so').read_bytes()
    return (patch_grid(patch(stock,diag=True,menu=True).data,stock,cols=request.param),
            find_anchors(Elf(stock)),request.param)


@pytest.mark.parametrize('table',TABLES)
@pytest.mark.parametrize('item',range(8))
@pytest.mark.parametrize('page',(0,1,2))
def test_native_idrive_all_rotation_tables(grid_binary,table,item,page):
    data,anc,cols=grid_binary; core=SoCore(data); e=Elf(data)
    if cols != 3 and page == 2:pytest.skip('Two-page layout')
    core.write_u32(anc.G+0x90,0x60000001)
    core.write_u32(anc.G+0x7c,0x60000002)
    core.stub(e.plt_stub('_ZNK13ZKSlideWindow14getCurrentPageEv'),'page',ret=page)
    for name,label in [('_ZN13ZKSlideWindow14turnToPrevPageEb','prev'),
                       ('_ZN13ZKSlideWindow14turnToNextPageEb','next'),
                       ('_ZN12ZKRadioGroup12setCheckedIDEi','select')]:
        core.stub(e.plt_stub(name),label,ret=0)
    core.exit_at(0x22a30c,'exit')
    core.call(table+4*item)
    assert core.passthrough[0]=='exit'
    assert core.calls[-1][0:3]==('select',0x60000002,RADIOS[item])
    turns=[x[0] for x in core.calls if x[0] in ('prev','next')]
    expected=(['next' if item//cols>page else 'prev']*abs(item//cols-page) if cols==3
              else ([] if page==item//cols else ['next' if item>=cols else 'prev']))
    assert turns==expected
