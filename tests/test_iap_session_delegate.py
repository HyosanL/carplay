import pytest
from emu.arm_so import BASE
from tools.audit_iap_session_delegate import (delegate_fixture, carplay_queue_fixture,
    carplay_copied_queue_fixture, pinned, APP_SHA)
from tools.audit_iap_session_delegate import carplay_ready_fixture, carplay_app_transport_fixture


@pytest.mark.parametrize('result', [0,17,-1])
def test_original_delegate_preserves_first_three_args_but_clobbers_r3(result):
    r = delegate_fixture(result=result)
    assert r['return_raw_u32'] == result & 0xffffffff
    assert r['calls'] == [{'bytes': b'offline-fixture'.hex(), 'arg2':2,
                           'arg3':BASE+0x25d70,'stack_flag':1}]


def test_unregistered_delegate_returns_zero_without_send():
    assert delegate_fixture(registered=False) == {'calls':[], 'return_raw_u32':0}


def test_legacy_constant_constructor_mock_hides_input_not_a_transport_proof():
    a = carplay_queue_fixture(0x11111111,17)
    assert a == carplay_queue_fixture(0x22222222,90)
    assert len(a['enqueued']) == 1
    assert a['enqueued'][0]['callback_link_address'] == 0x8afdc


@pytest.mark.parametrize('payload',[b'a',b'fixture',bytes(range(256))*2])
@pytest.mark.parametrize('result',[0,17,-1])
def test_original_api_copies_payload_before_queue_and_source_can_expire(payload,result):
    r=carplay_copied_queue_fixture(payload,result=result)
    assert r['return_raw_u32']==result & 0xffffffff
    row=r['enqueued'][0]
    assert row['bytes']==row['after_source_overwrite']==payload.hex()
    assert row['length']==len(payload) and row['independent_storage']
    assert row['queue_matches'] and row['userdata_is_carplay_object']
    assert row['callback_link_address']==0x8afdc


@pytest.mark.parametrize('allocation_failure',[1,2])
def test_copy_failure_and_no_queue_are_not_phone_receipt(allocation_failure):
    r=carplay_copied_queue_fixture(allocation_failure=allocation_failure)
    # Original API may queue a null data object; caller must not call this success.
    assert r['enqueued']==[{'null_data_object':True}]
    assert not r['phone_receipt_verified']


def test_no_queue_does_not_allocate_or_enqueue():
    r=carplay_copied_queue_fixture(queue_present=False)
    assert r['enqueued']==[] and r['allocations']==[]


@pytest.mark.parametrize('start_result',[0,1,-1])
def test_actual_carplay_ready_uses_separate_mode3_handle_and_delegate(start_result):
    r=carplay_ready_fixture(start_result=start_result)
    assert r['config']==[{'mode':3,'delegate_link_address':0x22d0c}]
    assert r['handle_saved_at_state_plus4'] and r['start_calls']==1
    assert not r['bootstrap_state_modified'] and not r['live_wifi_owner_verified']


def test_original_failed_create_still_calls_start_with_null_so_bridge_must_not_bind():
    r=carplay_ready_fixture(create_ok=False)
    assert not r['handle_saved_at_state_plus4'] and r['start_handle_present']==[False]


@pytest.mark.parametrize('present',[True,False])
@pytest.mark.parametrize('result',[0,19,-1])
def test_actual_mode3_delegate_forwards_packet_or_fails_without_object(present,result):
    payload=bytes.fromhex('40400006fffb')
    r=carplay_app_transport_fixture(payload,present=present,result=result)
    assert r['calls']==([{'object_matches':True,'bytes':payload.hex()}] if present else [])
    assert r['return_raw_u32']==(result if present else -1)&0xffffffff


def test_unrecognized_build_refused(tmp_path):
    (tmp_path/'bin').mkdir()
    (tmp_path/'bin/lylinkapp').write_bytes(b'unknown')
    with pytest.raises(ValueError): pinned('bin/lylinkapp',APP_SHA,tmp_path)
