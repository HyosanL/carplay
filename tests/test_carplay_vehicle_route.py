import pytest
from mods.carplay_vehicle_route import VehicleSpeedRoute, classify_frame


def route():
    r = VehicleSpeedRoute()
    r.session_changed(connected=True)
    r.request([4])
    r.accept_validated_frame(5, 0xd0, b'\x43\x55\x24', 10)
    return r


def ready(r, **changes):
    args = dict(now_monotonic=11, physical_kmh_verified=True, direction='forward',
                direction_verified=True, request_mapping_verified=True,
                wifi_adapter_verified=True)
    args.update(changes)
    return r.prepare(**args)


def test_offline_positive_is_not_transmission():
    result = ready(route())
    assert result['ready_for_verified_adapter']
    assert result['normalized_sample']['speed_mps'] == 10
    assert result['wire_payload'] is None and not result['sent']


@pytest.mark.parametrize('changes', [dict(physical_kmh_verified=False),
    dict(direction_verified=False), dict(direction='unknown'),
    dict(request_mapping_verified=False), dict(wifi_adapter_verified=False),
    dict(now_monotonic=13), dict(now_monotonic=9), dict(now_monotonic=float('nan'))])
def test_missing_evidence_blocks(changes):
    assert not ready(route(), **changes)['ready_for_verified_adapter']


def test_r35_gnss_only_request_does_not_allow_speed():
    r = route()
    r.request([1, 2, 3])
    assert 'vehicle_speed_not_requested' in ready(r)['reasons']


def test_disconnect_reconnect_clears_sample_and_request():
    r = route()
    r.session_changed(connected=False)
    r.session_changed(connected=True)
    assert r.latest is None and not r.requested_ids
    assert not ready(r)['ready_for_verified_adapter']


def test_old_arrival_does_not_replace_latest():
    r = route()
    r.accept_validated_frame(5, 0xd0, b'\x43\x55\xff', 9)
    assert r.latest.raw == 36


@pytest.mark.parametrize('channel,kind,payload', [(4,0xd0,b'\x43\x55\x24'),
    (5,0xde,b'\x10\x04\x00'), (5,0xd0,b'\x11\x02\x24'),
    (5,0xd0,b'\x43\x55\x24\x00'), (5,0x8d,b'\x02')])
def test_unknown_or_control_never_routed(channel, kind, payload):
    assert classify_frame(channel, kind, payload) is None


def test_verified_original_conversions():
    assert classify_frame(5,0xd0,b'\x43\x5c\x13\x88') == ('rpm',5000)
    assert classify_frame(5,0xd0,b'\x43\x71\xa8') == ('outside_temperature_c',20)
    assert classify_frame(5,0xd0,b'\x43\x70\x01') == ('safety3',True)
    assert classify_frame(5,0x8d,b'\x01') == ('daynight',True)
