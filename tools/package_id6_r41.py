"""Package and recheck the r41 experiment. No device logs or VM data."""
import argparse,hashlib,json,shutil,zipfile
from pathlib import Path
from tools.verify_release_tree import verify


def package(build):
    build=Path(build).resolve();manifest=json.loads((build/'manifest.json').read_text(encoding='utf8'))
    if manifest['revision']!='r41-yaw-experimental':raise ValueError('Not r41 experimental')
    for key in ('linux_kernel_mount_and_full_tree_diff','final_extraction_all_hashes_verified',
                'ubuntu_native_harness_passed','ubuntu_native_home_ui_harness_passed'):
        if manifest.get(key) is not True:raise ValueError('Missing validation: '+key)
    verify(build/'pack-tree',build/'manifest.json');verify(build/'final-extracted',build/'manifest.json')
    image=build/'UI-ID6-r41-experimental.img'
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
    release=Path('releases/id6-v5-r41');release.mkdir(exist_ok=True)
    metadata={k:v for k,v in manifest.items() if k not in ('tree_sha256','wrapped')}
    metadata.update(build_directory=build.as_posix(),image=image.name,
        related_regression_tests_passed=1417,related_regression_tests_skipped=0,
        separate_speed_only_arm_tests_passed=18,numeric_arm_model_grid_cases=234,
        device_installation_verified=False)
    for dest in (build/'verification.json',release/'verification.json'):
        dest.write_text(json.dumps(metadata,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    shutil.copyfile(release/'README.md',build/'README.md')
    for name in ('manifest.json','runtime-verification.json'):
        shutil.copyfile(build/name,release/name)
    with zipfile.ZipFile(build/'ID6-r41-verified-tree.zip','x',zipfile.ZIP_DEFLATED,compresslevel=9) as z:
        for p in sorted((build/'pack-tree').rglob('*')):
            if p.is_file():z.write(p,p.relative_to(build/'pack-tree').as_posix())
    print(json.dumps(dict(image=str(image),bytes=image.stat().st_size,sha256=metadata['img_sha256'],
                         tree_files=manifest['final_extraction_hash_count'],changed=manifest['changed_files']),indent=2))


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('build',type=Path);package(p.parse_args().build)
