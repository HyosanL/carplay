import struct
from tools.analyze_id6_session import summarize

WIRE = ('[1] WIRE_BEGIN seq=1 channel=5 type=76 bytes=9 packet=1\n'
        '[1] WIRE_DATA seq=2 channel=5 packet=1 offset=0 AA 55 00 05 4C 10 04 00 9B \n')

def test_matches_real_following_write_not_initial_zero_status():
    report=summarize(WIRE+'[1] UART_BRANCH seq=3 site=001189f8 r0=00000009 r6=00000009\n',
        b'LCP1'+struct.pack('<III',2,7,4), 'start_accepted=0\nstart_refused=0\nlast_start_status=0\n')
    assert report['can']['stage']=='start_sent_no_observed_start_reply'
    assert report['can']['matched_uart_writes']==[{'expected':9,'returned':9}]
    assert not report['carplay']['location_delivery_verified']

def test_unrelated_write_not_attributed_and_private_app_text_not_printed():
    report=summarize(WIRE+'[1] APP seq=3 private-device-name\n'
                     '[1] UART_BRANCH seq=4 site=001189f8 r0=00000009 r6=00000009\n')
    assert not report['can']['matched_uart_writes']
    assert 'private-device-name' not in str(report)

def test_refusal_is_not_success():
    assert summarize('',summary_text='start_accepted=0\nstart_refused=1\n')['can']['stage']=='start_refused_do_not_bypass'

def test_enabled_check_before_completion_matches_real_device_order():
    r=summarize(WIRE+'[1] UART_BRANCH seq=3 site=001189e4 r4=00000001\n'
                '[1] UART_BRANCH seq=4 site=001189f8 r0=00000009 r6=00000009\n')
    assert r['can']['matched_uart_writes']==[{'expected':9,'returned':9}]

def test_wide_snapshots_count_attributes_without_leaking_values(tmp_path):
    from zipfile import ZipFile
    from tools.analyze_id6_session import analyze_zip
    archive=tmp_path/'session.zip'
    with ZipFile(archive,'w') as z:
        z.writestr('id6-events.log','[1] PLATFORM_SAMPLE seq=1 mono_ms=100\n')
        z.writestr('sensors-start.txt','/sys/bus/iio/devices/iio:device0/in_illuminance_input=123\n')
        z.writestr('input-devices.txt','private device name')
    report=analyze_zip(archive)
    assert report['platform_snapshot_files']['sensors-start.txt']
    assert not report['platform_snapshot_files']['sensors-end.txt']
    assert report['exposed_numeric_sensor_attribute_counts']=={'in_illuminance_input':1}
    assert 'private device name' not in str(report)
