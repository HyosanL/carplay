"""Gate the helper-only home shortcut fix; no hardware acceptance claim."""
import argparse,json,shutil
from pathlib import Path
from tools.build_id6_r44 import sha
from tools.build_id6_r50 import SOURCES
from tools.package_id6_r41 import test_totals
from tools.verify_release_tree import verify
from tools.verify_image_permissions import verify as verify_modes

def package(build,report):
    build=Path(build).resolve();m=json.loads((build/'manifest.json').read_text(encoding='utf8'))
    if m['revision']!='r50-home-link-scope':raise ValueError('Not r50')
    for key in ('final_extraction_all_hashes_verified','linux_kernel_mount_and_full_tree_diff',
                'linux_mounted_all_inode_permissions_checked','real_local_scope_shortcut_verified',
                'multi_archive_ten_sessions_verified','completed_archive_immutable',
                'incomplete_archive_is_not_success','libiap_unchanged',
                'gui_and_resources_unchanged','bluetooth_daemons_unchanged'):
        if m.get(key) is not True:raise ValueError(key)
    if set(m['sources_sha256'])!=set(SOURCES):raise ValueError('Missing sources')
    for name,digest in m['sources_sha256'].items():
        if sha(name)!=digest:raise ValueError('Stale source: '+name)
    image=build/'UI-ID6-r50.img'
    if sha(image)!=m['img_sha256'] or image.stat().st_size!=m['img_bytes'] or image.stat().st_size>m['max_wrapped_bytes']:
        raise ValueError('IMG hash/size')
    if verify_modes(image,expected_files=m['tree_sha256'])!=m['permission_audit']:raise ValueError('Inode audit')
    verify(build/'pack-tree',build/'manifest.json');verify(build/'final-extracted',build/'manifest.json')
    old=json.loads(Path('releases/id6-v5-r49/manifest.json').read_text(encoding='utf8'))['tree_sha256'];new=m['tree_sha256']
    if old.keys()!=new.keys() or sorted(n for n in old if old[n]!=new[n])!=['lib/libid6native.so']:
        raise ValueError('Unexpected UI/IAP/non-helper changes')
    count=test_totals(report)
    if count<1618 or m['native_c_harnesses_passed']!=12:raise ValueError('Incomplete regression')
    log=(build/'ubuntu-build.log').read_text(encoding='utf8')
    for marker in ('NATIVE_HOME_LOCAL_SCOPE_CONNECTED_SHORTCUT_OK','NATIVE_HOME_UI_TESTS_OK',
                   'NATIVE_TUNNEL_MULTI_ARCHIVE_TEN_RETRY_REBOOT_CAP_NO_DELETE_OK',
                   'NATIVE_BT_POWER_DIAGNOSTICS_OK','NATIVE_LOG_EXPORT_AND_WAKE_TESTS_OK',
                   'ID6_NATIVE_HELPER_BUILD_OK','KERNEL_ALL_INODE_PERMISSIONS_OK'):
        if marker not in log:raise ValueError(marker)
    if m['automatic_deletion'] or m['usb_archive_session_limit']!=64 or m['usb_archive_bytes_per_session']!=10485760:
        raise ValueError('Changed r49 archive policy')
    metadata={k:v for k,v in m.items() if k not in ('tree_sha256','wrapped')}
    metadata.update(image=image.name,build_directory=build.as_posix(),related_regression_tests_passed=count,
        related_regression_tests_skipped=0,public_release_attachments='IMG and checksum only')
    release=Path('releases/id6-v5-r50');release.mkdir(exist_ok=True)
    for p in (release/'verification.json',build/'verification.json'):
        p.write_text(json.dumps(metadata,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    shutil.copyfile(build/'manifest.json',release/'manifest.json')
    shutil.copyfile(report,release/'regression-junit.xml');shutil.copyfile(report,build/'regression-junit.xml')
    print(json.dumps({k:metadata[k] for k in ('image','img_bytes','img_sha256','spare_bytes','related_regression_tests_passed')},indent=2))

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('build',type=Path);p.add_argument('--pytest-report',type=Path,required=True)
    a=p.parse_args();package(a.build,a.pytest_report)
