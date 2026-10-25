"""Fix ARM32 musl file ABI on the exact shipped r50 helper-only tree."""
import json,os,shlex,shutil,tarfile,time,uuid
from pathlib import Path
import paramiko
from tools.build_id6_r44 import sha
from tools.build_id6_r50 import SOURCES as PRIOR_SOURCES
from tools.build_id6_r49 import HARNESS
from tools.verify_native_fs_abi import verify as verify_arm
from tools.verify_release_tree import verify
from tools.verify_image_permissions import verify as verify_modes
from zkfw.image import wrap_sqfs,unpack

ROOT=Path(__file__).resolve().parents[1]
BASE=ROOT/'build/id6-r50-20261025-140516-9fd876'
BASE_SHA='9776981aa58865e4d0d92ff42d2efc4156a82cd0bf20d0f7f1f06475d003d35a'
LIMIT=20689468
SOURCES=(*PRIOR_SOURCES,'tools/verify_native_fs_abi.py','tools/build_id6_r51.py')

def build():
    os.chdir(ROOT)
    if sha(BASE/'UI-ID6-r50.img')!=BASE_SHA:raise ValueError('Not the shipped r50 image')
    verify(BASE/'pack-tree',BASE/'manifest.json')
    prior=json.loads((BASE/'manifest.json').read_text(encoding='utf8'))['tree_sha256']
    out=ROOT/'build'/('id6-r51-'+time.strftime('%Y%m%d-%H%M%S')+'-'+uuid.uuid4().hex[:6]);out.mkdir()
    tree=out/'pack-tree';shutil.copytree(BASE/'pack-tree',tree)
    sources={n:sha(n) for n in SOURCES};logs=[]
    c=paramiko.SSHClient();c.load_host_keys(str(Path.home()/'.ssh/id6-vm-known-hosts'));c.set_missing_host_key_policy(paramiko.RejectPolicy())
    def run(cmd,sudo=False):
        stdin,stdout,stderr=c.exec_command(cmd);ch=stdout.channel;chunks=[]
        if sudo:stdin.write(os.environ['ID6_VM_PASSWORD']+'\n');stdin.flush();stdin.channel.shutdown_write()
        while not ch.exit_status_ready() or ch.recv_ready() or ch.recv_stderr_ready():
            if ch.recv_ready():chunks.append(ch.recv(65536).decode('utf8','replace'))
            if ch.recv_stderr_ready():chunks.append(ch.recv_stderr(65536).decode('utf8','replace'))
            time.sleep(.03)
        text=''.join(chunks);print(text,flush=True);logs.append(cmd+'\n'+text)
        if ch.recv_exit_status():raise RuntimeError('Ubuntu r51 gate failed')
        return text
    try:
        c.connect('127.0.0.1',port=2222,username='user',password=os.environ['ID6_VM_PASSWORD'],timeout=10)
        remote=run('mktemp -d /tmp/id6-r51.XXXXXXXX').strip()
        if not remote.startswith('/tmp/id6-r51.') or '\n' in remote:raise ValueError('Bad temporary path')
        run('mkdir '+remote+'/mods '+remote+'/tests '+remote+'/tools');s=c.open_sftp()
        for name in SOURCES:
            with s.file(remote+'/'+name,'wb') as f:f.write(Path(name).read_bytes().replace(b'\r\n',b'\n'))
        run('cd '+remote+' && gcc -shared -fPIC tests/native_home_link_scope_plugin.c -ldl -o scope-plugin.so && gcc -D_FILE_OFFSET_BITS=64 -O2 -fwrapv -fno-builtin -pthread tests/native_home_link_scope_harness.c -ldl -o scope && ./scope ./scope-plugin.so')
        for name,label in HARNESS:
            extra=' "$(mktemp -d /tmp/id6-r51-test.XXXXXXXX)"' if label in ('bt-power','auto-capture','iap-observer','tunnel','tunnel-archive','native') else ''
            run('cd '+shlex.quote(remote)+' && gcc -D_FILE_OFFSET_BITS=64 -O2 -fwrapv -fno-builtin -pthread tests/'+name+' -ldl -o '+label+' && ./'+label+extra)
        run('bash '+remote+'/tools/build_id6_native.sh '+remote+'/libid6native.so')
        s.get(remote+'/libid6native.so',str(tree/'lib/libid6native.so'))
        arm_report=verify_arm(tree/'lib/libid6native.so')
        (out/'arm-file-abi-verification.json').write_text(json.dumps(arm_report,indent=2)+'\n',encoding='utf8')
        print(arm_report['marker'],flush=True)
        after={p.relative_to(tree).as_posix():sha(p) for p in tree.rglob('*') if p.is_file()}
        changed=sorted(n for n in prior if prior[n]!=after.get(n))
        if after.keys()!=prior.keys() or changed!=['lib/libid6native.so']:raise ValueError('Unexpected non-helper change')
        archive=out/'tree.tar'
        with tarfile.open(archive,'w') as tar:
            for p in sorted(tree.rglob('*')):tar.add(p,arcname=p.relative_to(tree).as_posix(),recursive=False)
        s.put(str(archive),remote+'/tree.tar')
        run('mkdir '+remote+'/source-tree && tar --no-same-owner -xf '+remote+'/tree.tar -C '+remote+'/source-tree')
        run("sudo -S -p '' bash "+remote+'/tools/build_canbus_diag_vm.sh '+remote+'/source-tree '+remote+'/UI-ID6-r51.sqfs',sudo=True)
        if 'KERNEL_ALL_INODE_PERMISSIONS_OK' not in '\n'.join(logs):raise ValueError('Missing kernel gate')
        sqfs=out/'UI-ID6-r51.sqfs';s.get(remote+'/UI-ID6-r51.sqfs',str(sqfs));s.close()
        image=out/'UI-ID6-r51.img';wrapped=wrap_sqfs(sqfs,image,max_bytes=LIMIT)
        modes=verify_modes(image,expected_files=after)
        m=dict(revision='r51-arm32-musl-file-abi',base_revision='r50',base_img_sha256=BASE_SHA,
            tree_sha256=after,changed_contents_from_r50=changed,unchanged_contents_from_r50=len(after)-1,
            sources_sha256=sources,native_c_harnesses_passed=12,arm_file_abi_cases_passed=12,
            real_local_scope_shortcut_verified=True,arm_dirent19_seek64_verified=True,
            completed_save_restart_gate_verified=True,multi_archive_ten_sessions_verified=True,
            usb_archive_session_limit=64,usb_archive_bytes_per_session=10485760,
            automatic_deletion=False,completed_archive_immutable=True,incomplete_archive_is_not_success=True,
            img_sha256=sha(image),img_bytes=image.stat().st_size,max_wrapped_bytes=LIMIT,spare_bytes=LIMIT-image.stat().st_size,
            sqfs_sha256=sha(sqfs),wrapped=wrapped,permission_audit=modes,
            linux_kernel_mount_and_full_tree_diff=True,linux_mounted_all_inode_permissions_checked=True,
            libiap_unchanged=True,gui_and_resources_unchanged=True,bluetooth_daemons_unchanged=True,
            device_installation_verified=False,repeat_tunnel_usb_hardware_verified=False,automatic_flashing=False,
            can_update_fixed=False,independent_ambient_switching_fixed=False,raw_device_logs_uploaded=False)
        manifest=out/'manifest.json';manifest.write_text(json.dumps(m,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
        unpack(image,out/'final-extracted');verify(out/'final-extracted',manifest)
        if verify_arm(out/'final-extracted/lib/libid6native.so')!=arm_report:raise ValueError('Final helper ARM report mismatch')
        m.update(final_extraction_all_hashes_verified=True,final_extraction_hash_count=len(after),final_helper_arm_abi_verified=True)
        if any(sha(n)!=h for n,h in sources.items()):raise ValueError('Source changed during build')
        manifest.write_text(json.dumps(m,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
        (out/(image.name+'.sha256')).write_text(m['img_sha256']+'  '+image.name+'\n',encoding='ascii')
        print('ID6_R51_ARM_FILE_ABI_BUILD_OK\n'+str(out),flush=True);return out
    finally:
        c.close();(out/'ubuntu-build.log').write_text('\n'.join(logs),encoding='utf8')

if __name__=='__main__':build()
