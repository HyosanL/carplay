from pathlib import Path
import struct
import pytest
from emu.arm_so import SoCore,BASE,SCRATCH
from mods.elf32 import Elf
from mods.carplay_location_trace import apply,ROUTE_SITES
from unicorn.arm_const import UC_ARM_REG_R4,UC_ARM_REG_R7,UC_ARM_REG_R8,UC_ARM_REG_CPSR

def probe(tag, *, gate=True,message=0xfffb,caller=0x13004,quota=0,full_transport=False):
    data,labels=apply(Path('build/base_ota/lib/libiap.so').read_bytes(),callback_trace=True,route_trace=True)
    e=Elf(data);c=SoCore(data);writes=[]
    errno=SCRATCH+1024;c.uc.mem_write(errno,struct.pack('<I',41))
    c.stub(e.plt_stub('__errno_location'),'errno',ret=errno)
    c.stub(e.plt_stub('open'),'open',fn=lambda p,flags,x:7 if gate else -1)
    def read(fd,dest,size):c.uc.mem_write(dest,struct.pack('<I',123));return 4
    def write(fd,src,size):writes.append(bytes(c.uc.mem_read(src,size)));return size
    c.stub(e.plt_stub('read'),'read',fn=read);c.stub(e.plt_stub('write'),'write',fn=write)
    c.stub(e.plt_stub('close'),'close',ret=0)
    c.write_u32(labels['token'],123);c.write_u32(labels['route_count'],quota)
    c.uc.reg_write(UC_ARM_REG_R8,message);c.uc.reg_write(UC_ARM_REG_R4,BASE+0x13ee0)
    c.uc.reg_write(UC_ARM_REG_R7,70)
    c.stub(0x13ee0,'transport',ret=17)
    site=dict((t,a) for a,t in ROUTE_SITES)[tag]
    c.exit_at(site+(8 if full_transport else 4),'resume');c.uc.reg_write(UC_ARM_REG_CPSR,0xa0000010)
    args={'r0':0x1d02,'r1':message,'r2':24,'r3':36}
    if tag==7:args['r0']=4
    if tag==13:args['r1']=17
    c.call(site,lr=BASE+caller,**args)
    assert c.passthrough[0]=='resume'
    assert c.uc.reg_read(UC_ARM_REG_R8)==message
    assert bytes(c.uc.mem_read(errno,4))==struct.pack('<I',41)
    if tag not in (14,16):assert c.uc.reg_read(UC_ARM_REG_CPSR)&0xf0000000==0xa0000000
    return [struct.unpack('<4sIII',w) for w in writes],c,labels

@pytest.mark.parametrize('tag,expected',[(7,(4,24)),(8,(0xfffb,1)),(9,(0xfffb,0xfffb)),
 (10,(0xfffb,0x1d02)),(11,(0x1d02,24)),(12,(24,1)),(13,(17,36)),(14,(0xfffb,1)),
 (15,(24,1)),(16,(70,1)),(17,(0xfffb,0)),(18,(70,0x1d02))])
def test_metadata_and_original_replay(tag,expected):
    rows,c,_=probe(tag)
    assert rows==[(b'LCP1',tag,*expected)]
    if tag in (9,17):assert sum(x[0]=='transport' for x in c.calls)==1

@pytest.mark.parametrize('tag',[7,8,9,10,11,12,13,14,15,16,17,18])
def test_gate_closed_has_no_records(tag):assert not probe(tag,gate=False)[0]

@pytest.mark.parametrize('tag',[8,9,10,14])
def test_unrelated_control_messages_are_not_recorded(tag):assert not probe(tag,message=0xaa01)[0]

def test_other_tlv_callers_are_not_identification():assert not probe(13,caller=0x14500)[0]
def test_route_quota_is_bounded():assert not probe(8,quota=256)[0]
def test_route_quota_does_not_spend_location_quota():
    _,c,labels=probe(8)
    assert c.read_u32(labels['count'])==0 and c.read_u32(labels['route_count'])==1

@pytest.mark.parametrize('ident,mask,rate',[(1,1,1),(2,2,1),(3,4,4),(4,8,4),(5,16,4),(6,32,4),(7,64,2)])
def test_original_request_parser_maps_all_seven_ids(ident,mask,rate):
    c=SoCore(Path('build/base_ota/lib/libiap.so').read_bytes());ctx=SCRATCH+512
    c.uc.mem_write(ctx,bytes(28));c.stub(0x13f88,'context',ret=ctx);c.stub(0x19ac,'log',ret=0)
    c.call(0x140ec,r0=ident,r1=0,r2=0,r3=0)
    assert struct.unpack('<HH',bytes(c.uc.mem_read(ctx,4)))==(mask,rate)

def test_plan_does_not_promote_request_or_return_to_delivery():
    from tools.analyze_iap2_location import analyze
    rows=[(2,7,4),(8,0xfffb,1),(9,0xfffb,90),(10,0xfffb,90),(13,17,12)]
    r=analyze(b''.join(b'LCP1'+struct.pack('<III',*row) for row in rows))
    p=r['route_plan']
    assert p['fields']['gnss_fix']['requested']
    assert not p['fields']['vehicle_speed']['requested']
    assert p['location_transport_call_observed']
    assert not p['fields']['vehicle_heading']['capability_advertisement_verified']
    assert not r['location_delivery_verified']

def test_negative_return_and_unknown_ids_are_not_hidden():
    from tools.analyze_iap2_location import analyze
    r=analyze(b'LCP1'+struct.pack('<III',10,0xfffb,0xffffffff)+b'LCP1'+struct.pack('<III',7,99,0))
    assert r['records'][0]['return_raw_signed']==-1
    assert r['route_plan']['unknown_sentence_ids']=={'99':1}

def test_raw_path_and_cap_are_not_location_delivery():
    from tools.analyze_iap2_location import analyze
    r=analyze((b'LCP1'+struct.pack('<III',17,20,0))*256)
    assert r['route_plan']['raw_api_activity']=={'raw_transport_call':256}
    assert r['route_plan']['route_quota_saturation_possible']
    assert not r['route_plan']['location_transport_call_observed']
    assert not r['location_delivery_verified']

@pytest.mark.parametrize('tag,second,first_value',[(9,10,0xfffb),(17,18,70)])
def test_real_transport_call_then_return_probes_do_not_duplicate_send(tag,second,first_value):
    rows,c,_=probe(tag,full_transport=True)
    assert [row[1] for row in rows]==[tag,second]
    assert rows[1]==(b'LCP1',second,first_value,17)
    assert sum(x[0]=='transport' for x in c.calls)==1

def test_offline_audit_is_pinned_and_has_no_injection(tmp_path):
    from tools.audit_carplay_routes import audit
    report=audit()
    assert len(report['original_parser_execution'])==7
    assert not report['sensor_injection_enabled']
    target=tmp_path/'lib';target.mkdir();(target/'libiap.so').write_bytes(b'unknown')
    with pytest.raises(ValueError):audit(tmp_path)

def test_missing_request_is_unknown_and_parser_is_positive_evidence():
    from tools.analyze_iap2_location import analyze
    assert analyze(b'')['route_plan']['fields']['vehicle_speed']['requested'] is None
    r=analyze(b'LCP1'+struct.pack('<III',7,4,0))
    assert r['route_plan']['fields']['vehicle_speed']['requested'] is True

@pytest.mark.parametrize('tag',[7,8,11,12,13,15])
@pytest.mark.parametrize('gate',[False,True])
def test_entry_replay_matches_original_stack_and_registers(tag,gate):
    from emu.arm_so import STACK_BASE,STACK_SIZE
    from unicorn.arm_const import UC_ARM_REG_SP,UC_ARM_REG_R11,UC_ARM_REG_LR
    original=Path('build/base_ota/lib/libiap.so').read_bytes()
    site=dict((t,a) for a,t in ROUTE_SITES)[tag]
    _,patched,_=probe(tag,gate=gate)
    raw=SoCore(original)
    raw.uc.reg_write(UC_ARM_REG_R8,0xfffb)
    raw.uc.reg_write(UC_ARM_REG_R4,BASE+0x13ee0)
    raw.uc.reg_write(UC_ARM_REG_R7,70)
    raw.exit_at(site+4,'resume')
    args={'r0':0x1d02,'r1':17 if tag==13 else 0xfffb,'r2':24,'r3':36}
    if tag==7:args['r0']=4
    raw.call(site,lr=BASE+0x13004,**args)
    expected_sp=raw.uc.reg_read(UC_ARM_REG_SP)
    assert patched.uc.reg_read(UC_ARM_REG_SP)==expected_sp
    size=STACK_BASE+STACK_SIZE-0x100-expected_sp
    assert bytes(patched.uc.mem_read(expected_sp,size))==bytes(raw.uc.mem_read(expected_sp,size))
    from unicorn import arm_const as regs
    for reg in [getattr(regs,'UC_ARM_REG_R'+str(i)) for i in range(13)]+[UC_ARM_REG_LR]:
        assert patched.uc.reg_read(reg)==raw.uc.reg_read(reg)

def test_recovery_reproduces_pinned_r33_library():
    import hashlib
    from mods.carplay_location_trace_r33 import apply as legacy_apply
    data=Path('build/base_ota/lib/libiap.so').read_bytes()
    output,_=legacy_apply(data,callback_trace=True)
    assert hashlib.sha256(output).hexdigest()=='334a2fce9b5c6fcb7e35d5d0f9c44e07663ba3e85f0d33ba5824f51af3208226'
    for site,_ in ROUTE_SITES:
        assert output[site:site+4]==data[site:site+4]

@pytest.mark.parametrize('gate',[False,True])
@pytest.mark.parametrize('with_callback',[False,True])
def test_identification_tlv_whole_function_preserves_stack_args_and_return(gate,with_callback):
    from emu.arm_so import STACK_BASE,STACK_SIZE
    from unicorn import arm_const as regs
    original=Path('build/base_ota/lib/libiap.so').read_bytes()
    traced,_=apply(original,callback_trace=True,route_trace=True)
    def run(data):
        c=SoCore(data);e=Elf(data);length=[0];callbacks=[];writes=[]
        ctx=SCRATCH+256;obj=SCRATCH+512;buf=SCRATCH+768;source=SCRATCH+1024;errno=SCRATCH+1536
        c.uc.mem_write(ctx+0x24,struct.pack('<I',obj));c.uc.mem_write(source,b'abcdefghijkl')
        c.uc.mem_write(errno,struct.pack('<I',41))
        c.stub(e.plt_stub('__errno_location'),'errno',ret=errno)
        c.stub(e.plt_stub('open'),'open',ret=7 if gate else -1)
        def read(fd,dest,size):c.uc.mem_write(dest,struct.pack('<I',123));return 4
        c.stub(e.plt_stub('read'),'read',fn=read)
        def write(fd,src,size):writes.append(bytes(c.uc.mem_read(src,size)));return size
        c.stub(e.plt_stub('write'),'write',fn=write);c.stub(e.plt_stub('close'),'close',ret=0)
        c.stub(0x19ac,'app-log',ret=0);c.stub(0x1650,'buffer',fn=lambda a,b,d:buf+length[0])
        c.stub(0x1640,'length',fn=lambda a,b,d:length[0])
        def set_length(a,b,d):length[0]=b;return 0
        c.stub(0x1638,'set-length',fn=set_length);c.stub(0x1660,'capacity',ret=128)
        def copy(dest,src,size):c.uc.mem_write(dest,bytes(c.uc.mem_read(src,size)));return dest
        c.stub(0x1240,'copy',fn=copy)
        def callback(a,b,d):
            callbacks.append((a,b));c.uc.mem_write(buf+4,b'abcdefghijkl');length[0]=16;return 0
        c.stub(0x13ee0,'identity-callback',fn=callback)
        initial_sp=STACK_BASE+STACK_SIZE-0x100
        c.uc.mem_write(initial_sp,struct.pack('<II',BASE+0x13ee0 if with_callback else 0,0x12345678))
        preserved=[getattr(regs,'UC_ARM_REG_R'+str(i)) for i in range(4,12)]
        for i,reg in enumerate(preserved):c.uc.reg_write(reg,0x100+i)
        c.exit_at(0x13004,'returned-to-caller')
        c.call(0x1043c,lr=BASE+0x13004,r0=ctx,r1=17,r2=source,r3=12)
        assert c.passthrough and c.passthrough[0]=='returned-to-caller'
        assert c.uc.reg_read(regs.UC_ARM_REG_SP)==initial_sp
        assert [c.uc.reg_read(reg) for reg in preserved]==list(range(0x100,0x108))
        assert bytes(c.uc.mem_read(errno,4))==struct.pack('<I',41)
        return length[0],bytes(c.uc.mem_read(buf,16)),callbacks,writes
    raw=run(original);patched=run(traced)
    assert patched[:3]==raw[:3]
    assert patched[0]==16 and patched[1]==b'\x00\x10\x00\x11abcdefghijkl'
    assert len(patched[2])==int(with_callback)
    assert len(patched[3])==int(gate)
