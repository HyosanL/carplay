"""Evidence-separated planning. No hardware I/O or capability modification."""
from collections import Counter

SENTENCES={1:'gnss_fix',2:'gnss_speed_course',3:'satellites_in_view',
           4:'vehicle_speed',5:'vehicle_gyro',6:'vehicle_accelerometer',7:'vehicle_heading'}

def plan(records):
    masks=[r['sentence_mask'] for r in records if r['event']=='start_callback_dispatch']
    parsed=Counter(r['sentence_id'] for r in records if r['event']=='request_sentence_parser')
    builds=Counter(r['message_id'] for r in records if r['event']=='control_message_build')
    calls=Counter(r['message_id'] for r in records if r['event']=='control_transport_call')
    returned=Counter(r['message_id'] for r in records if r['event']=='control_transport_return')
    identity=Counter(r['message_id'] for r in records if r['event']=='identification_message')
    # Decode the local parser's proven id -> 1 << (id-1) mask convention.
    # Semantic names 1..7 come from public reverse-engineering, not a local ABI contract.
    fields={name:{'sentence_id':i,'requested':True if parsed[i] or any(m&(1<<(i-1)) for m in masks)
                  else False if masks else None,
                  'request_observed':bool(masks) or bool(parsed[i]),
                  'parser_calls':parsed[i], 'capability_advertisement_verified':False,
                  'source_units_verified':False,'encoder_and_adapter_verified':False,
                  'iphone_consumption_verified':False}
            for i,name in SENTENCES.items()}
    fields['steering_angle']={'direct_location_sentence_identified':False,
       'use':'Potential input to a calibrated vehicle dead-reckoning estimator, NOT heading or gyro data itself.',
       'source_units_verified':False,'encoder_and_adapter_verified':False,'iphone_consumption_verified':False}
    return {'fields':fields,'unknown_mask_bits':[m&~127 for m in masks if m&~127],
      'unknown_sentence_ids':{str(i):n for i,n in parsed.items() if i not in SENTENCES},
      'identification_messages':dict(identity),
      'identification_parameter_build_counts':dict(Counter(str(r['parameter_id']) for r in records
                                                      if r['event']=='identification_parameter_build')),
      'control_build_counts':dict(builds),'transport_call_counts':dict(calls),'transport_return_counts':dict(returned),
      'location_message_build_observed':bool(builds['0xfffb']),
      'location_transport_call_observed':bool(calls['0xfffb']),
      'raw_api_activity':dict(Counter(r['event'] for r in records if r['event'].startswith('raw_'))),
      'route_quota_saturation_possible':sum(r['event'] in ('request_sentence_parser','control_message_build',
          'control_transport_call','control_transport_return','identification_message','identification_input',
          'identification_parameter_build','control_transport_presence','raw_api_entry','raw_transport_presence',
          'raw_transport_call','raw_transport_return') for r in records)>=256,
      'next_gates':['verify actual identification component and subtype advertisement',
                    'identify source, units, sign, calibration, timestamps and forward/reverse',
                    'verify encoder ABI and in-process transport lifecycle',
                    'send only verified sources requested by iPhone',
                    'confirm iPhone reception/use before measuring power changes'],
      'limits':'Parameter-build IDs/lengths are metadata, not the full advertised component. Raw API metadata does not identify its payload as location. Missing observations are not lack of support. Callback return is not iPhone reception. No GPS shutdown or battery saving proved.'}
