import struct
import pytest
from tools import probe_can_ota_server as probe


def directory_record(name):
    record = bytearray(46)
    record[:4] = b'PK\x01\x02'
    struct.pack_into('<HHH', record, 28, len(name), 0, 0)
    return bytes(record) + name


def test_zip_named_mce_directory_is_not_firmware(monkeypatch):
    directory = directory_record(b'can.mce/') + directory_record(b'can.mce/manual.pdf')
    footer = struct.pack('<4s4H2IH', b'PK\x05\x06', 0, 0, 2, 2, len(directory), 100, 0)
    calls = []
    def fetch(url, byte_range, limit):
        calls.append((byte_range, limit))
        return 206, {'Content-Range': 'bytes 0-99/100'}, footer if len(calls) == 1 else directory
    monkeypatch.setattr(probe, 'range_bytes', fetch)
    result = probe.inspect_zip_directory()
    assert result['pdf_files'] == 1 and result['firmware_files'] == 0
    assert calls == [('-65536', 65536), (f'100-{99 + len(directory)}', len(directory))]


def test_large_zip_directory_is_not_downloaded(monkeypatch):
    footer = struct.pack('<4s4H2IH', b'PK\x05\x06', 0, 0, 2, 2, 131073, 100, 0)
    monkeypatch.setattr(probe, 'range_bytes', lambda *args: (206, {'Content-Range': 'bytes 0-99/100'}, footer))
    with pytest.raises(ValueError, match='big ZIP directory'):
        probe.inspect_zip_directory()


def test_ignored_tail_range_does_not_trigger_full_download(monkeypatch):
    monkeypatch.setattr(probe, 'range_bytes', lambda *args: (200, {}, b'PK'))
    with pytest.raises(ValueError, match='refusing full ZIP download'):
        probe.inspect_zip_directory()
