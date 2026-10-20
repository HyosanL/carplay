"""Build freestanding runtime on the existing VM. No credentials saved."""
from pathlib import Path
import os,uuid,shlex,paramiko,hashlib,json
def build(*,yaw_experiment=False):
    root=Path(__file__).resolve().parents[1];out=root/'build'/('carplay-runtime-'+uuid.uuid4().hex[:8]);out.mkdir()
    c=paramiko.SSHClient();c.load_host_keys(str(Path.home()/'.ssh/id6-vm-known-hosts'))
    c.set_missing_host_key_policy(paramiko.RejectPolicy())
    try:
        c.connect('127.0.0.1',port=2222,username='user',password=os.environ['ID6_VM_PASSWORD'],timeout=10)
        _,o,_=c.exec_command('mktemp -d /tmp/id6-speed-runtime.XXXXXXXX');remote=o.read().decode().strip()
        if not remote.startswith('/tmp/id6-speed-runtime.'):raise RuntimeError('Unexpected path')
        s=c.open_sftp()
        sources=('carplay_speed_runtime.c','carplay_speed_sender.c','carplay_speed_sender.h','carplay_speed_ipc.h',
                 'carplay_yaw_ipc.h','carplay_yaw_experiment.h')
        for n in sources:
            with s.file(remote+'/'+n,'wb') as f:f.write((root/'mods'/n).read_bytes().replace(b'\r\n',b'\n'))
        define=' -DID6_YAW_EXPERIMENT=1' if yaw_experiment else ''
        cmd='cd '+shlex.quote(remote)+' && arm-linux-gnueabihf-gcc -std=c11 -Wall -Wextra -Werror -shared -nostdlib -fPIC -ffreestanding -fno-builtin -fno-stack-protector -fomit-frame-pointer -march=armv7-a -mfpu=vfpv3-d16 -mfloat-abi=hard -marm -Os'+define+' -Wl,--no-undefined,-Bsymbolic carplay_speed_runtime.c -lgcc -o runtime.so && test -z "$(arm-linux-gnueabihf-nm -u runtime.so)" && ! arm-linux-gnueabihf-readelf -d runtime.so | grep -q NEEDED'
        _,o,e=c.exec_command(cmd);log=o.read().decode()+e.read().decode();print(log)
        if o.channel.recv_exit_status():raise RuntimeError('Compilation failed')
        s.get(remote+'/runtime.so',str(out/'runtime.so'))
        (out/'verification.json').write_text(json.dumps({'yaw_experiment':yaw_experiment,'sources':{n:hashlib.sha256((root/'mods'/n).read_bytes().replace(b'\r\n',b'\n')).hexdigest() for n in sources},'sha256':hashlib.sha256((out/'runtime.so').read_bytes()).hexdigest(),'compile_log':log},indent=2))
        print(out);return out
    finally:c.close()
if __name__=='__main__':build()
