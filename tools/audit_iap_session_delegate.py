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
    """Legacy mocked constructor fixture; NOT evidence that bytes are ignored.

    0x11484 consumes r1/r2 and creates a copied data object. Mocking it with a
    constant loses the payload, making different inputs appear identical.
    Use carplay_copied_queue_fixture for actual buffer/lifetime evidence.
    """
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


def carplay_copied_queue_fixture(payload=b'offline-fixture', *, allocation_failure=0,
                                  queue_present=True, result=0):
    """Run original export AND original data constructor; mock only alloc/queue.

    No socket/phone I/O. Copy is read before and after source overwrite.
    Queue success is not downstream delivery or queue lifetime verification.
    """
    if not 0 < len(payload) <= 512:
        raise ValueError('Bounded fixture requires 1..512 bytes')
    core = SoCore(pinned('lib/libcarplay.so', CP_SHA))
    ctx, queue, source = SCRATCH+256, SCRATCH+1024, SCRATCH+2048
    objects = [SCRATCH+4096, SCRATCH+4352]
    core.uc.mem_write(source, payload)
    core.uc.mem_write(ctx+0x328, struct.pack('<I', queue if queue_present else 0))
    calls, rows = [], []
    def calloc(count, size, ignored):
        calls.append((count,size))
        index=len(calls)
        if allocation_failure == index: return 0
        assert index <= 2 and count*size <= 4096
        ptr=objects[index-1]
        core.uc.mem_write(ptr, bytes(count*size))
        return ptr
    def memcpy(dst, src, size):
        core.uc.mem_write(dst, bytes(core.uc.mem_read(src,size)))
        return dst
    def enqueue(q, obj, cb):
        if not obj:
            rows.append({'null_data_object':True})
            return result
        ptr, n=struct.unpack('<II', bytes(core.uc.mem_read(obj+8,8)))
        before=bytes(core.uc.mem_read(ptr,n))
        core.uc.mem_write(source, b'X'*len(payload))
        after=bytes(core.uc.mem_read(ptr,n))
        rows.append({'bytes':before.hex(), 'after_source_overwrite':after.hex(),
                     'length':n, 'independent_storage':ptr != source,
                     'callback_link_address':cb-BASE,
                     'userdata_is_carplay_object':core.uc.reg_read(UC_ARM_REG_R3)==ctx,
                     'queue_matches':q==queue})
        return result
    core.stub(0x68c8,'mock_calloc',fn=calloc)
    core.stub(0x6970,'memcpy',fn=memcpy)
    core.stub(0x13d88,'release_failed_object',ret=0)
    core.stub(0xb69f4,'queue_boundary',fn=enqueue)
    # Silence error reporting without changing constructor or queue arguments.
    core.stub(0x4c7c4,'log',ret=0)
    core.stub(0x4c1e0,'log_enabled',ret=0)
    returned=core.call(0x88110,r0=ctx,r1=source,r2=len(payload))
    assert core.uc.reg_read(UC_ARM_REG_SP)==STACK_BASE+STACK_SIZE-0x100
    return {'enqueued':rows,'allocations':calls,'return_raw_u32':returned,
            'phone_receipt_verified':False}


def carplay_ready_fixture(*, create_ok=True, start_result=0):
    """Original app ReceiveIAPTransportReady builds a separate mode3 object.

    Constructor/start are mocked boundaries, NOT a live owner-thread proof.
    App state 0x462cc is distinct from bootstrap state 0x462d4.
    """
    core=SoCore(pinned('bin/lylinkapp', APP_SHA))
    state,handle=SCRATCH+256,SCRATCH+1024
    core.write_u32(0x462cc,state)
    rows=[]
    def defaults(config,a,b):
        core.uc.mem_write(config,bytes(0x138))
        return 0
    def create(config,a,b):
        mode=struct.unpack('<I',bytes(core.uc.mem_read(config+0x40,4)))[0]
        delegate=struct.unpack('<I',bytes(core.uc.mem_read(config+0x118,4)))[0]
        rows.append({'mode':mode,'delegate_link_address':delegate-BASE})
        return handle if create_ok else 0
    core.stub(0x22854,'config_defaults',fn=defaults)
    core.stub(0x137e8,'copy_config_string',ret=0)
    core.stub(0x2af64,'read_mac',ret=0)
    core.stub(0x17144,'read_network_config',ret=1)
    core.stub(0x13ac4,'create_iap_boundary',fn=create)
    core.stub(0x1356c,'start_iap_boundary',ret=start_result)
    core.stub(0x135b4,'log',ret=0)
    core.call(0x22a48)
    assert core.uc.reg_read(UC_ARM_REG_SP)==STACK_BASE+STACK_SIZE-0x100
    saved=struct.unpack('<I',bytes(core.uc.mem_read(state+4,4)))[0]
    return {'config':rows,'handle_saved_at_state_plus4':saved==handle,
            'start_calls':sum(x[0]=='start_iap_boundary' for x in core.calls),
            'start_handle_present':[bool(x[1]) for x in core.calls if x[0]=='start_iap_boundary'],
            'bootstrap_state_modified':core.read_u32(0x462d4)!=0,
            'live_wifi_owner_verified':False}


def carplay_app_transport_fixture(payload=b'offline-fixture', *, present=True, result=0):
    """Original mode3 app delegate reaches the exported CarPlay packet API."""
    if not 0 < len(payload) <= 512: raise ValueError('Bounded packet')
    core=SoCore(pinned('bin/lylinkapp',APP_SHA))
    state,obj,packet=SCRATCH+256,SCRATCH+1024,SCRATCH+2048
    core.write_u32(0x462cc,state)
    core.uc.mem_write(state,struct.pack('<I',obj if present else 0))
    core.uc.mem_write(packet,payload)
    rows=[]
    def send(cp,ptr,n):
        rows.append({'object_matches':cp==obj,'bytes':bytes(core.uc.mem_read(ptr,n)).hex()})
        return result
    core.stub(0x1365c,'exported_SendiAPMessage',fn=send)
    returned=core.call(0x22d0c,r0=packet,r1=len(payload),r2=1,r3=0)
    assert core.uc.reg_read(UC_ARM_REG_SP)==STACK_BASE+STACK_SIZE-0x100
    return {'calls':rows,'return_raw_u32':returned}


def audit():
    a = carplay_copied_queue_fixture()
    b = carplay_copied_queue_fixture(b'different-length-fixture')
    assert a['enqueued'][0]['bytes'] != b['enqueued'][0]['bytes']
    return {'app_sha256': APP_SHA, 'carplay_sha256': CP_SHA,
            'app_delegate_registered': delegate_fixture(),
            'app_delegate_missing': delegate_fixture(registered=False),
            'carplay_named_api_copies_buffer': True,
            'carplay_named_api_queue': a,
            'carplay_ready_object':carplay_ready_fixture(),
            'carplay_mode3_transport':carplay_app_transport_fixture(),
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
            'note': 'SendiAPMessage copies r1/r2 bytes into a data object before enqueue. '
                    'Previous constant constructor mock hid this copy. Full downstream '
                    'queue ownership and physical delivery are not verified.'}


def creator_transport_mode_fixture(mode=2, config_110=4):
    """Original CreateiAP2, field copies only; do not infer an enum's meaning."""
    from tools.audit_iap_control_sender import original
    data=original(); c=SoCore(data)
    config,obj=SCRATCH+256,SCRATCH+1024
    c.uc.mem_write(config+0x40,struct.pack('<I',mode))
    c.uc.mem_write(config+0x110,struct.pack('<I',config_110))
    from unicorn.arm_const import UC_ARM_REG_R4,UC_ARM_REG_R5
    c.uc.reg_write(UC_ARM_REG_R4,config);c.uc.reg_write(UC_ARM_REG_R5,obj)
    c.exit_at(0x64c4,'mode_copied')
    c.call(0x64b4)
    value=struct.unpack('<I',bytes(c.uc.mem_read(obj+0xe8,4)))[0]
    assert value==mode
    return {'mode_raw':value,'mode_input_offset':'0x40','mode_object_offset':'0xe8',
            'config_110_is_mode':False,'wifi_enum_verified':False}


if __name__ == '__main__':
    import json
    print(json.dumps(audit(), indent=2))
