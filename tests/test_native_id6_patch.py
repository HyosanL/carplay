from pathlib import Path
import pytest
from unicorn.arm_const import UC_ARM_REG_R4,UC_ARM_REG_R5
from emu.arm_so import SoCore,BASE
from mods.elf32 import Elf
from mods.patch_screenoff import build,TIMER_ID
from mods.native_id6_patch import apply
from test_screenoff_patch import make_rig,touch,timer,names,THIS


@pytest.fixture(scope='module')
def native():
    original=Path('build/base_ota/lib/libzkgui.so').read_bytes()
    screen=build(original,diag=True,screen_v5=True,screen_native=True)
    data,labels=apply(screen.data,original,screen)
    screen.data=data
    return screen,labels,Elf(data)


@pytest.mark.parametrize('action',range(1,6))
def test_cached_dispatch_restores_callee_saved_registers(native,action):
    screen,labels,e=native;c=SoCore(screen.data)
    fake=e.sym('_Z15getProtocolDatav');c.write_u32(labels['cache'],BASE+fake)
    c.stub(fake,'helper',ret=1)
    c.uc.reg_write(UC_ARM_REG_R4,0x4444);c.uc.reg_write(UC_ARM_REG_R5,0x5555)
    assert c.call(labels['dispatch'],r0=action,r1=THIS)==1
    assert c.calls==[('helper',action,THIS,BASE+e.plt_stub('dlsym'))]
    assert c.uc.reg_read(UC_ARM_REG_R4)==0x4444
    assert c.uc.reg_read(UC_ARM_REG_R5)==0x5555


def test_native_blank_and_wake_never_call_screen_suspend_api(native):
    screen,labels,e=native;c=make_rig(screen,e)
    c.stub(labels['dispatch'],'native',ret=1)
    touch(c,1,80,50);timer(c,TIMER_ID);touch(c,2,80,50)
    assert ('native',4,THIS) == c.calls[0][:3]
    assert c.read_u32(screen.gstate_va)==1
    assert 'backlightOff' not in names(c) and 'system' not in names(c)
    touch(c,1,800,400)
    assert any(x[:3]==('native',5,THIS) for x in c.calls)
    assert 'backlightOn' not in names(c) and 'system' not in names(c)
    touch(c,2,800,400);assert c.read_u32(screen.gstate_va)==0


def test_missing_helper_does_not_trap_screen_blank(native):
    screen,labels,e=native;c=make_rig(screen,e)
    c.stub(labels['dispatch'],'native',ret=0)
    touch(c,1,80,50);timer(c,TIMER_ID);touch(c,2,80,50)
    assert c.read_u32(screen.gstate_va)==0


def test_helper_loader_failure_is_safe(native):
    screen,labels,e=native;c=SoCore(screen.data)
    c.stub(e.plt_stub('dlsym'),'dlsym',ret=0)
    c.stub(e.plt_stub('fopen'),'failure_status',ret=0)
    assert c.call(labels['dispatch'],r0=4,r1=THIS)==0
    assert c.read_u32(labels['cache'])==0


def test_cold_loader_finds_helper_next_to_actual_app_library(native):
    screen,labels,e=native;c=SoCore(screen.data)
    info_function=e.plt_stub('access');entry=e.sym('_Z15getProtocolDatav')
    owner=c.write_scratch(b'/mnt/extsd/temp/lib/libzkgui.so\0')
    def string(address):
        raw=bytearray()
        while len(raw)<512:
            byte=c.uc.mem_read(address+len(raw),1)[0]
            if not byte:return bytes(raw)
            raw.append(byte)
        raise AssertionError('Unterminated string')
    def sym(handle,name,unused):
        return BASE+info_function if string(name)==b'dladdr' else BASE+entry
    def info(address,output,unused):
        import struct
        c.uc.mem_write(output,struct.pack('<4I',owner,0,0,0));return 1
    def load(path,flags,unused):
        assert string(path)==b'/mnt/extsd/temp/lib/libid6native.so'
        assert flags==2;return 1
    c.stub(e.plt_stub('dlsym'),'dlsym',fn=sym)
    c.stub(info_function,'dladdr',fn=info)
    c.stub(e.plt_stub('dlopen'),'dlopen',fn=load)
    c.stub(entry,'helper',ret=1)
    assert c.call(labels['dispatch'],r0=1,r1=0)==1
    assert c.read_u32(labels['cache'])==BASE+entry


def test_failed_wake_can_be_retried(native):
    screen,labels,e=native;c=make_rig(screen,e)
    calls=[]
    def helper(action,activity,resolver):
        calls.append(action)
        return 0 if calls==[4,5] else 1
    c.stub(labels['dispatch'],'native',fn=helper)
    touch(c,1,80,50);timer(c,TIMER_ID);touch(c,2,80,50)
    touch(c,1,800,400);touch(c,2,800,400)
    assert c.read_u32(screen.gstate_va)==1
    touch(c,1,800,400);touch(c,2,800,400)
    assert calls==[4,5,5]
    assert c.read_u32(screen.gstate_va)==0
