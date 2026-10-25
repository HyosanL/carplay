"""Run the real ARM32 helper against the stock device directory/seek ABI.

Only synthetic in-memory libc results are supplied; no UART, USB or device.
Whole filesystem export/retry integration is separately covered by C harnesses.
"""
import argparse,hashlib,json,struct
from pathlib import Path
from unicorn import arm_const as arm
from emu.arm_so import SoCore,BASE,SCRATCH,SENTINEL
from mods.elf32 import Elf

OLD=Path('build/id6-r50-20261025-140516-9fd876/pack-tree/lib/libid6native.so')

def probe(raw,*,name_offset=19,file_size=57,legacy_seek=False,kind='file'):
    e=Elf(raw);c=SoCore(raw)
    c.uc.reg_write(arm.UC_ARM_REG_CP_REG,(15,0,0,1,0,0,2,0xf00000))
    c.uc.reg_write(arm.UC_ARM_REG_FPEXC,0x40000000)
    path=SCRATCH+0x1000;entry=SCRATCH+0x2000;c.uc.mem_write(path,b'/fixture\0')
    calls=[];read_count=0
    def text(p):return bytes(c.uc.mem_read(p,640)).split(b'\0',1)[0].decode()
    def opened(p,flags,mode):
        value=text(p);calls.append(dict(api='open',path=value,flags=flags))
        if value.rstrip('/')=='/fixture':return 3
        if value=='/fixture/.id6-tunnel-owned':
            if kind=='symlink':return -1
            return 3 if kind=='directory' else (-1 if flags&0x4000 else 4)
        return -1
    def readdir(p,a,b):
        nonlocal read_count
        if read_count==3:return 0
        name=(b'.',b'..',b'.id6-tunnel-owned')[read_count];read_count+=1
        data=bytearray(300);struct.pack_into('<QQHB',data,0,42,99,19+len(name)+1,8)
        data[name_offset:name_offset+len(name)+1]=name+b'\0';c.uc.mem_write(entry,bytes(data));return entry
    def seek(fd,padding,offset_low):
        sp=c.uc.reg_read(arm.UC_ARM_REG_SP);high=c.uc.reg_read(arm.UC_ARM_REG_R3)
        whence=struct.unpack('<I',c.uc.mem_read(sp,4))[0]
        calls.append(dict(api='lseek',fd=fd,r1=padding,r2=offset_low,r3=high,stack_whence=whence))
        if legacy_seek:assert padding==0 and offset_low==2
        else:
            assert fd==4 and offset_low==0 and high==0 and whence==2,'ARM musl lseek ABI mismatch'
            c.uc.reg_write(arm.UC_ARM_REG_R1,(file_size>>32)&0xffffffff)
        return file_size&0xffffffff
    functions={'p_open':opened,'p_close':lambda *a:0,'p_opendir':lambda *a:5,
        'p_readdir':readdir,'p_closedir':lambda *a:0,'p_lseek':seek}
    for i,(name,fn) in enumerate(functions.items()):
        address=SCRATCH+0x3000+i*16;c.uc.mem_write(address,struct.pack('<I',0xe12fff1e))
        c.stub(address-BASE,name,fn=fn);c.write_u32(e.local_sym(name),address)
    accepted=c.call(e.local_sym('tunnel_archive_size'),r0=path,max_insns=100000)
    assert c.uc.reg_read(arm.UC_ARM_REG_PC)==SENTINEL,'ARM test did not return'
    return dict(accepted=accepted,name_offset=name_offset,file_size=file_size,kind=kind,io=calls)

def toggle_gate(raw,exported):
    e=Elf(raw);c=SoCore(raw)
    c.uc.reg_write(arm.UC_ARM_REG_CP_REG,(15,0,0,1,0,0,2,0xf00000));c.uc.reg_write(arm.UC_ARM_REG_FPEXC,0x40000000)
    for name,value in (('tunnel_mode',3),('tunnel_exported',exported),('tunnel_begin_ms',1234),('tunnel_generation',7)):
        c.write_u32(e.local_sym(name),value)
    # Use the actual public action88 dispatcher: the optimizer can inline
    # tunnel_toggle. Mark initialization complete to isolate the UI gate from
    # unrelated SDK/libc loading; no resolver is invoked by this path.
    c.write_u32(e.local_sym('resolve'),1)
    c.stub(e.local_sym('schedule'),'schedule',ret=0)
    result=c.call(e.sym('id6_native'),r0=88,r1=0,r2=0,max_insns=100000)
    assert c.uc.reg_read(arm.UC_ARM_REG_PC)==SENTINEL
    state={n:c.read_u32(e.local_sym(n)) for n in ('tunnel_mode','tunnel_pending','tunnel_begin_ms','tunnel_generation')}
    assert result==1 and state['tunnel_generation']==7
    if exported:assert state['tunnel_mode']==1 and state['tunnel_pending']==1 and state['tunnel_begin_ms']==0
    else:assert state['tunnel_mode']==3 and state['tunnel_pending']==0 and state['tunnel_begin_ms']==1234
    return dict(previous_exported=exported,**state)

def verify(helper,baseline=OLD):
    raw=Path(helper).read_bytes();old=Path(baseline).read_bytes()
    # Pin the actual shipped r50 helper through its published file manifest.
    manifest=json.loads(Path('releases/id6-v5-r50/manifest.json').read_text(encoding='utf8'))
    assert hashlib.sha256(old).hexdigest()==manifest['tree_sha256']['lib/libid6native.so']
    assert b'ID6-R51-MUSL-FILE-ABI-1' in raw
    old_bad=probe(old,name_offset=19,legacy_seek=True);old_control=probe(old,name_offset=11,legacy_seek=True)
    assert not old_bad['accepted'] and old_control['accepted']==1
    assert any(x.get('path')=='/fixture/' for x in old_bad['io'])
    cases=[]
    for size,answer in ((0,1),(57,1),(10485760,1),(10485761,0),(4294967353,0),(-1,0)):
        case=probe(raw,file_size=size);assert case['accepted']==answer;cases.append(case)
    for kind in ('symlink','directory'):
        case=probe(raw,kind=kind);assert not case['accepted'];cases.append(case)
    gates=[toggle_gate(raw,0),toggle_gate(raw,1)]
    return dict(marker='ARM32_MUSL_DIRENT19_SEEK64_AND_RESTART_GATE_OK',helper_sha256=hashlib.sha256(raw).hexdigest(),
        old_r50_rejection=old_bad,old_r50_glibc_control=old_control,corrected_cases=cases,toggle_gates=gates,
        arm_cases_passed=12,actual_device_usb_verified=False,
        limitation='Real ARM instructions with synthetic device ABI; whole export integration uses separate Linux C harnesses')

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('helper',type=Path);p.add_argument('--baseline',type=Path,default=OLD)
    a=p.parse_args();print(json.dumps(verify(a.helper,a.baseline),indent=2))
