"""Explicitly authorized experimental yaw IMG, based on the verified r39 tree.

Never flashes. No VM passwords or device logs are saved. Only two libraries
change; all UI, MCU/CAN firmware, brightness and screen-off routes stay intact.
"""
import argparse,getpass,hashlib,json,os,shlex,shutil,subprocess,sys,tarfile,time,uuid
from pathlib import Path
import paramiko
from tools.build_carplay_runtime import build as build_runtime
from tools.verify_release_tree import verify
from zkfw.image import wrap_sqfs,unpack
from mods.carplay_location_trace import apply as trace_iap
from mods.carplay_speed_patch import apply as patch_iap

ROOT=Path(__file__).resolve().parents[1]
LIMIT=20689468
BASE=ROOT/'build/id6-r39-20261020-202157-11d53e'
NATIVE_SOURCES=('mods/native_id6.c','mods/carplay_speed_ipc.h','mods/carplay_yaw_ipc.h','mods/id6_home_ui.h','mods/id6_settings_ui.h','mods/bluetooth_power_diagnostics.h')


def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def source_sha(path):return hashlib.sha256(Path(path).read_bytes().replace(b'\r\n',b'\n')).hexdigest()


def build(password,base=BASE,runtime=None,*,revision='r41'):
    if revision not in ('r41','r42'):raise ValueError('Unsupported revision')
    os.chdir(ROOT);os.environ['ID6_VM_PASSWORD']=password
    base=Path(base).resolve()
    # Pin the already validated rollback artifact, not an arbitrary working tree.
    if sha(base/'UI-ID6-r39.img')!='56ff7894725423d1be3609a3ad7d154c042c99dbd954ea8973aa5859eff62dd8':
        raise ValueError('Not the validated r39 base')
    verify(base/'pack-tree',base/'manifest.json')
    runtime=Path(runtime).resolve() if runtime else build_runtime(yaw_experiment=True)/'runtime.so'
    compiled=json.loads((runtime.parent/'verification.json').read_text())
    if not compiled.get('yaw_experiment') or sha(runtime)!=compiled['sha256']:raise ValueError('Not the experimental runtime')
    for name,digest in compiled['sources'].items():
        if source_sha(ROOT/'mods'/name)!=digest:raise ValueError('Stale runtime source: '+name)
    env=dict(os.environ,ID6_YAW_RUNTIME_SO=str(runtime),ID6_SPEED_RUNTIME_SO=str(runtime),ID6_SPEED_CORE_SO=str(runtime))
    subprocess.run([sys.executable,'-m','pytest','tests/test_carplay_yaw_runtime.py',
        'tests/test_carplay_yaw_status.py','tests/test_carplay_speed_runtime.py',
        'tests/test_native_carplay_speed_sender.py',*(['tests/test_bluetooth_bootstrap.py'] if revision=='r42' else []),'-q'],check=True,env=env)
    local=ROOT/'build'/('id6-'+revision+'-'+time.strftime('%Y%m%d-%H%M%S')+'-'+uuid.uuid4().hex[:6]);local.mkdir()
    shutil.copyfile(runtime,local/'runtime.so');shutil.copyfile(runtime.parent/'verification.json',local/'runtime-verification.json')
    log=[];client=paramiko.SSHClient()
    client.load_host_keys(str(Path.home()/'.ssh/id6-vm-known-hosts'));client.set_missing_host_key_policy(paramiko.RejectPolicy())
    def execute(command,sudo=False):
        print(command,flush=True);stdin,out,err=client.exec_command(command)
        if sudo:stdin.write(password+'\n');stdin.flush();stdin.channel.shutdown_write()
        channel=out.channel;chunks=[]
        while not channel.exit_status_ready() or channel.recv_ready() or channel.recv_stderr_ready():
            if channel.recv_ready():chunks.append(channel.recv(65536).decode('utf8','replace'))
            if channel.recv_stderr_ready():chunks.append(channel.recv_stderr(65536).decode('utf8','replace'))
            time.sleep(.05)
        output=''.join(chunks);print(output,flush=True);log.append(command+'\n'+output)
        if channel.recv_exit_status():raise RuntimeError('Ubuntu step failed; see retained build log')
    try:
        client.connect('127.0.0.1',port=2222,username='user',password=password,timeout=10)
        _,out,_=client.exec_command('mktemp -d /tmp/id6-r41.XXXXXXXX');remote=out.read().decode().strip()
        if not remote.startswith('/tmp/id6-r41.') or '\n' in remote:raise ValueError('Unexpected build directory')
        execute('mkdir '+shlex.quote(remote+'/mods')+' '+shlex.quote(remote+'/tests')+' '+shlex.quote(remote+'/tools'))
        s=client.open_sftp()
        for name in (*NATIVE_SOURCES,'tests/native_id6_harness.c','tests/native_home_ui_harness.c',
                     'tools/build_id6_native.sh','tools/build_canbus_diag_vm.sh'):
            with s.file(remote+'/'+name,'wb') as f:f.write((ROOT/name).read_bytes().replace(b'\r\n',b'\n'))
        execute('cd '+shlex.quote(remote)+' && gcc -O2 -fwrapv -fno-builtin -pthread tests/native_id6_harness.c -ldl -o native-test && ./native-test "$(mktemp -d /tmp/id6-r41-test.XXXXXXXX)"')
        execute('cd '+shlex.quote(remote)+' && gcc -O2 -fwrapv -fno-builtin -pthread tests/native_home_ui_harness.c -o home-ui-test && ./home-ui-test')
        execute('bash '+shlex.quote(remote+'/tools/build_id6_native.sh')+' '+shlex.quote(remote+'/libid6native.so'))
        helper=local/'libid6native.so';s.get(remote+'/libid6native.so',str(helper))
        if b'ID6-R41-YAW-EXPERIMENT-1' not in helper.read_bytes():raise ValueError('Missing helper marker')
        pack=local/'pack-tree';shutil.copytree(base/'pack-tree',pack)
        shutil.copyfile(helper,pack/'lib/libid6native.so')
        original=(ROOT/'build/base_ota/lib/libiap.so').read_bytes()
        traced,_=trace_iap(original,callback_trace=True,route_trace=True,session_trace=True,speed_runtime=True)
        patched,_=patch_iap(traced,runtime.read_bytes());(pack/'lib/libiap.so').write_bytes(patched)
        before=json.loads((base/'manifest.json').read_text(encoding='utf8'))['tree_sha256']
        after={p.relative_to(pack).as_posix():sha(p) for p in pack.rglob('*') if p.is_file()}
        changed=sorted(k for k in after if before.get(k)!=after[k])
        if before.keys()!=after.keys() or changed!=['lib/libiap.so','lib/libid6native.so']:
            raise ValueError('Unexpected changes beyond the two runtime libraries')
        native_hashes={name:source_sha(ROOT/name) for name in NATIVE_SOURCES}
        manifest=dict(revision=revision+'-yaw-experimental',base_revision='r39',tree_sha256=after,
            changed_files=changed,unchanged_files=len(after)-len(changed),ui_identical_to_r39=True,
            native_helper_sources_sha256=native_hashes,native_helper_sha256=sha(helper),
            runtime_sources_sha256=compiled['sources'],runtime_sha256=sha(runtime),
            experimental_yaw_enabled=True,explicit_user_authorization='2026-10-21 send the experimental estimate',
            physical_calibration_verified=False,modelled_not_measured=True,
            model=dict(word_zero=536,steering_deg_per_word=1.05,increasing_word_is_left=True,
                steering_ratio=15,wheelbase_m=2.69,understeer_s2_per_m=.004125103,
                lag='backward Euler, tau100ms',xy_axes='assumed zero in planar model, NOT measured'),
            request_id=5,advertised_subtype=21,carrier='PAGCD in FFFB TLV0; degrees/sec',
            yaw_max_hz=5,speed_max_hz=1,max_source_age_ms=500,max_source_skew_ms=200,
            iphone_gnss_state_observed=False,only_during_gnss_loss=False,
            iphone_receipt_verified=False,navigation_use_verified=False,automatic_flashing=False,
            can_update_fixed=False,independent_ambient_switching_fixed=False,raw_device_logs_uploaded=False)
        if revision=='r42':
            from tools.audit_bluetooth_bootstrap import reproduce
            audit=reproduce()
            if not audit['cross_session_stall_reproduced']:raise ValueError('Published r41 regression not reproduced')
            (local/'r41-bootstrap-regression.json').write_text(json.dumps(audit,indent=2)+'\n',encoding='utf8')
            manifest.update(bluetooth_bootstrap_runtime_bypassed=True,foreign_session_close_lock_bypassed=True,
                same_owner_reentrant_close_fixed=True,device_bluetooth_recovery_verified=False,
                last_good_device_log_revision='r36',device_cause_proven=False,
                comparison='r41 cross-session stall reproduced; r42 bootstrap guards and cleanup fix; hardware confirmation pending')
        saved=local/'manifest.json';saved.write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf8')
        archive=local/'tree.tar'
        with tarfile.open(archive,'w') as tar:
            for p in sorted(pack.rglob('*')):tar.add(p,arcname=p.relative_to(pack).as_posix(),recursive=False)
        s.put(str(archive),remote+'/tree.tar')
        execute('mkdir '+shlex.quote(remote+'/source-tree')+' && tar --no-same-owner -xf '+shlex.quote(remote+'/tree.tar')+' -C '+shlex.quote(remote+'/source-tree'))
        stem='UI-ID6-'+revision+'-experimental'
        execute("sudo -S -p '' bash "+shlex.quote(remote+'/tools/build_canbus_diag_vm.sh')+' '+shlex.quote(remote+'/source-tree')+' '+shlex.quote(remote+'/'+stem+'.sqfs'),sudo=True)
        sqfs=local/(stem+'.sqfs');s.get(remote+'/'+stem+'.sqfs',str(sqfs));s.close()
        img=local/(stem+'.img');manifest['wrapped']=wrap_sqfs(sqfs,img,max_bytes=LIMIT)
        manifest.update(linux_kernel_mount_and_full_tree_diff=True,max_wrapped_bytes=LIMIT,
            img_sha256=sha(img),sqfs_sha256=sha(sqfs),img_bytes=img.stat().st_size,
            spare_bytes=LIMIT-img.stat().st_size,linux_mksquashfs='xz,128KiB')
        saved.write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf8')
        unpack(img,local/'final-extracted');verify(local/'final-extracted',saved)
        for name,digest in native_hashes.items():
            if source_sha(ROOT/name)!=digest:raise ValueError('Source changed during compilation: '+name)
        for name,digest in compiled['sources'].items():
            if source_sha(ROOT/'mods'/name)!=digest:raise ValueError('Runtime source changed: '+name)
        manifest.update(final_extraction_all_hashes_verified=True,final_extraction_hash_count=len(after),
            ubuntu_native_harness_passed=True,ubuntu_native_home_ui_harness_passed=True)
        saved.write_text(json.dumps(manifest,ensure_ascii=False,indent=2),encoding='utf8')
        (local/(stem+'.img.sha256')).write_text(manifest['img_sha256']+'  '+stem+'.img\n',encoding='ascii')
        print('ID6_'+revision.upper()+'_EXPERIMENT_IMG_BUILD_AND_VERIFY_OK\n'+str(img.resolve()),flush=True)
        return local
    finally:
        client.close();(local/'ubuntu-build.log').write_text('\n'.join(log),encoding='utf8')


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--base',type=Path,default=BASE)
    parser.add_argument('--runtime',type=Path);args=parser.parse_args()
    build(os.environ.get('ID6_VM_PASSWORD') or getpass.getpass('Ubuntu password: '),args.base,args.runtime)
