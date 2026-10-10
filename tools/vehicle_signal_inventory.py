"""Local candidate inventory: changing bytes are NOT identified vehicle signals.

No arbitrary values sent. Unknown payload values/APP strings omitted from report.
Raw input may contain private data; keep it local.
"""
from collections import Counter
from emu.frames import decode

KNOWN = {b'\x43\x55':'speed_app_path', b'\x43\x5c':'rpm_app_path',
         b'\x43\x71':'outside_temperature_app_path'}


def inventory(packets):
    streams={};hist=Counter();groups={};bad=0
    all_bytes={}
    for p in packets:all_bytes.setdefault(p['channel'],bytearray()).extend(bytes.fromhex(p['raw']))
    modes={}
    for ch,data in all_bytes.items():
        a=len(decode(data));b=len(decode(data,checksum='twos-complement'))
        modes[ch]='twos-complement' if b>a else 'additive'
    for p in packets:
        ch=p['channel'];buf=streams.setdefault(ch,bytearray());buf.extend(bytes.fromhex(p['raw']))
        while len(buf)>=6:
            if buf[:2]!=b'\xaa\x55':del buf[0];continue
            size=int.from_bytes(buf[2:4],'big')+4
            if size<6 or size>4096:del buf[0];bad+=1;continue
            if len(buf)<size:break
            framed=bytes(buf[:size]);frames=decode(framed,checksum=modes[ch])
            if len(frames)!=1:del buf[0];bad+=1;continue
            del buf[:size];f=frames[0];hist[(ch,f.type)]+=1
            # Vehicle RX channel5 only. Other channel types remain anonymous counts.
            if ch!=5 or f.type not in (0xd0,0x8b,0x8d):continue
            selector=f.payload[:2] if f.type==0xd0 else b''
            key=(ch,f.type,selector,len(f.payload))
            if len(groups)>=256 and key not in groups:continue
            if key not in groups:
                groups[key]={'count':0,'changes':[0]*len(f.payload),'previous':f.payload,
                             'first_seq':p['sequence'],'last_seq':p['sequence'],'times':[]}
            g=groups[key];g['count']+=1;g['last_seq']=p['sequence']
            if p.get('mono_ms'):g['times'].append(p['mono_ms'])
            for i,(a,b) in enumerate(zip(g['previous'],f.payload)):
                if a!=b:g['changes'][i]+=1
            g['previous']=f.payload
    result=[]
    for (ch,kind,sel,size),g in sorted(groups.items()):
        name='daynight_app_path' if kind==0x8d else KNOWN.get(sel,'unidentified')
        gaps=[b-a for a,b in zip(g['times'],g['times'][1:]) if b>a]
        result.append({'channel':ch,'type':f'0x{kind:02x}','selector':sel.hex(' '),
          'payload_bytes':size,'count':g['count'],'first_sequence':g['first_seq'],
          'last_sequence':g['last_seq'],'byte_changes':{str(i):n for i,n in enumerate(g['changes']) if n},
          'arrival_gap_ms_min':min(gaps) if gaps else None,'arrival_gap_ms_max':max(gaps) if gaps else None,
          'classification':name,'units_and_vehicle_semantics_verified':False})
    known={r['classification'] for r in result}
    return {'frame_type_counts':{f'ch{ch}/0x{t:02x}':n for (ch,t),n in sorted(hist.items())},
      'fields':result,'bad_or_unsupported_frames':bad,
      'partial_bytes_by_channel':{str(k):len(v) for k,v in streams.items() if v},
      'identification_matrix':{
        'speed':'observed_app_path' if 'speed_app_path' in known else 'not_observed',
        'rpm':'observed_app_path' if 'rpm_app_path' in known else 'not_observed',
        'outside_temperature':'observed_app_path' if 'outside_temperature_app_path' in known else 'not_observed',
        'daynight':'observed_app_path' if 'daynight_app_path' in known else 'not_observed',
        **{n:'not_identified' for n in ('latitude_longitude','absolute_heading','steering_angle','yaw_rate',
             'wheel_speeds','gear_reverse','ambient_illuminance','oil_temperature','coolant_temperature','individual_tire_pressure')}},
      'note':'No units guessed. Unknown changing bytes are candidates, not identified signals. No raw payload values or APP identifiers returned. App RX is not raw vehicle CAN.'}
