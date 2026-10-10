"""Bounded, redacted local ZIP triage. Never prints APP text or coordinates."""
import argparse
import json
import re
from zipfile import ZipFile
from tools.analyze_id6_events import analyze as events_analyze
from tools.analyze_iap2_location import analyze as location_analyze
from tools.vehicle_signal_inventory import inventory

LIMIT = 5 * 1024 * 1024


def summarize(events_text, location_data=b'', summary_text=''):
    parsed = events_analyze(events_text)
    events = parsed['update_and_display_events']
    counters = {key: int(value) for key, value in
                re.findall(r'^([a-zA-Z0-9_]+)=(\d+)$', summary_text, re.M)}
    starts = [w for w in parsed['wire_transmissions']
              if w['raw'] == 'aa 55 00 05 4c 10 04 00 9b']
    writes = []
    for w in starts:
        # Permit only the audited enabled-check before write completion.
        # Never cross another wire transmission or arbitrary/interleaved event.
        candidates = [e for e in events if e['sequence'] > w['sequence']]
        if candidates and candidates[0]['kind']=='UART_BRANCH' and 'site=001189e4' in candidates[0]['text']:
            candidates=candidates[1:]
        following = candidates[0] if candidates else None
        next_wire = next((x for x in parsed['wire_transmissions'] if x['sequence'] > w['sequence']), None)
        if next_wire and following and next_wire['sequence'] < following['sequence']:
            following=None
        if following and 'site=001189f8' in following['text']:
            regs = dict(re.findall(r'(r0|r6)=([0-9a-f]{8})', following['text']))
            if len(regs) == 2:
                writes.append({'expected':int(regs['r6'],16),
                               'returned':int(regs['r0'],16)})
    accepted = counters.get('start_accepted')
    refused = counters.get('start_refused')
    if accepted: stage='start_accepted_not_flash_completion'
    elif refused: stage='start_refused_do_not_bypass'
    elif starts: stage='start_sent_no_observed_start_reply'
    else: stage='start_not_observed'
    return {
        'can': {'stage':stage, 'start_wire_count':len(starts), 'matched_uart_writes':writes,
                'summary':counters,
                'mcu_to_can_relay_verified':False,'bootloader_response_verified':False,
                'note':'App UART success is not internal relay success. Initial last_start_status=0 is not an ACK.'},
        'carplay':location_analyze(location_data),
        'vehicle_inventory':inventory(parsed['rx_packets']),
        'capture_issues':parsed['capture_issues'],
        'display_readbacks':[e['text'] for e in events if e['kind']=='DISPLAY_READBACK'],
        'phone_disconnect_markers':sum(e['kind']=='APP' and 'LYLINK_PHONE_DISCONN' in e['text'] for e in events),
        'carplay_lifecycle_markers':{m:sum(e['kind']=='APP' and m in e['text'] for e in events)
          for m in ('LYLINK_LINK_ESTABLISH','LYLINK_VIDEO_START','LYLINK_VIDEO_STOP','LYLINK_FOREGROUND','LYLINK_BACKGROUND','LYLINK_PHONE_DISCONN')},
        'platform_samples':sum(e['kind']=='PLATFORM_SAMPLE' for e in events),
        'timing_note':'Epoch can change during time sync. Do not use last epoch minus first epoch as capture duration.',
    }


def analyze_zip(path):
    with ZipFile(path) as z:
        def read(name, required=False):
            matches=[i for i in z.infolist() if i.filename.endswith('/'+name) or i.filename==name]
            if not matches and not required:return b''
            if len(matches)!=1:raise ValueError('Missing or ambiguous '+name)
            i=matches[0]
            if i.file_size>LIMIT:raise ValueError('Oversized '+name)
            # Read only known members; never extract archive paths.
            with z.open(i) as stream: data=stream.read(LIMIT+1)
            if len(data)>LIMIT:raise ValueError('Oversized '+name)
            return data
        result=summarize(read('id6-events.log',True).decode('utf8','replace'),
                         read('iap2-location.bin'),
                         read('can-update-summary.txt').decode('utf8','replace'))
        result['platform_snapshot_files']={n:bool(read(n)) for n in ('location-source-inventory.txt',
            'tty-drivers.txt','sensors-start.txt','sensors-end.txt','memory.txt','cpu-stat.txt','input-devices.txt','wireless.txt')}
        sensor_text=read('sensors-start.txt').decode('utf8','replace')+'\n'+read('sensors-end.txt').decode('utf8','replace')
        attrs={}
        for line in sensor_text.splitlines():
            m=re.fullmatch(r'/sys/[^=]+/([a-z_]+)=\s*([-+]?\d+(?:\.\d+)?)\s*',line)
            if m:attrs[m[1]]=attrs.get(m[1],0)+1
        result['exposed_numeric_sensor_attribute_counts']=attrs
        result['platform_note']='Snapshot presence is not hardware support. Values describe monitor, not iPhone. No raw input-device names returned.'
        return result


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('zip')
    print(json.dumps(analyze_zip(p.parse_args().zip),ensure_ascii=False,indent=2))
