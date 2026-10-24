from pathlib import Path
import pytest
from unicorn import arm_const as r
from emu.arm_so import SoCore,BASE,SCRATCH,STACK_BASE,STACK_SIZE
from mods.elf32 import Elf
from mods.id6_tilt import patch
from tools.audit_idrive_tilt import decode_direction,emit_key


@pytest.mark.parametrize('raw,key',[(0x11,0x41),(0x12,0x41),(0x21,0x44),(0x22,0x44),(0x41,0x42),(0x42,0x42),(0x81,0x43),(0x82,0x43)])
def test_archived_can_raw_direction_to_serial_key(raw,key):
    assert decode_direction(raw)==key
    assert emit_key(key,True)==[(0xd0,f'4b8100{key:02x}31')]
    assert emit_key(key,False)==[(0xd0,f'4b8100{key:02x}30')]


@pytest.fixture(scope='module')
def binary():
    old=Path('build/base_ota/lib/libzkgui.so').read_bytes()
    data=Path('build/id6-r45-20261024-191154-c303e7/pack-tree/lib/libzkgui.so').read_bytes()
    return patch(data,old,0x6c7be4)


def setup(binary):
    data,labels=binary;e=Elf(data);c=SoCore(data)
    c.uc.reg_write(r.UC_ARM_REG_CP_REG,(15,0,0,1,0,0,2,0xf00000));c.uc.reg_write(r.UC_ARM_REG_FPEXC,0x40000000)
    c.uc.reg_write(r.UC_ARM_REG_CPSR,0xa0000010);c.uc.reg_write(r.UC_ARM_REG_FPSCR,0x1000000)
    return c,e,labels


@pytest.mark.parametrize('tilt',[-1,0,1,2])
@pytest.mark.parametrize('right',[False,True])
def test_settings_tilt_enters_or_backs_without_clicking(binary,tilt,right):
    c,e,l=setup(binary);g=l['settings_global'];seen=[]
    c.write_u32(g+0x460,SCRATCH+100);c.uc.mem_write(BASE+g+0x385,bytes([right]))
    c.stub(0x6c7be4,'native',fn=lambda tag,a,_:seen.append((tag,c.read_u32(a-BASE),c.read_u32(a-BASE+4),c.read_u32(a-BASE+8))) or tilt)
    dest=0x26b304 if tilt==0 else 0x26bb84 if tilt==1 and not right else 0x26bc38 if tilt==-1 and right else 0x26b290
    c.uc.reg_write(r.UC_ARM_REG_R6,SCRATCH+300)
    c.exit_at(dest,'landing');c.call(0x26b300,r0=13,r1=17,r2=19,max_insns=10000)
    assert seen==[(85,SCRATCH+100,SCRATCH+300,1)]
    assert c.uc.reg_read(r.UC_ARM_REG_R0)==13 and c.uc.reg_read(r.UC_ARM_REG_R1)==17
    assert c.uc.reg_read(r.UC_ARM_REG_SP)==STACK_BASE+STACK_SIZE-0x100
    if dest==0x26bb84:assert c.uc.reg_read(r.UC_ARM_REG_R3)==BASE+g
    assert c.uc.reg_read(r.UC_ARM_REG_FPSCR)==0x1000000


@pytest.mark.parametrize('tilt',[-1,0,1,2])
@pytest.mark.parametrize('can_turn',[False,True])
def test_home_page_turn_keeps_selection_index_and_focus_in_sync(binary,tilt,can_turn):
    c,e,l=setup(binary);g=l['main_global'];seen=[];checks=[]
    from mods.menu_anchors import widget_offsets
    _,_,off=widget_offsets(e);c.write_u32(g+off,SCRATCH+100);c.write_u32(g+0x7c,SCRATCH+500);c.write_u32(g+220,2)
    def native(tag,a,_):
        seen.append(tag)
        if tag==85:return tilt
        if tag in (30,31):assert a==SCRATCH+100;return int(can_turn)
        assert tag==45 and c.read_u32(a-BASE)==SCRATCH+100
        assert c.read_u32(a-BASE+4)==(22004 if tilt==1 else 22001)
        return 1
    c.stub(0x6c7be4,'native',fn=native)
    c.stub(e.plt_stub('_ZN12ZKRadioGroup12setCheckedIDEi'),'check',fn=lambda a,b,_:checks.append((a,b)) or 1)
    c.exit_at(0x22aa74 if tilt==0 else 0x22a30c,'landing')
    c.uc.reg_write(r.UC_ARM_REG_R4,SCRATCH+300)
    c.call(0x22aa70,r0=13,r1=17,r2=19,max_insns=10000)
    turning=tilt in (-1,1);index=3 if tilt==1 else 0
    assert seen==[85]+([31 if tilt==1 else 30] if turning else [])+([45] if turning and can_turn else [])
    assert checks==([(SCRATCH+500,22001+index)] if turning and can_turn else [])
    assert c.read_u32(g+220)==(index if turning and can_turn else 2)
    assert c.uc.reg_read(r.UC_ARM_REG_R0)==13 and c.uc.reg_read(r.UC_ARM_REG_R1)==17
    assert c.uc.reg_read(r.UC_ARM_REG_SP)==STACK_BASE+STACK_SIZE-0x100
    assert c.uc.reg_read(r.UC_ARM_REG_CPSR)&0xf0000000==0xa0000000
