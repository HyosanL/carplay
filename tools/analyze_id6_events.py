"""Offline r28 events report; do not upload raw logs or this report unredacted."""
import argparse,json,re
from pathlib import Path
from mods.canbus_diagnostics import analyze_rx

BRANCHES={
 '001189e4':'UART enabled check: r4=0 means UART is not open/enabled',
 '001189f8':'UART write completion: r0=write return, r6=expected bytes; errno meaningful on negative r0',
 '00267f8c':'CAN file storage-path selection',
 '00267fa0':'CAN file access result: r0=access return',
 '00267fb8':'CAN file access result: r0=access return',
 '00267fd0':'CAN file access result: r0=access return',
 '002680bc':'CAN stream open result',
 '002680d8':'CAN stream error-state flags r3',
 '00268174':'CAN stream post-read state',
 '00268230':'CAN file payload chunk-count finalization',
 '00268254':'CAN last chunk bytes r4 versus 1024',
 '00268364':'CAN external/storage file access result',
 '00269c0c':'CAN start callback file access result',
 '00269cb0':'CAN start fallback file access result',
 '00269cc8':'CAN start fallback file access result',
 '0027507c':'MCU header/version comparison r2/r3',
 '002754d8':'MCU header/version comparison r2/r3',
 '002756f0':'MCU header/version comparison r2/r3',
 '0026b51c':'DE subtype check: r3=0x10 enters update-start reply handling',
 '0026b654':'Update-start target check: r8=4 selects CAN',
 '0026b660':'CAN update-start status check: r9=0 accepts; nonzero returns without transfer',
}

def summarize_carplay_evidence(events):
    """Count known app markers only; never infer a fix or expose location text.

    Legacy GPS START/STOP labels are NOT reliable GNSS request markers.
    Archived MCU type14 executes navigation audio control. Keep old field
    names for report compatibility only. APP capture may omit vendor logs.
    """
    markers = {'gps_start_requests': 'GPS START--------------!!!',
               'gps_stop_requests': 'GPS STOP--------------!!!'}
    counts = {key: sum(event['kind'] == 'APP' and marker in event['text']
                       for event in events) for key, marker in markers.items()}
    return {**counts, 'gnss_fix_verified': False,
            'location_delivery_to_iphone_verified': False,
            'steering_angle_delivery_verified': False,
            'legacy_gps_marker_semantics_verified': False,
            'note': 'Legacy GPS-labelled counters are not validated GNSS requests: archived MCU type14 controls navigation audio. Zero markers do not prove GPS is unsupported. These counters do not prove location delivery. Vendor-library capture coverage is unverified.'}


def analyze(text):
    packets={};events=[];issues=[];clock_changes=[];previous=None
    for line in text.splitlines():
        m=re.fullmatch(r'\[(\d+)\] (\w+) seq=(\d+) (.*)',line)
        if not m:continue
        epoch,kind,seq,body=m.groups();event=dict(epoch=int(epoch),kind=kind,sequence=int(seq),text=body)
        events.append(event)
        if previous and event['epoch']<previous['epoch']:
            clock_changes.append(dict(sequence=int(seq),backward_seconds=previous['epoch']-event['epoch']))
        previous=event
        if kind in ('RX_BEGIN','TX_BEGIN','WIRE_BEGIN'):
            meta=dict(re.findall(r'(channel|type|bytes|packet)=(\d+)',body))
            if set(meta)!={'channel','type','bytes','packet'}:issues.append('Malformed packet begin');continue
            mono=re.search(r'\bmono_ms=(\d+)',body)
            ident=(kind.split('_')[0],int(meta['packet']));packets[ident]=dict(channel=int(meta['channel']),type=int(meta['type']),size=int(meta['bytes']),data=bytearray(),epoch=int(epoch),sequence=int(seq),mono_ms=int(mono[1]) if mono else None,complete=int(meta['bytes'])==0)
        elif kind in ('RX_DATA','TX_DATA','WIRE_DATA'):
            m=re.fullmatch(r'channel=(\d+) packet=(\d+) offset=(\d+) ((?:[0-9A-F]{2} )*)',body)
            if not m:issues.append('Malformed data chunk');continue
            channel,ident,offset,data=m.groups();p=packets.get((kind.split('_')[0],int(ident)))
            if p is None or int(channel)!=p['channel'] or int(offset)!=len(p['data']):issues.append('Missing/interleaved data chunk');continue
            p['data'].extend(bytes.fromhex(data));p['complete']=len(p['data'])==p['size']
        elif kind.endswith('_BRANCH'):
            site=re.search(r'site=([0-9a-f]{8})',body)
            if site:event['meaning']=BRANCHES.get(site[1],'Audited update branch; retain registers and flags')
    streams={};tx=[];wire=[];rx_packets=[]
    for (direction,ident),p in sorted(packets.items(),key=lambda x:x[0][1]):
        if not p['complete']:issues.append(f'Incomplete {direction} packet {ident}: {len(p["data"])}/{p["size"]}');continue
        if direction=='RX':
            streams.setdefault(p['channel'],bytearray()).extend(p['data'])
            rx_packets.append(dict(channel=p['channel'],sequence=p['sequence'],epoch=p['epoch'],mono_ms=p['mono_ms'],raw=bytes(p['data']).hex()))
        elif direction=='WIRE':wire.append(dict(epoch=p['epoch'],sequence=p['sequence'],size=p['size'],raw=p['data'].hex(' '),decoded=analyze_rx(bytes(p['data']))))
        else:tx.append(dict(epoch=p['epoch'],channel=p['channel'],type=f'0x{p["type"]:02x}',size=p['size'],payload=p['data'].hex(' ')))
    return dict(events=len(events),tx_requests=tx,rx_by_channel={str(ch):analyze_rx(bytes(raw)) for ch,raw in streams.items()},
                wire_transmissions=wire,clock_changes=clock_changes,
                carplay_evidence=summarize_carplay_evidence(events),
                update_and_display_events=[e for e in events if e['kind'] not in ('RX_BEGIN','RX_DATA','TX_BEGIN','TX_DATA','WIRE_BEGIN','WIRE_DATA')],
                rx_packets=rx_packets,capture_issues=issues,note='TX request or UART write success is not CAN acceptance/completion. Missing ACK with dropped/incomplete capture is inconclusive. SDK values are not physical luminance; filtered vehicle CAN is unavailable.')

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('events',type=Path);args=parser.parse_args()
    print(json.dumps(analyze(args.events.read_text(encoding='utf8',errors='replace')),ensure_ascii=False,indent=2))
