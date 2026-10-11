"""Execute pinned OTA signal conversions; audit automatic-night inputs offline."""
from pathlib import Path
import hashlib
import struct
from emu.arm_so import SoCore,SCRATCH
from mods.elf32 import Elf
from unicorn.arm_const import UC_ARM_REG_R4,UC_ARM_REG_R5,UC_ARM_REG_CP_REG,UC_ARM_REG_FPEXC

GUI_SHA='cd39b071ee387b1e628d98058f8590048f67fb972cd47da7194da7046271084d'

def original_reverse_status(value, root=Path('build/base_ota')):
    """Execute the original boolean getter, NOT a physical PRND decoder.

    A non-reverse UI state cannot distinguish P/N/D or actual motion direction.
    Synthetic state only: no polling thread, camera, MCU or vehicle operations.
    """
    data=(Path(root)/'lib/libzkgui.so').read_bytes()
    if hashlib.sha256(data).hexdigest()!=GUI_SHA:raise ValueError('Unknown GUI build')
    e=Elf(data)
    entry=e.sym('_ZN3sys25reverse_does_enter_statusEv')
    assert entry==0x120054
    assert e.u32(entry)==0xe59f3010 and e.u32(entry+4)==0xe79f0003
    state=(entry+12+e.u32(entry+24))&0xffffffff
    assert state==0x37efe0
    core=SoCore(data)
    core.write_u32(state,value)
    return core.call(entry)

def original_conversion(kind,value,root=Path('build/base_ota')):
    data=(Path(root)/'lib/libzkgui.so').read_bytes()
    if hashlib.sha256(data).hexdigest()!=GUI_SHA:raise ValueError('Unknown GUI build')
    c=SoCore(data);frame=SCRATCH+256;state=SCRATCH+512
    c.uc.reg_write(UC_ARM_REG_R4,frame);c.uc.reg_write(UC_ARM_REG_R5,state)
    if kind=='speed':
        c.uc.mem_write(frame+12,bytes([value]));start,end,offset=0x2864cc,0x2864d4,0x5ec
    elif kind=='rpm':
        c.uc.mem_write(frame+12,value.to_bytes(2,'big'));start,end,offset=0x286224,0x286234,0x5f0
    elif kind=='outside_temperature':
        c.uc.reg_write(UC_ARM_REG_CP_REG,(15,0,0,1,0,0,2,0xf00000))
        c.uc.reg_write(UC_ARM_REG_FPEXC,0x40000000)
        c.uc.mem_write(frame+12,bytes([value]));start,end,offset=0x286764,0x2867a0,0x600
    else:raise ValueError('Unknown signal')
    c.exit_at(end,'converted');c.call(start)
    assert c.passthrough and c.passthrough[0]=='converted'
    raw=bytes(c.uc.mem_read(state+offset,4))
    return struct.unpack('<f' if kind=='outside_temperature' else '<I',raw)[0]

def audit(root=Path('build/base_ota')):
    data=(Path(root)/'lib/libzkgui.so').read_bytes()
    if hashlib.sha256(data).hexdigest()!=GUI_SHA:raise ValueError('Unknown GUI build')
    e=Elf(data)
    target=e.sym('_ZN2lk19set_link_night_modeEb');calls=[]
    addr,off,size=e.sections['.text']
    for site in range(addr,addr+size,4):
        word=e.u32(site)
        if word&0x0f000000!=0x0b000000:continue
        imm=word&0xffffff
        if imm&(1<<23):imm-=1<<24
        if site+8+imm*4==target:calls.append(hex(site))
    assert calls==['0x21a05c','0x22a8f4','0x22b0a0']
    assert e.u32(0x21a058)==0xe5d40045
    assert e.u32(0x22a8f0)==0xe5d60045
    assert e.u32(0x22b098)==0xe5d76045
    return {'gui_sha256':GUI_SHA,'night_api_calls':calls,'night_input_state_offset':'0x45',
        'independent_ambient_source_verified':False,
        'speed_examples':{str(v):original_conversion('speed',v,root) for v in (0,50,100,255)},
        'rpm_examples':{str(v):original_conversion('rpm',v,root) for v in (0,800,2500,6000)},
        'outside_temperature_examples':{str(v):original_conversion('outside_temperature',v,root) for v in (108,128,168)},
        'speed_unit_evidence':'GUI mph display branch uses multiplier 0.62137; incoming app value is km/h candidate; physical calibration still separate',
        'safety_boolean':'D0/43/70 -> bool at state+0x4a; debug name safety3, not ambient',
        'cautions':'No claim of raw CAN visibility, complete private API audit or iPhone delivery.'}

if __name__=='__main__':
    import json
    print(json.dumps(audit(),indent=2))
