"""Final-image permission gate: reproduce the missed BT startup blocker."""
from copy import deepcopy
from pathlib import Path
import pytest
from tools.verify_image_permissions import inspect_image, validate, verify

GOOD = 'build/id6-r31-20261009-161838-1c26f7/UI-ID6-r31.img'
ALSO_GOOD = 'build/id6-r36-20261010-152330-dfbdfe/UI-ID6-r36.img'
BAD = 'build/id6-r43-20261024-144013-fdef34/UI-ID6-r43-bt-test.img'
ALSO_BAD = 'build/id6-r41-20261021-074241-d42c16/UI-ID6-r41-experimental.img'


@pytest.fixture(scope='module')
def records():
    return inspect_image(GOOD)['entries']


@pytest.mark.parametrize('image', [GOOD, ALSO_GOOD])
def test_known_working_images_have_executable_daemons(image):
    result = verify(image)
    assert result['required_daemons_executable'] and result['mode'] == '0770'


@pytest.mark.parametrize('image', [BAD, ALSO_BAD])
def test_released_non_executable_images_are_rejected(image):
    records = inspect_image(image)['entries']
    assert records['bin/blink']['mode'] == records['bin/lylinkapp']['mode'] == '0664'
    with pytest.raises(ValueError, match='permissions'):
        validate(records)


@pytest.mark.parametrize('path', ['/', 'bin', 'bin/blink', 'bin/lylinkapp', 'lib/libiap.so'])
@pytest.mark.parametrize('field,value', [('mode', '0664'), ('mode', '4770'), ('uid', 1000), ('gid', 1000)])
def test_permission_and_ownership_regression_cannot_pass(records, path, field, value):
    changed = deepcopy(records); changed[path][field] = value
    with pytest.raises(ValueError, match='permissions'):
        validate(changed)


@pytest.mark.parametrize('name', ['/', 'bin/blink', 'bin/lylinkapp'])
def test_missing_root_or_daemon_is_rejected(records, name):
    changed = deepcopy(records); del changed[name]
    with pytest.raises(ValueError, match='Missing'):
        validate(changed)


def test_expected_file_set_is_checked(records):
    with pytest.raises(ValueError, match='file set'):
        validate(records, expected_files={'bin/blink'})


def test_inode_cache_never_reuses_tables_for_another_payload(monkeypatch):
    from types import SimpleNamespace
    from zkfw import squashfs_read as sr
    sb=SimpleNamespace(inode_table=1,dir_table=2,frag_table=3,export_table=4)
    monkeypatch.setattr(sr,'id',lambda p:7,raising=False)
    monkeypatch.setattr(sr,'_TABLE_CACHE',{})
    monkeypatch.setattr(sr,'_load_tables_uncached',lambda p,s:(p,))
    a,b=bytes([1]),bytes([2])
    assert sr._load_tables(a,sb)==(a,)
    assert sr._load_tables(b,sb)==(b,)
