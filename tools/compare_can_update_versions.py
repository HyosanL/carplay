"""Read archived app images in memory; no device access or firmware output."""
from functools import lru_cache
from pathlib import Path
from zipfile import ZipFile
from zkfw import container, squashfs_read as sr
from mods.elf32 import Elf
from emu.arm_so import SoCore, BASE, SCRATCH
from mods.menu_port import b_word
import struct
import json

SOURCES = {
    '2411': 'references/firmwares/update2411.zip',
    '2412': 'references/firmwares/update2412.img',
    '2603': 'references/firmwares/update2603.img',
    '2607': 'references/firmwares/update2607.img',
    '2609': 'references/firmwares/update2607latestOTA.img',
}
ACK_PATHS = {
    '2411': (0xbe134, 0xbe240, 0xbdffc, 0xbe310, 'r4'),
    '2412': (0xbe9fc, 0xbeb08, 0xbe8c4, 0xbebd8, 'r4'),
    '2603': (0x2321bc, 0x23230c, 0x231f38, 0x2326f4, 'r6'),
    '2607': (0x267710, 0x267860, 0x26748c, 0x267c48, 'r6'),
    '2609': (0x26b514, 0x26b664, 0x26b290, 0x26ba4c, 'r6'),
}


@lru_cache(maxsize=5)
def load_library(version):
    path = Path(SOURCES[version])
    if path.suffix == '.zip':
        with ZipFile(path) as archive:
            members = [name for name in archive.namelist() if name.endswith('/update.img')]
            if len(members) != 1:
                raise ValueError('Ambiguous app image')
            raw = archive.read(members[0])
    else:
        raw = path.read_bytes()
    header, payload = container.parse(raw)
    fixed = sr.reconstruct_superblock(payload, inode_count=header.inode_count,
                                     mod_time=header.mod_time, block_size=header.block_size)
    superblock = sr.parse_superblock(fixed)
    entries = [entry for entry in sr.read_image(fixed, superblock)
               if entry.path == '/lib/libzkgui.so']
    if len(entries) != 1:
        raise ValueError('Missing or ambiguous app library')
    return sr.read_file(fixed, superblock, entries[0])


def start_refs(version):
    elf = Elf(load_library(version))
    return [ref for pos in elf.find_all(b'mcu_can_update_now\0') for ref in elf.pc_refs(pos)]


def run_sender(version, kind=0x4c, payload=b'\x10\x04\x00'):
    data = load_library(version); elf = Elf(data); core = SoCore(data)
    start, size = elf.symbols()['_Z14sendProtocolToihPKht']
    if size == 204:
        guard_slot = start + 0x20 + elf.u32(start + 0xc4) + elf.u32(start + 0xc8)
    elif size == 228:
        guard_slot = start + 0x14 + elf.u32(start + 0xdc) + elf.u32(start + 0xe0)
    else:
        raise ValueError('Unknown sender layout')
    core.write_u32(guard_slot & 0xffffffff, SCRATCH + 64)
    def copy(dest, source, size):
        core.uc.mem_write(dest, bytes(core.uc.mem_read(source, size))); return dest
    core.stub(elf.plt_stub('memcpy'), 'memcpy', fn=copy)
    checksum = '_Z15calculate_crc16PKht'
    if checksum in elf.plt():
        at = elf.plt_stub(checksum)
        core.uc.mem_write(BASE + at, struct.pack('<I', b_word(14, at, elf.sym(checksum))))
    sent = []
    def send(channel, pointer, size, *unused):
        sent.append({'channel': channel, 'wire': bytes(core.uc.mem_read(pointer, size)).hex(' ')})
        return 1
    target = '_ZN11UartContext6sendToEiPKhj'
    core.stub(elf.plt().get(target, elf.sym(target)), 'send', fn=send)
    pointer = core.write_scratch(payload)
    core.call(start, r0=5, r1=kind, r2=pointer, r3=len(payload))
    return sent


def run_start_payload(version):
    data = load_library(version); elf = Elf(data); core = SoCore(data)
    reference = start_refs(version)[-1][0]
    first, last = reference - 0x48, reference - 0x20
    requests = []
    def sender(channel, kind, pointer):
        from unicorn.arm_const import UC_ARM_REG_R3
        size = core.uc.reg_read(UC_ARM_REG_R3)
        requests.append({'channel': channel, 'kind': kind,
                         'payload': bytes(core.uc.mem_read(pointer, size)).hex(' ')})
        return 1
    name = '_Z14sendProtocolToihPKht'
    core.stub(elf.plt().get(name, elf.sym(name)), 'request', fn=sender)
    core.exit_at(last + 4, 'after_request')
    core.call(first)
    if core.passthrough is None:
        raise RuntimeError('Start setup did not reach expected endpoint')
    return requests


def run_ack_gate(version, subtype=0x10, target=4, status=0):
    data = load_library(version); core = SoCore(data)
    start, accepted, ignored, other, register = ACK_PATHS[version]
    pointer = core.write_scratch(b'\0' * 10 + bytes([subtype, target, status]))
    from unicorn import arm_const
    core.uc.reg_write(getattr(arm_const, 'UC_ARM_REG_' + register.upper()), pointer)
    core.exit_at(accepted, 'accepted_can')
    core.exit_at(ignored, 'returned')
    core.exit_at(other, 'other_subtype_or_target')
    if version in ('2411', '2412'):
        core.exit_at(0xbe158 + (0x8c8 if version == '2412' else 0), 'other_subtype_or_target')
    core.call(start)
    if core.passthrough is None:
        raise RuntimeError('ACK simulation did not reach endpoint')
    return core.passthrough[0]


if __name__ == '__main__':
    print(json.dumps({version: {'start_request': run_start_payload(version),
                               'wire': run_sender(version)} for version in SOURCES}, indent=2))
