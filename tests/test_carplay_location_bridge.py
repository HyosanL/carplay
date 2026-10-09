from dataclasses import replace
import pytest
from mods.carplay_location_bridge import LocationSample, prepare

SAMPLE = LocationSample('vehicle_gnss', 10, 37, 127, 3, 0, 90, 5)

def check(sample=SAMPLE, **kwargs):
    args = dict(now_monotonic=11, connected=True, requested=True,
                source_verified=True, adapter_verified=True)
    args.update(kwargs)
    return prepare(sample, **args)

def test_ready_is_not_sent():
    r = check()
    assert r['ready_for_verified_adapter'] and not r['sent']
    assert not r['iphone_consumption_verified']

@pytest.mark.parametrize('kwargs', [dict(connected=False), dict(requested=False),
    dict(source_verified=False), dict(adapter_verified=False),
    dict(now_monotonic=13), dict(now_monotonic=9), dict(max_age_s=0)])
def test_blocked_lifecycle(kwargs):
    r = check(**kwargs)
    assert not r['ready_for_verified_adapter'] and r['sample'] is None

@pytest.mark.parametrize('changes', [dict(latitude=float('nan')), dict(longitude=181),
    dict(accuracy_m=0), dict(speed_mps=-1), dict(true_heading_deg=360),
    dict(heading_accuracy_deg=None), dict(source='iphone'), dict(source='steering_angle'),
    dict(observed_monotonic=float('inf'))])
def test_no_fake_invalid_or_circular_data(changes):
    assert not check(replace(SAMPLE, **changes))['ready_for_verified_adapter']

def test_heading_optional_not_fabricated():
    r = check(replace(SAMPLE, true_heading_deg=None, heading_accuracy_deg=None))
    assert r['ready_for_verified_adapter'] and r['sample'].true_heading_deg is None
