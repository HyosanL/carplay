"""Repackage published r43 with r31/r36 permissions; change NO app bytes.

Real Linux SquashFS/kernel verification is mandatory. Never flash a device.
"""
import hashlib
import json
import os
import shlex
import shutil
import tarfile
import time
import uuid
from pathlib import Path

import paramiko

from tools.verify_release_tree import verify
from tools.verify_image_permissions import inspect_image, verify as verify_modes
from zkfw.image import wrap_sqfs, unpack

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / 'build/id6-r43-20261024-144013-fdef34'
SOURCES = ('tools/build_id6_r44.py', 'tools/build_canbus_diag_vm.sh',
           'tools/verify_image_permissions.py', 'tests/linux_exec_permission_harness.py')
LIMIT = 20689468


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def build():
    os.chdir(ROOT)
    if sha(BASE / 'UI-ID6-r43-bt-test.img') != 'bc28d427145d08c4192770edd97b7f15fab0a156030cdd21fa53b7f7c57ad9e7':
        raise ValueError('Not the published r43 IMG')
    verify(BASE / 'pack-tree', BASE / 'manifest.json')
    before = json.loads((BASE / 'manifest.json').read_text(encoding='utf8'))
    bad_modes = inspect_image(BASE / 'UI-ID6-r43-bt-test.img')['entries']
    if any(bad_modes[n]['mode'] != '0664' for n in ('bin/blink', 'bin/lylinkapp')):
        raise ValueError('Released packaging defect not reproduced')
    good = ROOT / 'build/id6-r31-20261009-161838-1c26f7/UI-ID6-r31.img'
    good_modes = verify_modes(good)
    out = ROOT / 'build' / ('id6-r44-' + time.strftime('%Y%m%d-%H%M%S') + '-' + uuid.uuid4().hex[:6])
    out.mkdir(); tree = out / 'pack-tree'
    shutil.copytree(BASE / 'pack-tree', tree)
    verify(tree, BASE / 'manifest.json')
    sources = {p: sha(p) for p in SOURCES}
    archive = out / 'tree.tar'
    with tarfile.open(archive, 'w') as tar:
        for p in sorted(tree.rglob('*')):
            info = tar.gettarinfo(str(p), arcname=p.relative_to(tree).as_posix())
            if not (info.isdir() or info.isfile()):
                raise ValueError('Unsupported tar entry')
            # Do not derive Unix execute permissions from NTFS stat/umask.
            info.mode = 0o770; info.uid = info.gid = 0; info.uname = info.gname = ''
            if info.isfile():
                with p.open('rb') as f:
                    tar.addfile(info, f)
            else:
                tar.addfile(info)
    logs = []
    client = paramiko.SSHClient()
    client.load_host_keys(str(Path.home() / '.ssh/id6-vm-known-hosts'))
    client.set_missing_host_key_policy(paramiko.RejectPolicy())

    def execute(command, *, sudo=False):
        stdin, stdout, stderr = client.exec_command(command)
        if sudo:
            stdin.write(os.environ['ID6_VM_PASSWORD'] + '\n'); stdin.flush(); stdin.channel.shutdown_write()
        channel = stdout.channel; chunks = []
        while not channel.exit_status_ready() or channel.recv_ready() or channel.recv_stderr_ready():
            if channel.recv_ready():
                chunks.append(channel.recv(65536).decode('utf8', 'replace'))
            if channel.recv_stderr_ready():
                chunks.append(channel.recv_stderr(65536).decode('utf8', 'replace'))
            time.sleep(.03)
        text = ''.join(chunks); logs.append(command + '\n' + text); print(text, flush=True)
        if channel.recv_exit_status():
            raise RuntimeError('Ubuntu permission/package verification failed')
        return text

    try:
        client.connect('127.0.0.1', port=2222, username='user',
                       password=os.environ['ID6_VM_PASSWORD'], timeout=10)
        remote = execute('mktemp -d /tmp/id6-r44.XXXXXXXX').strip()
        if not remote.startswith('/tmp/id6-r44.') or '\n' in remote:
            raise ValueError('Unexpected temporary path')
        s = client.open_sftp()
        for local, name in [('tools/build_canbus_diag_vm.sh', 'build.sh'),
                            ('tests/linux_exec_permission_harness.py', 'exec-mode-test.py')]:
            with s.file(remote + '/' + name, 'wb') as f:
                f.write(Path(local).read_bytes().replace(b'\r\n', b'\n'))
        s.put(str(archive), remote + '/tree.tar')
        execute('python3 ' + shlex.quote(remote + '/exec-mode-test.py'))
        execute('mkdir -m 0770 ' + shlex.quote(remote + '/source-tree') +
                ' && tar --no-same-owner -xf ' + shlex.quote(remote + '/tree.tar') +
                ' -C ' + shlex.quote(remote + '/source-tree'))
        execute("sudo -S -p '' bash " + shlex.quote(remote + '/build.sh') + ' ' +
                shlex.quote(remote + '/source-tree') + ' ' +
                shlex.quote(remote + '/UI-ID6-r44.sqfs'), sudo=True)
        for marker in ('LINUX_EXEC_PERMISSION_REPRODUCED', 'KERNEL_MOUNT_AND_FULL_TREE_DIFF_OK',
                       'KERNEL_ALL_INODE_PERMISSIONS_OK'):
            if marker not in '\n'.join(logs):
                raise ValueError('Missing Linux verification: ' + marker)
        sqfs = out / 'UI-ID6-r44.sqfs'
        s.get(remote + '/UI-ID6-r44.sqfs', str(sqfs)); s.close()
        image = out / 'UI-ID6-r44.img'
        wrapped = wrap_sqfs(sqfs, image, max_bytes=LIMIT)
        modes = verify_modes(image, expected_files=before['tree_sha256'])
        manifest = dict(revision='r44-executable-permissions', base_revision='r43',
            tree_sha256=before['tree_sha256'], changed_file_contents=[],
            unchanged_file_contents=len(before['tree_sha256']), sources_sha256=sources,
            permission_audit=modes, known_working_r31_permission_reference=good_modes,
            img_sha256=sha(image), img_bytes=image.stat().st_size, max_wrapped_bytes=LIMIT,
            spare_bytes=LIMIT-image.stat().st_size, sqfs_sha256=sha(sqfs), wrapped=wrapped,
            linux_kernel_mount_and_full_tree_diff=True, linux_mounted_all_inode_permissions_checked=True,
            linux_safe_execution_permission_fixture_passed=True, content_identical_to_r43=True,
            bt_port_missing_observed_in_r43_device_log=True, r43_missing_executable_bits_proven=True,
            libiap_unchanged=True, native_helper_unchanged=True, ui_unchanged=True,
            boot_diagnostic_marker='r43 (helper bytes intentionally unchanged)',
            bluetooth_recovery_verified=False, device_installation_verified=False,
            can_update_fixed=False, independent_ambient_switching_fixed=False,
            automatic_flashing=False, raw_device_logs_uploaded=False)
        (out / 'manifest.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
        unpack(image, out / 'final-extracted')
        verify(out / 'final-extracted', out / 'manifest.json')
        manifest.update(final_extraction_all_hashes_verified=True, final_extraction_hash_count=len(before['tree_sha256']))
        if any(sha(p) != digest for p, digest in sources.items()):
            raise ValueError('Build source changed during packaging')
        (out / 'manifest.json').write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
        (out / (image.name + '.sha256')).write_text(manifest['img_sha256'] + '  ' + image.name + '\n', encoding='ascii')
        for name in ('focus-overview.jpg', 'settings-before-after.jpg'):
            shutil.copyfile(BASE / name, out / name)
        print('ID6_R44_EXECUTABLE_PERMISSIONS_BUILD_OK\n' + str(out), flush=True)
        return out
    finally:
        client.close()
        (out / 'ubuntu-build.log').write_text('\n'.join(logs), encoding='utf8')


if __name__ == '__main__':
    build()
