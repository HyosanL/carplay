"""Reproducible archived CAN dispatcher inventory; no hardware I/O.

Handled ID != every ID received by the CAN controller. Signal names are only
assigned where the original state and serial output can be tied to app paths.
"""
import hashlib
import json
from pathlib import Path
from capstone import Cs,CS_ARCH_ARM,CS_MODE_THUMB
from unicorn import UC_HOOK_CODE
from tools.audit_coprocessor_sensors import dispatch_ids,CAN_SHA
from tools.audit_can_mcu_relay import archived_core,CAN_BASE,read_archived

NAMES={0xa5:'RPM',0xaa:'RPM',0x1a0:'speed output variant; physical units not independently verified',
       0x1a1:'speed',0x202:'headlight/day-night boolean',0x2ca:'outside-temperature app field',
       0x304:'gear decoder variant',0x3f9:'gear',
       0xc4:'unidentified 0..1080 field; angle candidate, not validated steering',
       0x302:'unidentified 0..1080 field; angle candidate, not validated steering',
       0x1c2:'unidentified 8-byte group -> D0/4C41',
       0x365:'unidentified subset -> D0/4C41',0x36d:'unidentified subset -> D0/4C41',
       0x2fa:'safety3 bits -> D0/4370; precise semantics not validated',
       0x297:'safety3 bits -> D0/4370; decoder variant',
       0x330:'unidentified 4372 field and 24-bit field',
       0x3af:'recognized but no payload action in this dispatcher'}


def decode_pure(ident,payload):
    if ident not in (0xa5,0xaa,0x1a1,0x2ca,0x304,0xc4,0x302):raise ValueError('Not a pinned pure handler')
    core,blob=archived_core('can_tk668_bmw.mce',CAN_BASE)
    assert hashlib.sha256(blob).hexdigest()==CAN_SHA
    pointer=0x20005000;core.write_mem(pointer+10,bytes([len(payload)]));core.write_mem(pointer+11,payload)
    stop=[]
    def end(uc,address,size,unused):
        if address==0x08002974:stop.append(address);uc.emu_stop()
    core.uc.hook_add(UC_HOOK_CODE,end)
    entry=dispatch_ids()[ident];core.call(entry,r4=pointer,max_insns=300)
    assert stop and not core.unhandled_mmio
    return core.read_mem(0x20002b6c,0x24)


def state_packet(kind,value):
    entry,offset,length={'rpm':(0x08003dd8,8,2),'speed':(0x0800403c,5,1),
        'outside':(0x08003ec0,0x14,1),'safety3':(0x08003fdc,0xe,1)}[kind]
    core,_=archived_core('can_tk668_bmw.mce',CAN_BASE)
    core.write_mem(0x20002b6c+offset,value.to_bytes(length,'little'));out=[]
    def hook(uc,address,size,unused):
        if address==0x0800222e:
            out.append((core.get_reg('r0'),core.read_mem(core.get_reg('r1'),core.get_reg('r2')).hex()))
            core.set_reg('pc',core.get_reg('lr'))
    core.uc.hook_add(UC_HOOK_CODE,hook);core.call(entry,max_insns=100)
    assert not core.unhandled_mmio
    return out


def catalog():
    ids=dispatch_ids();blob,payload=read_archived('can_tk668_bmw.mce');md=Cs(CS_ARCH_ARM,CS_MODE_THUMB)
    rows=[]
    for ident,entry in ids.items():
        if entry==0x08003954:continue
        first=next(md.disasm(payload[entry-CAN_BASE:entry-CAN_BASE+4],entry))
        body=int(first.op_str[1:],16) if first.mnemonic in ('b','b.w') else entry
        rows.append(dict(can_id=f'0x{ident:03X}',dispatch=f'0x{entry:08X}',body=f'0x{body:08X}',
            classification=NAMES.get(ident,'unidentified; not assigned a sensor name')))
    return dict(scope='archived can_tk668_bmw.mce only, NOT installed CAN44 firmware dump',
        sha256=hashlib.sha256(blob).hexdigest(),standard_ids_tested=len(ids),handled_ids=len(rows),signals=rows,
        independent_lux_verified=False,gnss_fix_or_coordinates_verified=False,
        limits='Dispatcher coverage, not hardware acceptance-filter coverage or all branches/UART paths. '
        'Recognized IDs include no-op and variant handlers. Unidentified is not proven absent.')


if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path);a=p.parse_args();result=catalog()
    if a.output:a.output.write_text(json.dumps(result,indent=2)+'\n',encoding='utf8')
    print(json.dumps(result,indent=2))
