"""Decode fixed 32-byte status exported by settings diagnostics. No raw logs."""
import argparse,json,struct
from pathlib import Path
def analyze(data):
    if len(data)!=32:raise ValueError('Expected exactly 32 bytes')
    magic,adv,req,attempt,result,raw,age,seq=struct.unpack('<8I',data)
    if magic!=0x31505343:raise ValueError('Unknown speed status format')
    names=('attempted','disconnected','unverified','not_requested','no_sample','stale','rate_limit','invalid','overflow','transport_failed','not_speed_frame')
    return {'speed_advertised':bool(adv),'phone_requested_speed':bool(req),'send_attempts_current_session':attempt,
        'last_result':names[result] if result<len(names) else f'unknown_{result}',
        'transport_return':raw if raw<0x80000000 else raw-0x100000000,
        'snapshot_age_ms':None if age==0xffffffff else age,'snapshot_sequence':seq,
        'iphone_receipt_verified':False,'navigation_app_usage_verified':False}
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('status',type=Path);a=p.parse_args();print(json.dumps(analyze(a.status.read_bytes()),indent=2))
