import pytest
from tools.compare_can_update_versions import SOURCES, run_start_payload, run_sender, run_ack_gate


@pytest.mark.parametrize('version', SOURCES)
def test_archived_can_start_command_and_actual_serial_frame_are_identical(version):
    assert run_start_payload(version) == [{'channel': 5, 'kind': 0x4c, 'payload': '10 04 00'}]
    assert run_sender(version) == [{'channel': 5, 'wire': 'aa 55 00 05 4c 10 04 00 9b'}]


@pytest.mark.parametrize('version', SOURCES)
@pytest.mark.parametrize('status', [0, 1, 2, 255])
def test_archived_start_ack_gate_never_accepts_nonzero_status(version, status):
    assert run_ack_gate(version, status=status) == ('accepted_can' if status == 0 else 'returned')


@pytest.mark.parametrize('version', SOURCES)
def test_de_zero_zero_is_not_a_start_ack_in_old_or_new_app(version):
    assert run_ack_gate(version, subtype=0, target=0) != 'accepted_can'
