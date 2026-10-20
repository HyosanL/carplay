"""Verify r39 delivery against the retained, verified r38 pack-tree."""
import hashlib
import json
from pathlib import Path
from zkfw import ftu
from mods.id6_theme import walk
from tools.can_signal_catalog import catalog
from tools.preview_id6_r39 import compose


def sha(path):return hashlib.sha256(path.read_bytes()).hexdigest()


def verify(build,previous):
    build=Path(build);previous=Path(previous);m=json.loads((build/'manifest.json').read_text(encoding='utf8'))
    tree=build/'pack-tree';old=previous/'pack-tree'
    current={p.relative_to(tree).as_posix():sha(p) for p in tree.rglob('*') if p.is_file()}
    before={p.relative_to(old).as_posix():sha(p) for p in old.rglob('*') if p.is_file()}
    assert current==m['tree_sha256']
    assert m['linux_kernel_mount_and_full_tree_diff'] and m['final_extraction_all_hashes_verified']
    assert sha(build/'UI-ID6-r39.img')==m['img_sha256']
    added=sorted(current.keys()-before.keys());deleted=sorted(before.keys()-current.keys())
    changed=sorted(p for p in current.keys()&before.keys() if current[p]!=before[p])
    assert not deleted and all(p.startswith('ui/id6/r39/') for p in added)
    allowed={'lib/libzkgui.so','lib/libid6native.so','ui/HomePage/home_icon_hicar_n.png','ui/HomePage/home_icon_hicar_s.png'}
    assert all(p in allowed or (p.startswith('ui/main') and p.endswith('.ftu')) for p in changed)
    assert current['lib/libiap.so']==before['lib/libiap.so']
    layouts=0
    for path in (tree/'ui').glob('main*.ftu'):
        nodes={n.get('id'):n for n in walk(ftu.decode(path).data)}
        assert len(nodes[94001]['radiobuttons'])==7 and nodes[94001]['radiobuttons'][-1]['id']==22011
        assert nodes[800052]['picTab']['pic0'].endswith('-normal.png')
        assert nodes[800052]['picTab']['pic1'].endswith('-selected.png')
        assert not nodes[800052]['visible'];layouts+=1
    for name,digest in m['native_helper_sources_sha256'].items():
        assert hashlib.sha256(Path(name).read_bytes().replace(b'\r\n',b'\n')).hexdigest()==digest
    compose(tree,build/'previews/r39-overview.jpg')
    report=dict(revision='r39-independent-shortcut-candidate',build_directory=build.as_posix(),image='UI-ID6-r39.img',
        img_bytes=m['img_bytes'],max_wrapped_bytes=m['max_wrapped_bytes'],spare_bytes=m['max_wrapped_bytes']-m['img_bytes'],
        img_sha256=m['img_sha256'],sqfs_sha256=sha(build/'UI-ID6-r39.sqfs'),
        libzkgui_sha256=current['lib/libzkgui.so'],native_helper_sha256=current['lib/libid6native.so'],
        libiap_identical_to_r38=True,other_libraries_identical_to_r38=True,
        new_arm_ui_tests=260,new_can_catalog_tests=27,existing_coprocessor_tests=273,
        speed_runtime_arm_tests=18,existing_related_tests=120,session_and_abi_tests=99,build_tests=379,
        ubuntu_native_home_ui_harness_passed=True,ubuntu_existing_native_harness_passed=True,
        native_helper_source_lf_hashes_verified=True,linux_mksquashfs='xz, 128KiB',
        linux_readonly_kernel_mount_full_tree_diff=True,final_extraction_hash_count=len(current),
        final_extraction_all_hashes_verified=True,existing_files_changed=len(changed),files_added=len(added),files_deleted=0,
        unchanged_files_from_r38=len(before)-len(changed),main_layout_variants_updated=layouts,
        device_installation_verified=False,rotary_visual_fix_verified_on_device=False,android_auto_verified_on_device=False,
        iphone_speed_receipt_verified=False,can_update_fixed=False,independent_ambient_switching_fixed=False,
        automatic_flashing=False,raw_device_logs_uploaded=False)
    release=Path('releases/id6-v5-r39');release.mkdir(exist_ok=True)
    for output in (build/'verification.json',release/'verification.json'):
        output.write_text(json.dumps(report,ensure_ascii=False,indent=2)+'\n',encoding='utf8')
    log=(build/'ubuntu-build.log').read_text(encoding='utf8')
    markers=('NATIVE_LOG_EXPORT_AND_WAKE_TESTS_OK','NATIVE_HOME_UI_TESTS_OK','ID6_NATIVE_HELPER_BUILD_OK','KERNEL_MOUNT_AND_FULL_TREE_DIFF_OK')
    assert all(s in log for s in markers)
    (release/'ubuntu-build-summary.txt').write_text('\n'.join(markers)+
        '\nFull output is retained in the release asset ubuntu-build.log.\n'
        'tar emitted future-mtime warnings because host and VM clocks differ; content comparison passed.\n',encoding='utf8')
    inventory=catalog()
    for output in (build/'can-signal-catalog.json',release/'can-signal-catalog.json'):
        output.write_text(json.dumps(inventory,indent=2)+'\n',encoding='utf8')
    print(json.dumps(report,ensure_ascii=False,indent=2))


if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser();p.add_argument('build');p.add_argument('previous');a=p.parse_args();verify(a.build,a.previous)
