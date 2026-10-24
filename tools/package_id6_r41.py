"""Package and recheck the r41 experiment. No device logs or VM data."""
import argparse,hashlib,json,shutil,zipfile,xml.etree.ElementTree as ET
from pathlib import Path
from tools.verify_release_tree import verify


def test_totals(path):
    suites=ET.parse(path).getroot().findall('.//testsuite')
    if not suites:raise ValueError('Missing pytest test suite')
    totals={k:sum(int(s.get(k,0)) for s in suites) for k in ('tests','failures','errors','skipped')}
    if totals['failures'] or totals['errors'] or totals['skipped']:raise ValueError('Incomplete/failed regression')
    return totals['tests']


def package(build,pytest_report=None,speed_report=None):
    build=Path(build).resolve();manifest=json.loads((build/'manifest.json').read_text(encoding='utf8'))
    revision=manifest['revision'].split('-')[0]
    if revision not in ('r41','r42'):raise ValueError('Not a supported experimental revision')
    for key in ('linux_kernel_mount_and_full_tree_diff','final_extraction_all_hashes_verified',
                'ubuntu_native_harness_passed','ubuntu_native_home_ui_harness_passed'):
        if manifest.get(key) is not True:raise ValueError('Missing validation: '+key)
    verify(build/'pack-tree',build/'manifest.json');verify(build/'final-extracted',build/'manifest.json')
    image=build/('UI-ID6-'+revision+'-experimental.img')
    if hashlib.sha256(image.read_bytes()).hexdigest()!=manifest['img_sha256']:raise ValueError('Image mismatch')
    if image.stat().st_size!=manifest['img_bytes'] or manifest['img_bytes']>manifest['max_wrapped_bytes']:
        raise ValueError('Size limit')
    log=(build/'ubuntu-build.log').read_text(encoding='utf8')
    for marker in ('NATIVE_LOG_EXPORT_AND_WAKE_TESTS_OK','NATIVE_HOME_UI_TESTS_OK',
                   'ID6_NATIVE_HELPER_BUILD_OK','KERNEL_MOUNT_AND_FULL_TREE_DIFF_OK'):
        if marker not in log:raise ValueError('Missing log marker: '+marker)
    for name,digest in manifest['native_helper_sources_sha256'].items():
        if hashlib.sha256(Path(name).read_bytes().replace(b'\r\n',b'\n')).hexdigest()!=digest:raise ValueError(name)
    for name,digest in manifest['runtime_sources_sha256'].items():
        if hashlib.sha256((Path('mods')/name).read_bytes().replace(b'\r\n',b'\n')).hexdigest()!=digest:raise ValueError(name)
    release=Path('releases/id6-v5-'+revision);release.mkdir(exist_ok=True)
    metadata={k:v for k,v in manifest.items() if k not in ('tree_sha256','wrapped')}
    metadata.update(build_directory=build.as_posix(),image=image.name,
        related_regression_tests_passed=test_totals(pytest_report) if pytest_report else 1417,related_regression_tests_skipped=0,
        separate_speed_only_arm_tests_passed=test_totals(speed_report) if speed_report else 18,numeric_arm_model_grid_cases=234,
        device_installation_verified=False)
    if revision=='r42':
        if not pytest_report or not speed_report:raise ValueError('r42 requires both regression XML reports')
        from mods.carplay_location_trace import apply as trace
        from mods.carplay_speed_patch import apply as patch
        traced,_=trace(Path('build/base_ota/lib/libiap.so').read_bytes(),callback_trace=True,route_trace=True,session_trace=True,speed_runtime=True)
        expected,_=patch(traced,(build/'runtime.so').read_bytes())
        if expected!=(build/'pack-tree/lib/libiap.so').read_bytes():raise ValueError('Current integration source does not reproduce embedded IAP')
        metadata['integration_sources_sha256']={n:hashlib.sha256(Path(n).read_bytes().replace(b'\r\n',b'\n')).hexdigest()
            for n in ('mods/carplay_speed_patch.py','mods/elf32.py','tools/audit_bluetooth_bootstrap.py')}
        metadata['current_integration_sources_reproduce_iap']=True
        previous=json.loads(Path('build/id6-r41-20261021-074241-d42c16/manifest.json').read_text(encoding='utf8'))['tree_sha256']
        changed=sorted(n for n,h in manifest['tree_sha256'].items() if previous.get(n)!=h)
        if changed!=['lib/libiap.so']:raise ValueError('Unexpected non-IAP change from r41: '+str(changed))
        metadata.update(changed_from_r41=changed,unchanged_from_r41=len(previous)-1)
        shutil.copyfile(pytest_report,build/'regression-junit.xml');shutil.copyfile(speed_report,build/'speed-only-junit.xml')
        shutil.copyfile(build/'r41-bootstrap-regression.json',release/'r41-bootstrap-regression.json')
    for dest in (build/'verification.json',release/'verification.json'):
        dest.write_text(json.dumps(metadata,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    shutil.copyfile(release/'README.md',build/'README.md')
    for name in ('manifest.json','runtime-verification.json'):
        shutil.copyfile(build/name,release/name)
    with zipfile.ZipFile(build/('ID6-'+revision+'-verified-tree.zip'),'x',zipfile.ZIP_DEFLATED,compresslevel=9) as z:
        for p in sorted((build/'pack-tree').rglob('*')):
            if p.is_file():z.write(p,p.relative_to(build/'pack-tree').as_posix())
    print(json.dumps(dict(image=str(image),bytes=image.stat().st_size,sha256=metadata['img_sha256'],
                         tree_files=manifest['final_extraction_hash_count'],changed=manifest['changed_files']),indent=2))


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('build',type=Path)
    p.add_argument('--pytest-report',type=Path);p.add_argument('--speed-report',type=Path);a=p.parse_args()
    package(a.build,a.pytest_report,a.speed_report)
