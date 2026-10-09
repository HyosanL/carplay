"""Offline execution of archived coprocessor paths at their linked addresses.

No serial device, flash command, or modified MCE output exists in this tool.
The archive is not assumed to match the physically installed MCU/CAN box.
"""
from pathlib import Path
from zipfile import ZipFile
import hashlib
import json
import struct

from unicorn import UC_HOOK_CODE
from emu.stm32 import Stm32Core

ARCHIVE = Path('references/old version 20241107BM113.zip')
MCU_BASE = 0x08004000
CAN_BASE = 0x08002000


def read_archived(suffix):
    with ZipFile(ARCHIVE) as archive:
        matches = [name for name in archive.namelist() if name.endswith('/' + suffix)]
        if len(matches) != 1:
            raise ValueError('Ambiguous archive member')
        blob = archive.read(matches[0])
    payload = blob[128:]
    if len(payload) != struct.unpack_from('<I', blob, 8)[0]:
        raise ValueError('MCE payload length mismatch')
    if sum(payload) & 0xffffffff != struct.unpack_from('<I', blob, 0x74)[0]:
        raise ValueError('MCE checksum mismatch')
    return blob, payload


def archived_core(suffix, base):
    blob, payload = read_archived(suffix)
    sp, reset = struct.unpack_from('<II', payload)
    if not (0x20000000 <= sp <= 0x20010000 and reset & 1
            and base <= (reset & ~1) < base + len(payload)):
        raise ValueError('Invalid vector table for explicit linked base')
    # Both archived reset handlers begin ldr r0,[pc,#0x18]; blx r0.
    offset = (reset & ~1) - base
    if payload[offset:offset + 4] != bytes.fromhex('06488047'):
        raise ValueError('Reset signature does not match linked image')
    core = Stm32Core()
    core.write_mem(base, payload)
    return core, blob


def run_mcu_relay(control=0, selector=4):
    core, blob = archived_core('mcuUpdate_tk1130_05.mce', MCU_BASE)
    pointer = 0x20005000
    core.write_mem(pointer, bytes([0x10, selector, control]))
    captured = []
    ended = []

    def hook(uc, address, size, unused):
        if address == 0x0800a1a4:
            captured.append(core.read_mem(core.get_reg('r0'), core.get_reg('r1')))
            # Mock the queue ONLY; execute the real selector and constant loads.
            core.set_reg('pc', core.get_reg('lr'))
        elif address in (0x08005726, 0x08004f62):
            ended.append(address)
            uc.emu_stop()

    core.uc.hook_add(UC_HOOK_CODE, hook)
    core.call(0x08004f3e, r4=pointer, max_insns=1000)
    if not ended:
        raise RuntimeError('Relay simulation instruction limit reached')
    return {'archive_sha256': hashlib.sha256(blob).hexdigest(),
            'linked_base': hex(MCU_BASE),
            'queued_frames': [frame.hex(' ') for frame in captured],
            'exit': hex(ended[0]), 'mmio_accesses': len(core.unhandled_mmio)}


def run_can_boot_request(control=1):
    core, blob = archived_core('can_tk668_bmw.mce', CAN_BASE)
    core.write_mem(0x20001b28, bytes.fromhex('aa55000350') + bytes([control, 0]))
    flash_writes = []
    ended = []
    # Flash erase/write, IRQ and reset operations are passive mocks.
    mocked = {0x08005638, 0x080057ac, 0x08005e74, 0x08006744, 0x08006760}

    def hook(uc, address, size, unused):
        if address in mocked:
            if address == 0x080057ac:
                flash_writes.append({'address': hex(core.get_reg('r0')),
                                     'bytes': core.read_mem(core.get_reg('r1'), core.get_reg('r2')).hex(' ')})
            core.set_reg('r0', 0)
            core.set_reg('pc', core.get_reg('lr'))
        elif address in (0x08006264, 0x08006266):
            ended.append(address)
            uc.emu_stop()

    core.uc.hook_add(UC_HOOK_CODE, hook)
    core.call(0x0800620a, max_insns=100000)
    if not ended:
        raise RuntimeError('Boot request simulation instruction limit reached')
    return {'archive_sha256': hashlib.sha256(blob).hexdigest(),
            'linked_base': hex(CAN_BASE), 'mock_flash_writes': flash_writes,
            'exit': hex(ended[0]), 'mmio_accesses': len(core.unhandled_mmio),
            'note': 'Parser/checksum is not exercised. Bootloader below 0x08002000 is absent from this MCE.'}


def run_mcu_boot_reply(value):
    core, _ = archived_core('mcuUpdate_tk1130_05.mce', MCU_BASE)
    # RX queue pointer is the literal referenced by the original handler.
    pointer = struct.unpack('<I', core.read_mem(0x08006b40, 4))[0]
    core.write_mem(pointer, bytes.fromhex('aa550003e0') + bytes([value, 0]))
    sent = []; ended = []
    def hook(uc, address, size, unused):
        if address == 0x080057f8:
            sent.append({'type': core.get_reg('r0'),
                         'payload': core.read_mem(core.get_reg('r1'), core.get_reg('r2')).hex(' ')})
            core.set_reg('pc', core.get_reg('lr'))
        elif address == 0x08006b2c:
            ended.append(address); uc.emu_stop()
    core.uc.hook_add(UC_HOOK_CODE, hook)
    core.call(0x080069f8, max_insns=500)
    if not ended:
        raise RuntimeError('Boot reply simulation instruction limit reached')
    return sent


if __name__ == '__main__':
    print(json.dumps({'mcu_relay_start': run_mcu_relay(),
                      'mcu_relay_other': run_mcu_relay(1),
                      'can_application_boot_request': run_can_boot_request(),
                      'mcu_reply_accepted': run_mcu_boot_reply(1),
                      'mcu_reply_refused': run_mcu_boot_reply(0),
                      'scope': 'Archived firmware offline execution, not installed-device proof.'}, indent=2))
