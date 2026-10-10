"""Run pinned original iAP sender with synthetic memory and mock transport only.

Proves generic TLV/header/callback ABI, not the semantics of location sentences,
Wi-Fi session identity, concurrency, phone acceptance, or a device producer.
"""
import hashlib
import struct
from pathlib import Path
from emu.arm_so import SoCore, BASE, SCRATCH, STACK_BASE, STACK_SIZE
from mods.elf32 import Elf
from unicorn.arm_const import UC_ARM_REG_R3, UC_ARM_REG_SP

IAP_SHA = '6b76c3ff0a020c8fa91870c40282fb4307565860e100090e0c84301a94eea541'


def original(root=Path('build/base_ota')):
    data = (Path(root) / 'lib/libiap.so').read_bytes()
    if hashlib.sha256(data).hexdigest() != IAP_SHA:
        raise ValueError('Unknown iAP library: ABI audit refused')
    return data


def put32(core, address, value):
    core.uc.mem_write(address, struct.pack('<I', value))


def tlv_fixture(parameter_id=0x1234, payload=b'fixture', root=Path('build/base_ota')):
    """Execute original parameter builder; opaque bytes are not sensor data."""
    if not 0 <= parameter_id <= 65535 or not 0 < len(payload) <= 128:
        raise ValueError('Invalid bounded fixture')
    core = SoCore(original(root))
    ctx, buf, storage, source = [SCRATCH + n for n in (256, 512, 1024, 2048)]
    put32(core, ctx + 0x24, buf)
    core.uc.mem_write(buf, struct.pack('<4I', 0, 0, 256, storage))
    core.uc.mem_write(source, payload)
    # Original stack args: nested builder and userdata. Neither is supplied.
    core.uc.mem_write(STACK_BASE + STACK_SIZE - 0x100, bytes(8))
    core.stub(0x19ac, 'log', ret=0)
    def memcpy(dest, src, count):
        core.uc.mem_write(dest, bytes(core.uc.mem_read(src, count)))
        return dest
    core.stub(0x1240, 'memcpy', fn=memcpy)
    core.call(0x1043c, r0=ctx, r1=parameter_id, r2=source, r3=len(payload))
    size = struct.unpack('<I', bytes(core.uc.mem_read(buf + 4, 4)))[0]
    result = bytes(core.uc.mem_read(storage, size))
    assert result == struct.pack('>HH', len(payload) + 4, parameter_id) + payload
    assert core.uc.reg_read(UC_ARM_REG_SP) == STACK_BASE + STACK_SIZE - 0x100
    return result


def control_fixture(*, callback=True, result=0, session=2, flag=1,
                    message=0xfffb, data=None):
    """Original generic control builder; transport replaced by a mock callback."""
    core = SoCore(data if data is not None else original())
    if data is not None:
        elf = Elf(data)
        errno = SCRATCH + 4096
        put32(core, errno, 0)
        core.stub(elf.plt_stub('__errno_location'), 'errno', ret=errno)
        core.stub(elf.plt_stub('open'), 'gate_absent', ret=0xffffffff)
        core.stub(elf.plt_stub('close'), 'close', ret=0)
    ctx, buf, storage = [SCRATCH + n for n in (256, 512, 1024)]
    opaque = tlv_fixture()
    core.uc.mem_write(buf, struct.pack('<4I', 0, 0, 256, storage))
    put32(core, ctx + 0x24, buf)
    put32(core, ctx + 0x48, BASE + 0x13ee0 if callback else 0)
    put32(core, ctx, 0x11223344)
    core.uc.mem_write(ctx + 0x20, bytes([session]))
    core.uc.mem_write(STACK_BASE + STACK_SIZE - 0x100, struct.pack('<I', flag))
    rows = []
    def builder(arg0, arg1, arg2):
        assert arg0 == ctx and arg1 == 0x55667788
        core.uc.mem_write(storage + 6, opaque)
        put32(core, buf + 4, 6 + len(opaque))
        return 0
    def transport(ptr, size, session_arg):
        userdata = core.uc.reg_read(UC_ARM_REG_R3)
        stack_flag = struct.unpack('<I', bytes(core.uc.mem_read(core.uc.reg_read(UC_ARM_REG_SP), 4)))[0]
        rows.append({'packet': bytes(core.uc.mem_read(ptr, size)).hex(),
                     'length': size, 'session_arg': session_arg,
                     'userdata': userdata, 'flag': stack_flag})
        return result
    core.stub(0x19ac, 'log', ret=0)
    core.stub(0x13f88, 'fixture_builder', fn=builder)
    core.stub(0x13ee0, 'mock_transport', fn=transport)
    returned = core.call(0x10864, r0=ctx, r1=message, r2=BASE + 0x13f88, r3=0x55667788)
    assert core.uc.reg_read(UC_ARM_REG_SP) == STACK_BASE + STACK_SIZE - 0x100
    if rows:
        assert bytes.fromhex(rows[0]['packet']) == b'@@' + struct.pack('>HH', 6 + len(opaque), message) + opaque
    return {'mock_transport_calls': rows, 'return_raw_u32': returned}


def raw_fixture(*, gate=True, callback=True, result=0):
    core = SoCore(original())
    handle, parent, ctx, source = [SCRATCH + n for n in (256, 512, 1024, 2048)]
    opaque = b'fixture-not-location'
    put32(core, handle, parent)
    put32(core, parent + 0x144, int(gate))
    put32(core, parent + 0x104, ctx)
    put32(core, ctx + 0x48, BASE + 0x13ee0 if callback else 0)
    put32(core, ctx, 0x11223344)
    core.uc.mem_write(ctx + 0x20, b'\x02')
    core.uc.mem_write(source, opaque)
    rows = []
    def transport(ptr, size, session):
        rows.append(bytes(core.uc.mem_read(ptr, size)))
        assert session == 2
        assert core.uc.reg_read(UC_ARM_REG_R3) == 0x11223344
        assert bytes(core.uc.mem_read(core.uc.reg_read(UC_ARM_REG_SP), 4)) == bytes(4)
        return result
    core.stub(0x19ac, 'log', ret=0)
    core.stub(0x1afc, 'log2', ret=0)
    core.stub(0x13ee0, 'mock_transport', fn=transport)
    returned = core.call(0x6b08, r0=handle, r1=source, r2=len(opaque))
    assert all(row == opaque for row in rows)
    assert core.uc.reg_read(UC_ARM_REG_SP) == STACK_BASE + STACK_SIZE - 0x100
    return {'mock_transport_count': len(rows), 'adds_control_header': False,
            'return_raw_u32': returned}


def audit():
    data = original()
    # Original log-name literal used by the parameter-24 builder, NOT a
    # location component. This does not imply an active Wi-Fi connection.
    name_address = (0x11f90 + 8 + struct.unpack_from('<I', data, 0x12034)[0]) & 0xffffffff
    name = data[name_address:data.index(b'\0', name_address)].decode('ascii')
    assert name == '_addMsgParamWiFiWirelessCarPlay'
    assert struct.unpack_from('<I', data, 0x11fdc)[0] == 0xe3a01018
    return {'libiap_sha256': IAP_SHA, 'control': control_fixture(),
            'raw': raw_fixture(), 'raw_gate_closed': raw_fixture(gate=False),
            'control_function_abi': 'context, message_id, payload_builder, builder_userdata, stack flag',
            'transport_callback_abi': 'buffer, length, context+0x20 byte, context+0 userdata, stack flag',
            'control_buffer': 'context+0x24 -> length at +4, capacity at +8, data pointer at +12',
            'header': '40 40 / big-endian total length / big-endian message ID',
            'tlv': 'big-endian parameter length including 4-byte header / parameter ID / opaque bytes',
            'raw_gate': 'handle[0] parent+0x144 != 0, sender context parent+0x104',
            'identity_parameter_24_builder': name,
            'identity_parameter_24_is_location_advertisement': False,
            'context_byte_is_active_wifi_session_verified': False,
            'location_parameter_semantics_verified': False,
            'thread_safety_and_lifetime_verified': False,
            'hardware_io': False, 'sensor_injection': False,
            'iphone_delivery_verified': False}


if __name__ == '__main__':
    import json
    print(json.dumps(audit(), indent=2))
