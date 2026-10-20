import struct
import pytest
from tools.can_signal_catalog import catalog,decode_pure,state_packet


def test_complete_dispatch_catalog_does_not_invent_unknown_sensor_names():
    data=catalog();assert data['standard_ids_tested']==2048 and data['handled_ids']==34
    assert len({r['can_id'] for r in data['signals']})==34
    assert next(r for r in data['signals'] if r['can_id']=='0x202')['body']=='0x08002D64'
    assert not data['independent_lux_verified'] and not data['gnss_fix_or_coordinates_verified']


@pytest.mark.parametrize('ident',(0xa5,0xaa))
@pytest.mark.parametrize('rpm',(0,1000,3000,6000))
def test_rpm_original_decoder_and_serial(ident,rpm):
    payload=bytearray(8);offset=5 if ident==0xa5 else 4
    struct.pack_into('<H',payload,offset,rpm*4)
    state=decode_pure(ident,payload);assert struct.unpack_from('<H',state,8)[0]==rpm
    if rpm:assert state_packet('rpm',rpm)==[(0xd0,'435c'+rpm.to_bytes(2,'big').hex())]


@pytest.mark.parametrize('speed',(1,20,62,100,200))
def test_speed_original_decoder_and_serial(speed):
    payload=bytearray(8);struct.pack_into('<H',payload,2,speed*62)
    assert decode_pure(0x1a1,payload)[5]==speed
    assert state_packet('speed',speed)==[(0xd0,bytes([0x43,0x55,speed]).hex())]


@pytest.mark.parametrize('raw',(0,40,80,100,140))
def test_outside_temperature_field_not_continuous_illuminance(raw):
    state=decode_pure(0x2ca,bytes([raw])+bytes(7));expected=raw+48
    assert state[0x14]==expected
    assert state_packet('outside',expected)==[(0xd0,bytes([0x43,0x71,expected]).hex())]


@pytest.mark.parametrize('ident',(0xc4,0x302))
@pytest.mark.parametrize('raw',(0,0x2000,0x8000,0xffff))
def test_angle_candidate_is_only_a_bounded_unidentified_field(ident,raw):
    p=bytearray(8);struct.pack_into('<H',p,0 if ident==0xc4 else 2,raw)
    result=struct.unpack_from('<H',decode_pure(ident,p),0x1e)[0]
    assert 0<=result<=1080
