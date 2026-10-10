import pytest
from tools.audit_vehicle_signal_routes import audit,original_conversion

@pytest.mark.parametrize('value',[0,50,100,255])
def test_original_speed_byte_conversion(value):assert original_conversion('speed',value)==value

@pytest.mark.parametrize('value',[0,800,2500,6000])
def test_original_rpm_big_endian_conversion(value):assert original_conversion('rpm',value)==value

@pytest.mark.parametrize('value',[108,128,168])
def test_original_temperature_conversion(value):assert original_conversion('outside_temperature',value)==(value-128)*0.5

def test_all_current_night_calls_use_existing_bit():
    result=audit()
    assert len(result['night_api_calls'])==3
    assert not result['independent_ambient_source_verified']
