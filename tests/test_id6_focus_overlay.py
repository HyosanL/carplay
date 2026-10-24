"""Root focus coordinates and explicit selected-ID ARM adapter, not hardware."""
import copy
from pathlib import Path

import pytest
from unicorn import arm_const as arm

from emu.arm_so import SoCore, BASE, STACK_BASE, STACK_SIZE
from mods.elf32 import Elf
from mods.menu_anchors import find_anchors, widget_offsets
from mods.id6_focus_ui import apply
from zkfw import ftu
from mods.id6_theme import walk


@pytest.fixture(scope='module')
def binary():
    from mods.patch_screenoff import build
    from mods.id6_grid import patch_grid
    from mods.native_id6_patch import apply as native
    from mods.id6_device_features import patch as features
    from mods.id6_r39 import patch
    old=Path('build/base_ota/lib/libzkgui.so').read_bytes()
    screen=build(old,diag=True,menu=True,screen_v5=True,screen_native=True,main_indices=(0,1,2,4,7,6))
    raw=patch_grid(screen.data,old,cols=3,item_count=6)
    raw,labels=native(raw,old,screen);raw=features(raw,old,screen,labels['dispatch'])
    new,ui=patch(raw,old,labels['dispatch'],focus_overlay=True)
    return new,old,labels['dispatch'],ui


@pytest.mark.parametrize('checked',[22001,22002,22003,22004,22009,22010,22011])
@pytest.mark.parametrize('hover',[False,True])
def test_arm_adapter_delivers_exact_requested_id_without_changing_original_call(binary,checked,hover):
    data,old,dispatch,labels=binary;e=Elf(data);original=Elf(old);c=SoCore(data)
    c.uc.reg_write(arm.UC_ARM_REG_CP_REG,(15,0,0,1,0,0,2,0xf00000))
    c.uc.reg_write(arm.UC_ARM_REG_FPEXC,0x40000000)
    anc=find_anchors(original);_,_,off=widget_offsets(original)
    c.write_u32(anc.G+0x7c,0x60001000);c.write_u32(anc.G+off,0x60002000)
    received=[]
    def capture(action,args,unused):
        assert action==45
        received.append(tuple(c.read_u32(args-BASE+i) for i in (0,4)))
        return 1
    c.stub(dispatch,'native',fn=capture)
    c.stub(e.plt_stub('_ZN12ZKRadioGroup12setCheckedIDEi'),'checked',ret=19)
    c.uc.reg_write(arm.UC_ARM_REG_R4,0x1234)
    group=0x60001000 if hover else 0x60003000
    assert c.call(labels['checked_hook'],r0=group,r1=checked)==19
    assert received==([(0x60002000,checked)] if hover else [])
    assert c.calls[-1][0:3]==('checked',group,checked)
    assert c.uc.reg_read(arm.UC_ARM_REG_SP)==STACK_BASE+STACK_SIZE-0x100
    assert c.uc.reg_read(arm.UC_ARM_REG_R4)==0x1234


def test_ftu_keeps_routes_and_blank_above_single_noninteractive_frame(tmp_path):
    source=Path('build/id6-r42-20261024-102441-be83fd/pack-tree/ui')
    target=tmp_path/'ui';target.mkdir()
    names=['main.ftu','main_1280_480-F20.ftu','main_2400_900-F30.ftu']
    before={}
    for name in names:
        data=(source/name).read_bytes();(target/name).write_bytes(data);before[name]=ftu.decode(data).data
    assert apply(tmp_path)['layouts']==3
    for name in names:
        data=ftu.decode(target/name).data;nodes={n.get('id'):n for n in walk(data)}
        assert nodes[800053]['touchable'] is False and nodes[800053]['visible'] is False
        assert list(data.values())[-1]['id']==800016
        assert [r['id'] for r in nodes[94001]['radiobuttons']]==[22001,22002,22003,22004,22009,22010,22011]
        restored=copy.deepcopy(data);restored.pop('button__800053')
        oldnodes={n.get('id'):n for n in walk(before[name])}
        for r in next(n for n in walk(restored) if n.get('id')==94001)['radiobuttons']:
            assert r['picTab']=={'pic2':'/id6/r39/empty.png'}
            r['picTab']=oldnodes[r['id']]['picTab']
        assert restored==before[name]
