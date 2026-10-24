"""Finalize the permission-only IMG; no proprietary tree ZIP/device-log upload."""
import argparse
import json
import shutil
from pathlib import Path
from tools.build_id6_r44 import sha
from tools.package_id6_r41 import test_totals
from tools.verify_release_tree import verify
from tools.verify_image_permissions import verify as verify_modes


def package(build, report):
    build = Path(build).resolve()
    m = json.loads((build/'manifest.json').read_text(encoding='utf8'))
    assert m['revision'] == 'r44-executable-permissions'
    for key in ('content_identical_to_r43', 'linux_kernel_mount_and_full_tree_diff',
                'linux_mounted_all_inode_permissions_checked', 'linux_safe_execution_permission_fixture_passed',
                'final_extraction_all_hashes_verified'):
        if m.get(key) is not True:raise ValueError(key)
    for p, digest in m['sources_sha256'].items():
        if sha(p) != digest:raise ValueError('Changed source: '+p)
    image = build/'UI-ID6-r44.img'
    assert sha(image) == m['img_sha256'] and image.stat().st_size <= m['max_wrapped_bytes']
    assert verify_modes(image, expected_files=m['tree_sha256']) == m['permission_audit']
    verify(build/'pack-tree', build/'manifest.json')
    verify(build/'final-extracted', build/'manifest.json')
    count = test_totals(report)
    if count < 1507:raise ValueError('Incomplete regression')
    metadata = {k:v for k,v in m.items() if k not in ('tree_sha256','wrapped')}
    metadata.update(build_directory=build.as_posix(), image=image.name,
                    related_regression_tests_passed=count, related_regression_tests_skipped=0,
                    settings_jog_navigation_fixed=False)
    release=Path('releases/id6-v5-r44');release.mkdir(exist_ok=True)
    for p in (release/'verification.json',build/'verification.json'):
        p.write_text(json.dumps(metadata,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    for name in ('manifest.json',):shutil.copyfile(build/name,release/name)
    shutil.copyfile(report,release/'regression-junit.xml')
    shutil.copyfile(report,build/'regression-junit.xml')
    print(json.dumps(metadata,ensure_ascii=False,indent=2))


if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('build',type=Path);p.add_argument('--pytest-report',required=True,type=Path)
    a=p.parse_args();package(a.build,a.pytest_report)
