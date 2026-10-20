import struct,zipfile
import pytest
from tools.analyze_carplay_yaw_status import decode,read


def fixture():return struct.pack('<20I',0x31574159,1,1,1,1,12,11,0xfffffff9,10,30,
                                  546,36,0x33,0xfffffe0c,42,123,1000,4,7,0xfffffff9)


def test_signed_bounded_status_and_evidence_boundaries(tmp_path):
    result=decode(fixture())
    assert result['attempts']==12 and result['raw_return']==-7
    assert result['last_attempt_return']==-7 and result['current_model_deg_per_s']==-.5
    assert not result['iphone_receipt_verified'] and not result['only_during_gnss_loss']
    with zipfile.ZipFile(tmp_path/'local.zip','w') as z:z.writestr('ID6-DIAG-NATIVE/carplay-yaw.status',fixture())
    assert read(tmp_path/'local.zip')==result


@pytest.mark.parametrize('data',[b'',bytes(80),fixture()[:-1],fixture()+b'\0'])
def test_bad_size_version_or_magic(data):
    with pytest.raises(ValueError):decode(data)
