from pathlib import Path
import struct
import pytest
from unicorn.arm_const import UC_ARM_REG_R4,UC_ARM_REG_R5,UC_ARM_REG_R8,UC_ARM_REG_SP
from mods.id6_gauges import patch,SPEED_SITES,RPM_SITES,INIT_SPEED_SITES,INIT_RPM_SITES
from mods.patch_screenoff import build
from mods.elf32 import Elf
from emu.arm_so import SoCore


@pytest.fixture(scope='module')
def binary():
    return patch(build(Path('build/base_ota/lib/libzkgui.so').read_bytes(),screen_v5=True).data)[0]


@pytest.mark.parametrize('site',SPEED_SITES+RPM_SITES+INIT_SPEED_SITES+INIT_RPM_SITES)
@pytest.mark.parametrize('value',[0,1,49,50,99,100,254,255,999,3000,5999,6000,6500,8000,65535])
def test_native_bar_call_becomes_correct_bounded_needle(binary,site,value):
    c=SoCore(binary);e=Elf(binary);speed=site in SPEED_SITES+INIT_SPEED_SITES;result=[]
    packet=c.write_scratch(bytes(12)+bytes([min(value,255)])+bytes(1600))
    c.uc.mem_write(packet+0x5ec,struct.pack('<I',value))
    c.uc.reg_write(UC_ARM_REG_R4,packet if site in INIT_SPEED_SITES else value)
    c.uc.reg_write(UC_ARM_REG_R5,packet);c.uc.reg_write(UC_ARM_REG_R8,value)
    def fmt(ptr,formatptr,index):
        raw=bytes(c.uc.mem_read(formatptr,70)).split(b'\0')[0].decode()
        text=(raw%index).encode()+b'\0';c.uc.mem_write(ptr,text);return len(text)-1
    def picture(widget,path,_):
        result.append((widget,bytes(c.uc.mem_read(path,70)).split(b'\0')[0].decode()))
    c.stub(e.plt_stub('sprintf'),'sprintf',fn=fmt)
    c.stub(e.plt_stub('_ZN6ZKBase16setBackgroundPicEPKc'),'setpic',fn=picture)
    c.exit_at(site+4,'resume');c.call(site,r0=0x12345678)
    expected=min(value,255 if site in SPEED_SITES else 260)//2 if speed else min(value,6000)//50
    kind='speed' if speed else 'rpm'
    assert result==[(0x12345678,f'/id6/gauges/{kind}-{expected:03d}.png')]
    assert c.uc.reg_read(UC_ARM_REG_R8)==value
    assert c.uc.reg_read(UC_ARM_REG_R5)==packet
    assert c.passthrough[0]=='resume'


def test_unknown_binary_rejected(binary):
    data=bytearray(binary);struct.pack_into('<I',data,SPEED_SITES[0],0)
    with pytest.raises(AssertionError):patch(data)
