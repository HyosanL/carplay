from tools.vehicle_signal_inventory import inventory
from tools.analyze_id6_events import analyze
from emu.frames import encode

def packet(raw,seq=1,mono_ms=None,channel=5):
    return dict(raw=raw.hex(),channel=channel,sequence=seq,mono_ms=mono_ms)

def test_fragmented_frames_and_known_paths_no_guessed_units():
    a=encode(0xd0,b'\x43\x55\x01');b=encode(0xd0,b'\x43\x55\x02')
    r=inventory([packet(a[:3],1,100),packet(a[3:],2,120),packet(b,3,170)])
    f=r['fields'][0]
    assert f['count']==2 and f['byte_changes']=={'2':1}
    assert f['arrival_gap_ms_min']==50
    assert r['identification_matrix']['speed']=='observed_app_path'
    assert not f['units_and_vehicle_semantics_verified']
    assert 'payload' not in f

def test_unknown_not_mislabeled_steering_or_heading():
    r=inventory([packet(encode(0xd0,b'\x11\x00\x00')),packet(encode(0xd0,b'\x11\x00\xff'),2)])
    assert r['fields'][0]['classification']=='unidentified'
    assert r['identification_matrix']['steering_angle']=='not_identified'
    assert r['fields'][0]['arrival_gap_ms_min'] is None

def test_twos_complement_checksum_and_partial_report():
    raw=bytearray(encode(0x8d,b'\x01'));raw[-1]=(-raw[-1])&255
    r=inventory([packet(bytes(raw)+b'\xaa\x55')])
    assert r['fields'][0]['classification']=='daynight_app_path'
    assert r['partial_bytes_by_channel']=={'5':2}

def test_nonvehicle_channels_counts_only():
    r=inventory([packet(encode(0xd0,b'\x43\x55\x01'),channel=7)])
    assert not r['fields'] and r['frame_type_counts']=={'ch7/0xd0':1}

def test_monotonic_metadata_backward_wallclock_compatible():
    raw=encode(0x8d,b'\x00')
    text=f'[100] RX_BEGIN seq=1 channel=5 type=141 bytes={len(raw)} packet=1 mono_ms=1234\n'
    text+=f'[1] RX_DATA seq=2 channel=5 packet=1 offset=0 {raw.hex(" ").upper()} \n'
    r=analyze(text)
    assert r['rx_packets'][0]['mono_ms']==1234
    assert len(r['clock_changes'])==1

def test_no_observation_is_not_absence():
    assert inventory([])['identification_matrix']['absolute_heading']=='not_identified'
