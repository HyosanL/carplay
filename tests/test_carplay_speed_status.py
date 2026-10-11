import struct
import pytest
from tools.analyze_carplay_speed_status import analyze


def test_status_separates_transport_attempt_from_phone_receipt():
    status = analyze(struct.pack('<8I', 0x31505343, 1, 1, 10, 0, 0, 20, 42))
    assert status['speed_advertised'] and status['phone_requested_speed']
    assert status['send_attempts_current_session'] == 10
    assert status['last_result'] == 'attempted'
    assert not status['iphone_receipt_verified']
    assert not status['navigation_app_usage_verified']


def test_status_decodes_error_and_missing_snapshot():
    status = analyze(struct.pack('<8I', 0x31505343, 0, 0, 0, 9, 0xfffffffb, 0xffffffff, 0))
    assert status['last_result'] == 'transport_failed'
    assert status['transport_return'] == -5
    assert status['snapshot_age_ms'] is None


@pytest.mark.parametrize('data', [b'', bytes(31), bytes(32), bytes(33)])
def test_status_rejects_truncation_unknown_format_and_trailing_bytes(data):
    with pytest.raises(ValueError):
        analyze(data)
