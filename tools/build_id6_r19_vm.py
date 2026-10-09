"""Build on the user's existing Ubuntu VM; verify before emitting a device IMG.

No flashing, no VM reset, no credentials stored. SSH password is prompted or
provided through ID6_VM_PASSWORD for unattended local runs (never written).
"""
import argparse
import getpass
import hashlib
import json
import os
from pathlib import Path
import shlex
import shutil
import subprocess
import sys
import tarfile
import time
import uuid
import paramiko

from tools.prepare_id6_r19 import prepare
from tools.verify_release_tree import verify
from zkfw.image import wrap_sqfs,unpack
from tools.compact_id6_r19 import omissions

ROOT=Path(__file__).resolve().parents[1]
LIMIT=20689468

def build(host,port,user,password):
    os.chdir(ROOT)
    run='id6-r25-'+time.strftime('%Y%m%d-%H%M%S')+'-'+uuid.uuid4().hex[:6]
    local=ROOT/'build'/run;local.mkdir()
    client=paramiko.SSHClient()
    # Host keys stay outside the repository. Pin a first-use localhost VM key.
    known=Path.home()/'.ssh/id6-vm-known-hosts';known.parent.mkdir(exist_ok=True)
    if known.exists():client.load_host_keys(str(known))
    client.set_missing_host_key_policy(paramiko.AutoAddPolicy())
    log=[]
    def execute(command,*,sudo=False):
        print(command,flush=True)
        stdin,out,err=client.exec_command(command)
        if sudo:stdin.write(password+'\n');stdin.flush();stdin.channel.shutdown_write()
        # Drain both streams while running to avoid large-output deadlocks.
        channel=out.channel;chunks=[]
        while not channel.exit_status_ready() or channel.recv_ready() or channel.recv_stderr_ready():
            if channel.recv_ready():chunks.append(channel.recv(65536).decode('utf8','replace'))
            if channel.recv_stderr_ready():chunks.append(channel.recv_stderr(65536).decode('utf8','replace'))
            time.sleep(.1)
        text=''.join(chunks);print(text,flush=True);log.append(command+'\n'+text)
        if channel.recv_exit_status()!=0:raise RuntimeError('Ubuntu command failed; see retained build log')
    try:
        client.connect(host,port=port,username=user,password=password,timeout=10,banner_timeout=10,auth_timeout=10)
        client.save_host_keys(str(known))
        _,out,_=client.exec_command('printf "%s" "$HOME"');home=out.read().decode()
        if not home.startswith('/home/') or '\n' in home:raise ValueError('Unexpected guest home')
        remote=home+'/Shared/'+run
        execute('mkdir -p '+shlex.quote(remote+'/mods/vendor')+' '+shlex.quote(remote+'/tools')+' '+shlex.quote(remote+'/tests'))
        s=client.open_sftp()
        for name in ('mods/native_id6.c','mods/native_color.h','mods/vendor/nanojpeg.c','tests/native_id6_harness.c','tests/native_color_harness.c','tools/build_id6_native.sh','tools/build_canbus_diag_vm.sh'):
            with s.file(remote+'/'+name,'wb') as f:f.write((ROOT/name).read_bytes().replace(b'\r\n',b'\n'))
        execute('cd '+shlex.quote(remote)+' && gcc -O2 -fwrapv -fno-builtin -pthread tests/native_id6_harness.c -ldl -o native-test && ./native-test "$(mktemp -d /tmp/id6-r19-test.XXXXXX)"')
        execute('cd '+shlex.quote(remote)+' && gcc -O2 -fwrapv -fno-builtin -pthread tests/native_color_harness.c -ldl -o color-preview && ./color-preview --tone-test')
        execute('bash '+shlex.quote(remote+'/tools/build_id6_native.sh')+' '+shlex.quote(remote+'/libid6native.so'))
        helper=local/'libid6native.so';s.get(remote+'/libid6native.so',str(helper))
        tree=local/'candidate-tree';out=local/'previews'
        prepare(ROOT/'build/id6-r18-three-tree',tree,out,ROOT/'build/nbt-id6-original-inspection',helper)
        subprocess.run([sys.executable,'-m','pytest','tests/test_id6_r19.py','tests/test_native_id6_patch.py','tests/test_id6_r21_layout.py','tests/test_vehicle_paint_masks.py','-q'],check=True)
        pack=local/'pack-tree'
        # Cached source copies are not referenced by FTU; retain them in the
        # candidate/source audit, but omit these duplicates from the IMG.
        from zkfw import ftu
        for p in (tree/'ui').glob('*.ftu'):
            assert 'psdz-original' not in str(ftu.decode(p).data),p
        omitted=omissions(tree)
        def ignore(folder,names):
            result=[name for name in names if (Path(folder)/name).relative_to(tree).as_posix() in omitted]
            if Path(folder)==tree/'ui/id6':result.append('psdz-original')
            return result
        shutil.copytree(tree,pack,ignore=ignore)
        manifest=json.loads((out/'manifest.json').read_text(encoding='utf8'))
        manifest['tree_sha256']={p.relative_to(pack).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in pack.rglob('*') if p.is_file()}
        manifest['native_helper_source_sha256']=hashlib.sha256((ROOT/'mods/native_id6.c').read_bytes().replace(b'\r\n',b'\n')).hexdigest()
        manifest['native_helper_source_encoding']='UTF-8; LF normalized before Ubuntu compilation'
        manifest['native_helper_sha256']=hashlib.sha256(helper.read_bytes()).hexdigest()
        manifest['pack_omissions']=['ui/id6/psdz-original (unreferenced cached source duplicates only)',*sorted(omitted)]
        archive=local/'tree.tar'
        with tarfile.open(archive,'w') as tar:
            for p in sorted(pack.rglob('*')):tar.add(p,arcname=p.relative_to(pack).as_posix(),recursive=False)
        s.put(str(archive),remote+'/tree.tar')
        execute('mkdir '+shlex.quote(remote+'/source-tree')+' && tar --no-same-owner -xf '+shlex.quote(remote+'/tree.tar')+' -C '+shlex.quote(remote+'/source-tree'))
        from mods.id6_vehicle_catalog import MODELS
        execute('cd '+shlex.quote(remote)+' && gcc -O2 -fwrapv -fno-builtin -pthread tests/native_color_harness.c -ldl -o color-preview && mkdir native-colors && for model in '+' '.join(MODELS)+'; do ./color-preview mask source-tree/ui/id6/vehicles/tile-$model-n.jpg native-colors/$model-mask.pgm || exit 1; colors="0 1 7 8"; if [ "$model" = F20 ]; then colors="0 1 2 3 4 5 6 7 8 9"; fi; for c in $colors; do for state in n s; do ./color-preview source-tree/ui/id6/vehicles/tile-$model-$state.jpg native-colors/$model-color-$c-$state.png $c || exit 1; done; done; done')
        colors=local/'native-colors';colors.mkdir()
        for model in MODELS:
            filenames=[f'{model}-mask.pgm',*[f'{model}-color-{i}-{state}.png' for i in (range(10) if model=='F20' else (0,1,7,8)) for state in ('n','s')]]
            for filename in filenames:s.get(remote+'/native-colors/'+filename,str(colors/filename))
            print('Native paint images downloaded: '+model,flush=True)
        from tools.preview_runtime_color import finish
        manifest['native_runtime_color_pixel_checks']=finish(local)
        manifest['color_palette_baked_images_in_img']=False
        execute("sudo -S -p '' bash "+shlex.quote(remote+'/tools/build_canbus_diag_vm.sh')+' '+shlex.quote(remote+'/source-tree')+' '+shlex.quote(remote+'/UI-ID6-r25.sqfs'),sudo=True)
        sqfs=local/'UI-ID6-r25.sqfs';s.get(remote+'/UI-ID6-r25.sqfs',str(sqfs));s.close()
        img=local/'UI-ID6-r25.img';manifest['wrapped']=wrap_sqfs(sqfs,img,max_bytes=LIMIT)
        manifest.update(linux_kernel_mount_and_full_tree_diff=True,max_wrapped_bytes=LIMIT,
                        img_sha256=hashlib.sha256(img.read_bytes()).hexdigest(),img_bytes=img.stat().st_size)
        saved=local/'manifest.json';saved.write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf8')
        extracted=local/'final-extracted';unpack(img,extracted);verify(extracted,saved)
        (local/'UI-ID6-r25.img.sha256').write_text(manifest['img_sha256']+'  UI-ID6-r25.img\n',encoding='ascii')
        manifest['final_extraction_all_hashes_verified']=True
        saved.write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf8')
        print('ID6_R25_IMG_BUILD_AND_VERIFY_OK\n'+str(img.resolve()),flush=True)
        return local
    finally:
        client.close();(local/'ubuntu-build.log').write_text('\n'.join(log),encoding='utf8')

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--host',default='127.0.0.1');p.add_argument('--port',type=int,default=2222);p.add_argument('--user',default='user')
    a=p.parse_args();password=os.environ.get('ID6_VM_PASSWORD') or getpass.getpass('Ubuntu SSH password: ')
    build(a.host,a.port,a.user,password)
