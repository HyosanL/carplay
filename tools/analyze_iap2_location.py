"""Decode local metadata-only probes; never infer location delivery from requests."""
import argparse
import json
import struct
from pathlib import Path


def analyze(data):
    records=[];issues=[]
    for offset in range(0,len(data),16):
        part=data[offset:offset+16]
        if len(part)!=16 or part[:4]!=b'LCP1':
            issues.append(f'invalid record at{offset}');continue
        tag,a,b=struct.unpack_from('<III',part,4)
        if tag==1:records.append({'event':'location_message','message_id':f'0x{a:04x}'})
        elif tag==2:records.append({'event':'start_callback_dispatch','sentence_mask':a,'update_rate_raw':b})
        elif tag==3:records.append({'event':'stop_callback_dispatch'})
        elif tag==4:records.append({'event':'start_callback_presence','present':bool(a)})
        elif tag==5:records.append({'event':'start_callback_call_path'})
        elif tag==6:records.append({'event':'start_callback_returned'})
        elif tag==7:records.append({'event':'request_sentence_parser','sentence_id':a,'payload_bytes':b})
        elif tag==8:records.append({'event':'control_message_build','message_id':f'0x{a:04x}','payload_builder_present':bool(b)})
        elif tag==9:records.append({'event':'control_transport_call','message_id':f'0x{a:04x}','bytes':b})
        elif tag==10:records.append({'event':'control_transport_return','message_id':f'0x{a:04x}',
                                    'return_raw_signed':b if b<0x80000000 else b-0x100000000})
        elif tag==11:records.append({'event':'identification_message','message_id':f'0x{a:04x}','payload_bytes':b})
        elif tag==12:records.append({'event':'identification_input','bytes':a,'buffer_present':bool(b)})
        elif tag==13:records.append({'event':'identification_parameter_build','parameter_id':a,'payload_bytes':b})
        elif tag==14:records.append({'event':'control_transport_presence','message_id':f'0x{a:04x}','present':bool(b)})
        elif tag==15:records.append({'event':'raw_api_entry','bytes':a,'buffer_present':bool(b)})
        elif tag==16:records.append({'event':'raw_transport_presence','bytes':a,'present':bool(b)})
        elif tag==17:records.append({'event':'raw_transport_call','bytes':a})
        elif tag==18:records.append({'event':'raw_transport_return','bytes':a,
                                    'return_raw_signed':b if b<0x80000000 else b-0x100000000})
        elif tag in (19,21,22):records.append({'event':{19:'iap_create_config',21:'iap_start_object',22:'iap_destroy_object'}[tag],
            'mode_raw_bounded':a,'transport_delegate_present':bool(b),
            'mode_semantics_verified':False})
        elif tag==20:records.append({'event':'location_request_parent_transport',
            'session_byte_raw':a,'transport_callback_present':bool(b),
            'active_wifi_verified':False})
        elif tag==23:records.append({'event':'control_transport_session',
            'message_id':f'0x{a:04x}','session_byte_raw':b,'active_wifi_verified':False})
        else:issues.append(f'unknown tag{tag} at{offset}')
    from tools.carplay_route_plan import plan
    sessions=[r for r in records if r['event'] in ('iap_create_config','iap_start_object','iap_destroy_object',
        'location_request_parent_transport','control_transport_session')]
    return {'records':records,'issues':issues,'route_plan':plan(records),'session_metadata':sessions,
            'session_quota_saturation_possible':len(sessions)>=128,'location_delivery_verified':False,
            'note':'Presence/call/return records do not prove success, coordinates or iPhone consumption. Dispatch alone does not prove callback exists. No coordinates are stored.'}


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('file',type=Path)
    print(json.dumps(analyze(parser.parse_args().file.read_bytes()),indent=2))
