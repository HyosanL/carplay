"""Original ARM bootstrap/cross-session pass-through, not RF hardware tests."""
import os,struct
from pathlib import Path
import pytest
from unicorn import UC_HOOK_CODE
from unicorn import arm_const as reg
from test_carplay_speed_runtime import rig,identity,request,sample
from tools.audit_bluetooth_bootstrap import local_symbol,reproduce
from mods.elf32 import Elf
from emu.arm_so import BASE,SCRATCH,SENTINEL,STACK_BASE,STACK_SIZE


def write(rig,label,value):rig[0].write_u32(rig[1][label],value)


def test_published_r41_foreign_close_stalls_before_checking_context():
    result=reproduce()
    assert result['cross_session_stall_reproduced'] and result['scheduler_yields']>100
    assert not result['device_cause_proven']


@pytest.mark.parametrize('active',[0,1])
def test_foreign_bluetooth_close_never_waits_for_carplay_lock(rig,active):
    c,l,env,ctx,*_=rig
    runtime=Elf(Path(os.environ['ID6_SPEED_RUNTIME_SO']).read_bytes())
    c.write_u32(l['runtime_base']+local_symbol(runtime,'busy'),1)
    write(rig,'context',ctx if active else 0);write(rig,'active',active)
    c.call(l['close'],r0=SCRATCH+16000,max_insns=10000)
    assert c.uc.reg_read(reg.UC_ARM_REG_PC)==SENTINEL
    assert not env['syscalls']
    # The real shared free entry also bypasses runtime lock/IO for foreign BT.
    c.exit_at(0x10258,'original_free_body')
    before=STACK_BASE+STACK_SIZE-0x100
    c.call(0x10254,r0=SCRATCH+16000,max_insns=10000)
    assert c.passthrough[0]=='original_free_body'
    assert c.uc.reg_read(reg.UC_ARM_REG_SP)==before-16
    assert not env['syscalls']


def test_no_syscall_io_or_runtime_entry_in_cold_boot_tick_wait_request(rig):
    c,l,env,ctx,parent,p,out,_=rig
    c.exit_at(0xbc00,'stock_tick');c.call(0xbbfc,max_insns=10000)
    assert c.passthrough[0]=='stock_tick' and not env['syscalls']
    cond,mutex,link=SCRATCH+13000,SCRATCH+13100,SCRATCH+13200
    c.stub(0x1408,'stock_wait',ret=17)
    c.uc.reg_write(reg.UC_ARM_REG_R4,link)
    c.exit_at(0x4534,'stock_wait_return');c.call(0x4530,r0=cond,r1=mutex,max_insns=10000)
    assert c.passthrough[0]=='stock_wait_return' and c.uc.reg_read(reg.UC_ARM_REG_R0)==17
    assert not env['syscalls']
    c.call(l['tick']);request(rig,ids=(1,2,3));c.call(l['close'],r0=ctx)
    assert not env['syscalls'] and not env['sent']


@pytest.mark.parametrize('mode',[0,1,2,4,255])
def test_bt_identity_actual_callsite_matches_stock_packet_and_stack(rig,mode):
    c,l,env,ctx,parent,p,out,_=rig
    c.uc.mem_write(parent+0xe8,struct.pack('<I',mode))
    packet=bytes.fromhex('404000121d01000600061d01000600071d00')
    c.uc.mem_write(p,packet);c.uc.mem_write(STACK_BASE+STACK_SIZE-0x100,bytes(4))
    c.uc.reg_write(reg.UC_ARM_REG_R4,BASE+0x13ee0)
    c.uc.reg_write(reg.UC_ARM_REG_R5,ctx);c.uc.reg_write(reg.UC_ARM_REG_R6,p)
    minimum=[STACK_BASE+STACK_SIZE-0x100]
    def stack(uc,at,size,unused):minimum[0]=min(minimum[0],uc.reg_read(reg.UC_ARM_REG_SP))
    c.uc.hook_add(UC_HOOK_CODE,stack)
    c.exit_at(0x109b4,'stock_identity_return')
    c.call(0x109b0,r0=p,r1=len(packet),r2=2,r3=parent,max_insns=10000)
    assert env['sent']==[packet] and not env['syscalls']
    assert minimum[0]>=STACK_BASE+STACK_SIZE-0x100-24
    assert c.uc.reg_read(reg.UC_ARM_REG_SP)==STACK_BASE+STACK_SIZE-0x100
    assert c.uc.reg_read(reg.UC_ARM_REG_LR)==BASE+0x109b4


def test_same_thread_transport_can_close_without_waiting_on_its_own_lock(rig):
    c,l,env,ctx,parent,p,out,_=rig
    callback=SCRATCH+20000
    # Real ARM transport body: push; load ctx/function; BLX close; return0.
    code=struct.pack('<8I',0xe92d4010,0xe59f000c,0xe59f400c,0xe12fff34,
                     0xe3a00000,0xe8bd8010,ctx,BASE+l['close'])
    c.uc.mem_write(callback,code);c.uc.mem_write(ctx+0x48,struct.pack('<I',callback))
    def watch(uc,at,size,unused):
        if at==callback:
            a=uc.reg_read(reg.UC_ARM_REG_R0);n=uc.reg_read(reg.UC_ARM_REG_R1)
            env['sent'].append(bytes(uc.mem_read(a,n)))
    c.uc.hook_add(UC_HOOK_CODE,watch)
    identity(rig);request(rig);sample(rig)
    c.call(l['tick'],max_insns=300000)
    assert len(env['sent'])==1 and c.read_u32(l['context'])==0 and c.read_u32(l['active'])==0
    assert 158 not in env['syscalls']
