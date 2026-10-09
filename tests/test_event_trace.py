from pathlib import Path
import struct
from functools import lru_cache
import pytest
from unicorn.arm_const import UC_ARM_REG_CPSR,UC_ARM_REG_D0,UC_ARM_REG_FPSCR,UC_ARM_REG_FPEXC,UC_ARM_REG_C1_C0_2
from unicorn.arm_const import UC_ARM_REG_SP, UC_ARM_REG_LR, UC_ARM_REG_R12
from mods.elf32 import Elf
from mods.event_trace import apply
from emu.arm_so import SoCore,STACK_BASE,STACK_SIZE


@lru_cache(maxsize=1)
def candidate():
    from mods.patch_screenoff import build
    data=Path('build/base_ota/lib/libzkgui.so').read_bytes()
    return apply(build(data).data,0x500000)


def test_log_wrapper_contiguous_va_and_original_return():
    data,labels=candidate();e=Elf(data);c=SoCore(data);seen=[]
    def trace(action,ptr,*unused):
        assert action==23
        priority,tag,fmt,va=struct.unpack('<IIII',c.uc.mem_read(ptr,16))
        seen.append((priority,tag,fmt,bytes(c.uc.mem_read(va,12))))
        return 1
    c.stub(0x500000,'trace',fn=trace)
    c.stub(e.plt_stub('__android_log_print'),'original',ret=71)
    # SoCore call initial stack is under our control; extra args at call SP.
    sp=STACK_BASE+STACK_SIZE-0x100;c.uc.mem_write(sp,struct.pack('<II',22,33))
    result=c.call(labels['call_0'],r0=4,r1=101,r2=102,r3=11)
    assert seen==[(4,101,102,struct.pack('<III',11,22,33))]
    assert c.calls[-1][0]=='original'
    assert result==71


def test_rx_before_filter_preserves_original_channel_behavior():
    data,labels=candidate();e=Elf(data);c=SoCore(data);seen=[]
    def trace(action,ptr,*unused):
        seen.append((action,struct.unpack('<IIII',c.uc.mem_read(ptr,16))))
        return 0
    c.stub(0x500000,'trace',fn=trace)
    c.exit_at(e.sym('_Z13parseProtocoliPKhj')+4,'original')
    c.call(labels['rx_entry'],r0=7,r1=100,r2=200,r3=300)
    assert seen==[(25,(7,100,200,300))]
    assert c.passthrough[1:]==(7,100)


def test_tx_first_pc_literal_relocated_exactly():
    data,labels=candidate();e=Elf(data);c=SoCore(data)
    c.stub(0x500000,'trace',ret=0)
    entry=e.sym('_Z14sendProtocolToihPKht');c.exit_at(entry+4,'original')
    c.call(labels['tx_entry'],r0=5,r1=222,r2=100,r3=3)
    assert c.passthrough[1:]==(5,222)
    assert c.uc.reg_read(UC_ARM_REG_R12)==e.u32(entry+8+0xd4)


def test_wire_entry_preserves_arguments_and_original_stack_push():
    data,labels=candidate();e=Elf(data);c=SoCore(data);seen=[]
    def trace(action,ptr,*unused):
        seen.append((action,struct.unpack('<IIII',c.uc.mem_read(ptr,16))))
        return 0
    c.stub(0x500000,'trace',fn=trace)
    entry=e.sym('_ZN11UartContext4sendEPKhj');c.exit_at(entry+4,'original')
    before=STACK_BASE+STACK_SIZE-0x100
    c.call(labels['wire_entry'],r0=101,r1=102,r2=9,r3=104)
    assert seen==[(29,(101,102,9,104))]
    assert c.passthrough[1:]==(101,102)
    assert c.uc.reg_read(UC_ARM_REG_SP)==before-16


def test_display_wrapper_preserves_arguments():
    data,labels=candidate();e=Elf(data);c=SoCore(data);seen=[]
    def trace(action,ptr,*unused):
        seen.append((action,struct.unpack('<IIIIII',c.uc.mem_read(ptr,24))))
        return 0
    c.stub(0x500000,'trace',fn=trace)
    c.stub(e.plt_stub('_ZN16BrightnessHelper13setBrightnessEi'),'setter',ret=19)
    c.call(labels['call_1'],r0=100,r1=38,r2=200,r3=300)
    assert seen[0][0]==26 and seen[0][1][0]==1
    assert seen[0][1][2:]==(100,38,200,300)
    assert c.calls[-1]==('setter',100,38,200)


@pytest.mark.parametrize('flags',[0x60000000,0x80000000])
@pytest.mark.parametrize('site',[0x1189e4,0x1189f8,0x267f8c,0x267fa0,0x267fb8,0x267fd0,0x2680bc,0x2680d8,0x268174,0x268230,0x268254,0x268364,0x269c0c,0x269cb0,0x269cc8,0x2754c4,0x2754d8,0x275068,0x27507c,0x2756dc,0x2756f0,0x26b51c,0x26b654,0x26b660])
def test_branch_probe_preserves_flags_registers_and_vfp(site,flags):
    data,labels=candidate();e=Elf(data);c=SoCore(data);word=Elf(Path('build/base_ota/lib/libzkgui.so').read_bytes()).u32(site)
    c.uc.reg_write(UC_ARM_REG_FPEXC,1<<30)
    c.uc.reg_write(UC_ARM_REG_D0,0x1122334455667788);c.uc.reg_write(UC_ARM_REG_FPSCR,0)
    cpsr=c.uc.reg_read(UC_ARM_REG_CPSR);c.uc.reg_write(UC_ARM_REG_CPSR,(cpsr&0x0fffffff)|flags)
    def trace(action,ptr,*unused):
        assert action==27
        saved=struct.unpack('<17I',c.uc.mem_read(ptr,68));assert saved[0]==site and saved[1]&0xf0000000==flags
        c.uc.reg_write(UC_ARM_REG_CPSR,(cpsr&0x0fffffff)|(~flags&0xf0000000))
        c.uc.reg_write(UC_ARM_REG_D0,0);c.uc.reg_write(UC_ARM_REG_FPSCR,1<<22)
        return -1
    c.stub(0x500000,'trace',fn=trace)
    off=word&0xffffff
    if off&0x800000:off-=1<<24
    target=site+8+off*4;c.exit_at(target,'taken');c.exit_at(site+4,'fallthrough')
    c.call(labels[f'branch_{site:x}'],r0=12,r1=34)
    cond=word>>28
    expected=(bool(flags&0x40000000) if cond==0 else not bool(flags&0x40000000) if cond==1 else not bool(flags&0x80000000))
    assert c.passthrough==('taken' if expected else 'fallthrough',12,34)
    assert c.uc.reg_read(UC_ARM_REG_D0)==0x1122334455667788
    assert c.uc.reg_read(UC_ARM_REG_FPSCR)==0
