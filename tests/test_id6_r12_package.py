import hashlib
import json
import struct
from pathlib import Path
from types import SimpleNamespace
import pytest
from mods.elf32 import Elf
from mods.diagnostics_v5 import commands
from mods.patch_screenoff import build
from test_screenoff_patch import run_2582,make_rig,sys_cmds
from tools.verify_id6_tree import verify


def test_hash_gate_rejects_changed_payload(tmp_path):
    tree=tmp_path/'tree';tree.mkdir();(tree/'a').write_bytes(b'good')
    manifest=tmp_path/'manifest.json'
    manifest.write_text(json.dumps({'tree_sha256':{'a':hashlib.sha256(b'good').hexdigest()}}))
    verify(tree,manifest)
    (tree/'a').write_bytes(b'bad')
    with pytest.raises(ValueError):verify(tree,manifest)


def test_final_candidate_factory_codes_point_to_v5_commands():
    source=Path('build/base_ota/lib/libzkgui.so').read_bytes()
    original=Elf(source)
    patched=build(source,diag=True,menu=True,diagnostic_commands=commands(),screen_v5=True)
    final=Path('build/id6-v5-r14-final-tree/lib/libzkgui.so').read_bytes()
    candidate=SimpleNamespace(data=final,addr=patched.addr)
    start=original.pc_refs(original.find_all(b'logcat -v time > /tmp/t113.log\0')[0])[0][0]
    # Native start callback also sets its enabled byte before tail-calling system.
    core=make_rig(candidate,Elf(final))
    state=core.write_scratch(bytes(128));slot=core.write_scratch(struct.pack('<I',state))
    core.call(start,r1=1,r2=0,r3=slot)
    assert sys_cmds(core)==[commands()['START']]
    for site in patched.addr.sites_2582:
        assert run_2582(candidate,Elf(final),site)==[commands()['CMD']]
