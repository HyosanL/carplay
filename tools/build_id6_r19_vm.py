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

def build(host,port,user,password,revision='r28'):
    os.chdir(ROOT)
    if revision not in ('r28','r29','r30','r31','r32','r33','r34','r35','r36','r37','r38','r39'):raise ValueError('Unsupported release revision')
    runtime=None
    if revision in ('r37','r38','r39'):
        from tools.build_carplay_runtime import build as build_runtime
        runtime=build_runtime()/'runtime.so'
        env=dict(os.environ,ID6_SPEED_RUNTIME_SO=str(runtime))
        subprocess.run([sys.executable,'-m','pytest','tests/test_carplay_speed_runtime.py','-q'],check=True,env=env)
    if revision in ('r35','r36','r37','r38','r39'):
        # In particular, compare original/replayed stacks and the whole identity
        # TLV function. Packaging tests alone missed the r34 fp omission.
        subprocess.run([sys.executable,'-m','pytest','tests/test_carplay_route_trace.py',
            'tests/test_carplay_location_trace.py','tests/test_carplay_location_bridge.py',
            'tests/test_carplay_evidence.py','tests/test_carplay_navigation_audio.py',
            'tests/test_vehicle_signal_inventory.py','tests/test_native_id6_patch.py','-q'],check=True)
    if revision in ('r36','r37','r38','r39'):
        subprocess.run([sys.executable,'-m','pytest','tests/test_carplay_session_trace.py',
            'tests/test_iap_control_sender.py','tests/test_iap_session_delegate.py',
            'tests/test_vehicle_signal_routes.py','tests/test_carplay_vehicle_route.py','-q'],check=True)
    if revision=='r38':
        subprocess.run([sys.executable,'-m','pytest','tests/test_id6_r38.py','-q'],check=True)
    if revision=='r39':
        subprocess.run([sys.executable,'-m','pytest','tests/test_id6_r39.py','tests/test_coprocessor_sensors.py','-q'],check=True)
    run='id6-'+revision+'-'+time.strftime('%Y%m%d-%H%M%S')+'-'+uuid.uuid4().hex[:6]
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
        for name in ('mods/native_id6.c','mods/carplay_speed_ipc.h','mods/carplay_yaw_ipc.h','mods/id6_home_ui.h','mods/id6_settings_ui.h','mods/bluetooth_power_diagnostics.h','tests/native_id6_harness.c','tests/native_home_ui_harness.c','tools/build_id6_native.sh','tools/build_canbus_diag_vm.sh'):
            with s.file(remote+'/'+name,'wb') as f:f.write((ROOT/name).read_bytes().replace(b'\r\n',b'\n'))
        execute('cd '+shlex.quote(remote)+' && gcc -O2 -fwrapv -fno-builtin -pthread tests/native_id6_harness.c -ldl -o native-test && ./native-test "$(mktemp -d /tmp/id6-r19-test.XXXXXX)"')
        if revision in ('r38','r39'):
            execute('cd '+shlex.quote(remote)+' && gcc -O2 -fwrapv -fno-builtin -pthread tests/native_home_ui_harness.c -o home-ui-test && ./home-ui-test')
        execute('bash '+shlex.quote(remote+'/tools/build_id6_native.sh')+' '+shlex.quote(remote+'/libid6native.so'))
        helper=local/'libid6native.so';s.get(remote+'/libid6native.so',str(helper))
        if revision=='r38':assert b'ID6-R38-HOME-UI-1' in helper.read_bytes()
        if revision=='r39':assert b'ID6-R39-SHORTCUT-STATES-1' in helper.read_bytes()
        if revision in ('r35','r36','r37','r38','r39'):
            assert b'ID6-R35-CARPLAY-STACK-FIX-1' in helper.read_bytes()
            assert b'ID6-R34-CARPLAY-ROUTES-1' in helper.read_bytes()
        if revision=='r36':assert b'ID6-R36-IAP-SESSION-METADATA-1' in helper.read_bytes()
        tree=local/'candidate-tree';out=local/'previews'
        prepare(ROOT/'build/id6-r18-three-tree',tree,out,ROOT/'build/nbt-id6-original-inspection',helper,speed_runtime=runtime,home_polish='r39' if revision=='r39' else revision=='r38')
        if revision=='r39':
            from zkfw import ftu
            from mods.id6_theme import walk
            for layout in (tree/'ui').glob('main*.ftu'):
                nodes={n.get('id'):n for n in walk(ftu.decode(layout).data)}
                assert nodes[800052]['picTab']['pic0'].endswith('-normal.png')
                assert len(nodes[94001]['radiobuttons'])==7 and nodes[94001]['radiobuttons'][-1]['id']==22011
        if revision=='r35':
            assert b'ID6-R36-IAP-SESSION-METADATA-1' not in helper.read_bytes(), 'Current helper requires r36 build'
            assert hashlib.sha256((tree/'lib/libiap.so').read_bytes()).hexdigest()=='4231fca11b50e4e28751238bd352198cf490f3c260d64f1cf00cc63043de1c87'
        if revision=='r36':
            from mods.carplay_location_trace import apply as trace_iap
            expected,_=trace_iap((ROOT/'build/base_ota/lib/libiap.so').read_bytes(),
                callback_trace=True,route_trace=True,session_trace=True)
            assert (tree/'lib/libiap.so').read_bytes()==expected
            assert hashlib.sha256(expected).hexdigest()=='f80d727159c6e6185ae1be2ae959e001f6895ba89e0f6813648e624778e40c9b'
        if revision in ('r37','r38','r39'):
            from mods.carplay_location_trace import apply as trace_iap
            from mods.carplay_speed_patch import apply as patch_speed
            traced,_=trace_iap((ROOT/'build/base_ota/lib/libiap.so').read_bytes(),callback_trace=True,route_trace=True,session_trace=True,speed_runtime=True)
            expected,_=patch_speed(traced,runtime.read_bytes())
            assert (tree/'lib/libiap.so').read_bytes()==expected
        subprocess.run([sys.executable,'-m','pytest','tests/test_id6_r19.py','tests/test_native_id6_patch.py','tests/test_id6_r21_layout.py','tests/test_canbus_diagnostics.py','tests/test_runtime_v5.py','tests/test_event_trace.py','tests/test_event_analysis.py','-q'],check=True)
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
        manifest['revision']=revision+'-device-candidate'
        manifest['native_helper_source_sha256']=hashlib.sha256((ROOT/'mods/native_id6.c').read_bytes().replace(b'\r\n',b'\n')).hexdigest()
        manifest['native_helper_source_encoding']='UTF-8; LF normalized before Ubuntu compilation'
        manifest['native_helper_sources_sha256']={name:hashlib.sha256((ROOT/name).read_bytes().replace(b'\r\n',b'\n')).hexdigest()
            for name in ('mods/native_id6.c','mods/carplay_speed_ipc.h','mods/carplay_yaw_ipc.h','mods/id6_home_ui.h','mods/id6_settings_ui.h','mods/bluetooth_power_diagnostics.h')}
        manifest['native_helper_sha256']=hashlib.sha256(helper.read_bytes()).hexdigest()
        if runtime:
            manifest['carplay_speed_runtime_sha256']=hashlib.sha256(runtime.read_bytes()).hexdigest()
            manifest['carplay_speed_integration']='channel5 validated D0/4355 + user-confirmed 4354 PRD -> atomic snapshot -> original owner loop -> requested FFFB/PASCD'
            manifest['carplay_speed_phone_receipt_verified']=False
            manifest['gnss_source_identified']=False
        manifest['pack_omissions']=['ui/id6/psdz-original (unreferenced cached source duplicates only)',*sorted(omitted)]
        archive=local/'tree.tar'
        with tarfile.open(archive,'w') as tar:
            for p in sorted(pack.rglob('*')):tar.add(p,arcname=p.relative_to(pack).as_posix(),recursive=False)
        s.put(str(archive),remote+'/tree.tar')
        execute('mkdir '+shlex.quote(remote+'/source-tree')+' && tar --no-same-owner -xf '+shlex.quote(remote+'/tree.tar')+' -C '+shlex.quote(remote+'/source-tree'))
        # No runtime repaint renderer, masks, palette or temporary color FTUs.
        assert not list(pack.rglob('paint-*.mask'))
        assert not list((pack/'ui').glob('*-color.ftu'))
        assert b'id6-color' not in helper.read_bytes()
        manifest['runtime_color_enabled']=False
        stem='UI-ID6-'+revision
        execute("sudo -S -p '' bash "+shlex.quote(remote+'/tools/build_canbus_diag_vm.sh')+' '+shlex.quote(remote+'/source-tree')+' '+shlex.quote(remote+'/'+stem+'.sqfs'),sudo=True)
        sqfs=local/(stem+'.sqfs');s.get(remote+'/'+stem+'.sqfs',str(sqfs));s.close()
        img=local/(stem+'.img');manifest['wrapped']=wrap_sqfs(sqfs,img,max_bytes=LIMIT)
        manifest.update(linux_kernel_mount_and_full_tree_diff=True,max_wrapped_bytes=LIMIT,
                        img_sha256=hashlib.sha256(img.read_bytes()).hexdigest(),img_bytes=img.stat().st_size)
        saved=local/'manifest.json';saved.write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf8')
        extracted=local/'final-extracted';unpack(img,extracted);verify(extracted,saved)
        (local/(stem+'.img.sha256')).write_text(manifest['img_sha256']+'  '+stem+'.img\n',encoding='ascii')
        manifest['final_extraction_all_hashes_verified']=True
        saved.write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf8')
        print('ID6_'+revision.upper()+'_IMG_BUILD_AND_VERIFY_OK\n'+str(img.resolve()),flush=True)
        return local
    finally:
        client.close();(local/'ubuntu-build.log').write_text('\n'.join(log),encoding='utf8')

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--host',default='127.0.0.1');p.add_argument('--port',type=int,default=2222);p.add_argument('--user',default='user')
    p.add_argument('--revision',choices=('r28','r29','r30','r31','r32','r33','r34','r35','r36','r37','r38','r39'),default='r28')
    a=p.parse_args();password=os.environ.get('ID6_VM_PASSWORD') or getpass.getpass('Ubuntu SSH password: ')
    build(a.host,a.port,a.user,password,a.revision)
