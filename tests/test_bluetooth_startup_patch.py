"""Execute all BT hooks as ARM; preserve original instruction semantics/errno."""
from pathlib import Path
import pytest
from unicorn import arm_const as r
from emu.arm_so import SoCore,BASE,SCRATCH,SENTINEL,STACK_BASE,STACK_SIZE
from mods.elf32 import Elf
from mods.bluetooth_startup_patch import patch


@pytest.fixture(scope='module')
def binary():
    old=Path('build/base_ota/lib/libzkgui.so').read_bytes()
    from mods.id6_v5 import build_library
    gui=build_library(native_helper=True,grid_cols=3,main_indices=(0,1,2,4,7,6),details=True,
                      diagnostic_events=True,home_polish='r39',focus_overlay=True)
    new,labels=patch(gui,old,0x6c7be4)
    return new,labels


@pytest.mark.parametrize('action',range(70,80))
@pytest.mark.parametrize('fd',[-1,7])
def test_hook_replays_original_instruction_and_preserves_errno_flags_and_stack(binary,action,fd):
    data,labels=binary;e=Elf(data);c=SoCore(data)
    c.uc.reg_write(r.UC_ARM_REG_CP_REG,(15,0,0,1,0,0,2,0xf00000));c.uc.reg_write(r.UC_ARM_REG_FPEXC,0x40000000)
    c.uc.reg_write(r.UC_ARM_REG_CPSR,0xa0000010)
    c.uc.reg_write(r.UC_ARM_REG_FPSCR,0x1000000)
    c.write_u32(0x356248,fd);c.uc.mem_write(BASE+0x6c0a99,b'\1')
    err=SCRATCH+1000;c.uc.mem_write(err,(11).to_bytes(4,'little'))
    c.stub(e.plt_stub('__errno_location'),'errno',ret=err)
    seen=[]
    def native(tag,args,unused):
        seen.append((tag,[c.read_u32(args-BASE+i) for i in (0,4,8,12,16)]))
        c.uc.mem_write(err,(99).to_bytes(4,'little'));return 123
    c.stub(0x6c7be4,'native',fn=native)
    c.stub(e.sym('_ZN2bt4initEv'),'stock_bt_init',ret=0)
    at,_,name=next(x for x in labels['sites'] if x[1]==action)
    c.uc.reg_write(r.UC_ARM_REG_R4,31)
    c.uc.reg_write(r.UC_ARM_REG_R3,1)
    c.uc.reg_write(r.UC_ARM_REG_R5,SCRATCH+0x3000)
    if action==76:c.uc.reg_write(r.UC_ARM_REG_R3,SCRATCH+0x2000)
    if action==71:
        sp=STACK_BASE+STACK_SIZE-0x100
        c.uc.mem_write(sp, __import__('struct').pack('<6I',41,42,43,44,45,SENTINEL))
    else:c.exit_at(at+4,'stock')
    c.call(at,r0=13,r1=17,r2=19,max_insns=10000)
    assert seen==[(action,[fd&0xffffffff,1,13,17 if action==77 else 31,11])]
    assert int.from_bytes(c.uc.mem_read(err,4),'little')==11
    assert c.uc.reg_read(r.UC_ARM_REG_FPSCR)==0x1000000
    assert c.uc.reg_read(r.UC_ARM_REG_CPSR)&0xf0000000==0xa0000000
    assert c.uc.reg_read(r.UC_ARM_REG_SP)==STACK_BASE+STACK_SIZE-0x100+(24 if action==71 else 0)
    if action==74:assert c.uc.reg_read(r.UC_ARM_REG_R0)==18
    elif action in (72,79):
        assert c.uc.reg_read(r.UC_ARM_REG_R0)==err
        assert c.uc.reg_read(r.UC_ARM_REG_LR)==BASE+at+4
    else:assert c.uc.reg_read(r.UC_ARM_REG_R0)==13
    if action==71:assert c.uc.reg_read(r.UC_ARM_REG_PC)==SENTINEL


def test_only_original_background_worker_poll_limit_changes(binary):
    data,_=binary
    assert Elf(data).u32(0x13b894)==0xe30067cf # movw r6,1999


@pytest.mark.parametrize('decision',[0,1,2])
def test_click_only_retries_stock_init_on_explicit_native_decision(binary,decision):
    data,_=binary;e=Elf(data);c=SoCore(data)
    c.uc.reg_write(r.UC_ARM_REG_CP_REG,(15,0,0,1,0,0,2,0xf00000));c.uc.reg_write(r.UC_ARM_REG_FPEXC,0x40000000)
    c.stub(e.plt_stub('__errno_location'),'errno',ret=SCRATCH+1000)
    c.stub(0x6c7be4,'native',ret=decision)
    c.stub(e.sym('_ZN2bt4initEv'),'stock_bt_init',ret=0)
    c.exit_at(0x19d1e8,'stock_click')
    c.call(0x19d1e4,r0=13)
    assert len([x for x in c.calls if x[0]=='stock_bt_init'])==int(decision==2)
    assert c.passthrough[0]=='stock_click' and c.uc.reg_read(r.UC_ARM_REG_R0)==13
