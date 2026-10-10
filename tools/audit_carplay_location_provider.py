"""Pinned, offline location-provider audit. No sensor or transport injection."""
import argparse
import hashlib
import json
import struct
from pathlib import Path
from emu.arm_so import SoCore, SCRATCH
from mods.elf32 import Elf
from unicorn.arm_const import UC_ARM_REG_CP_REG, UC_ARM_REG_FPEXC

IAP_SHA='6b76c3ff0a020c8fa91870c40282fb4307565860e100090e0c84301a94eea541'

def audit(root=Path('build/base_ota')):
    data=(Path(root)/'lib/libiap.so').read_bytes()
    if hashlib.sha256(data).hexdigest()!=IAP_SHA:
        raise ValueError('Unknown iAP library; fixed-address audit refused')
    elf=Elf(data)
    assert elf.u32(0x1f11c)==0x13ee0
    assert elf.u32(0x1f124)==0x13fa8
    c=SoCore(data);ctx=SCRATCH+256;parent=SCRATCH+1024
    c.uc.reg_write(UC_ARM_REG_CP_REG,(15,0,0,1,0,0,2,0xf00000))
    c.uc.reg_write(UC_ARM_REG_FPEXC,0x40000000)
    c.uc.mem_write(ctx,b'\xa5'*32)
    c.stub(0x1288,'allocate',ret=ctx);c.stub(0x19ac,'logger',ret=0)
    assert c.call(0x13ee0,r0=parent)==ctx
    words=struct.unpack('<7I',bytes(c.uc.mem_read(ctx,28)))
    assert words==(0,0,0,0,0,0,parent)
    calls=[]
    va,off,size=elf.sections['.text']
    for site in range(va,va+size,4):
        word=elf.u32(site)
        if word&0x0e000000!=0x0a000000:continue
        immediate=word&0xffffff
        if immediate&(1<<23):immediate-=1<<24
        if site+8+immediate*4==0x13f88:calls.append(hex(site))
    return {
        'libiap_sha256':IAP_SHA,
        'location_factory':'0x13ee0',
        'factory_context_bytes':28,
        'factory_start_callback_null':words[3]==0,
        'factory_stop_callback_null':words[4]==0,
        'factory_user_data_null':words[5]==0,
        'factory_parent_preserved':words[6]==parent,
        'location_context_accessor_direct_call_sites':calls,
        'public_location_provider_registration_exports':[
            n for n in elf.symbols() if 'location' in n.lower()],
        'device_gnss_source_identified':False,
        'device_steering_source_identified':False,
        'callbacks_modified':False,
        'sensor_injection_enabled':False,
        'note':'Constructor and export evidence do not exclude an indirect/private registration path. '
               'A null callback is not proof that assigning a callback alone supplies GPS. '
               'No hardware I/O, coordinates, authentication or device identifiers read.'}

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--root',type=Path,default=Path('build/base_ota'))
    print(json.dumps(audit(p.parse_args().root),indent=2))
