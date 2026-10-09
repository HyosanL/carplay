from tools.analyze_id6_events import analyze

def test_split_rx_and_tx_reconstructed_and_ack_identified():
    text='''[100] START seq=1 button
[100] RX_BEGIN seq=2 channel=5 type=0 bytes=9 packet=1
[100] RX_DATA seq=3 channel=5 packet=1 offset=0 AA 55 00 05 DE 
[100] RX_DATA seq=4 channel=5 packet=1 offset=5 10 04 02 07 
[100] TX_BEGIN seq=5 channel=5 type=76 bytes=3 packet=2
[100] TX_DATA seq=6 channel=5 packet=2 offset=0 01 02 03 
'''
    result=analyze(text)
    assert result['capture_issues']==[]
    assert result['tx_requests'][0]['payload']=='01 02 03'
    assert result['rx_by_channel']['5']['can_events'][0]['event']=='refused'

def test_missing_packet_data_is_explicit_and_not_no_reply_claim():
    result=analyze('[1] RX_BEGIN seq=1 channel=5 type=0 bytes=9 packet=3\n')
    assert result['capture_issues'] and result['rx_by_channel']=={}

def test_uart_write_and_brightness_events_are_not_interpreted_as_can_ack():
    result=analyze('[1] UART_BRANCH seq=2 site=001189f8 r0=ffffffff r6=00000009 errno=5\n[2] DISPLAY_READBACK seq=3 SDK brightness=100 blank_overlay=0')
    assert 'write return' in result['update_and_display_events'][0]['meaning']
    assert result['rx_by_channel']=={}


def test_wall_clock_change_and_wire_frame_are_separate_from_rx():
    result=analyze('''[40000] WIRE_BEGIN seq=1 channel=0 type=0 bytes=9 packet=1
[7601] WIRE_DATA seq=2 channel=0 packet=1 offset=0 AA 55 00 05 4C 10 04 00 9B 
''')
    assert result['capture_issues']==[]
    assert result['clock_changes']==[{'sequence':2,'backward_seconds':32399}]
    assert result['wire_transmissions'][0]['decoded']['valid_frames']==1
    assert result['wire_transmissions'][0]['decoded']['frame_types']=={'0x4c':1}
    assert result['rx_by_channel']=={}
