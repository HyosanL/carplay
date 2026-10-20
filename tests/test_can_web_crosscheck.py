import pytest
from tools.can_web_crosscheck import probe,ids,Tables,report,angle_observations,angle_log_observations
from tools.can_signal_catalog import state_packet


@pytest.mark.parametrize('value',(1,100,539,540,541,1000,1079))
def test_original_angle_word_sender_not_lux_or_gps(value):
    assert state_packet('angle_word',value)==[(0xd0,b'\x11'.hex()+value.to_bytes(2,'big').hex())]


@pytest.mark.parametrize('value',(0,1080))
def test_original_angle_endpoints_are_suppressed(value):assert not state_packet('angle_word',value)


@pytest.mark.parametrize('ident',(0x286,0x32e,0x34a,0x34c))
def test_loopy_ambient_and_gps_ids_not_handled_by_archived_dispatcher(ident):assert ids()[ident]==0x08003954


def test_temperature_bytes_do_not_reach_3f9_decoder():
    for value in (0,48,100,150,255):
        p=bytes([value])*6+b'\x01\xff';result=probe(0x3f9,p)
        assert result['read_data_bytes']==[6] and bytes.fromhex(result['state'])[4]==0x34


@pytest.mark.parametrize('ident',(0x2b2,0x3af))
def test_recognized_noop_is_not_a_forwarded_sensor(ident):assert not probe(ident,bytes(8))['read_data_bytes']


def test_date_and_distance_fields_match_primary_source_byte_positions():
    date=probe(0x2f8,bytes.fromhex('0c223803a0ea0700'))
    assert date['read_data_bytes']==list(range(7))
    distance=probe(0x330,bytes.fromhex('0102032800000000'))
    assert distance['read_data_bytes']==[0,1,2,3]


def test_loopy_ids_are_hex_without_required_0x_prefix():
    p=Tables();p.feed('<table><tr><td>1C2</td><td>8</td><td>x</td><td>x</td><td>PDC</td></tr></table>')
    assert p.rows==[['1C2','8','x','x','PDC']]


def test_dlc_gated_gear_handler_is_not_mislabeled_noop():
    assert probe(0x304,bytes.fromhex('0100000000000000'),dlc=8)['read_data_bytes']==[]
    r=probe(0x304,bytes.fromhex('0100000000000000'),dlc=2)
    assert r['read_data_bytes']==[0] and bytes.fromhex(r['state'])[4]==0x34


def test_report_is_bounded_without_mocking_ignition_gpio():
    r=report()
    assert r['handled_ids']==34 and '0x130' in r['not_pure_probed']
    assert r['handler_probes']['0x304']==dict(dlc=2,read_data_bytes=[0])
    assert not r['angle_degrees_calibrated'] and not r['carplay_angle_delivery_verified']


@pytest.mark.parametrize('twos',(False,True))
def test_angle_aggregate_handles_split_checksums_without_exposing_raw(twos):
    from emu.frames import encode
    raw=bytearray()
    for value in (539,540,540):
        frame=bytearray(encode(0xd0,b'\x11'+value.to_bytes(2,'big')))
        if twos:frame[-1]=(-frame[-1])&255
        raw.extend(frame)
    packets=[dict(channel=5,raw=raw[:7].hex()),dict(channel=5,raw=raw[7:].hex()),
             dict(channel=7,raw=encode(0xd0,b'\x11\xff\xff').hex())]
    assert angle_observations(packets)==dict(count=3,distinct=2,minimum=539,maximum=540,
        physical_units_verified=False,carplay_delivery_verified=False)


def test_native_hex_log_does_not_invent_channel_metadata():
    from emu.frames import encode
    raw=encode(0xd0,b'\x11\x02\x1c')
    r=angle_log_observations('[123] zkgui: '+raw.hex(' ')+'\n')
    assert r['count']==1 and r['minimum']==540
    assert r['source_format']=='native-hex' and not r['channel_metadata_present']
