"""Gate horizontal-jog/diagnostic candidate and retain all r45 vendor content."""
import argparse,json,shutil
from pathlib import Path
from tools.build_id6_r44 import sha
from tools.package_id6_r41 import test_totals
from tools.verify_release_tree import verify
from tools.verify_image_permissions import verify as verify_modes


def package(build,report):
    build=Path(build).resolve();m=json.loads((build/'manifest.json').read_text(encoding='utf8'))
    if m['revision']!='r46-bt-power-test':raise ValueError('Not r46')
    for key in ('final_extraction_all_hashes_verified','linux_kernel_mount_and_full_tree_diff',
                'linux_mounted_all_inode_permissions_checked','native_settings_jog_harness',
                'native_tilt_harness','native_auto_capture_harness','libiap_unchanged'):
        if m.get(key) is not True:raise ValueError(key)
    for name,digest in m['sources_sha256'].items():
        if sha(name)!=digest:raise ValueError('Stale source: '+name)
    image=build/'UI-ID6-r46.img'
    if sha(image)!=m['img_sha256'] or image.stat().st_size>m['max_wrapped_bytes']:raise ValueError('IMG hash/size')
    if verify_modes(image,expected_files=m['tree_sha256'])!=m['permission_audit']:raise ValueError('Inode audit')
    verify(build/'pack-tree',build/'manifest.json');verify(build/'final-extracted',build/'manifest.json')
    prior=json.loads(Path('build/id6-r45-20261024-191154-c303e7/manifest.json').read_text(encoding='utf8'))['tree_sha256']
    changed=sorted(n for n,h in m['tree_sha256'].items() if prior.get(n)!=h)
    if changed!=['lib/libid6native.so','lib/libzkgui.so']:raise ValueError('Unexpected app content changes: '+str(changed))
    count=test_totals(report)
    if count<1552:raise ValueError('Incomplete regression')
    log=(build/'ubuntu-ui-build.log').read_text(encoding='utf8')
    for marker in ('NATIVE_HORIZONTAL_TILT_PHASE_SCOPE_OK','NATIVE_AUTO_CAPTURE_ONCE_STOP_TIMEOUT_OK','KERNEL_ALL_INODE_PERMISSIONS_OK'):
        if marker not in log:raise ValueError(marker)
    metadata={k:v for k,v in m.items() if k not in ('tree_sha256','wrapped')}
    metadata.update(image=image.name,build_directory=build.as_posix(),changed_contents_from_r45=changed,
        unchanged_contents_from_r45=len(prior)-len(changed),related_regression_tests_passed=count,
        related_regression_tests_skipped=0,device_installation_verified=False,settings_tilt_hardware_verified=False,
        user_report_r45_bluetooth_connected=True,carplay_maneuver_sequence_verified=False,
        diagnostic_auto_capture='once per process after real BT IS; manual start/stop wins; 600 seconds/4MiB bounds',
        public_release_attachments='IMG and checksum only')
    release=Path('releases/id6-v5-r46');release.mkdir(exist_ok=True)
    for p in (release/'verification.json',build/'verification.json'):
        p.write_text(json.dumps(metadata,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    shutil.copyfile(build/'manifest.json',release/'manifest.json')
    shutil.copyfile(report,build/'regression-junit.xml');shutil.copyfile(report,release/'regression-junit.xml')
    print(json.dumps({k:metadata[k] for k in ('image','img_bytes','img_sha256','spare_bytes','related_regression_tests_passed','permission_audit','changed_contents_from_r45')},indent=2))


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('build',type=Path);p.add_argument('--pytest-report',type=Path,required=True)
    a=p.parse_args();package(a.build,a.pytest_report)
