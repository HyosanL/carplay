"""Validate bounded tunnel workflow candidate against the shipped r47 tree."""
import argparse,json,shutil
from pathlib import Path
from tools.build_id6_r44 import sha
from tools.package_id6_r41 import test_totals
from tools.verify_release_tree import verify
from tools.verify_image_permissions import verify as verify_modes

def package(build,report):
    build=Path(build).resolve();m=json.loads((build/'manifest.json').read_text(encoding='utf8'))
    if m['revision']!='r48-bt-power-test':raise ValueError('Not r48')
    for key in ('final_extraction_all_hashes_verified','linux_kernel_mount_and_full_tree_diff',
                'linux_mounted_all_inode_permissions_checked','native_settings_jog_harness',
                'native_tilt_harness','native_auto_capture_harness','native_left_home_harness',
                'native_iap_request_observer_harness','native_tunnel_harness','libiap_unchanged'):
        if m.get(key) is not True:raise ValueError(key)
    for name,digest in m['sources_sha256'].items():
        if sha(name)!=digest:raise ValueError('Stale source: '+name)
    image=build/'UI-ID6-r48.img'
    if sha(image)!=m['img_sha256'] or image.stat().st_size>m['max_wrapped_bytes']:raise ValueError('IMG hash/size')
    if verify_modes(image,expected_files=m['tree_sha256'])!=m['permission_audit']:raise ValueError('Inode audit')
    verify(build/'pack-tree',build/'manifest.json');verify(build/'final-extracted',build/'manifest.json')
    prior=json.loads(Path('releases/id6-v5-r47/manifest.json').read_text(encoding='utf8'))['tree_sha256'];current=m['tree_sha256']
    changed=sorted(n for n in prior if current.get(n)!=prior[n])
    expected=['lib/libid6native.so','lib/libzkgui.so']+sorted(n for n in prior if n.startswith('ui/settings') and n.endswith('.ftu'))
    if changed!=expected or current.keys()!=prior.keys():raise ValueError('Unexpected content changes: '+str(changed))
    count=test_totals(report)
    if count<1618:raise ValueError('Incomplete regression')
    if test_totals(build/'time-language-junit.xml')!=48:raise ValueError('Missing final r48 time/language ARM run')
    log=(build/'ubuntu-ui-build.log').read_text(encoding='utf8')
    for marker in ('NATIVE_TUNNEL_TOGGLE_USB_RETRY_LIMIT_CANCEL_OK','NATIVE_SETTINGS_JOG_ALL_BUTTONS_OK',
                   'NATIVE_IAP_REQUEST_OBSERVATION_BOUNDED_METADATA_OK','NATIVE_BT_POWER_DIAGNOSTICS_OK',
                   'NATIVE_AUTO_CAPTURE_ONCE_STOP_TIMEOUT_OK','KERNEL_ALL_INODE_PERMISSIONS_OK'):
        if marker not in log:raise ValueError(marker)
    preview=json.loads((build/'settings-simulation/simulation.json').read_text(encoding='utf8'))
    if preview['states']!=46 or preview['physical_device'] is not False:raise ValueError('Missing preview')
    metadata={k:v for k,v in m.items() if k not in ('tree_sha256','wrapped')}
    metadata.update(image=image.name,build_directory=build.as_posix(),changed_contents_from_r47=changed,
        unchanged_contents_from_r47=len(prior)-len(changed),related_regression_tests_passed=count,
        related_regression_tests_skipped=0,native_c_harnesses_passed=10,
        time_language_original_arm_cases=48,final_gui_time_language_cases=48,simulated_primary_settings_states=46,
        device_installation_verified=False,tunnel_hardware_recording_verified=False,
        tunnel_specific_signal_identified=False,phone_transport_library_changed=False,
        gear_and_yaw_model_unchanged=True,public_release_attachments='IMG and checksum only')
    release=Path('releases/id6-v5-r48');release.mkdir(exist_ok=True)
    for p in (release/'verification.json',build/'verification.json'):
        p.write_text(json.dumps(metadata,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    for src,dest in ((build/'manifest.json',release/'manifest.json'),(report,release/'regression-junit.xml'),
                     (report,build/'regression-junit.xml'),(build/'settings-simulation/simulation.json',release/'settings-simulation.json')):
        shutil.copyfile(src,dest)
    shutil.copyfile(build/'time-language-junit.xml',release/'time-language-junit.xml')
    print(json.dumps({k:metadata[k] for k in ('image','img_bytes','img_sha256','spare_bytes','related_regression_tests_passed','changed_contents_from_r47')},indent=2))

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('build',type=Path);p.add_argument('--pytest-report',type=Path,required=True)
    a=p.parse_args();package(a.build,a.pytest_report)
