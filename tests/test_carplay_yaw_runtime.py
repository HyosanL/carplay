"""Actual experimental ARM path. Mock I/O is NOT iPhone receipt evidence."""
import os,struct,math
from pathlib import Path
import pytest
from test_carplay_speed_runtime import rig,identity,request,sample
from tools.audit_iap_session_delegate import carplay_copied_queue_fixture


@pytest.fixture(autouse=True)
def experimental_binary(monkeypatch):
    path=os.environ.get('ID6_YAW_RUNTIME_SO')
    if not path:pytest.skip('Explicit Ubuntu experimental runtime required')
    monkeypatch.setenv('ID6_SPEED_RUNTIME_SO',path)


def observation(rig,*,word=546,kmh=36,gear=0x33,seq=1,producer=123,
                speed_ms=None,angle_ms=None,flags=7,magic=0x31575956,reserved0=0,reserved1=0):
    env=rig[2];now=env['ms']
    env['yaw_snapshot']=struct.pack('<12I',magic,seq,producer,now,
        now if speed_ms is None else speed_ms,now if angle_ms is None else angle_ms,
        kmh,word,gear,flags,reserved0,reserved1)


def tick(rig):rig[0].call(rig[1]['tick'],max_insns=400000)


def sentences(rig,kind=b'PAGCD'):
    return [p[10:].split(b'\0',1)[0] for p in rig[2]['sent'] if kind in p]


def z_value(rig):return float(sentences(rig)[-1].split(b'*')[0].split(b',')[-1])


def test_experimental_identity_advertises_only_speed_and_gyro(rig):
    packet=identity(rig)
    at=6;groups=[]
    while at<len(packet):
        n,i=struct.unpack_from('>HH',packet,at)
        if i==22:
            j=at+4
            while j<at+n:
                length,ident=struct.unpack_from('>HH',packet,j);groups.append(ident);j+=length
        at+=n
    assert groups==[0,1,20,21]
    assert not ({17,18,19,22,23,24}&set(groups))


@pytest.mark.parametrize('ids',[(1,2,3),(4,),(),(6,7)])
def test_no_yaw_without_explicit_request5(rig,ids):
    identity(rig);request(rig,ids=ids);observation(rig);sample(rig);tick(rig)
    assert not sentences(rig)
    if ids==(4,):assert len(sentences(rig,b'PASCD'))==1


@pytest.mark.parametrize('gear,sign',[(0x33,1),(0x32,-1)])
@pytest.mark.parametrize('word,direction',[(526,-1),(536,0),(546,1)])
def test_requested_planar_rate_units_sign_checksum_and_original_queue(rig,gear,sign,word,direction):
    identity(rig);request(rig,ids=(5,));observation(rig,gear=gear,word=word);tick(rig)
    p=rig[2]['sent'][0];body=sentences(rig)[0]
    assert struct.unpack_from('>HHHH',p,2)==(len(p),0xfffb,len(p)-6,0)
    sentence,check=body.rstrip(b'\r\n').split(b'*');checksum=0
    for byte in sentence[1:]:checksum^=byte
    assert check==f'{checksum:02X}'.encode()
    fields=sentence.split(b',');assert fields[:6]==[b'$PAGCD',b'1.000',b'1',b'0.000',b'0.000',b'0.000']
    expected=sign*(36/3.6)*math.tan(math.radians((word-536)*1.05/15))/(2.69+.004125103*(36/3.6)**2)*180/math.pi
    assert z_value(rig)==pytest.approx(expected,abs=.001)
    assert direction==0 or z_value(rig)*sign*direction>0
    row=carplay_copied_queue_fixture(p)['enqueued'][0]
    assert row['bytes']==row['after_source_overwrite']==p.hex()
    status=rig[2]['yaw_status'];assert status[:7]==(0x31574159,1,1,1,1,1,0)
    assert struct.unpack('<i',struct.pack('<I',status[13]))[0]/1000==z_value(rig)


@pytest.mark.parametrize('changes,result',[
    ({'word':0},8),({'word':1080},8),({'kmh':121},8),({'kmh':255},8),
    ({'word':900,'kmh':90},8),({'kmh':1,'gear':0x34},8),
    ({'gear':0x31},7),({'gear':0xff},7),({'flags':3},3),({'flags':15},3),
    ({'magic':0},3),({'producer':0},3),({'seq':0},3),({'reserved0':1},3),({'reserved1':1},3),
    ({'angle_ms':0},4),({'speed_ms':0},4),({'angle_ms':1001},4),({'speed_ms':1001},4),
])
def test_invalid_inputs_never_reach_transport(rig,changes,result):
    identity(rig);request(rig,ids=(5,));observation(rig,**changes);tick(rig)
    assert not sentences(rig) and rig[2]['yaw_status'][6]==result


def test_no_old_session_stale_skew_duplicate_or_replayed_failure(rig):
    identity(rig);request(rig,ids=(5,));env=rig[2]
    env['ms']=2000;observation(rig,angle_ms=1600,speed_ms=2000);tick(rig)
    assert not sentences(rig) and env['yaw_status'][6]==5
    env['ms']=2300;observation(rig,angle_ms=1700);tick(rig)
    assert not sentences(rig) and env['yaw_status'][6]==4
    # A fresh START must not inherit an old IPC value from the prior session.
    request(rig,ids=(5,));observation(rig,angle_ms=2200,speed_ms=2200);tick(rig)
    assert not sentences(rig) and env['yaw_status'][6]==6
    env['ms']=2500;observation(rig,seq=2);env['transport_return']=-7;tick(rig)
    assert len(sentences(rig))==1 and env['yaw_status'][6:8]==(11,0xfffffff9)
    env['ms']=2700;tick(rig)
    assert len(sentences(rig))==1 and env['yaw_status'][6]==9


def test_stop_reconnect_owner_and_source_restart(rig):
    identity(rig);request(rig,ids=(5,));env=rig[2];observation(rig)
    env['tid']=101;tick(rig);assert not sentences(rig)
    env['tid']=100;tick(rig);assert len(sentences(rig))==1
    env['ms']=1200;observation(rig,producer=456,seq=2);tick(rig)
    assert len(sentences(rig))==1 and env['yaw_status'][6]==6
    env['ms']=1400;observation(rig,producer=456,seq=3);tick(rig);assert len(sentences(rig))==2
    request(rig,ids=(),msg=0xfffc);env['ms']=1600;observation(rig,producer=456,seq=4);tick(rig)
    assert len(sentences(rig))==2
    assert env['yaw_status'][4:6]==(0,2)
    request(rig,ids=(5,));env['ms']=1800;observation(rig,producer=456,seq=5);tick(rig)
    assert len(sentences(rig))==3
    rig[0].call(rig[1]['close'],r0=rig[3]);env['ms']=2000;observation(rig,seq=6);tick(rig)
    identity(rig);tick(rig);assert len(sentences(rig))==3
    assert env['yaw_status'][4:6]==(0,3)


def test_speed1hz_and_yaw5hz_coexist(rig):
    identity(rig);request(rig,ids=(4,5));env=rig[2]
    for i in range(11):
        env['ms']=1000+i*100;observation(rig,seq=i+1);sample(rig,seq=i+1);tick(rig)
    assert len(sentences(rig))==6 and len(sentences(rig,b'PASCD'))==2


@pytest.mark.parametrize('gear', [0x33,0x32,0x34])
def test_stationary_rate_is_zero(rig,gear):
    identity(rig);request(rig,ids=(5,));observation(rig,word=900,gear=gear,kmh=0);tick(rig)
    assert z_value(rig)==0


def test_short_snapshot_and_malformed_start_clear_authorization(rig):
    identity(rig);request(rig,ids=(5,));observation(rig);rig[2]['yaw_snapshot']=b'bad';tick(rig)
    assert not sentences(rig) and rig[2]['yaw_status'][6]==2
    c,l,env,ctx,_,ptr,*_=rig;c.uc.mem_write(ptr,b'\0\x03\0\x05')
    c.call(l['request'],r0=0xfffa,r1=ptr,r2=4,r3=ctx,max_insns=400000)
    env['ms']=1300;observation(rig,seq=2);tick(rig);assert not sentences(rig)


def test_arm_model_across_word_range_speed_gears_and_envelope(rig):
    identity(rig);env=rig[2];seq=0
    for gear,letter in [(0x33,'D'),(0x32,'R'),(0x34,'P')]:
        for kmh in (0,5,20,50,90,120):
            for word in (1,236,386,486,526,535,536,537,546,586,686,836,1079):
                env['ms']+=250;seq+=1;request(rig,ids=(5,))
                observation(rig,gear=gear,kmh=kmh,word=word,seq=seq)
                before=len(sentences(rig));tick(rig)
                front=math.radians((word-536)*1.05/15);velocity=kmh/3.6
                rad=velocity*math.tan(front)/(2.69+.004125103*velocity**2)
                if letter=='R':rad=-rad
                if not kmh:rad=0
                invalid=(letter=='P' and kmh) or abs(front)>.7 or abs(rad)>math.radians(40) or abs(rad)*velocity>3
                if invalid:
                    assert len(sentences(rig))==before and env['yaw_status'][6]==8
                else:
                    assert len(sentences(rig))==before+1
                    # Bound Taylor and float32 differences, not vehicle accuracy.
                    assert z_value(rig)==pytest.approx(math.degrees(rad),abs=.025)


def test_changed_only_angle_is_not_kept_alive_by_new_speed(rig):
    identity(rig);request(rig,ids=(5,));env=rig[2];observation(rig);tick(rig)
    for index in range(1,7):
        env['ms']=1000+index*200;observation(rig,seq=index+1,angle_ms=1000);tick(rig)
    # At400ms, the source-skew limit already blocks; at600ms the angle is stale.
    assert len(sentences(rig))==2
    assert env['yaw_status'][6]==4 and env['yaw_status'][9]==1200
