from pathlib import Path
import pytest
from tools.audit_carplay_location_provider import audit

def test_original_location_factory_leaves_providers_unbound():
    result=audit()
    assert result['factory_start_callback_null']
    assert result['factory_stop_callback_null']
    assert result['factory_user_data_null']
    assert result['factory_parent_preserved']
    assert result['location_context_accessor_direct_call_sites']==['0x13fe4','0x14130']
    assert not result['public_location_provider_registration_exports']

def test_provider_audit_never_injects_or_promotes_source_support():
    result=audit()
    for key in ('callbacks_modified','sensor_injection_enabled',
                'device_gnss_source_identified','device_steering_source_identified'):
        assert result[key] is False

def test_unknown_library_is_not_audited(tmp_path):
    folder=tmp_path/'lib';folder.mkdir();(folder/'libiap.so').write_bytes(b'unknown')
    with pytest.raises(ValueError,match='fixed-address'):audit(tmp_path)
