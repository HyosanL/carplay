"""Pinned offline steering source/consumer and iAP request audit. NO transmission.

The GUI consumes an atlas coordinate, not a proven angle in physical degrees.
The existing runtime remains speed-only; no capability bit or packet is changed.
"""
import hashlib
import struct
from pathlib import Path
from unicorn.arm_const import UC_ARM_REG_R4
from emu.arm_so import SoCore,SCRATCH
from mods.elf32 import Elf
from tools.audit_vehicle_signal_routes import GUI_SHA
from tools.audit_carplay_routes import IAP_SHA
from tools.can_signal_catalog import decode_pure,state_packet

ROOT=Path('build/base_ota')
UPSTREAM='https://github.com/cvetaevvitaliy/carplay/blob/76e97ff9a1070e8b509339e3e7deef9cc6b92bff/carplay/sdk/AccessorySDK/Support/'


def _pinned(name,sha):
    data=(ROOT/'lib'/name).read_bytes()
    if hashlib.sha256(data).hexdigest()!=sha:raise ValueError('Unknown pinned '+name)
    return data


def archived_word(ident,raw):
    if ident not in (0xc4,0x302) or type(raw) is not int or not 0<=raw<=65535:
        raise ValueError('Only archived 16-bit steering candidates')
    p=bytearray(8);struct.pack_into('<H',p,0 if ident==0xc4 else 2,raw)
    return struct.unpack_from('<H',decode_pure(ident,p),0x1e)[0]


def guide_index(word):
    if type(word) is not int or not 0<=word<=65535:raise ValueError('Not an unsigned word')
    data=_pinned('libzkgui.so',GUI_SHA);e=Elf(data)
    # Original listener: selector byte 0x11 branches into the atlas calculation.
    assert e.u32(0x166a20)==0xe3510011 and e.u32(0x166a28)==0x0a00006f
    core=SoCore(data);p=bytearray(16);p[10]=0x11;p[11:13]=word.to_bytes(2,'big')
    core.uc.mem_write(SCRATCH,bytes(p));core.stub(0xdcb1c,'logger',ret=0)
    core.exit_at(0x166c28,'atlas-index');core.call(0x166bec,r0=SCRATCH)
    if not core.passthrough or core.passthrough[0]!='atlas-index':raise RuntimeError('Atlas bound')
    return core.uc.reg_read(UC_ARM_REG_R4)


def request_mask(ident):
    if type(ident) is not int or not 0<=ident<=65535:raise ValueError('Not a request ID')
    data=_pinned('libiap.so',IAP_SHA);core=SoCore(data);ctx=SCRATCH+512
    core.uc.mem_write(ctx,bytes(28));core.stub(0x13f88,'context',ret=ctx)
    core.stub(0x19ac,'info-logger',ret=0);core.stub(0x1afc,'unknown-id-logger',ret=0)
    core.call(0x140ec,r0=ident,r1=0,r2=0,r3=0)
    return struct.unpack('<HH',bytes(core.uc.mem_read(ctx,4)))[0]


def report():
    return dict(scope='offline original ARM execution; no app patch, advertisement or transmission',
        gui_sha256=GUI_SHA,iap_sha256=IAP_SHA,
        source='0C4/302 -> normalized state+1e -> D0/11 BE16 -> GUI atlas index',
        source_variants={hex(i):{hex(raw):archived_word(i,raw) for raw in (0,0x4d00,0x8000,0xb3ff,65535)} for i in (0xc4,0x302)},
        gui_atlas_examples={str(v):guide_index(v) for v in (1,18,539,540,541,1079)},
        raw_540_means_physical_zero_verified=False,
        request_masks={str(i):request_mask(i) for i in range(10)},
        gyro_request=5,gyro_sentence='PAGCD',gyro_units='3-axis angular rates in degrees/second, NOT steering wheel angle',
        gyro_fields=['reference_seconds','sample_count','offset_seconds,x_degrees_per_second,y_degrees_per_second,z_degrees_per_second (repeated)'],
        primary_source_header=UPSTREAM+'StringUtils.h',primary_source_parser=UPSTREAM+'StringUtils.c',
        direct_steering_sentence_identified=False,
        source_degrees_calibrated=False,vehicle_yaw_model_calibrated=False,
        sensor_axes_verified=False,steering_transmission_enabled=False,
        existing_speed_transport_changed=False,
        needed=['known straight/left/right wheel-angle samples for this installed CAN',
                'a verified vehicle-yaw source, or a separately approved and calibrated vehicle model',
                'axis/frame mapping, requested gyro advertisement and sender integration',
                'iPhone reception and navigation validation'])


if __name__=='__main__':
    import argparse,json
    p=argparse.ArgumentParser();p.add_argument('--output',type=Path);a=p.parse_args();r=report()
    encoded=json.dumps(r,ensure_ascii=False,indent=2)+'\n'
    if a.output:
        a.output.parent.mkdir(parents=True,exist_ok=True);a.output.write_text(encoded,encoding='utf8')
    print(encoded)
