"""Six-menu/profile and registered callback checks against actual OTA ARM code."""
from pathlib import Path
import pytest
from mods.elf32 import Elf
from mods.patch_screenoff import build
from mods.native_id6_patch import apply
from mods.id6_device_features import patch
from mods.id6_grid import patch_grid,TABLES,RADIOS
from mods.menu_anchors import find_anchors
from emu.arm_so import SoCore,BASE

INDICES=(0,1,2,4,7,6)
THIS=0x60001000

@pytest.mark.parametrize('variant',(
    '1024_600','1280_480','1280_480_1','1280_480_2','1600_600','1600_600_1',
    '1600_600_1_small','1600_600_2','1920_720_1','1920_720_2','1920_720_3',
    '2400_900','2400_900_1','2400_900_2','2400_900_3'))
@pytest.mark.parametrize('replacement',(0,0x60008000))
def test_every_registered_home_layout_uses_vehicle_selection(binary,variant,replacement):
    data,old,screen,labels=binary;e=Elf(data);original=Elf(old);c=SoCore(data)
    name=f'main_{variant}Activity'
    symbol=f'_ZNK{len(name)}{name}10getAppNameEv'
    at=original.sym(symbol);expected=at+12+original.u32(at+12)
    c.stub(labels['dispatch'],'native',ret=replacement)
    assert c.call(e.sym(symbol),r0=THIS)==(replacement or BASE+expected)
    assert c.calls[-1][:3]==('native',40,BASE+expected)

@pytest.fixture(scope='module')
def binary():
    old=Path('build/base_ota/lib/libzkgui.so').read_bytes()
    screen=build(old,diag=True,menu=True,screen_v5=True,screen_native=True,main_indices=INDICES)
    data=patch_grid(screen.data,old,cols=3,item_count=6)
    data,labels=apply(data,old,screen)
    data=patch(data,old,screen,labels['dispatch'])
    return data,old,screen,labels

@pytest.mark.parametrize('direction',range(4))
@pytest.mark.parametrize('item',range(8))
@pytest.mark.parametrize('page',(0,1))
def test_six_menu_rotation_wraps_without_hidden_items(binary,direction,item,page):
    data,old,screen,labels=binary;e=Elf(data);anc=find_anchors(Elf(old));c=SoCore(data)
    c.write_u32(anc.G+0x90,0x60000001);c.write_u32(anc.G+0x7c,0x60000002)
    c.stub(e.plt_stub('_ZNK13ZKSlideWindow14getCurrentPageEv'),'page',ret=page)
    for name,label in [('_ZN13ZKSlideWindow14turnToPrevPageEb','prev'),
                       ('_ZN13ZKSlideWindow14turnToNextPageEb','next'),
                       ('_ZN12ZKRadioGroup12setCheckedIDEi','select')]:c.stub(e.plt_stub(name),label,ret=0)
    c.exit_at(0x22a30c,'exit');c.call(TABLES[direction]+4*item)
    target=item if item<6 else (5 if direction%2==0 else 0)
    assert c.calls[-1][:3]==('select',0x60000002,RADIOS[target])
    assert [x[0] for x in c.calls if x[0] in ('prev','next')]==([] if page==target//3 else ['next' if target//3>page else 'prev'])
    if item>=6:assert c.read_u32(anc.G+anc.menu_field_off)==target

@pytest.mark.parametrize('wid,action',[(800020,20),(800023,21),(800021,1),(800022,2)])
def test_settings_registered_virtual_callback(binary,wid,action):
    data,old,screen,labels=binary;e=Elf(data);c=SoCore(data)
    c.stub(e.plt_stub('_ZNK6ZKBase5getIDEv'),'id',ret=wid)
    c.stub(labels['dispatch'],'native',ret=1)
    assert c.call(e.sym('_ZN16settingsActivity7onClickEP6ZKBase'),r0=THIS,r1=0x60002000)==1
    assert c.calls[-1][:3]==('native',action,THIS)

@pytest.mark.parametrize('wid',list(range(22005,22011))+list(range(22040,22046)))
def test_vehicle_radio_intercepts_only_model_controls(binary,wid):
    data,old,screen,labels=binary;e=Elf(data);c=SoCore(data)
    c.stub(labels['dispatch'],'native',ret=1)
    assert c.call(e.sym('_ZN10bgActivity16onCheckedChangedEP12ZKRadioGroupi'),r0=THIS,r1=0x60002000,r2=wid)==1
    assert c.calls[-1][:3]==('native',100+wid-(22005 if wid<22040 else 22040),THIS)

@pytest.mark.parametrize('wid,action',[(800058,18),(800059,19),*[(800060+i,160+i) for i in range(10)]])
def test_runtime_color_buttons_use_registered_bg_callback(binary,wid,action):
    data,old,screen,labels=binary;e=Elf(data);c=SoCore(data)
    c.stub(e.plt_stub('_ZNK6ZKBase5getIDEv'),'id',ret=wid)
    c.stub(labels['dispatch'],'native',ret=1)
    assert c.call(e.sym('_ZN10bgActivity7onClickEP6ZKBase'),r0=THIS,r1=0x60002000)==1
    assert c.calls[-1][:3]==('native',action,THIS)

@pytest.mark.parametrize('offset',(22100,22200))
@pytest.mark.parametrize('index',range(28))
def test_extended_oem_model_radio_dispatch(binary,offset,index):
    data,old,screen,labels=binary;e=Elf(data);c=SoCore(data)
    c.stub(labels['dispatch'],'native',ret=1)
    assert c.call(e.sym('_ZN10bgActivity16onCheckedChangedEP12ZKRadioGroupi'),r0=THIS,r1=0x60002000,r2=offset+index)==1
    assert c.calls[-1][:3]==('native',100+index,THIS)

def test_home_is_ninety_by_ninetyfive_percent_with_unchanged_gap():
    from tools.prepare_id6_r19 import CW,CH,PITCH,TOP
    assert CW==550*.9
    assert CH==600*.95 and PITCH-CW==60 and TOP==(720-CH)//2

@pytest.mark.parametrize('replacement',(0,0x60008000))
def test_main_layout_getter_preserves_original_and_fails_safe(binary,replacement):
    data,old,screen,labels=binary;e=Elf(data);c=SoCore(data)
    def target(at):
        segment=next(p for p in e.phdrs() if p[0]==1 and p[2]<=at<p[2]+p[4])
        value=int.from_bytes(data[segment[1]+at-segment[2]:segment[1]+at-segment[2]+4],'little')&0xffffff
        if value&0x800000:value-=1<<24
        return at+8+value*4
    getter=e.sym('_ZNK12mainActivity10getAppNameEv');wrapper=target(getter)
    c.stub(target(wrapper+4),'stock_layout',ret=0x60007000)
    c.stub(labels['dispatch'],'native',ret=replacement)
    assert c.call(getter,r0=THIS)==(replacement or 0x60007000)
    assert c.calls[-1][:3]==('native',40,0x60007000)

def test_ui_refresh_timer_has_ui_activity_and_repeats(binary):
    data,old,screen,labels=binary;e=Elf(data);c=SoCore(data)
    c.stub(labels['dispatch'],'native',ret=1)
    assert c.call(e.sym('_ZN12mainActivity7onTimerEi'),r0=THIS,r1=0x5600)==1
    assert c.calls[-1][:3]==('native',10,THIS)

@pytest.mark.parametrize('wid,action,index,radio',[(800050,30,0,22001),(800051,31,3,22004)])
@pytest.mark.parametrize('success',(0,1))
def test_home_arrow_callback_synchronizes_idrive_only_after_turn(binary,wid,action,index,radio,success):
    data,old,screen,labels=binary;e=Elf(data);anc=find_anchors(Elf(old));c=SoCore(data)
    c.write_u32(anc.G+anc.menu_field_off,2);c.write_u32(anc.G+0x7c,0x60000002)
    c.stub(e.plt_stub('_ZNK6ZKBase5getIDEv'),'id',ret=wid)
    c.stub(e.plt_stub('_ZN12ZKRadioGroup12setCheckedIDEi'),'select',ret=0)
    c.stub(labels['dispatch'],'native',ret=success)
    assert c.call(e.sym('_ZN12mainActivity7onClickEP6ZKBase'),r0=THIS,r1=0x60002000)==success
    assert any(x[:3]==('native',action,THIS) for x in c.calls)
    assert c.read_u32(anc.G+anc.menu_field_off)==(index if success else 2)
    assert [x[:3] for x in c.calls if x[0]=='select']==([('select',0x60000002,radio)] if success else [])

def test_screen_card_calls_blank_and_keeps_app_alive(binary):
    data,old,screen,labels=binary;e=Elf(data);c=SoCore(data);anc=find_anchors(Elf(old))
    c.write_u32(anc.G+20,THIS);c.stub(labels['dispatch'],'native',ret=1)
    # Enter original home item callback, which supplies its normal saved LR.
    c.stub(e.plt_stub('_ZNK6ZKBase5getIDEv'),'id',ret=30001)
    c.call(anc.tile_funcs[1].func,r0=THIS,r1=5)
    assert any(x[:3]==('native',4,THIS) for x in c.calls)
    assert c.read_u32(screen.gstate_va)==1

def test_screen_card_idrive_calls_same_blank_helper(binary):
    data,old,screen,labels=binary;e=Elf(data);c=SoCore(data);anc=find_anchors(Elf(old))
    c.write_u32(anc.G+20,THIS);c.stub(labels['dispatch'],'native',ret=1)
    c.exit_at(anc.common_exit,'exit');c.call(anc.chain_targets[4])
    assert c.calls[-1][:3]==('native',4,THIS)
    assert c.read_u32(screen.gstate_va)==1

@pytest.mark.parametrize('widget',[(800020,20),(800021,1),(800022,2)])
def test_all_resolution_settings_callbacks_are_hooked(binary,widget):
    data,old,screen,labels=binary;e=Elf(data)
    for symbol,at,size in Elf(old)._dynsym:
        if not symbol.startswith('_ZN') or 'settings' not in symbol or not symbol.endswith('7onClickEP6ZKBase'):continue
        c=SoCore(data);c.stub(e.plt_stub('_ZNK6ZKBase5getIDEv'),'id',ret=widget[0])
        c.stub(labels['dispatch'],'native',ret=1)
        assert c.call(at,r0=THIS,r1=0x60002000)==1
        assert c.calls[-1][:3]==('native',widget[1],THIS)

def test_home_profile_click_targets_preserve_original_routes(binary):
    data,old,screen,labels=binary
    from test_menu_port import Rig
    baseline=build(old,diag=True,menu=True).data;anc=find_anchors(Elf(old))
    # Compare route traces for car/nav/communications/media/settings. Screen is new.
    for index,original in enumerate(INDICES[:-1]):
        a=Rig(baseline,anc,old).tile(1,original,0)
        b=Rig(data,anc,old).tile(1,index,0)
        assert a==b,(index,original,a,b)

@pytest.mark.skipif(not Path('build/id6-r19-ui-draft-tree').exists(),reason='Local OEM cache not bundled')
def test_candidate_layout_vehicle_choices_and_new_controls():
    import json
    from mods.id6_theme import walk
    from zkfw import ftu
    tree=Path('build/id6-r19-ui-draft-tree');source=Path('build/id6-r18-three-tree')
    for p in (tree/'ui').glob('main*.ftu'):
        nodes=list(walk(ftu.decode(p).data));main=next(n for n in nodes if n.get('id')==30001)
        old=next(n for n in walk(ftu.decode(source/'ui'/p.name).data) if n.get('id')==30001)
        assert main['cols']==3 and len(main['items'])==6
        assert main['items']==[old['items'][i] for i in INDICES]
        assert len(next(n for n in nodes if n.get('id')==94001)['radiobuttons'])==6
        assert next(n for n in nodes if n.get('id')==800016)['visible'] is False
        assert next(n for n in nodes if n.get('id')==800040)['touchable'] is False
    for p in (tree/'ui').glob('settings*.ftu'):
        byid={n['id']:n for n in walk(ftu.decode(p).data) if 'id' in n}
        assert all(byid[x]['visible'] and byid[x]['touchable'] for x in (800020,800021,800022))
    manifest=json.loads(Path('build/id6-r19-ui-draft/manifest.json').read_text(encoding='utf8'))
    assert {x['model'] for x in manifest['vehicles']}=={'F20','F30','F48','G01','G20','G30'}
    assert manifest['card_top']+manifest['card_horizon_y']==manifest['horizon_screen_y']==410
    assert manifest['release_blockers'] and not manifest['device_tested']

@pytest.mark.skipif(not Path('build/id6-r19-arrows-ui-draft-tree').exists(),reason='Local arrow preview not built')
def test_original_arrows_are_lossless_and_blank_overlay_stays_on_top():
    import json
    from PIL import Image
    from mods.id6_psdz_port import Originals,BMW
    from zkfw import ftu
    tree=Path('build/id6-r19-arrows-ui-draft-tree')
    m=json.loads(Path('build/id6-r19-arrows-ui-draft/manifest.json').read_text(encoding='utf8'))
    o=Originals(Path('build/nbt-id6-original-inspection'))
    try:
        for record,state in zip(m['arrows'],('normal','pressed'),strict=True):
            original=o.get(record['path'].removeprefix(BMW))
            right=Image.open(tree/f'ui/id6/r19/arrow-right-{state}.png').convert('RGBA')
            left=Image.open(tree/f'ui/id6/r19/arrow-left-{state}.png').convert('RGBA')
            assert right.size==original.size==(64,128)
            assert right.tobytes()==original.tobytes()
            assert left.tobytes()==original.transpose(Image.Transpose.FLIP_LEFT_RIGHT).tobytes()
    finally:o.close()
    for p in (tree/'ui').glob('main*.ftu'):
        d=ftu.decode(p).data
        assert list(d.values())[-1]['id']==800016
        byid={n['id']:n for n in d.values() if isinstance(n,dict) and 'id' in n}
        assert all(byid[i]['touchable'] and not byid[i]['visible'] for i in (800050,800051))

def test_full_home_card_surface_has_glow_without_hard_background_line():
    from tools.prepare_id6_r19 import card_surface,CW,CH,TOP
    im=card_surface();assert (CW,CH,TOP)==(495,570,75)
    assert TOP == 720-TOP-CH
    assert im.getpixel((250,410-TOP))[:3]!=(69,83,87)
    assert im.getpixel((250,410-TOP-1))==im.getpixel((250,410-TOP))
    assert im.getextrema()[3]==(255,255)

def test_pack_compaction_never_considers_dynamic_vehicle_or_gauge_files():
    from tools.compact_id6_r19 import omissions
    tree=Path('build/id6-r19-arrows-ui-draft-tree')
    if not tree.exists():pytest.skip('Local candidate missing')
    paths=omissions(tree)
    assert not any(p.startswith(('ui/id6/vehicles/','ui/id6/gauges/','ui/id6/r19/')) for p in paths)
