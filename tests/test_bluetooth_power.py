"""Actual BT power click/AT command regression; not physical Bluetooth tests."""
import pytest

from tools.audit_bluetooth_power import TREES, switch_case


@pytest.mark.parametrize("revision", ["r36", "r41"])
@pytest.mark.parametrize("on", [False, True])
def test_real_switch_click_sends_power_command_but_does_not_fake_state(revision, on):
    result = switch_case(TREES[revision], on=on)
    assert result["stored"] == [["bt_power_key", int(not on)]]
    assert result["writes"] == [[7, "AT#P0\r\n" if on else "AT#P1\r\n"]]
    assert result["on_after_no_response"] is on
    assert not result["daemon_or_radio_verified"]


@pytest.mark.parametrize("revision", ["r36", "r41"])
def test_no_bt_serial_fd_still_saves_setting_but_cannot_turn_radio_on(revision):
    result = switch_case(TREES[revision], fd=-1)
    assert result["stored"] == [["bt_power_key", 1]]
    assert result["writes"] == []
    assert result["on_after_no_response"] is False


@pytest.mark.parametrize("revision", ["r36", "r41"])
@pytest.mark.parametrize("write_result", [-1, 0, 2])
def test_failed_or_partial_write_never_counts_as_power_on(revision, write_result):
    result = switch_case(TREES[revision], write_result=write_result)
    assert result["writes"] == [[7, "AT#P1\r\n"]]
    assert result["on_after_no_response"] is False
