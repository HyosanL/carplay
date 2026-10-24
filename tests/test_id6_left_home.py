from pathlib import Path
import pytest
from unicorn import arm_const as r
from emu.arm_so import SoCore,BASE,SCRATCH,STACK_BASE,STACK_SIZE
from mods.elf32 import Elf
from mods.id6_left_home import patch
from mods.id6_tilt import patch as tilt_patch


@pytest.mark.parametrize('result',[0,1,30002,30003,30004])
def test_global_main_listener_preserves_state_and_uses_existing_back_callback(result):
    old=Path('build/base_ota/lib/libzkgui.so').read_bytes();src=Path('build/id6-r46-20261024-204516-c1d858/pack-tree/lib/libzkgui.so').read_bytes()
    data,l=patch(src,old,0x6c7be4);e=Elf(data);c=SoCore(data);seen=[];clicks=[]
    c.uc.reg_write(r.UC_ARM_REG_CP_REG,(15,0,0,1,0,0,2,0xf00000));c.uc.reg_write(r.UC_ARM_REG_FPEXC,0x40000000)
    c.uc.reg_write(r.UC_ARM_REG_CPSR,0xa0000010);c.uc.reg_write(r.UC_ARM_REG_FPSCR,0x1000000)
    from mods.menu_anchors import widget_offsets
    g,_,off=widget_offsets(e);c.write_u32(g+off,SCRATCH+100);c.uc.reg_write(r.UC_ARM_REG_R4,SCRATCH+200)
    c.stub(0x6c7be4,'dispatch',fn=lambda tag,a,_:seen.append((tag,c.read_u32(a-BASE),c.read_u32(a-BASE+4))) or result)
    c.stub(e.plt_stub('_ZN7BaseApp15findControlByIDEi'),'find',ret=SCRATCH+300)
    c.stub(e.sym('_ZN12mainActivity16onSlideItemClickEP13ZKSlideWindowi'),'back',fn=lambda a,b,d:clicks.append((a,b,d)) or 1)
    c.stub(e.plt_stub('_ZN13EasyUIContext11getInstanceEv'),'original',ret=77)
    c.exit_at(0x22a2f4 if not result else 0x22a30c,'exit');c.call(0x22a2f0,r0=13,r1=17,r2=19,max_insns=20000)
    assert seen==[(87,SCRATCH+100,SCRATCH+200)]
    assert clicks==([(SCRATCH+100,SCRATCH+300,3 if result==30002 else 2)] if result>1 else [])
    assert c.uc.reg_read(r.UC_ARM_REG_R0)==(13 if result else 77)
    assert c.uc.reg_read(r.UC_ARM_REG_R1)==17 and c.uc.reg_read(r.UC_ARM_REG_SP)==STACK_BASE+STACK_SIZE-0x100
    assert c.uc.reg_read(r.UC_ARM_REG_FPSCR)==0x1000000


def test_settings_left_tab_uses_original_home_back_branch():
    old=Path('build/base_ota/lib/libzkgui.so').read_bytes();src=Path('build/id6-r43-20261024-144013-fdef34/pack-tree/lib/libzkgui.so').read_bytes()
    # Unpatched input sites: apply settings adapter first, then opt-in tilt.
    from mods.id6_settings_jog import patch as settings
    src,_=settings(src,old,0x6c7be4);data,l=tilt_patch(src,old,0x6c7be4,left_home=True);c=SoCore(data)
    c.uc.reg_write(r.UC_ARM_REG_CP_REG,(15,0,0,1,0,0,2,0xf00000));c.uc.reg_write(r.UC_ARM_REG_FPEXC,0x40000000)
    c.uc.mem_write(BASE+l['settings_global']+0x385,b'\0');c.stub(0x6c7be4,'dispatch',ret=-1)
    c.exit_at(0x26de14,'stock_home');c.call(0x26b300,max_insns=20000)
    assert c.uc.reg_read(r.UC_ARM_REG_R3)==BASE+l['settings_global'] and c.uc.reg_read(r.UC_ARM_REG_R2)==0
