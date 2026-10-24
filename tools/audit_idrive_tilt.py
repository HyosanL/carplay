"""Offline CAN direction decoder and serial emitter; never opens a device."""
from unicorn import UC_HOOK_CODE
from tools.audit_can_mcu_relay import archived_core,CAN_BASE
from tools.audit_coprocessor_sensors import dispatch_ids,CAN_SHA
import hashlib


def decode_direction(raw):
    core,blob=archived_core('can_tk668_bmw.mce',CAN_BASE)
    assert hashlib.sha256(blob).hexdigest()==CAN_SHA
    pointer=0x20005000;core.write_mem(pointer+10,b'\6')
    core.write_mem(pointer+11,bytes([0xe1,0xfd,1,raw,0xdd,0]))
    ended=[]
    def stop(uc,at,size,unused):
        if at==0x08002842:ended.append(at);uc.emu_stop()
    core.uc.hook_add(UC_HOOK_CODE,stop);core.call(dispatch_ids()[0x267],r4=pointer,max_insns=1000)
    assert ended and not core.unhandled_mmio
    return core.read_mem(0x20002b6c+0x20,1)[0]


def emit_key(key,pressed):
    core,_=archived_core('can_tk668_bmw.mce',CAN_BASE);out=[]
    def hook(uc,at,size,unused):
        if at==0x0800222e:
            out.append((core.get_reg('r0'),core.read_mem(core.get_reg('r1'),core.get_reg('r2')).hex()))
            core.set_reg('pc',core.get_reg('lr'))
    core.uc.hook_add(UC_HOOK_CODE,hook);core.call(0x08003e54,r0=key,r1=int(pressed),max_insns=1000)
    assert not core.unhandled_mmio
    return out


if __name__=='__main__':
    for raw in (0x11,0x21,0x41,0x81):
        key=decode_direction(raw);print(hex(raw),hex(key),emit_key(key,True),emit_key(key,False))
