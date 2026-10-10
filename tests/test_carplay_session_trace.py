from pathlib import Path
import struct
import pytest
from emu.arm_so import SoCore,BASE,SCRATCH
from mods.elf32 import Elf
from mods.carplay_location_trace import apply,SESSION_SITES
from unicorn import arm_const as regs


def execute(tag, *, gate=True, quota=0, token=123, mode=2, present=True, parent=True):
    original=Path('build/base_ota/lib/libiap.so').read_bytes()
    patched,labels=apply(original,callback_trace=True,route_trace=True,session_trace=True)
    core=SoCore(patched);raw=SoCore(original);site=dict((t,a) for a,t in SESSION_SITES)[tag]
    ctx=SCRATCH+256;sender=SCRATCH+1024;errno=SCRATCH+2048;writes=[]
    for c in (core,raw):
        c.uc.mem_write(ctx,bytes(512));c.uc.mem_write(sender,bytes(128))
        c.uc.mem_write(ctx+24,struct.pack('<I',sender if parent else 0))
        c.uc.mem_write(ctx+0x110,struct.pack('<I',mode))
        c.uc.mem_write(ctx+0xe8,struct.pack('<I',mode))
        c.uc.mem_write(ctx+0x118,struct.pack('<I',0xabcdef01 if present else 0))
        c.uc.mem_write(ctx+0xec,struct.pack('<I',0xabcdef01 if present else 0))
        c.uc.mem_write(sender+0x20,bytes([2]))
        c.uc.mem_write(sender+0x48,struct.pack('<I',0xabcdef01 if present else 0))
        c.uc.reg_write(regs.UC_ARM_REG_R4,ctx)
        c.uc.reg_write(regs.UC_ARM_REG_R5,sender)
        c.uc.reg_write(regs.UC_ARM_REG_R8,0xfffb)
        c.uc.reg_write(regs.UC_ARM_REG_CPSR,0xa0000010)
        c.exit_at(site+4,'resume')
    e=Elf(patched)
    core.uc.mem_write(errno,struct.pack('<I',41))
    core.stub(e.plt_stub('__errno_location'),'errno',ret=errno)
    core.stub(e.plt_stub('open'),'open',ret=7 if gate else 0xffffffff)
    def read(fd,dest,size):core.uc.mem_write(dest,struct.pack('<I',token));return 4
    def write(fd,src,size):writes.append(bytes(core.uc.mem_read(src,size)));return size
    core.stub(e.plt_stub('read'),'read',fn=read)
    core.stub(e.plt_stub('write'),'write',fn=write)
    core.stub(e.plt_stub('close'),'close',ret=0)
    core.write_u32(labels['token'],123);core.write_u32(labels['session_count'],quota)
    for c in (core,raw):
        c.call(site,r0=0,r1=7,r2=19,r3=23)
        assert c.passthrough[0]=='resume'
    for reg in [getattr(regs,'UC_ARM_REG_R'+str(i)) for i in range(13)]+[regs.UC_ARM_REG_SP,regs.UC_ARM_REG_LR,regs.UC_ARM_REG_CPSR]:
        assert core.uc.reg_read(reg)==raw.uc.reg_read(reg),(tag,reg)
    assert bytes(core.uc.mem_read(errno,4))==struct.pack('<I',41)
    return [struct.unpack('<4sIII',w) for w in writes],core,labels


@pytest.mark.parametrize('tag', [19,20,21,22,23])
@pytest.mark.parametrize('gate', [False,True])
def test_session_probes_preserve_original_registers_flags_and_stack(tag,gate):
    rows,_,_=execute(tag,gate=gate)
    expected=(0xfffb,2) if tag==23 else (2,1)
    assert rows==[(b'LCP1',tag,*expected)] if gate else rows==[]


@pytest.mark.parametrize('tag', [19,20,21,22,23])
def test_session_cap_independent_of_route_and_location(tag):
    rows,c,l=execute(tag,quota=128)
    assert rows==[] and c.read_u32(l['count'])==0 and c.read_u32(l['route_count'])==0


def test_new_capture_token_resets_session_cap():
    assert len(execute(19,quota=128,token=124)[0])==1


def test_null_parent_is_not_dereferenced():
    assert execute(20,parent=False)[0]==[(b'LCP1',20,255,0)]


@pytest.mark.parametrize('tag',[19,21,22])
def test_large_unknown_mode_is_not_dumped(tag):
    assert execute(tag,mode=0x12345678,present=False)[0]==[(b'LCP1',tag,255,0)]


def test_parser_keeps_unknown_session_semantics_unverified():
    from tools.analyze_iap2_location import analyze
    report=analyze(b'LCP1'+struct.pack('<III',20,2,1))
    assert not report['session_metadata'][0]['active_wifi_verified']
    assert not report['location_delivery_verified']


def test_existing_r35_bytes_unchanged_without_new_option():
    import hashlib
    data,_=apply(Path('build/base_ota/lib/libiap.so').read_bytes(),callback_trace=True,route_trace=True)
    assert hashlib.sha256(data).hexdigest()=='4231fca11b50e4e28751238bd352198cf490f3c260d64f1cf00cc63043de1c87'


def test_r36_whole_control_sender_gate_off_matches_original():
    from tools.audit_iap_control_sender import control_fixture
    original=Path('build/base_ota/lib/libiap.so').read_bytes()
    patched,_=apply(original,callback_trace=True,route_trace=True,session_trace=True)
    assert control_fixture(data=patched)==control_fixture()
