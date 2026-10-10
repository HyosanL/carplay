import pytest
from emu.arm_so import BASE
from tools.audit_iap_session_delegate import delegate_fixture, carplay_queue_fixture, pinned, APP_SHA


@pytest.mark.parametrize('result', [0,17,-1])
def test_original_delegate_preserves_first_three_args_but_clobbers_r3(result):
    r = delegate_fixture(result=result)
    assert r['return_raw_u32'] == result & 0xffffffff
    assert r['calls'] == [{'bytes': b'offline-fixture'.hex(), 'arg2':2,
                           'arg3':BASE+0x25d70,'stack_flag':1}]


def test_unregistered_delegate_returns_zero_without_send():
    assert delegate_fixture(registered=False) == {'calls':[], 'return_raw_u32':0}


def test_named_api_does_not_forward_arbitrary_buffer_arguments():
    a = carplay_queue_fixture(0x11111111,17)
    assert a == carplay_queue_fixture(0x22222222,90)
    assert len(a['enqueued']) == 1
    assert a['enqueued'][0]['callback_link_address'] == 0x8afdc


def test_unrecognized_build_refused(tmp_path):
    (tmp_path/'bin').mkdir()
    (tmp_path/'bin/lylinkapp').write_bytes(b'unknown')
    with pytest.raises(ValueError): pinned('bin/lylinkapp',APP_SHA,tmp_path)
