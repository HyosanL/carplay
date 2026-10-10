"""Pinned offline ARM audit; never sends sensor values or opens device nodes."""
import argparse
import hashlib
import json
import struct
from pathlib import Path
from emu.arm_so import SoCore,SCRATCH
from mods.elf32 import Elf
from tools.carplay_route_plan import SENTENCES

IAP_SHA='6b76c3ff0a020c8fa91870c40282fb4307565860e100090e0c84301a94eea541'

def audit(root=Path('build/base_ota')):
    root=Path(root);data=(root/'lib/libiap.so').read_bytes()
    digest=hashlib.sha256(data).hexdigest()
    if digest!=IAP_SHA:raise ValueError('Unknown libiap build; do not reuse fixed addresses')
    e=Elf(data);rows=[]
    for ident in range(1,8):
        c=SoCore(data);ctx=SCRATCH+512;c.uc.mem_write(ctx,bytes(28))
        c.stub(0x13f88,'context',ret=ctx);c.stub(0x19ac,'logger',ret=0)
        c.call(0x140ec,r0=ident,r1=0,r2=0,r3=0)
        mask,rate=struct.unpack('<HH',bytes(c.uc.mem_read(ctx,4)))
        rows.append({'id':ident,'mask':mask,'rate_raw':rate,'semantic_candidate':SENTENCES[ident],
                     'semantic_mapping_source':'public reverse-engineering; local parser proves mask only'})
    return {'libiap_sha256':digest,'original_parser_execution':rows,
      'exports':{n:hex(e.sym(n)) for n in ('CreateiAP2','SetHUIdentInfoData','SendiAPRawDataToHS')},
      'local_route_sites':{'identity_input':'0x6b48','identity_handler':'0x11644',
        'identity_parameter_builder':'0x1043c, caller in 0x11c24..0x13de4',
        'location_request_parser':'0x140ec','start_callback':'0x1407c..0x14098',
        'control_message_builder':'0x10864','transport_callback':'0x109b0','transport_return':'0x109b4'},
      'raw_api_path':'SendiAPRawDataToHS 0x6b08 -> 0x38dc -> 0x10a40; separate from control message builder',
      'unobserved_routes':['raw API payload type not inspected in r34','external middleware IPC source/encoder ABI'],
      'all_possible_routes_exhaustively_verified':False,'sensor_injection_enabled':False,
      'note':'No unsupported capability advertised. Raw data and control-message APIs are not interchangeable. Transport callback return does not prove iPhone reception.'}

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--root',type=Path,default=Path('build/base_ota'))
    print(json.dumps(audit(p.parse_args().root),ensure_ascii=False,indent=2))
