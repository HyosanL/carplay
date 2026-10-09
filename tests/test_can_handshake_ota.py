"""Run the archived OTA sender/checks against passive mocks, never hardware."""
from pathlib import Path
import pytest
from emu.arm_so import SoCore,SCRATCH
from mods.elf32 import Elf


def test_oem_can_start_sender_produces_twos_complement_wire_frame():
    data=Path('build/base_ota/lib/libzkgui.so').read_bytes()
    e=Elf(data);c=SoCore(data);sent=[]
    c.uc.mem_map(0x500000,4096);c.uc.mem_write(0x500000,b'\x10\x04\x00')
    guard_slot=(0x118568+e.u32(0x118630)+e.u32(0x118634))&0xffffffff
    c.write_u32(guard_slot,SCRATCH+64)
    def copy(dest,source,size):
        c.uc.mem_write(dest,bytes(c.uc.mem_read(source,size)));return dest
    c.stub(e.plt_stub('memcpy'),'memcpy',fn=copy)
    def send(channel,pointer,size,*unused):
        sent.append((channel,bytes(c.uc.mem_read(pointer,size))))
        return 1
    c.stub(e.sym('_ZN11UartContext6sendToEiPKhj'),'send',fn=send)
    c.call(e.sym('_Z14sendProtocolToihPKht'),r0=5,r1=0x4c,r2=0x500000,r3=3)
    assert sent==[(5,bytes.fromhex('AA 55 00 05 4C 10 04 00 9B'))]


@pytest.mark.parametrize('status',[0,1,2,255])
def test_ota_can_status_requires_zero_without_bypass(status):
    data=Path('build/base_ota/lib/libzkgui.so').read_bytes();c=SoCore(data)
    pointer=0x500000;c.uc.mem_map(pointer,4096);c.uc.mem_write(pointer,b'\0'*12+bytes([status]))
    from unicorn.arm_const import UC_ARM_REG_R6
    c.uc.reg_write(UC_ARM_REG_R6,pointer)
    c.exit_at(0x26b664,'accepted');c.exit_at(0x26b290,'returned')
    c.call(0x26b658)
    assert c.passthrough[0]==('accepted' if status==0 else 'returned')


def test_de_zero_zero_is_not_an_update_start_reply():
    data=Path('build/base_ota/lib/libzkgui.so').read_bytes();c=SoCore(data)
    pointer=c.write_scratch(b'\0'*10+b'\0\0')
    from unicorn.arm_const import UC_ARM_REG_R6
    c.uc.reg_write(UC_ARM_REG_R6,pointer)
    c.exit_at(0x26b644,'start_reply');c.exit_at(0x26b290,'ignored')
    c.call(0x26b514)
    assert c.passthrough[0]=='ignored'
