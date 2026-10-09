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
        else:issues.append(f'unknown tag{tag} at{offset}')
    return {'records':records,'issues':issues,'location_delivery_verified':False,
            'note':'Presence/call/return records do not prove success, coordinates or iPhone consumption. Dispatch alone does not prove callback exists. No coordinates are stored.'}


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('file',type=Path)
    print(json.dumps(analyze(parser.parse_args().file.read_bytes()),indent=2))
