"""Pinned archived MCU/CAN sensor paths, with correct link bases. No device I/O.

Exhaustive 11-bit ID dispatch, NOT exhaustive execution of every handler branch.
Missing strings/ID32E do not prove no GNSS on the installed hardware.
"""
import hashlib
import json
import struct
import re
from unicorn import UC_HOOK_CODE
from tools.audit_can_mcu_relay import archived_core, read_archived, CAN_BASE

CAN_SHA='00b52ca39cb46c80e39d884571b3226df135aa10a2b0b5e5ae7efc54db5f9f6e'
MCU_SHA='00ce2ad38270d007a2d200a8d88f7671dbdf1eee2df8d2ec790702dba4b9f298'

def dispatch_ids():
    core,blob=archived_core('can_tk668_bmw.mce',CAN_BASE)
    if hashlib.sha256(blob).hexdigest()!=CAN_SHA:raise ValueError('Unknown CAN archive')
    assert core.read_mem(0x08002852,4)==bytes.fromhex('40f26722')
    pointer=0x20005000;hits=[];rows={}
    def hook(uc,address,size,unused):
        if not 0x08002852<=address<0x08002922:
            hits.append(address);uc.emu_stop()
    core.uc.hook_add(UC_HOOK_CODE,hook)
    for ident in range(2048):
        hits.clear();core.write_mem(pointer,struct.pack('<I',ident))
        core.call(0x08002852,r4=pointer,max_insns=100)
        if len(hits)!=1:raise RuntimeError('Dispatcher bound/coverage failure')
        rows[ident]=hits[0]
    assert not core.unhandled_mmio
    return rows

def decode_light(byte,initial=0):
    core,blob=archived_core('can_tk668_bmw.mce',CAN_BASE)
    if hashlib.sha256(blob).hexdigest()!=CAN_SHA:raise ValueError('Unknown CAN archive')
    ptr=0x20005000;core.write_mem(ptr+11,bytes([byte]))
    state=struct.unpack('<I',core.read_mem(0x08002fcc,4))[0]
    assert state==0x20002b6c
    core.write_mem(state+2,bytes([initial]))
    done=[]
    def hook(uc,address,size,unused):
        if address==0x08002d7c:done.append(address);uc.emu_stop()
    core.uc.hook_add(UC_HOOK_CODE,hook)
    core.call(0x08002d64,r4=ptr,max_insns=100)
    if not done:raise RuntimeError('Light handler instruction bound')
    return core.read_mem(state+2,1)[0]

def serial_state(kind,value):
    core,blob=archived_core('can_tk668_bmw.mce',CAN_BASE)
    if hashlib.sha256(blob).hexdigest()!=CAN_SHA:raise ValueError('Unknown CAN archive')
    entry,offset={'light':(0x08003e94,2),'gear_candidate':(0x08003e28,4)}[kind]
    core.write_mem(0x20002b6c+offset,bytes([value]));rows=[]
    def hook(uc,address,size,unused):
        if address==0x0800222e:
            rows.append((core.get_reg('r0'),core.read_mem(core.get_reg('r1'),core.get_reg('r2')).hex()))
            core.set_reg('pc',core.get_reg('lr'))
    core.uc.hook_add(UC_HOOK_CODE,hook)
    core.call(entry,max_insns=100)
    return rows

def decode_archived_gear(raw,initial=0):
    core,blob=archived_core('can_tk668_bmw.mce',CAN_BASE)
    if hashlib.sha256(blob).hexdigest()!=CAN_SHA:raise ValueError('Unknown CAN archive')
    pointer=0x20005000;core.write_mem(pointer+17,bytes([raw]))
    core.write_mem(0x20002b70,bytes([initial]));done=[]
    def hook(uc,address,size,unused):
        if address==0x08002974:done.append(address);uc.emu_stop()
    core.uc.hook_add(UC_HOOK_CODE,hook);core.call(0x080029e8,r4=pointer,max_insns=100)
    if not done:raise RuntimeError('Gear handler bound')
    return core.read_mem(0x20002b70,1)[0]

def audit():
    rows=dispatch_ids();strings={}
    for name,sha in [('can_tk668_bmw.mce',CAN_SHA),('mcuUpdate_tk1130_05.mce',MCU_SHA)]:
        blob,payload=read_archived(name)
        if hashlib.sha256(blob).hexdigest()!=sha:raise ValueError('Archive changed')
        strings[name]=[s.decode() for s in re.findall(rb'[ -~]{5,}',payload)
            if any(k in s.lower() for k in (b'gnss',b'gps',b'nmea',b'gpgga',b'gprmc',b'satellite'))]
    return {'scope':'archived images only; not installed MCU94/CAN44',
        'can_sha256':CAN_SHA,'mcu_sha256':MCU_SHA,'tested_standard_ids':len(rows),
        'nondefault_dispatch':{hex(i):hex(a) for i,a in rows.items() if a!=0x08003954},
        'ambient_candidate_0x32e_dispatch':hex(rows[0x32e]),
        'headlight_0x202_dispatch':hex(rows[0x202]),
        'light_byte_examples':{hex(b):decode_light(b) for b in (0,1,127,253,254,255)},
        'light_serial_examples':{str(v):serial_state('light',v) for v in (0,1,2,255)},
        'gear_candidate_serial_examples':{hex(v):serial_state('gear_candidate',v) for v in (0,49,50,51,52)},
        'gnss_string_matches':strings,'verified_gnss_fix_or_coordinate_source':False,
        'archived_0x3f9_gear_examples':{str(v):hex(decode_archived_gear(v)) for v in (0,1,2,3,4,5)},
        'device_user_confirmation':{'0x34':'P','0x32':'R','0x33':'D','0x31':'unconfirmed'},
        'verified_all_prnd_semantics':False,'verified_continuous_lux_source':False,
        'limits':'Full CAN-ID dispatch coverage is not full UART/handler/dataflow coverage. '
            'No sensor names assigned to unknown fields. Absence of strings is not absence of hardware.'}

if __name__=='__main__':print(json.dumps(audit(),indent=2))
