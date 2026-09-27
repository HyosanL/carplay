from pathlib import Path
import pytest
from unicorn.arm_const import UC_ARM_REG_R5, UC_ARM_REG_R9
from mods.patch_screenoff import build,TIMER_ID
from mods.diagnostics_v5 import commands
from mods.canbus_diagnostics import enable_rx_log
from mods.runtime_v5 import apply
from mods.elf32 import Elf
from emu.arm_so import SoCore
from test_screenoff_patch import make_rig,touch,timer,names


@pytest.fixture(scope='module')
def patched():
    return build(Path('build/base_ota/lib/libzkgui.so').read_bytes(),diag=True,menu=True,
                 diagnostic_commands=commands(),screen_v5=True)


def test_release_blanks_then_new_gesture_wakes(patched):
    e=Elf(patched.data);c=make_rig(patched,e)
    assert patched.addr.backlight_off==e.plt_stub('_ZN16BrightnessHelper9screenOffEv')
    touch(c,1,80,50);timer(c,TIMER_ID)
    assert c.read_u32(patched.gstate_va)==3
    assert 'backlightOff' not in names(c)
    touch(c,2,80,50)
    assert c.read_u32(patched.gstate_va)==1
    assert names(c).count('backlightOff')==1
    assert not any(x[0]=='registerTimer' and x[3]==15000 for x in c.calls)
    touch(c,1,800,400)
    assert names(c).count('backlightOn')==1
    touch(c,2,800,400)
    assert c.read_u32(patched.gstate_va)==0


def test_no_timed_recovery_and_cancel(patched):
    c=make_rig(patched,Elf(patched.data))
    touch(c,1,80,50);timer(c,TIMER_ID);touch(c,4,80,50)
    assert c.read_u32(patched.gstate_va)==0
    assert 'backlightOff' not in names(c)
    touch(c,1,80,50);timer(c,TIMER_ID);touch(c,2,80,50);timer(c,TIMER_ID)
    assert c.read_u32(patched.gstate_va)==1
    assert names(c).count('backlightOn')==0
    touch(c,1,800,400)
    assert names(c).count('backlightOn')==1
    touch(c,2,800,400)
    assert c.read_u32(patched.gstate_va)==0


@pytest.fixture(scope='module')
def runtime(patched):
    return apply(enable_rx_log(patched.data))[0]


@pytest.mark.parametrize('value',range(0,101))
def test_brightness_only_two_lowest_normal_values(runtime,value):
    c=SoCore(runtime);c.uc.reg_write(UC_ARM_REG_R5,value)
    c.exit_at(0x121554,'setter');c.call(0x121550)
    assert c.passthrough[2]=={40:38,41:40}.get(value,value)
    assert c.uc.reg_read(UC_ARM_REG_R5)==value  # persisted setting remains unchanged


@pytest.mark.parametrize('enabled,size,length,opened,expected',[
    (True,0,3,True,True),(False,0,3,True,False),
    (True,4194303,3,True,False),(True,4194263,3,True,True),
    (True,0,4097,True,False),(True,0,3,False,False),
])
def test_rx_native_file_guard(runtime,enabled,size,length,opened,expected):
    c=SoCore(runtime);e=Elf(runtime);chunks=[]
    c.stub(e.plt_stub('__android_log_print'),'log',ret=0)
    c.stub(e.plt_stub('access'),'access',ret=0 if enabled else -1)
    c.stub(e.plt_stub('fopen'),'open',ret=0x60000000 if opened else 0)
    c.stub(e.plt_stub('fseek'),'seek',ret=0)
    c.stub(e.plt_stub('ftell'),'size',ret=size)
    c.stub(e.plt_stub('time'),'time',ret=1800000000)
    c.stub(e.plt_stub('fprintf'),'timestamp',ret=21)
    def write(ptr,unit,count):
        chunks.append(bytes(c.uc.mem_read(ptr,unit*count)));return count
    c.stub(e.plt_stub('fwrite'),'write',fn=write)
    c.stub(e.plt_stub('fclose'),'close',ret=0)
    ptr=c.write_scratch(b'AA 55 03 \0');c.uc.reg_write(UC_ARM_REG_R9,length)
    hook=e.sym('_Z13parseProtocoliPKhj')+0x1dc
    c.exit_at(hook+4,'continue');c.call(hook,r3=ptr)
    assert c.passthrough[0]=='continue'
    assert chunks==([b'AA 55 03 ',b'\n'] if expected else [])
    assert any(x[0]=='timestamp' and x[3]==1800000000 for x in c.calls)==expected


def test_timestamped_native_capture_parses():
    from mods.canbus_diagnostics import rx_bytes
    assert rx_bytes('[1800000000] zkgui: AA 55 03 \n')==bytes.fromhex('AA 55 03')
