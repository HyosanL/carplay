"""Bounded r41 diagnostic decoder. Callback attempts are NOT phone use."""
import argparse,json,struct,zipfile
from pathlib import Path

RESULTS=('attempted','not_requested','no_source','bad_source','stale','source_skew',
         'old_session','unknown_gear','outside_model_envelope','duplicate','rate_limit',
         'transport_failed','disabled','packet_overflow')


def decode(data):
    if len(data)!=80:raise ValueError('Expected exactly 80 bytes')
    values=struct.unpack('<20I',data)
    if values[:3]!=(0x31574159,1,1) or values[6]>=len(RESULTS):raise ValueError('Unknown r41 status')
    signed=lambda n:struct.unpack('<i',struct.pack('<I',n))[0]
    age=lambda n:None if n==0xffffffff else n
    return dict(experimental=True,modelled_not_measured=True,
        advertised=bool(values[3]),requested=bool(values[4]),attempts=values[5],
        result=RESULTS[values[6]],raw_return=signed(values[7]),
        speed_age_ms=age(values[8]),angle_age_ms=age(values[9]),
        angle_word=values[10],kmh=values[11],raw_gear=values[12],
        current_model_deg_per_s=signed(values[13])/1000,
        last_sequence=values[14],producer=values[15],request_start_ms=values[16],
        blocked_observations=values[17],source_flags=values[18],last_attempt_return=signed(values[19]),
        iphone_receipt_verified=False,navigation_use_verified=False,
        iphone_gnss_state_observed=False,only_during_gnss_loss=False)


def read(path):
    path=Path(path)
    if path.suffix.lower()=='.zip':
        with zipfile.ZipFile(path) as z:
            names=[n for n in z.namelist() if n.rsplit('/',1)[-1]=='carplay-yaw.status']
            if len(names)!=1:raise ValueError('Expected one carplay-yaw.status')
            if z.getinfo(names[0]).file_size!=80:raise ValueError('Invalid bounded status size')
            return decode(z.read(names[0]))
    return decode(path.read_bytes())


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('path',type=Path)
    print(json.dumps(read(parser.parse_args().path),ensure_ascii=False,indent=2))
