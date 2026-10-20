"""Read-only archived decoder probes and primary-web-source crosscheck.

Never sends a packet, opens a UART or modifies a firmware. Optional public
Loopybunny download is cached under ignored build/, not redistributed as source.
"""
import hashlib
import json
from functools import lru_cache
from pathlib import Path
from html.parser import HTMLParser
from unicorn import UC_HOOK_CODE,UC_HOOK_MEM_READ
from unicorn.arm_const import UC_ARM_REG_CP_REG,UC_ARM_REG_FPEXC
from tools.audit_can_mcu_relay import archived_core,CAN_BASE
from tools.audit_coprocessor_sensors import dispatch_ids,CAN_SHA

LOOPY='https://www.loopybunny.co.uk/CarPC/k_can.html'
F22='https://www.reddit.com/r/CarHacking/comments/1utkf1b/bmw_f2221_found_can_ids_and_byte_positions/'
RACE='https://racechrono.com/forum/d/1746-1746?page=5'
CLUSTER='https://github.com/r00li/CarCluster/blob/fa368b469fd509827837a9d872a8f9d7f5b41c1b/CarCluster/src/Clusters/BMW_F/BMWFSeriesCluster.cpp'


class Tables(HTMLParser):
    def __init__(self):super().__init__();self.rows=[];self.cells=[];self.incell=False;self.text=[]
    def handle_starttag(self,t,a):
        if t=='tr':self.cells=[]
        if t in ('td','th'):self.incell=True;self.text=[]
    def handle_endtag(self,t):
        if t in ('td','th'):self.incell=False;self.cells.append(' '.join(''.join(self.text).split()))
        if t=='tr' and self.cells:self.rows.append(self.cells)
    def handle_data(self,d):
        if self.incell:self.text.append(d)


@lru_cache(maxsize=1)
def ids():return dispatch_ids()


PURE=(0x1b3,0x1b4,0x1c2,0x1f6,0x242,0x297,0x2b2,0x2ca,0x2f8,0x2fa,0x2fc,
      0x302,0x304,0x330,0x365,0x36d,0x39f,0x3af,0x3f9,0xc4)


def probe(ident,payload,*,dlc=8):
    if ident not in PURE or len(payload)!=8 or dlc not in (2,8):raise ValueError('Only pinned offline probes')
    core,blob=archived_core('can_tk668_bmw.mce',CAN_BASE)
    if hashlib.sha256(blob).hexdigest()!=CAN_SHA:raise ValueError('Archive mismatch')
    ptr=0x20005000;core.write_mem(ptr+10,bytes([dlc]));core.write_mem(ptr+11,payload)
    core.uc.reg_write(UC_ARM_REG_CP_REG,(15,0,0,1,0,0,2,0xf00000))
    core.uc.reg_write(UC_ARM_REG_FPEXC,0x40000000)
    reads=set();packets=[];end=[]
    def read(uc,access,address,size,value,unused):
        for i in range(size):
            if ptr+11<=address+i<ptr+19:reads.add(address+i-ptr-11)
    def code(uc,at,size,unused):
        if at in (0x08002974,0x08003956):end.append(at);uc.emu_stop()
        elif at==0x0800222e:
            packets.append((core.get_reg('r0'),core.read_mem(core.get_reg('r1'),core.get_reg('r2')).hex()))
            core.set_reg('pc',core.get_reg('lr'))
    core.uc.hook_add(UC_HOOK_MEM_READ,read,begin=ptr+11,end=ptr+18)
    core.uc.hook_add(UC_HOOK_CODE,code);core.call(ids()[ident],r4=ptr,max_insns=2000)
    if not end or core.unhandled_mmio:raise RuntimeError('Probe did not reach pure handler boundary')
    return dict(dlc=dlc,read_data_bytes=sorted(reads),state=core.read_mem(0x20002b6c,0x24).hex(),packets=packets)


def _angle_words(raw):
    """Aggregate checksum-valid frames only, never return raw records.

    These are uncalibrated words, not degrees, headings, or a CarPlay receipt.
    """
    from emu.frames import decode
    modes=[decode(raw),decode(raw,checksum='twos-complement')]
    frames=max(modes,key=len);values=[]
    for f in frames:
        if f.type==0xd0 and len(f.payload)==3 and f.payload[0]==0x11:
            values.append(int.from_bytes(f.payload[1:],'big'))
    return dict(count=len(values),distinct=len(set(values)),
        minimum=min(values) if values else None,maximum=max(values) if values else None,
        physical_units_verified=False,carplay_delivery_verified=False)


def angle_observations(packets):
    return _angle_words(b''.join(bytes.fromhex(p['raw']) for p in packets if p['channel']==5))


def angle_log_observations(text):
    from tools.analyze_id6_events import analyze
    from mods.canbus_diagnostics import rx_bytes
    packets=analyze(text)['rx_packets']
    if packets:
        result=angle_observations(packets);result.update(source_format='events',channel_metadata_present=True)
    else:
        result=_angle_words(rx_bytes(text));result.update(source_format='native-hex',channel_metadata_present=False)
    return result


def report(loopy_html=None):
    zero=bytes(8);a=probe(0x3f9,zero[:6]+b'\x01\x00');b=probe(0x3f9,b'\xff'*6+b'\x01\xff')
    assert a['state']==b['state'] and a['read_data_bytes']==b['read_data_bytes']==[6]
    result=dict(scope='archived decoder plus primary-source crosscheck; device calibration still required',
        can_sha256=CAN_SHA,sources=dict(loopy=LOOPY,f22_firsthand=F22,racechrono_firsthand=RACE,carcluster_original=CLUSTER),
        handled_ids=len([v for v in ids().values() if v!=0x08003954]),
        absent_dispatch={f'0x{i:03X}':ids()[i]==0x08003954 for i in (0x286,0x32e,0x34a,0x34c)},
        handler_probes={f'0x{i:03X}':{k:v for k,v in probe(i,bytes.fromhex('8102030405060708'),dlc=2 if i==0x304 else 8).items() if k in ('dlc','read_data_bytes')} for i in PURE},
        not_pure_probed={'0x130':'handler invokes GPIO routines; static B0 low-nibble branch only, no mocked hardware result claimed'},
        temperature_bytes_in_3f9_not_read=True,
        angle_wire='CAN state+0x1e -> original 0x080040e0 -> D0 / 11 / BE16; not a two-byte 11/02 selector',
        angle_degrees_calibrated=False,carplay_angle_delivery_verified=False)
    if loopy_html:
        data=Path(loopy_html).read_bytes();p=Tables();p.feed(data.decode('utf8','replace'));rows=[]
        for r in p.rows:
            try:ident=int(r[0],16)
            except (ValueError,IndexError):continue
            if ident in ids() and ids()[ident]!=0x08003954 and len(r)>=5:
                rows.append(dict(can_id=f'0x{ident:03X}',description=r[4],platform_claim_not_device_proof=True))
        result.update(loopy_snapshot_sha256=hashlib.sha256(data).hexdigest(),loopy_matches=rows)
    return result


if __name__=='__main__':
    import argparse,urllib.request
    p=argparse.ArgumentParser();p.add_argument('--fetch-loopy',action='store_true');p.add_argument('--local-rx',type=Path);p.add_argument('--out',type=Path,required=True);a=p.parse_args()
    a.out.mkdir(parents=True,exist_ok=True);source=a.out/'loopybunny.html'
    if a.fetch_loopy:
        data=urllib.request.urlopen(LOOPY,timeout=20).read(600000)
        if not data.startswith(b'<!DOCTYPE') or b'Can-ID' not in data:raise ValueError('Unexpected source')
        if source.exists() and source.read_bytes()!=data:raise FileExistsError('Use a fresh dated source snapshot')
        source.write_bytes(data)
    result=report(source if source.exists() else None)
    if a.local_rx:
        result['angle_app_rx_aggregate']=angle_log_observations(a.local_rx.read_text(encoding='utf8',errors='replace'))
    (a.out/'crosscheck.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    print(json.dumps(result,ensure_ascii=True,indent=2))
