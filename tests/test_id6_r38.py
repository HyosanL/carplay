import struct
from pathlib import Path
import pytest
from unicorn import arm_const as arm
from emu.arm_so import SoCore,BASE,STACK_BASE,STACK_SIZE
from mods.elf32 import Elf
from mods.menu_anchors import find_anchors,widget_offsets
from mods.id6_v5 import build_library
from mods.id6_home_polish import patch


@pytest.fixture(scope='module')
def binary():
    original=Path('build/base_ota/lib/libzkgui.so').read_bytes()
    # Resolve the dispatch target from the exact library builder, not an address.
    from mods.patch_screenoff import build
    from mods.id6_grid import patch_grid
    from mods.native_id6_patch import apply
    from mods.id6_device_features import patch as features
    screen=build(original,diag=True,menu=True,screen_v5=True,screen_native=True,main_indices=(0,1,2,4,7,6))
    data=patch_grid(screen.data,original,cols=3,item_count=6)
    data,labels=apply(data,original,screen);data=features(data,original,screen,labels['dispatch'])
    new,ui=patch(data,original,labels['dispatch'])
    return new,original,labels['dispatch'],ui


@pytest.mark.parametrize('hover',(False,True))
def test_checked_hook_preserves_original_args_stack_and_callee_registers(binary,hover):
    data,original,dispatch,labels=binary;e=Elf(data);c=SoCore(data);anc=find_anchors(Elf(original))
    c.uc.reg_write(arm.UC_ARM_REG_CP_REG,(15,0,0,1,0,0,2,0xf00000));c.uc.reg_write(arm.UC_ARM_REG_FPEXC,0x40000000)
    _,_,offset=widget_offsets(Elf(original));c.write_u32(anc.G+0x7c,0x60001000);c.write_u32(anc.G+offset,0x60002000)
    c.stub(dispatch,'native',ret=1)
    c.stub(e.plt_stub('_ZN12ZKRadioGroup12setCheckedIDEi'),'checked',ret=17)
    c.uc.reg_write(arm.UC_ARM_REG_R4,0x1234)
    sp=c.uc.reg_read(arm.UC_ARM_REG_SP)
    assert c.call(labels['checked_hook'],r0=0x60001000 if hover else 0x60003000,r1=22002)==17
    assert c.uc.reg_read(arm.UC_ARM_REG_SP)==STACK_BASE+STACK_SIZE-0x100
    assert c.uc.reg_read(arm.UC_ARM_REG_R4)==0x1234
    assert [x[1:3] for x in c.calls if x[0]=='native']==([(42,0x60002000)] if hover else [])
    assert c.calls[-1][0]=='checked' and c.calls[-1][2]==22002


@pytest.mark.parametrize('index,widget,handled',[(1,30001,1),(1,30001,0),(0,30001,1),(1,30003,1)])
def test_navigation_tile_only_shortcuts_when_home_index_and_native_gate_match(binary,index,widget,handled):
    data,original,dispatch,labels=binary;e=Elf(data);c=SoCore(data)
    c.stub(e.plt_stub('_ZNK6ZKBase5getIDEv'),'getid',ret=widget)
    c.stub(dispatch,'native',ret=handled);entry=e.sym('_ZN12mainActivity16onSlideItemClickEP13ZKSlideWindowi')
    c.exit_at(entry+4,'stock_body')
    c.call(entry,r0=0x60002000,r1=0x60003000,r2=index)
    assert (c.passthrough is None)==bool(index==1 and widget==30001 and handled)


@pytest.mark.parametrize('link_type,family',[(1,'carplay'),(2,'carplay'),(3,'android-auto'),(4,'android-auto')])
def test_original_connected_submenu_routes_prove_supported_link_families(link_type,family):
    raw=Path('build/base_ota/lib/libzkgui.so').read_bytes();e=Elf(raw);c=SoCore(raw)
    for name,va in e.plt().items():c.stub(va,name,ret=0)
    c.stub(e.sym('_ZN2lk15get_lylink_typeEv'),'type',ret=link_type)
    opened=[]
    def capture(ctx,name,intent):
        opened.append(c.read_bytes(name-BASE,64).split(b'\0',1)[0].decode());return 0
    c.stub(e.plt_stub('_ZN13EasyUIContext12openActivityEPKcP6Intent'),'open',fn=capture)
    # Stock handler index2=CarPlay, index3=AA. Both go straight to the existing
    # projection activity when the matching wired/wireless family is connected.
    c.call(find_anchors(e).tile_funcs[0].func,r1=2 if family=='carplay' else 3)
    assert opened==['lylinkviewActivity']


@pytest.mark.parametrize('handled',(0,1))
def test_idrive_navigation_uses_existing_submenu_when_not_connected(binary,handled):
    data,original,dispatch,labels=binary;e=Elf(data);old=Elf(original);anc=find_anchors(old);c=SoCore(data)
    _,_,offset=widget_offsets(old);c.write_u32(anc.G+offset,0x60002000)
    c.stub(dispatch,'native',ret=handled);c.exit_at(anc.common_exit,'handled')
    # Recover the preserved target from the hook's final direct branch.
    from capstone import Cs,CS_ARCH_ARM,CS_MODE_ARM
    tail=list(Cs(CS_ARCH_ARM,CS_MODE_ARM).disasm(c.read_bytes(labels['idrive_original'],8),labels['idrive_original']))
    old_target=int(tail[-1].op_str[1:],16);c.exit_at(old_target,'stock_submenu')
    c.call(labels['idrive_navigation'])
    assert c.passthrough[0]==('handled' if handled else 'stock_submenu')


@pytest.mark.parametrize('name',['car.ftu','car_1280_480.ftu','car_1600_600.ftu','car_2400_900.ftu','car_1024_600.ftu','car_1600_600_small.ftu'])
def test_stock_video_surface_uses_unthemed_root(name):
    from zkfw import ftu
    tree=Path('build/id6-r38-ui-review')
    if not tree.exists():pytest.skip('Local preview candidate not generated')
    new=ftu.decode(tree/'ui'/name).data;stock=ftu.decode(Path('build/base_ota/ui')/name).data
    assert new.get('backgroundPic')==stock.get('backgroundPic')
    assert new.get('backgroundColor')==stock.get('backgroundColor')


def test_all_home_vehicle_variants_have_bounded_shortcut_below_blank_layer():
    from zkfw import ftu
    from mods.id6_theme import walk
    tree=Path('build/id6-r38-ui-review')
    if not tree.exists():pytest.skip('Local preview candidate not generated')
    for path in (tree/'ui').glob('main*.ftu'):
        data=ftu.decode(path).data;nodes={n.get('id'):n for n in walk(data)}
        button=nodes[800052];assert not button['visible'] and button['touchable']
        root=data['position'];p=button['position']
        assert p['left']>=0 and p['top']>=0 and p['left']+p['width']<=root['width']
        assert p['top']+p['height']<=root['height']
        assert list(data.values())[-1]['id']==800016
        assert all(r['picTab']=={'pic2':'/id6/r38/focus.png'} for r in nodes[94001]['radiobuttons'])


@pytest.mark.parametrize('direction',range(4))
@pytest.mark.parametrize('item',range(6))
def test_actual_rotation_table_synchronizes_frame_before_native_selection(binary,direction,item):
    from mods.id6_grid import TABLES,RADIOS
    data,original,dispatch,labels=binary;e=Elf(data);old=Elf(original);anc=find_anchors(old);c=SoCore(data)
    c.uc.reg_write(arm.UC_ARM_REG_CP_REG,(15,0,0,1,0,0,2,0xf00000));c.uc.reg_write(arm.UC_ARM_REG_FPEXC,0x40000000)
    _,_,offset=widget_offsets(old);c.write_u32(anc.G+offset,0x60002000)
    c.write_u32(anc.G+0x7c,0x60001000);c.write_u32(anc.G+0x90,0x60003000)
    c.stub(dispatch,'native',ret=1)
    c.stub(e.plt_stub('_ZNK13ZKSlideWindow14getCurrentPageEv'),'page',ret=item//3)
    c.stub(e.plt_stub('_ZN12ZKRadioGroup12setCheckedIDEi'),'checked',ret=0)
    c.exit_at(anc.common_exit,'done');c.call(TABLES[direction]+4*item)
    events=[x for x in c.calls if x[0] in ('native','checked')]
    assert events[0][0:3]==('native',42,0x60002000)
    assert events[1][0:3]==('checked',0x60001000,RADIOS[item])
