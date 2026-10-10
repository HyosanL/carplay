"""Offline execution of app delegate and similarly named CarPlay queue API.

Synthetic pointers and callbacks only. No device, socket, CAN or phone writes.
"""
import hashlib
import struct
from pathlib import Path
from emu.arm_so import SoCore, BASE, SCRATCH, STACK_BASE, STACK_SIZE
from mods.elf32 import Elf
from unicorn.arm_const import UC_ARM_REG_R3, UC_ARM_REG_SP

APP_SHA = 'e4387a068fb138d05d150ae893db044797b9fe7a6e0b58db014dcddce5d6e95f'
CP_SHA = 'df09c9150d14ed85e1207b71fbaa5a65dd5805e5a8823f88e143d61711ec87fd'


def pinned(relative, digest, root=Path('build/base_ota')):
    data = (Path(root) / relative).read_bytes()
    if hashlib.sha256(data).hexdigest() != digest:
        raise ValueError('Unknown executable/library; fixed-address audit refused')
    return data


def delegate_fixture(*, registered=True, result=-1):
    data = pinned('bin/lylinkapp', APP_SHA)
    core = SoCore(data)
    state, packet = SCRATCH + 256, SCRATCH + 1024
    # Original PC-relative literal resolves app state pointer at link VA 0x462d4.
    literal = struct.unpack_from('<I', data, 0x25d6c - 0x10000)[0]
    assert (0x25d4c + 8 + literal) & 0xffffffff == 0x462d4
    core.write_u32(0x462d4, state)
    core.uc.mem_write(state + 0x13c, struct.pack('<I', BASE + 0x25d70 if registered else 0))
    opaque = b'offline-fixture'
    core.uc.mem_write(packet, opaque)
    core.uc.mem_write(STACK_BASE + STACK_SIZE - 0x100, struct.pack('<I', 1))
    rows = []
    def sink(ptr, length, arg2):
        rows.append({'bytes': bytes(core.uc.mem_read(ptr, length)).hex(),
                     'arg2': arg2, 'arg3': core.uc.reg_read(UC_ARM_REG_R3),
                     'stack_flag': struct.unpack('<I', bytes(core.uc.mem_read(core.uc.reg_read(UC_ARM_REG_SP),4)))[0]})
        return result
    core.stub(0x25d70, 'mock_delegate', fn=sink)
    returned = core.call(0x25d48, r0=packet, r1=len(opaque), r2=2, r3=0x11223344)
    assert core.uc.reg_read(UC_ARM_REG_SP) == STACK_BASE + STACK_SIZE - 0x100
    return {'calls': rows, 'return_raw_u32': returned}


def carplay_queue_fixture(buffer_arg=0x11111111, length_arg=17):
    data = pinned('lib/libcarplay.so', CP_SHA)
    core = SoCore(data)
    ctx, queue = SCRATCH + 256, SCRATCH + 1024
    core.uc.mem_write(ctx + 0x328, struct.pack('<I', queue))
    rows = []
    core.stub(0x11484, 'queue_parameter', ret=0x12345678)
    def enqueue(arg0, arg1, arg2):
        rows.append({'queue': arg0, 'queue_parameter': arg1,
                     'callback_link_address': arg2 - BASE,
                     'userdata': core.uc.reg_read(UC_ARM_REG_R3)})
        return 0
    core.stub(0xb69f4, 'mock_enqueue', fn=enqueue)
    returned = core.call(0x88110, r0=ctx, r1=buffer_arg, r2=length_arg)
    assert core.uc.reg_read(UC_ARM_REG_SP) == STACK_BASE + STACK_SIZE - 0x100
    return {'enqueued': rows, 'return_raw_u32': returned}


def audit():
    a = carplay_queue_fixture()
    b = carplay_queue_fixture(0x22222222, 90)
    assert a == b
    return {'app_sha256': APP_SHA, 'carplay_sha256': CP_SHA,
            'app_delegate_registered': delegate_fixture(),
            'app_delegate_missing': delegate_fixture(registered=False),
            'carplay_named_api_different_buffer_args_same_queue': a == b,
            'carplay_named_api_queue': a,
            'app_create_iap_calls': ['0x22ba4','0x265e4','0x2689c','0x26a24'],
            'app_start_iap_calls': ['0x22bfc','0x26950'],
            'app_destroy_iap_calls': ['0x24ee4','0x26218'],
            'transport_delegate': 'config+0x118 -> 0x25d48 -> app state+0x13c callback',
            'registration_site': '0x26940 stores incoming callback; 0x26950 starts iAP',
            'disconnect_clear_site': '0x26a3c stores zero to app state+0x13c',
            'delegate_userdata_forwarded': False,
            'delegate_r3': 'overwritten with callback pointer; only r0/r1/r2 preserved',
            'active_wifi_instance_observed': False,
            'lifetime_and_concurrency_verified': False,
            'device_transmission_enabled': False,
            'note': 'SendiAPMessage in libcarplay is not proven to forward r1/r2 buffer and length; '
                    'this execution path queues a fixed callback with CarPlay object userdata.'}


if __name__ == '__main__':
    import json
    print(json.dumps(audit(), indent=2))
