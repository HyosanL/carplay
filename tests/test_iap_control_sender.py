import pytest
from tools.audit_iap_control_sender import tlv_fixture, control_fixture, raw_fixture, original


def test_original_tlv():
    assert tlv_fixture(4, b'abc') == b'\x00\x07\x00\x04abc'


@pytest.mark.parametrize('session,flag,result', [(0,0,0),(1,1,7),(2,255,-1)])
def test_original_control_abi(session, flag, result):
    r = control_fixture(session=session, flag=flag, result=result)
    rows = r['mock_transport_calls']
    assert len(rows) == 1 and rows[0]['session_arg'] == session
    assert rows[0]['flag'] == flag and rows[0]['userdata'] == 0x11223344
    assert r['return_raw_u32'] == result & 0xffffffff


def test_null_control_transport_never_calls():
    assert control_fixture(callback=False)['mock_transport_calls'] == []


@pytest.mark.parametrize('gate,callback,count', [(True,True,1),(False,True,0),(True,False,0)])
def test_raw_is_not_control_encoder(gate, callback, count):
    r = raw_fixture(gate=gate, callback=callback)
    assert r['mock_transport_count'] == count and not r['adds_control_header']


def test_r35_keeps_control_abi_and_packet():
    from mods.carplay_location_trace import apply
    patched, _ = apply(original(), callback_trace=True, route_trace=True)
    assert control_fixture(data=patched) == control_fixture()


def test_unknown_library_refused(tmp_path):
    (tmp_path/'lib').mkdir()
    (tmp_path/'lib/libiap.so').write_bytes(b'unknown')
    with pytest.raises(ValueError): original(tmp_path)


def test_identity_24_is_wifi_component_not_location_support():
    from tools.audit_iap_control_sender import audit
    r = audit()
    assert r['identity_parameter_24_builder'] == '_addMsgParamWiFiWirelessCarPlay'
    assert not r['identity_parameter_24_is_location_advertisement']
