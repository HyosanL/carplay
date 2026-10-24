"""Execute the shipped ARM date/time and per-language rotary paths.

SDK list painting/storage are stubs, not proof of actual device persistence.
"""
from pathlib import Path
import os
import pytest
from unicorn import arm_const as r
from emu.arm_so import SoCore,BASE,SCRATCH
from mods.elf32 import Elf
from mods.id6_settings_jog import global_base

@pytest.fixture(scope='module')
def binary():
    return Path(os.environ.get('ID6_SETTINGS_GUI','build/id6-r47-20261024-220020-832901/pack-tree/lib/libzkgui.so')).read_bytes()

def setup(data):
    e=Elf(data);c=SoCore(data);g=global_base(Elf(Path('build/base_ota/lib/libzkgui.so').read_bytes()));calls=[]
    c.stub(e.plt_stub('_ZN12ZKRadioGroup12setCheckedIDEi'),'checked',fn=lambda a,b,_:calls.append(('checked',a,b)) or 0)
    c.stub(e.plt_stub('_ZN10ZKListView12setSelectionEi'),'select',fn=lambda a,b,_:calls.append(('select',a,b)) or 0)
    c.stub(e.plt_stub('_ZN10ZKListView15refreshListViewEv'),'refresh',ret=0)
    c.stub(e.plt_stub('_ZNK10ZKListView16getListItemCountEv'),'count',ret=15)
    c.exit_at(0x26b290,'done')
    return c,e,g,calls

@pytest.mark.parametrize('slot',range(8))
def test_time_navigation_reaches_hour_minute_confirm_and_format(binary,slot):
    c,e,g,calls=setup(binary);c.write_u32(g+0x388,slot);c.uc.mem_write(BASE+g+0x386,b'\0')
    c.write_u32(g+0x398,SCRATCH+100)
    c.call(0x26c2f0,max_insns=2000)
    new=min(slot+1,7);expected=[22027,22029,22031,22033,22035,22037,22038,22039][new]
    assert c.read_u32(g+0x388)==new and calls==[('checked',SCRATCH+100,expected)]

@pytest.mark.parametrize('slot',range(5))
def test_each_date_hour_minute_field_enters_edit_mode(binary,slot):
    c,e,g,calls=setup(binary);c.write_u32(g+0x388,slot);c.write_u32(g+0x398,SCRATCH+100)
    c.call(0x26d29c,max_insns=2000)
    assert c.read_bytes(g+0x386,1)==b'\1'
    assert calls==[('checked',SCRATCH+100,[22028,22030,22032,22034,22036][slot])]

@pytest.mark.parametrize('slot,control_offset,value_offset',[(0,0x2dc,0x2d0),(1,0x2e0,0x2d4),(2,0x2e4,0x2d8),(3,0x2e8,0x2c8),(4,0x2ec,0x2cc)])
def test_editing_each_field_changes_its_own_value_not_another_control(binary,slot,control_offset,value_offset):
    c,e,g,calls=setup(binary);c.write_u32(g+0x388,slot);c.uc.mem_write(BASE+g+0x386,b'\1')
    c.write_u32(g+control_offset,SCRATCH+100);c.write_u32(g+value_offset,5)
    c.stub(0x105f50,'month_days',ret=31)
    c.call(0x26c2f0,max_insns=3000)
    assert c.read_u32(g+value_offset)==6 and calls==[('select',SCRATCH+100,5)]

@pytest.mark.parametrize('language',range(15))
def test_language_enter_then_confirm_uses_individual_language_index(binary,language):
    c,e,g,calls=setup(binary);c.write_u32(g+0x394,SCRATCH+100)
    c.write_u32(g+0x37c,language);c.uc.mem_write(BASE+g+0x386,b'\0')
    applied=[];c.stub(0x268aa0,'apply_language',fn=lambda a,b,d:applied.append(a) or 0)
    c.call(0x26d2d4,max_insns=2000)
    assert c.read_bytes(g+0x386,1)==b'\1' and calls==[('checked',SCRATCH+100,22026)] and not applied
    c.call(0x26d2d4,max_insns=2000);assert applied==[language]

@pytest.mark.parametrize('language',range(15))
def test_language_rotation_selects_an_individual_row(binary,language):
    c,e,g,calls=setup(binary);c.write_u32(g+0x37c,language);c.write_u32(g+0x498,SCRATCH+100)
    c.uc.mem_write(BASE+g+0x386,b'\1');c.uc.reg_write(r.UC_ARM_REG_R7,0)
    c.call(0x26c344,max_insns=3000)
    assert calls==[('select',SCRATCH+100,14 if language==14 else language)]
    assert c.read_u32(g+0x37c)==(0 if language==14 else language+1)
