"""Recheck and package the BT power trial; never flash or upload device logs."""
import argparse
import hashlib
import json
import shutil
import zipfile
from pathlib import Path

from tools.package_id6_r41 import test_totals
from tools.verify_release_tree import verify


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest()


def package(build, pytest_report):
    build = Path(build).resolve()
    manifest = json.loads((build / 'manifest.json').read_text(encoding='utf8'))
    if manifest['revision'] != 'r43-bt-power-test':
        raise ValueError('Not an r43 trial')
    for key in ('linux_kernel_mount_and_full_tree_diff', 'final_extraction_all_hashes_verified',
                'native_root_focus_harness', 'native_legacy_ui_harness',
                'native_bt_power_harness', 'native_diagnostics_and_wake_harness',
                'libiap_unchanged', 'flash_image_created'):
        if manifest.get(key) is not True:
            raise ValueError('Missing validation: ' + key)
    for key in ('bluetooth_recovery_verified', 'device_failure_cause_proven',
                'physical_touch_or_jog_verified', 'can_update_fixed',
                'independent_ambient_switching_fixed', 'automatic_flashing'):
        if manifest.get(key) is not False:
            raise ValueError('Incorrect device claim: ' + key)
    for name, digest in manifest['sources_sha256'].items():
        if sha(name) != digest:
            raise ValueError('Source changed after build: ' + name)
    verify(build / 'pack-tree', build / 'manifest.json')
    verify(build / 'final-extracted', build / 'manifest.json')
    image = build / 'UI-ID6-r43-bt-test.img'
    if sha(image) != manifest['img_sha256'] or image.stat().st_size != manifest['img_bytes']:
        raise ValueError('Image mismatch')
    if image.stat().st_size > manifest['max_wrapped_bytes']:
        raise ValueError('Image exceeds partition limit')
    log = (build / 'ubuntu-ui-build.log').read_text(encoding='utf8')
    for marker in ('NATIVE_HOME_UI_TESTS_OK', 'NATIVE_ROOT_FOCUS_TESTS_OK',
                   'NATIVE_BT_POWER_DIAGNOSTICS_OK', 'NATIVE_LOG_EXPORT_AND_WAKE_TESTS_OK',
                   'ID6_NATIVE_HELPER_BUILD_OK', 'KERNEL_MOUNT_AND_FULL_TREE_DIFF_OK'):
        if marker not in log:
            raise ValueError('Missing Ubuntu evidence: ' + marker)
    count = test_totals(pytest_report)
    if count < 1479:
        raise ValueError('Expected complete 1479-test regression or more')
    if len(manifest['settings_focus']['markers']) != 30:
        raise ValueError('Settings focus coverage mismatch')
    if len(manifest['tree_sha256']) != 2153:
        raise ValueError('Pack tree file count mismatch')
    release = Path('releases/id6-v5-r43')
    release.mkdir(exist_ok=True)
    metadata = {k: v for k, v in manifest.items() if k not in ('tree_sha256', 'wrapped')}
    metadata.update(build_directory=build.as_posix(), image=image.name,
                    related_regression_tests_passed=count, related_regression_tests_skipped=0,
                    device_installation_verified=False, github_release_type='prerelease',
                    settings_selected_text_preview_preserved=True)
    for dest in (build / 'verification.json', release / 'verification.json'):
        dest.write_text(json.dumps(metadata, ensure_ascii=False, indent=2) + '\n', encoding='utf8')
    for name in ('manifest.json', 'ubuntu-ui-build.log', 'settings-before-after.jpg', 'focus-overview.jpg'):
        shutil.copyfile(build / name, release / name)
    shutil.copyfile(pytest_report, build / 'regression-junit.xml')
    shutil.copyfile(pytest_report, release / 'regression-junit.xml')
    archive = build / 'ID6-r43-verified-tree.zip'
    if archive.exists():
        raise ValueError('Refuse to overwrite existing verified tree archive')
    with zipfile.ZipFile(archive, 'x', zipfile.ZIP_DEFLATED, compresslevel=9) as z:
        for p in sorted((build / 'pack-tree').rglob('*')):
            if p.is_file():
                z.write(p, p.relative_to(build / 'pack-tree').as_posix())
    print(json.dumps(dict(image=str(image), bytes=image.stat().st_size,
                          sha256=manifest['img_sha256'], spare_bytes=manifest['spare_bytes'],
                          tests=count, changed_files=len(manifest['changed_files']),
                          tree_files=len(manifest['tree_sha256'])), indent=2))
    return metadata


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('build', type=Path)
    parser.add_argument('--pytest-report', required=True, type=Path)
    args = parser.parse_args()
    package(args.build, args.pytest_report)
