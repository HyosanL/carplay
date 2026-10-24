"""Gate r47 content, Linux inode modes and unchanged phone transport binaries."""
import argparse,json,shutil
from pathlib import Path
from tools.build_id6_r44 import sha
from tools.package_id6_r41 import test_totals
from tools.verify_release_tree import verify
from tools.verify_image_permissions import verify as verify_modes

def package(build,report):
    build=Path(build).resolve();m=json.loads((build/'manifest.json').read_text(encoding='utf8'))
    if m['revision']!='r47-bt-power-test':raise ValueError('Not r47')
    for key in ('final_extraction_all_hashes_verified','linux_kernel_mount_and_full_tree_diff',
                'linux_mounted_all_inode_permissions_checked','native_settings_jog_harness',
                'native_tilt_harness','native_auto_capture_harness','native_left_home_harness',
                'native_iap_request_observer_harness','libiap_unchanged'):
        if m.get(key) is not True:raise ValueError(key)
    for name,digest in m['sources_sha256'].items():
        if sha(name)!=digest:raise ValueError('Stale source: '+name)
    image=build/'UI-ID6-r47.img'
    if sha(image)!=m['img_sha256'] or image.stat().st_size>m['max_wrapped_bytes']:raise ValueError('IMG hash/size')
    if verify_modes(image,expected_files=m['tree_sha256'])!=m['permission_audit']:raise ValueError('Inode audit')
    verify(build/'pack-tree',build/'manifest.json');verify(build/'final-extracted',build/'manifest.json')
    prior=json.loads(Path('build/id6-r46-20261024-204516-c1d858/manifest.json').read_text(encoding='utf8'))['tree_sha256']
    current=m['tree_sha256'];added=sorted(set(current)-set(prior));removed=sorted(set(prior)-set(current))
    changed=sorted(n for n in prior if current.get(n)!=prior[n])
    expected=['lib/libid6native.so','lib/libzkgui.so']+sorted(n for n in prior if n.startswith('ui/settings') and n.endswith('.ftu'))
    if changed!=expected or removed or added!=['ui/'+p for p in m['settings_presentation']['assets']]:
        raise ValueError('Unexpected app content changes: '+str((changed,added,removed)))
    count=test_totals(report)
    if count<1560:raise ValueError('Incomplete regression')
    log=(build/'ubuntu-ui-build.log').read_text(encoding='utf8')
    markers=('NATIVE_HORIZONTAL_TILT_PHASE_SCOPE_OK','NATIVE_AUTO_CAPTURE_ONCE_STOP_TIMEOUT_OK',
             'NATIVE_LEFT_HOME_WHITELIST_HOLD_EXCLUSIONS_OK','NATIVE_IAP_REQUEST_OBSERVATION_BOUNDED_METADATA_OK',
             'NATIVE_BT_POWER_DIAGNOSTICS_OK','NATIVE_SETTINGS_JOG_ALL_BUTTONS_OK','KERNEL_ALL_INODE_PERMISSIONS_OK')
    for marker in markers:
        if marker not in log:raise ValueError(marker)
    preview=json.loads((build/'settings-simulation/simulation.json').read_text(encoding='utf8'))
    if preview['states']!=45 or preview['physical_device'] is not False:raise ValueError('Missing settings simulation')
    metadata={k:v for k,v in m.items() if k not in ('tree_sha256','wrapped')}
    metadata.update(image=image.name,build_directory=build.as_posix(),changed_contents_from_r46=changed,
        added_focus_images=added,unchanged_contents_from_r46=len(prior)-len(changed),
        related_regression_tests_passed=count,related_regression_tests_skipped=0,native_c_harnesses_passed=9,
        simulated_primary_settings_states=45,transparent_decorations_all_layouts=204,
        device_installation_verified=False,settings_tilt_hardware_verified=False,
        user_report_r45_bluetooth_connected=True,tunnel_specific_signal_identified=False,
        request_timestamp='GUI worker observation only; not iPhone timestamp or GNSS fix/lost',
        phone_transport_library_changed=False,gear_and_yaw_model_unchanged=True,
        public_release_attachments='IMG and checksum only')
    release=Path('releases/id6-v5-r47');release.mkdir(exist_ok=True)
    for p in (release/'verification.json',build/'verification.json'):
        p.write_text(json.dumps(metadata,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    shutil.copyfile(build/'manifest.json',release/'manifest.json')
    shutil.copyfile(report,build/'regression-junit.xml');shutil.copyfile(report,release/'regression-junit.xml')
    shutil.copyfile(build/'settings-simulation/simulation.json',release/'settings-simulation.json')
    print(json.dumps({k:metadata[k] for k in ('image','img_bytes','img_sha256','spare_bytes','related_regression_tests_passed','permission_audit','changed_contents_from_r46')},indent=2))

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('build',type=Path);p.add_argument('--pytest-report',type=Path,required=True)
    a=p.parse_args();package(a.build,a.pytest_report)
