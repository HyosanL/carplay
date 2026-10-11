import pytest
from tools.audit_coprocessor_sensors import dispatch_ids,decode_light,serial_state,decode_archived_gear

def test_all_standard_ids_correct_link_address_dispatch():
    rows=dispatch_ids()
    assert len(rows)==2048
    assert rows[0x202]==0x0800299a
    assert rows[0x32e]==0x08003954
    assert len({i for i,a in rows.items() if a!=0x08003954})==34

@pytest.mark.parametrize('byte',range(256))
def test_original_headlight_decision_all_values(byte):
    assert decode_light(byte)==(0 if byte in (254,255) else 1)

@pytest.mark.parametrize('value',[0,1,2,255])
def test_light_serial_is_boolean_not_lux(value):
    assert serial_state('light',value)==[(0x8d,'01' if value==1 else '00')]

@pytest.mark.parametrize('value',[0,49,50,51,52,255])
def test_candidate_gear_field_forwarded_but_not_semantically_identified(value):
    assert serial_state('gear_candidate',value)==[(0xd0,bytes([0x43,0x54,value]).hex())]

@pytest.mark.parametrize('raw,wire',[(0,0),(1,0x34),(2,0x32),(3,0x31),(4,0),(5,0x33)])
def test_original_gear_decoder_not_a_generic_bmw_bus_mapping(raw,wire):
    assert decode_archived_gear(raw)==wire
