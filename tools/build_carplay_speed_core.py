"""Compile/test sender on existing Ubuntu; no IMG, device I/O or flashing.

Password only from process env or prompt, never persisted. Output paths fresh.
"""
import argparse
import getpass
import os
from pathlib import Path
import shlex
import uuid
import paramiko
import hashlib
import json
import subprocess
import sys

def build(host='127.0.0.1', port=2222, user='user', password=None):
    root=Path(__file__).resolve().parents[1]
    local=root/'build'/('carplay-speed-core-'+uuid.uuid4().hex[:8])
    local.mkdir()
    client=paramiko.SSHClient()
    keys=Path.home()/'.ssh/id6-vm-known-hosts'
    if keys.exists(): client.load_host_keys(str(keys))
    client.set_missing_host_key_policy(paramiko.RejectPolicy())
    logs=[]
    try:
        client.connect(host,port=port,username=user,password=password,timeout=10)
        _,out,err=client.exec_command('mktemp -d /tmp/id6-speed-core.XXXXXXXX')
        remote=out.read().decode().strip()
        if out.channel.recv_exit_status()!=0 or not remote.startswith('/tmp/id6-speed-core.'):
            raise RuntimeError('Unexpected VM build directory')
        def run(command):
            _,o,e=client.exec_command('cd '+shlex.quote(remote)+' && '+command)
            result=o.read().decode()+e.read().decode()
            logs.append(result)
            print(result,flush=True)
            if o.channel.recv_exit_status()!=0: raise RuntimeError('Native verification failed')
        run('mkdir mods tests')
        s=client.open_sftp()
        for name in ('mods/carplay_speed_sender.c','mods/carplay_speed_sender.h','tests/carplay_speed_sender_harness.c'):
            with s.file(remote+'/'+name,'wb') as f: f.write((root/name).read_bytes().replace(b'\r\n',b'\n'))
        run('gcc -std=c11 -Wall -Wextra -Werror -O2 -fsanitize=undefined,address mods/carplay_speed_sender.c tests/carplay_speed_sender_harness.c -o core-test && ./core-test')
        run('arm-linux-gnueabihf-gcc -std=c11 -Wall -Wextra -Werror -shared -nostdlib -fPIC -ffreestanding -fno-builtin -fno-stack-protector -march=armv7-a -mfpu=vfpv3-d16 -mfloat-abi=hard -marm -Os -Wl,--no-undefined,-Bsymbolic mods/carplay_speed_sender.c -lgcc -o libid6speed.so && test -z "$(arm-linux-gnueabihf-nm -u libid6speed.so)" && ! arm-linux-gnueabihf-readelf -d libid6speed.so | grep -q NEEDED')
        s.get(remote+'/libid6speed.so',str(local/'libid6speed.so'))
        env=dict(os.environ,ID6_SPEED_CORE_SO=str(local/'libid6speed.so'))
        tests=subprocess.run([sys.executable,'-m','pytest','tests/test_native_carplay_speed_sender.py',
            'tests/test_iap_control_sender.py','tests/test_iap_session_delegate.py',
            'tests/test_carplay_vehicle_route.py','tests/test_carplay_session_trace.py',
            'tests/test_can_mcu_relay.py','-q'],cwd=root,env=env,text=True,capture_output=True)
        print(tests.stdout+tests.stderr,flush=True)
        if tests.returncode: raise RuntimeError('ARM/original ABI regression failed')
        report={'native_sanitizer_harness_passed':True,'arm_dependency_free':True,
            'tests':tests.stdout,'guest_build_directory':remote,
            'arm_sha256':hashlib.sha256((local/'libid6speed.so').read_bytes()).hexdigest(),
            'source_lf_sha256':{name:hashlib.sha256((root/name).read_bytes().replace(b'\r\n',b'\n')).hexdigest()
                for name in ('mods/carplay_speed_sender.c','mods/carplay_speed_sender.h','tests/carplay_speed_sender_harness.c')},
            'vendor_integration_installed':False,'physical_transport_verified':False,
            'iphone_receipt_verified':False,'flashable_img_created':False}
        (local/'verification.json').write_text(json.dumps(report,indent=2),encoding='utf8')
        (local/'build.log').write_text('\n'.join(logs)+tests.stdout+tests.stderr,encoding='utf8')
        print('ARM_SPEED_CORE_OK '+str(local),flush=True)
        return local
    finally: client.close()

if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('--host',default='127.0.0.1');p.add_argument('--port',type=int,default=2222)
    p.add_argument('--user',default='user'); a=p.parse_args()
    build(a.host,a.port,a.user,os.environ.get('ID6_VM_PASSWORD') or getpass.getpass('Ubuntu password: '))
