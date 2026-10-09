from tools.audit_can_mcu_relay import (
    MCU_BASE, CAN_BASE, archived_core, run_mcu_relay, run_can_boot_request, run_mcu_boot_reply,
)
from pathlib import Path
import hashlib
import subprocess
import sys


def test_internal_boot_reply_is_translated_to_app_start_ack():
    assert run_mcu_boot_reply(1) == [{'type': 0xde, 'payload': '10 04 00'}]
    assert run_mcu_boot_reply(0) == [{'type': 0xde, 'payload': '10 04 01'}]
    assert run_mcu_boot_reply(2) == []


def test_linked_reset_handlers_and_literal_frames_match():
    mcu, _ = archived_core('mcuUpdate_tk1130_05.mce', MCU_BASE)
    can, _ = archived_core('can_tk668_bmw.mce', CAN_BASE)
    assert mcu.read_mem(0x08004188, 4) == bytes.fromhex('06488047')
    assert can.read_mem(0x08002168, 4) == bytes.fromhex('06488047')
    assert mcu.read_mem(0x0800a98b, 7) == bytes.fromhex('aa5500035001ac')


def test_mcu_real_selector_queues_can_update_entry():
    result = run_mcu_relay()
    assert result['queued_frames'] == ['aa 55 00 03 50 01 ac']
    assert result['mmio_accesses'] == 0


def test_other_control_is_distinct_and_wrong_target_not_forwarded():
    assert run_mcu_relay(1)['queued_frames'] == ['aa 55 00 03 50 02 ab']
    assert run_mcu_relay(selector=3)['queued_frames'] == []


def test_can_application_requests_bootloader_with_mock_flash_only():
    result = run_can_boot_request()
    assert result['mock_flash_writes'] == [{'address': '0x8001800', 'bytes': 'a5 00 00 00'}]
    assert result['exit'] == '0x8006264'
    assert result['mmio_accesses'] == 0
    assert run_can_boot_request(2)['mock_flash_writes'] == []


def test_historical_wrong_base_generator_stops_without_changing_candidates():
    candidates = [Path('build') / ('mce-' + variant) / 'can_tk668_bmw.mce'
                  for variant in ('origdate', 'newdate')]
    def snapshot():
        return [hashlib.sha256(path.read_bytes()).hexdigest() if path.exists() else None
                for path in candidates]
    before = snapshot()
    result = subprocess.run([sys.executable, 'mods/patch_canbus.py'],
                            capture_output=True, text=True, timeout=15)
    assert result.returncode != 0
    assert 'generation disabled' in result.stderr
    assert snapshot() == before
