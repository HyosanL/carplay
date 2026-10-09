from tools.analyze_id6_events import analyze


def test_gps_requests_are_not_position_delivery():
    result = analyze('[1] APP seq=1 GPS START--------------!!!\n'
                     '[2] APP seq=2 GPS STOP--------------!!!\n'
                     '[3] APP seq=3 GPS START--------------!!!')
    evidence = result['carplay_evidence']
    assert evidence['gps_start_requests'] == 2
    assert evidence['gps_stop_requests'] == 1
    assert not evidence['gnss_fix_verified']
    assert not evidence['location_delivery_to_iphone_verified']
    assert not evidence['steering_angle_delivery_verified']


def test_no_markers_does_not_claim_gps_absent():
    evidence = analyze('[1] START seq=1 button')['carplay_evidence']
    assert evidence['gps_start_requests'] == 0
    assert 'do not prove GPS is unsupported' in evidence['note']


def test_only_app_markers_count_and_summary_contains_no_location():
    evidence = analyze('[1] TX_DATA seq=1 GPS START--------------!!!\n'
                       '[2] APP seq=2 GPS START--------------!!! lat=37.123 lon=127.456')['carplay_evidence']
    assert evidence['gps_start_requests'] == 1
    assert '37.123' not in str(evidence)
    assert '127.456' not in str(evidence)
