import pytest
from tools.audit_steering_carplay import archived_word,guide_index,request_mask
from tools.can_signal_catalog import state_packet
from mods.carplay_vehicle_route import classify_frame,VehicleSpeedRoute


@pytest.mark.parametrize('ident',(0xc4,0x302))
@pytest.mark.parametrize('raw',(0,0x2fff,0x3000,0x4cff,0x4d00,0x7fff,0x8000,0xb3ff,0xb400,65535))
def test_archived_normalization_is_not_a_degree_or_heading(ident,raw):
    if ident==0xc4:
        shifted=(0x2fff-min(raw,0x2fff)) if raw<0x8000 else (0xffff-raw+0x2fff)&65535
        expected=min(1080,shifted//22)
    else:expected=1080-min(1080,(min(max(raw,0x4d00),0xb3ff)-0x4d00)//24)
    assert archived_word(ident,raw)==expected


@pytest.mark.parametrize('word',(1,17,18,539,540,541,1079,1080))
def test_original_gui_consumes_word_as_18_step_atlas_index(word):assert guide_index(word)==word//18


def test_same_apparent_can_center_is_not_a_universal_540_zero():
    assert archived_word(0xc4,0)==558
    assert archived_word(0x302,0x8000)==536
    assert archived_word(0xc4,0)!=archived_word(0x302,0x8000)


@pytest.mark.parametrize('ident',range(1,8))
def test_original_location_parser_masks(ident):assert request_mask(ident)==1<<(ident-1)


@pytest.mark.parametrize('ident',(0,8,9,255,65535))
def test_do_not_invent_a_steering_request_type(ident):assert request_mask(ident)==0


@pytest.mark.parametrize('word',(1,540,1079))
def test_angle_is_only_classified_and_never_becomes_a_speed_sample(word):
    payload=b'\x11'+word.to_bytes(2,'big')
    assert state_packet('angle_word',word)==[(0xd0,payload.hex())]
    assert classify_frame(5,0xd0,payload)==('steering_word_uncalibrated',word)
    r=VehicleSpeedRoute();r.session_changed(connected=True);r.request([4,5,7])
    r.accept_validated_frame(5,0xd0,payload,1.0)
    assert r.latest is None
    assert not r.prepare(now_monotonic=1.1)['ready_for_verified_adapter']


@pytest.mark.parametrize('payload',(b'\x11',b'\x11\x02',b'\x11\x02\x1c\x00',b'\x11\x00\x00',b'\x11\x04\x38',b'\x11\xff\xff'))
def test_bad_or_suppressed_angle_words_do_not_get_units(payload):assert classify_frame(5,0xd0,payload) is None
