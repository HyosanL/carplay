"""Execute cross-compiled sender on ARM, then original vendor raw sender.

Mocks replace transport only. No physical app patch, phone receipt or units proof.
Run with ID6_SPEED_CORE_SO pointing to build_carplay_speed_core's artifact.
"""
import os
import struct
from pathlib import Path
import pytest
from emu.arm_so import SoCore, BASE, SCRATCH, STACK_BASE, STACK_SIZE
from mods.elf32 import Elf
from tools.audit_iap_control_sender import raw_fixture
from tools.audit_iap_session_delegate import carplay_app_transport_fixture, carplay_copied_queue_fixture
from unicorn.arm_const import UC_ARM_REG_SP

@pytest.fixture
def rig():
    p=os.environ.get('ID6_SPEED_CORE_SO')
    if not p: pytest.skip('Explicit cross-compiled native artifact required')
    b=Path(p).read_bytes(); c,e=SoCore(b),Elf(b)
    # SoCore maps segments but is not a dynamic loader. Native static function
    # pointers in the GOT need the same RELATIVE relocation as ld.so applies.
    if '.rel.dyn' in e.sections:
        _,off,size=e.sections['.rel.dyn']
        for at in range(off,off+size,8):
            address,info=struct.unpack_from('<II',b,at)
            assert info&255==23, 'Unexpected import/relocation in freestanding core'
            c.write_u32(address,c.read_u32(address)+BASE)
    return c,e

def encode(rig,samples,gear='P',cap=512):
    c,e=rig; a,out,n=SCRATCH+256,SCRATCH+1024,SCRATCH+2048
    c.uc.mem_write(a,b''.join(struct.pack('<II',*s) for s in samples))
    c.uc.mem_write(STACK_BASE+STACK_SIZE-0x100,struct.pack('<II',cap,n))
    r=c.call(e.sym('id6_speed_packet'),r0=a,r1=len(samples),r2=ord(gear),r3=out,max_insns=100000)
    size=struct.unpack('<I',bytes(c.uc.mem_read(n,4)))[0]
    assert c.uc.reg_read(UC_ARM_REG_SP)==STACK_BASE+STACK_SIZE-0x100
    return r,bytes(c.uc.mem_read(out,size))

def test_arm_golden_then_original_vendor_raw_transport(rig):
    status,p=encode(rig,[(17877092,0),(17877252,0)])
    assert status==0
    assert p[10:]==b'$PASCD,17877.092,C,P,0,2,0.00,0.000,0.16,0.000*54\r\n\0'
    assert p[:2]==b'@@' and int.from_bytes(p[2:4],'big')==len(p)
    assert int.from_bytes(p[6:8],'big')==len(p)-6 and p[8:10]==b'\0\0'
    r=raw_fixture(payload=p)
    assert r['mock_packets_hex']==[p.hex()]
    assert raw_fixture(payload=p,gate=False)['mock_transport_count']==0
    assert raw_fixture(payload=p,callback=False)['mock_transport_count']==0
    # Execute actual app mode3 delegate and the unmocked original data copier.
    # These are separate emulation boundaries, not one physical phone session.
    assert carplay_app_transport_fixture(p)['calls'][0]['bytes']==p.hex()
    copied=carplay_copied_queue_fixture(p)['enqueued'][0]
    assert copied['bytes']==copied['after_source_overwrite']==p.hex()


def test_arm_carplay_owner_lifecycle_blocks_wrong_thread_and_old_generation(rig):
    c,e=rig; state,req,ret=SCRATCH+256,SCRATCH+1024,SCRATCH+2048
    sp=STACK_BASE+STACK_SIZE-0x100
    def ready(thread=7):
        c.uc.mem_write(sp,struct.pack('<II',1,31))
        return c.call(e.sym('id6_carplay_owner_ready'),r0=state,r1=thread,
                      r2=BASE+e.sym('id6_carplay_owner_init'),r3=0x5678)
    c.call(e.sym('id6_carplay_owner_init'),r0=state)
    assert ready()==0
    generation=struct.unpack('<I',bytes(c.uc.mem_read(state,4)))[0]
    c.uc.mem_write(req,bytes.fromhex('4040000afffa00040004'))
    assert c.call(e.sym('id6_carplay_owner_request'),r0=state,r1=8,r2=req,r3=10)==7
    assert c.call(e.sym('id6_carplay_owner_request'),r0=state,r1=7,r2=req,r3=10)==0
    c.uc.mem_write(sp,struct.pack('<II',36,ord('D')))
    assert c.call(e.sym('id6_carplay_owner_sample'),r0=state,r1=7,r2=generation,r3=1000)==0
    rows=[]
    def send(obj,p,n):
        assert obj==0x5678
        rows.append(bytes(c.uc.mem_read(p,n)))
        return 0
    # Initialized once before replacing init with the synthetic transport.
    # Encoder/request/owner functions continue to execute unmodified ARM code.
    target=e.sym('id6_carplay_owner_init')
    c.stub(target,'mock_SendiAPMessage',fn=send)
    c.uc.ctl_remove_cache(BASE+target,BASE+target+128)
    assert c.call(e.sym('id6_carplay_owner_tick'),r0=state,r1=8,r2=1000,r3=ret)==7
    assert c.call(e.sym('id6_carplay_owner_tick'),r0=state,r1=7,r2=1000,r3=ret,max_insns=100000)==0
    assert len(rows)==1
    assert carplay_copied_queue_fixture(rows[0])['enqueued'][0]['bytes']==rows[0].hex()
    assert c.call(e.sym('id6_carplay_owner_close'),r0=state,r1=8)==7
    assert c.call(e.sym('id6_carplay_owner_close'),r0=state,r1=7)==0
    assert ready(8)==0
    c.uc.mem_write(sp,struct.pack('<II',36,ord('D')))
    assert c.call(e.sym('id6_carplay_owner_sample'),r0=state,r1=8,r2=generation,r3=2000)==7

def test_arm_decoded_vehicle_frame_bridge_to_carplay_queue(rig):
    c,e=rig; state,req,obs,payload,ret=[SCRATCH+i for i in (256,1024,2048,2304,2560)]
    sp=STACK_BASE+STACK_SIZE-0x100
    c.call(e.sym('id6_carplay_owner_init'),r0=state)
    c.uc.mem_write(sp,struct.pack('<II',1,31))
    target=e.sym('id6_carplay_owner_init')
    assert c.call(e.sym('id6_carplay_owner_ready'),r0=state,r1=7,r2=BASE+target,r3=0x5678)==0
    generation=struct.unpack('<I',bytes(c.uc.mem_read(state,4)))[0]
    c.uc.mem_write(req,bytes.fromhex('4040000afffa00040004'))
    assert c.call(e.sym('id6_carplay_owner_request'),r0=state,r1=7,r2=req,r3=10)==0
    def vehicle(data,*,channel=5,kind=0xd0,gear='D',verified=1,thread=7,gen=None,ms=1000):
        c.uc.mem_write(payload,data)
        c.uc.mem_write(obs,struct.pack('<8I',generation if gen is None else gen,ms,
            channel,kind,payload,len(data),ord(gear),verified))
        return c.call(e.sym('id6_carplay_owner_vehicle'),r0=state,r1=thread,r2=obs)
    assert vehicle(bytes.fromhex('435c0320'))==10 # RPM never becomes speed
    assert vehicle(bytes.fromhex('435524'),channel=4)==10
    assert vehicle(bytes.fromhex('435524'),thread=8)==7
    assert vehicle(bytes.fromhex('435524'),gen=generation-1)==7
    assert vehicle(bytes.fromhex('435524'),verified=0)==2
    assert vehicle(bytes.fromhex('435524'),gear='?')==7
    assert vehicle(bytes.fromhex('43552400'))==7
    assert vehicle(bytes.fromhex('435524'))==0
    rows=[]
    def send(obj,p,n):
        assert obj==0x5678
        rows.append(bytes(c.uc.mem_read(p,n)))
        return 0
    c.stub(target,'mock_SendiAPMessage',fn=send)
    c.uc.ctl_remove_cache(BASE+target,BASE+target+128)
    assert c.call(e.sym('id6_carplay_owner_tick'),r0=state,r1=7,r2=1000,r3=ret,max_insns=100000)==0
    assert b',D,0,1,0.00,10.000*' in rows[0]
    assert carplay_app_transport_fixture(rows[0])['calls'][0]['bytes']==rows[0].hex()
    assert carplay_copied_queue_fixture(rows[0])['enqueued'][0]['bytes']==rows[0].hex()

@pytest.mark.parametrize('count',[1,2,8,16])
@pytest.mark.parametrize('gear',list('PRND'))
def test_arm_sentence_bounds_checksum_and_data(rig,count,gear):
    status,p=encode(rig,[(10000+i*100,10000+i) for i in range(count)],gear)
    assert status==0
    sentence=p[10:-1]; body,check=sentence[1:].split(b'*')
    value=0
    for b in body: value^=b
    assert check==f'{value:02X}\r\n'.encode()
    assert f',C,{gear},0,{count},'.encode() in body

@pytest.mark.parametrize('samples,gear,capacity,expected',[
    ([(1,0)],'?',512,7), ([(1,0),(1,0)],'P',512,7),
    ([(1,0),(2002,0)],'P',512,5), ([(1,70835)],'P',512,7),
    ([(1,0)],'P',12,8),
])
def test_arm_invalid_data_never_builds_packet(rig,samples,gear,capacity,expected):
    r,p=encode(rig,samples,gear,capacity)
    assert r==expected and p==b''

def test_arm_native_session_tick_calls_transport_and_disconnect_clears(rig):
    c,e=rig; state=SCRATCH+256; req=SCRATCH+1024; ret=SCRATCH+2048
    c.call(e.sym('id6_speed_init'),r0=state)
    c.uc.mem_write(STACK_BASE+STACK_SIZE-0x100,struct.pack('<II',1,31))
    c.call(e.sym('id6_speed_connect'),r0=state,r1=BASE+e.sym('id6_speed_request'),r2=123,r3=2)
    c.uc.mem_write(req,bytes.fromhex('4040000afffa00040004'))
    assert c.call(e.sym('id6_speed_request'),r0=state,r1=req,r2=10)==0
    c.uc.mem_write(STACK_BASE+STACK_SIZE-0x100,struct.pack('<I',ord('D')))
    assert c.call(e.sym('id6_speed_sample'),r0=state,r1=1,r2=1000,r3=36)==0
    # Requests were parsed before replacing that address with a transport mock.
    captured=[]
    def sink(p,n,session):
        from unicorn.arm_const import UC_ARM_REG_R3
        captured.append(bytes(c.uc.mem_read(p,n)))
        assert session==2 and c.uc.reg_read(UC_ARM_REG_R3)==123
        assert bytes(c.uc.mem_read(c.uc.reg_read(UC_ARM_REG_SP),4))==struct.pack('<I',1)
        return -7
    c.stub(e.sym('id6_speed_request'),'mock_sink',fn=sink)
    c.uc.ctl_remove_cache(BASE+e.sym('id6_speed_request'),BASE+e.sym('id6_speed_request')+308)
    assert c.call(e.sym('id6_speed_tick'),r0=state,r1=1000,r2=ret,max_insns=100000)==9
    assert len(captured)==1 and b',D,0,1,0.00,10.000*' in captured[0]
    assert bytes(c.uc.mem_read(ret,4))==struct.pack('<i',-7)
    c.call(e.sym('id6_speed_disconnect'),r0=state)
    assert c.call(e.sym('id6_speed_tick'),r0=state,r1=2000,r2=ret)==1


@pytest.mark.parametrize('packet',[
    bytes.fromhex('4040000afffa00040001'), # GPS request is NOT speed request.
    bytes.fromhex('4040000afffa00030004'), # TLV shorter than header.
    bytes.fromhex('4040000afffa00050004'), # Truncated value.
    bytes.fromhex('4040000bfffa0005000400'), # Speed marker must be empty.
    bytes.fromhex('4040000afffa00040004')+b'x', # Trailing data / length mismatch.
    bytes.fromhex('40400006fffc'),
])
def test_arm_request_validation_revokes_old_subscription(rig,packet):
    c,e=rig; state,req=SCRATCH+256,SCRATCH+1024
    c.call(e.sym('id6_speed_init'),r0=state)
    c.uc.mem_write(state+16,struct.pack('<I',1))
    c.uc.mem_write(state+20,struct.pack('<I',1))
    c.uc.mem_write(req,packet)
    assert c.call(e.sym('id6_speed_request'),r0=state,r1=req,r2=len(packet))!=0
    assert bytes(c.uc.mem_read(state+20,4))==bytes(4)


def test_arm_vendor_adapter_uses_original_three_argument_api(rig):
    c,e=rig; state,req,ret=SCRATCH+256,SCRATCH+1024,SCRATCH+2048
    c.call(e.sym('id6_vendor_speed_init'),r0=state)
    c.uc.mem_write(STACK_BASE+STACK_SIZE-0x100,struct.pack('<I',31))
    assert c.call(e.sym('id6_vendor_speed_bind'),r0=state,
        r1=BASE+e.sym('id6_speed_request'),r2=0x5678,r3=2)==0
    c.uc.mem_write(req,bytes.fromhex('4040000afffa00040004'))
    assert c.call(e.sym('id6_speed_request'),r0=state,r1=req,r2=10)==0
    generation=struct.unpack('<I',bytes(c.uc.mem_read(state,4)))[0]
    c.uc.mem_write(STACK_BASE+STACK_SIZE-0x100,struct.pack('<I',ord('D')))
    assert c.call(e.sym('id6_speed_sample'),r0=state,r1=generation,r2=1000,r3=36)==0
    rows=[]
    def vendor(handle,p,n):
        assert handle==0x5678
        rows.append(bytes(c.uc.mem_read(p,n)))
        return -7
    c.stub(e.sym('id6_speed_request'),'mock_vendor_raw_api',fn=vendor)
    c.uc.ctl_remove_cache(BASE+e.sym('id6_speed_request'),BASE+e.sym('id6_speed_request')+308)
    assert c.call(e.sym('id6_speed_tick'),r0=state,r1=1000,r2=ret,max_insns=100000)==9
    assert len(rows)==1 and b',D,0,1,0.00,10.000*' in rows[0]
    assert raw_fixture(payload=rows[0])['mock_packets_hex']==[rows[0].hex()]
    c.call(e.sym('id6_vendor_speed_unbind'),r0=state)
    assert bytes(c.uc.mem_read(state+184,8))==bytes(8)
    assert c.call(e.sym('id6_speed_tick'),r0=state,r1=2000,r2=ret)==1


def tlvs(data):
    rows=[]; at=0
    while at<len(data):
        n,k=struct.unpack_from('>HH',data,at)
        assert n>=4 and at+n<=len(data)
        rows.append((k,data[at+4:at+n])); at+=n
    return rows


def parameter(k,p): return struct.pack('>HH',len(p)+4,k)+p


def identity(sent=b'\xaa\x01',received=b'\xaa\x00',extra=b''):
    body=parameter(0,b'original-name\0')+parameter(6,sent)+parameter(7,received)+parameter(24,b'opaque-transport')+extra
    return b'@@'+struct.pack('>HH',len(body)+6,0x1d01)+body


def augment(rig,packet,*,proofs=15,cap=512,overlap=False):
    c,e=rig; src,out,length=SCRATCH+256,SCRATCH+1024,SCRATCH+2048
    c.uc.mem_write(src,packet); c.uc.mem_write(length,struct.pack('<I',999))
    if overlap:out=src+1
    c.uc.mem_write(STACK_BASE+STACK_SIZE-0x100,struct.pack('<II',length,proofs))
    r=c.call(e.sym('id6_speed_identification'),r0=src,r1=len(packet),r2=out,r3=cap,max_insns=100000)
    n=struct.unpack('<I',bytes(c.uc.mem_read(length,4)))[0]
    assert c.uc.reg_read(UC_ARM_REG_SP)==STACK_BASE+STACK_SIZE-0x100
    return r,bytes(c.uc.mem_read(out,n))


@pytest.mark.parametrize('sent',[b'\xaa\x01',b'\xaa\x01\xff\xfb'])
@pytest.mark.parametrize('received',[b'\xaa\x00',b'\xff\xfa',b'\xff\xfa\xff\xfc'])
def test_arm_speed_only_advertisement_preserves_identity_and_deduplicates_messages(rig,sent,received):
    original=identity(sent,received); r,out=augment(rig,original)
    assert r==0 and out[:2]==b'@@' and int.from_bytes(out[2:4],'big')==len(out)
    before=dict(tlvs(original[6:])); after=dict(tlvs(out[6:]))
    assert after[0]==before[0] and after[24]==before[24]
    assert after[6].count(b'\xff\xfb')==1
    assert after[7].count(b'\xff\xfa')==after[7].count(b'\xff\xfc')==1
    component=dict(tlvs(after[22]))
    assert component=={0:b'\0\0',1:b'VehicleSpeed\0',20:b''}
    assert 17 not in component and 18 not in component
    assert carplay_copied_queue_fixture(out)['enqueued'][0]['bytes']==out.hex()


@pytest.mark.parametrize('proofs',[0,1,7,14,31])
def test_arm_advertisement_never_enabled_without_all_source_proofs(rig,proofs):
    assert augment(rig,identity(),proofs=proofs)==(2,b'')


@pytest.mark.parametrize('packet',[
    b'@@\0\x06\xff\xfb',
    identity(sent=b'x'),
    identity(extra=parameter(6,b'\0\0')),
    identity(extra=parameter(22,b'')),
    identity(extra=b'\0\x03\0\x22'),
    identity()[:-1],
])
def test_arm_rejects_malformed_or_conflicting_identity(rig,packet):
    assert augment(rig,packet)==(7,b'')


def test_arm_identity_buffer_bounds_and_aliasing(rig):
    assert augment(rig,identity(),cap=8)==(8,b'')
    assert augment(rig,identity(),overlap=True)==(7,b'')
