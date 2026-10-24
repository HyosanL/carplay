"""Reproduce a published r41 cross-session cleanup stall, offline only.

The occupied-lock fixture demonstrates a regression, NOT a trace of the user's
device failure. No phone, Bluetooth radio, configuration or firmware is touched.
"""
import hashlib,json,struct,os
from pathlib import Path
from unicorn import UC_HOOK_INTR
from unicorn.arm_const import UC_ARM_REG_R0,UC_ARM_REG_R7,UC_ARM_REG_PC
from emu.arm_so import SoCore,BASE,SCRATCH,SENTINEL
from mods.elf32 import Elf

OLD=Path(os.environ.get('ID6_R41_REFERENCE_TREE','build/id6-r41-20261021-074241-d42c16/pack-tree'))/'lib/libiap.so'
RUNTIME=Path('build/carplay-runtime-d8bd6dd7/runtime.so')


def local_symbol(elf,name):
    _,off,size=elf.sections['.symtab'];_,strings,_=elf.sections['.strtab']
    for at in range(off,off+size,16):
        n,value=struct.unpack_from('<II',elf.data,at);start=strings+n
        if elf.data[start:elf.data.index(b'\0',start)].decode()==name:return value
    raise ValueError('No local symbol: '+name)


def reproduce():
    data=OLD.read_bytes();e=Elf(data)
    reference=json.loads(Path('references/diagnostics/r41-bootstrap-symbols.json').read_text())
    if hashlib.sha256(data).hexdigest()!=reference['iap_sha256']:raise ValueError('Not published r41 IAP')
    if RUNTIME.exists():
        runtime=RUNTIME.read_bytes();r=Elf(runtime)
        if hashlib.sha256(runtime).hexdigest()!=reference['runtime_sha256']:raise ValueError('Not published runtime')
        assert local_symbol(r,'busy')==reference['busy'] and local_symbol(r,'context')==reference['context']
        assert r.sym('id6_runtime_close')==reference['close']
    pos=data.index(bytes.fromhex(reference['prefix']));segments=[p for p in e.phdrs() if p[0]==1 and p[1]<=pos<p[1]+p[4]]
    if len(segments)!=1:raise ValueError('Ambiguous embedded segment')
    p=segments[0];base=p[2]+pos-p[1];c=SoCore(data);yields=[]
    def syscall(uc,number,unused):
        n=uc.reg_read(UC_ARM_REG_R7)
        if n!=158:raise AssertionError('Unexpected syscall '+str(n))
        yields.append(n);uc.reg_write(UC_ARM_REG_R0,0)
    c.uc.hook_add(UC_HOOK_INTR,syscall)
    c.write_u32(base+reference['busy'],1)
    # No active CarPlay context; this close belongs to another iAP/BT session.
    c.write_u32(base+reference['context'],0)
    c.call(base+reference['close'],r0=SCRATCH+512,max_insns=30000)
    stalled=c.uc.reg_read(UC_ARM_REG_PC)!=SENTINEL and len(yields)>100
    r36=Path(os.environ.get('ID6_R36_REFERENCE_TREE','build/id6-r36-20261010-152330-dfbdfe/pack-tree'))
    r41=OLD.parents[1]
    layouts=[p.relative_to(r36).as_posix() for p in (r36/'ui').glob('bt*.ftu')]
    bt_code={}
    if (r36/'lib/libzkgui.so').exists() and (r41/'lib/libzkgui.so').exists():
        original_gui=Elf((r36/'lib/libzkgui.so').read_bytes());updated_gui=Elf((r41/'lib/libzkgui.so').read_bytes())
        for name in ('_ZN2bt4initEv','_ZN2bt8power_onEv','_ZN2bt9power_offEv'):
            a,s=original_gui.symbols()[name];b,t=updated_gui.symbols()[name]
            bt_code[name]=s==t and original_gui.data[a:a+s]==updated_gui.data[b:b+t]
    return dict(published_r41_runtime_sha256=reference['runtime_sha256'],
        fixture='occupied transmission lock; foreign close; no active CarPlay context',
        returned=False if stalled else True,scheduler_yields=len(yields),instruction_budget=30000,
        cross_session_stall_reproduced=stalled,device_cause_proven=False,bluetooth_hardware_access=False,
        r36_r41_bluetooth_layouts=len(layouts),r36_r41_bluetooth_layouts_equal=all((r36/n).read_bytes()==(r41/n).read_bytes() for n in layouts) if layouts else None,
        original_bt_init_and_power_code_equal=bt_code)


if __name__=='__main__':print(json.dumps(reproduce(),indent=2))
