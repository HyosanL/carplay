"""Actual embedded ARM runtime/hooks + original CarPlay packet copier.

Synthetic syscalls/transport only: no physical phone receipt assertion.
"""
import os,struct
from pathlib import Path
import pytest
from unicorn import UC_HOOK_INTR
from unicorn import arm_const as reg
from emu.arm_so import SoCore,BASE,SCRATCH,STACK_BASE,STACK_SIZE
from mods.elf32 import Elf
from mods.carplay_location_trace import apply as passive
from mods.carplay_speed_patch import apply
from tools.audit_iap_session_delegate import carplay_copied_queue_fixture

@pytest.fixture
def rig():
    path=os.environ.get('ID6_SPEED_RUNTIME_SO')
    if not path:pytest.skip('Explicit Ubuntu compiled runtime required')
    raw=Path('build/base_ota/lib/libiap.so').read_bytes()
    traced,_=passive(raw,callback_trace=True,route_trace=True,session_trace=True,speed_runtime=True)
    patched,labels=apply(traced,Path(path).read_bytes());c=SoCore(patched)
    c.uc.reg_write(reg.UC_ARM_REG_CP_REG,(15,0,0,1,0,0,2,0xf00000))
    c.uc.reg_write(reg.UC_ARM_REG_FPEXC,0x40000000)
    env={'tid':100,'ms':1000,'snapshot':None,'status':None,'files':{},'sent':[],'syscalls':[],
         'yaw_snapshot':None,'yaw_status':None,'transport_return':0}
    ctx,parent,packet,out=[SCRATCH+i for i in (256,1024,2048,8192)]
    def w(p,v):c.uc.mem_write(p,struct.pack('<I',v))
    w(ctx,parent);w(ctx+0x48,BASE+0x13ee0);w(parent+0xe8,3)
    w(parent+0xec,0x1234);w(parent+0x104,ctx);c.uc.mem_write(ctx+0x20,b'\x02')
    def interrupt(uc,num,unused):
        n=uc.reg_read(reg.UC_ARM_REG_R7);a,b,d=[uc.reg_read(x) for x in (reg.UC_ARM_REG_R0,reg.UC_ARM_REG_R1,reg.UC_ARM_REG_R2)]
        env['syscalls'].append(n);result=0
        if n==224:result=env['tid']
        elif n==263:uc.mem_write(b,struct.pack('<ii',env['ms']//1000,(env['ms']%1000)*1000000))
        elif n==5:
            name=bytes(uc.mem_read(a,100)).split(b'\0',1)[0].decode()
            if name.endswith('vehicle-speed.bin'):result=20 if env['snapshot'] else -2
            elif name.endswith('carplay-speed.status'):result=21
            elif name.endswith('vehicle-yaw.bin'):result=22 if env['yaw_snapshot'] else -2
            elif name.endswith('carplay-yaw.status'):result=23
            else:raise AssertionError(name)
        elif n==3:
            assert (a,d) in ((20,32),(22,48))
            data=env['snapshot'] if a==20 else env['yaw_snapshot']
            uc.mem_write(b,data[:d]);result=min(len(data),d)
        elif n==4:
            assert (a,d) in ((21,32),(23,80))
            env['status' if a==21 else 'yaw_status']=struct.unpack('<'+str(d//4)+'I',bytes(uc.mem_read(b,d)));result=d
        elif n in (6,158):pass
        else:raise AssertionError(n)
        uc.reg_write(reg.UC_ARM_REG_R0,result&0xffffffff)
    c.uc.hook_add(UC_HOOK_INTR,interrupt)
    def send(p,n,s):
        assert s==2 and c.uc.reg_read(reg.UC_ARM_REG_R3)==parent
        assert bytes(c.uc.mem_read(c.uc.reg_read(reg.UC_ARM_REG_SP),4))==bytes(4)
        env['sent'].append(bytes(c.uc.mem_read(p,n)));return env['transport_return']
    c.stub(0x13ee0,'actual_transport_boundary',fn=send)
    return c,labels,env,ctx,parent,packet,out,patched

def identity(rig,mode=3,payload_size=0):
    c,l,env,ctx,parent,packet,out,_=rig
    c.uc.mem_write(parent+0xe8,struct.pack('<I',mode))
    def tlv(i,b):return struct.pack('>HH',len(b)+4,i)+b
    body=tlv(6,b'\x1d\x01')+tlv(7,b'\x1d\x00')+tlv(0,b'A'*payload_size)
    p=b'@@'+struct.pack('>HH',6+len(body),0x1d01)+body;c.uc.mem_write(packet,p)
    n=c.call(l['identity'],r0=ctx,r1=packet,r2=len(p),r3=out,max_insns=200000)
    if n:c.call(l['identity_done'],r0=ctx,r1=0,r2=n,max_insns=200000)
    return bytes(c.uc.mem_read(out,n))

def request(rig,ids=(4,),msg=0xfffa):
    c,l,_,ctx,_,p,_,_=rig;b=b''.join(struct.pack('>HH',4,i) for i in ids);c.uc.mem_write(p,b or b'\0')
    c.call(l['request'],r0=msg,r1=p,r2=len(b),r3=ctx,max_insns=200000)

def sample(rig,*,gear=0x33,kmh=36,ms=None,seq=1,valid=1):
    _,_,env,*_=rig;stamp=env['ms'] if ms is None else ms
    env['snapshot']=struct.pack('<8I',0x31505356,seq,stamp,kmh,gear,valid,123,0)

def test_embedded_pic_no_imports_large_identity_and_native_speed_to_original_queue(rig):
    p=identity(rig,payload_size=700);assert len(p)>700 and b'VehicleSpeed\0' in p
    assert b'\xff\xfb' in p and b'\xff\xfa' in p and b'\xff\xfc' in p
    request(rig);sample(rig)
    c,l,env,*_=rig;c.call(l['tick'],max_insns=200000)
    assert len(env['sent'])==1
    assert b',C,D,0,1,0.00,10.000*' in env['sent'][0]
    row=carplay_copied_queue_fixture(env['sent'][0])['enqueued'][0]
    assert row['bytes']==row['after_source_overwrite']==env['sent'][0].hex()
    assert env['status'][1:4]==(1,1,1)

@pytest.mark.parametrize('mode',[0,1,2,4,255])
def test_no_speed_advertisement_or_transport_for_non_carplay_modes(rig,mode):
    assert identity(rig,mode)==b'';request(rig);sample(rig)
    rig[0].call(rig[1]['tick']);assert rig[2]['sent']==[]

@pytest.mark.parametrize('gear',[0,0x31,0x35,0xff])
def test_unknown_gears_never_default_to_drive(rig,gear):
    identity(rig);request(rig);sample(rig,gear=gear)
    rig[0].call(rig[1]['tick']);assert rig[2]['sent']==[]

@pytest.mark.parametrize('gear,letter',[(0x34,b'P'),(0x32,b'R'),(0x33,b'D')])
def test_user_confirmed_gear_map(rig,gear,letter):
    identity(rig);request(rig);sample(rig,gear=gear)
    rig[0].call(rig[1]['tick'],max_insns=200000)
    assert b',C,'+letter+b',0,' in rig[2]['sent'][0]

def test_requests_stop_stale_wrong_thread_reconnect_and_1hz(rig):
    c,l,env,ctx,*_=rig;identity(rig);sample(rig);request(rig,ids=(1,2,3))
    c.call(l['tick']);assert not env['sent']
    request(rig);env['tid']=101;c.call(l['tick']);assert not env['sent']
    env['tid']=100;sample(rig,ms=0);c.call(l['tick']);assert not env['sent']
    env['ms']=1300;sample(rig);c.call(l['tick'],max_insns=200000);assert len(env['sent'])==1
    env['ms']=1500;sample(rig,seq=2);c.call(l['tick']);assert len(env['sent'])==1
    request(rig,ids=(),msg=0xfffc);env['ms']=2500;sample(rig,seq=3);c.call(l['tick']);assert len(env['sent'])==1
    request(rig);sample(rig,seq=4);c.call(l['tick'],max_insns=200000);assert len(env['sent'])==2
    c.call(l['close'],r0=ctx);env['ms']=3500;sample(rig,seq=5);c.call(l['tick']);assert len(env['sent'])==2

def test_timer_wait_only_on_authorized_owner_and_balanced_wake_counter(rig):
    c,l,env,_,_,_,_,_=rig;cond,mutex,link,api=[SCRATCH+i for i in (14000,14100,14200,14400)]
    c.uc.mem_write(api,struct.pack('<II',BASE+0x1408,BASE+0x1318))
    c.stub(0x1408,'original_wait',ret=17)
    calls=[]
    def timed(a,b,d):calls.append(struct.unpack('<ii',bytes(c.uc.mem_read(d,8))));return 110
    c.stub(0x1318,'original_timed_wait',fn=timed)
    def wait():return c.call(l['wait'],r0=cond,r1=mutex,r2=link,r3=api,max_insns=200000)
    assert wait()==17 and not calls
    identity(rig);request(rig);assert wait()==0 and calls==[(1,250000000)]
    assert struct.unpack('<I',bytes(c.uc.mem_read(link+28,4)))[0]==1
    env['tid']=101;assert wait()==17

def test_identity_real_arm_callsite_preserves_stack_callee_state_and_callback_flag(rig):
    c,l,env,ctx,parent,p,out,patched=rig
    # A real outgoing non-identity packet must pass through unchanged, even
    # when speed capability is active. Test original call ABI, not just core.
    opaque=b'@@\x00\x06\x1d\x02';c.uc.mem_write(p,opaque)
    sp=STACK_BASE+STACK_SIZE-0x100;c.uc.mem_write(sp,bytes(4))
    c.uc.reg_write(reg.UC_ARM_REG_R4,BASE+0x13ee0);c.uc.reg_write(reg.UC_ARM_REG_R5,ctx)
    c.uc.reg_write(reg.UC_ARM_REG_R6,p)
    c.exit_at(0x109b4,'resume');c.call(0x109b0,r0=p,r1=len(opaque),r2=2,r3=parent,max_insns=200000)
    assert env['sent']==[opaque] and c.uc.reg_read(reg.UC_ARM_REG_SP)==sp
    assert c.uc.reg_read(reg.UC_ARM_REG_R4)==BASE+0x13ee0 and c.uc.reg_read(reg.UC_ARM_REG_R5)==ctx
    assert c.uc.reg_read(reg.UC_ARM_REG_LR)==BASE+0x109b4

def test_actual_identity_callsite_rewrites_and_binds_then_actual_tick_hook_sends(rig):
    c,l,env,ctx,parent,p,out,patched=rig
    body=bytes.fromhex('000600061d01000600071d00')
    packet=b'@@'+struct.pack('>HH',6+len(body),0x1d01)+body;c.uc.mem_write(p,packet)
    sp=STACK_BASE+STACK_SIZE-0x100;c.uc.mem_write(sp,bytes(4))
    c.uc.reg_write(reg.UC_ARM_REG_R4,BASE+0x13ee0);c.uc.reg_write(reg.UC_ARM_REG_R5,ctx)
    c.uc.reg_write(reg.UC_ARM_REG_R6,p);c.exit_at(0x109b4,'resume')
    c.call(0x109b0,r0=p,r1=len(packet),r2=2,r3=parent,max_insns=200000)
    assert len(env['sent'])==1 and b'VehicleSpeed\0' in env['sent'][0]
    request(rig);sample(rig)
    c.uc.reg_write(reg.UC_ARM_REG_R5,1);c.exit_at(0xbc00,'tick_resume')
    c.call(0xbbfc,max_insns=200000)
    assert len(env['sent'])==2 and b',C,D,0,1,0.00,10.000*' in env['sent'][1]
    assert c.uc.reg_read(reg.UC_ARM_REG_SP)==sp

def test_original_control_factory_userdata_is_the_parent_not_an_invented_offset():
    from tools.audit_iap_control_sender import original
    c=SoCore(original());ctx,parent=SCRATCH+256,SCRATCH+1024
    c.stub(0xedc4,'module_flags',ret=16);alloc=iter([ctx,SCRATCH+2000])
    c.stub(0x1288,'alloc',fn=lambda n,a,b:next(alloc))
    c.stub(0x1354,'memset',fn=lambda p,x,n:(c.uc.mem_write(p,bytes([x])*n) or p))
    c.stub(0x15dc,'buf',ret=SCRATCH+3000);c.stub(0x124c,'mutex',ret=0)
    c.stub(0x19ac,'log',ret=0);c.stub(0xfbe4,'start',ret=0);c.stub(0xfd04,'modules',ret=0)
    c.uc.mem_write(STACK_BASE+STACK_SIZE-0x100,struct.pack('<5I',0,0,0,0,parent))
    assert c.call(0xff70,r0=1,r1=BASE+0x39bc,r2=0x7777,r3=0x8888)==ctx
    assert struct.unpack('<I',bytes(c.uc.mem_read(ctx,4)))[0]==parent
    assert struct.unpack('<I',bytes(c.uc.mem_read(ctx+0x48,4)))[0]==BASE+0x39bc
