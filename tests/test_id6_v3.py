import copy
import shutil
from pathlib import Path
import pytest
from unicorn.arm_const import UC_ARM_REG_R6
from emu.arm_so import SoCore, SCRATCH
from mods.elf32 import Elf
from mods.build_ota_tree import OTA_TREE
from mods import patch_screenoff as ps
from mods.diagnostics_v3 import commands
from mods.id6_details import apply
from mods.id6_approved import theme, semantic
from mods.id6_theme import walk
from zkfw import ftu
from test_screenoff_patch import make_rig, touch, timer, names


@pytest.fixture(scope='module')
def patched():
    return ps.build((OTA_TREE/'lib/libzkgui.so').read_bytes(),diag=True,menu=True,diagnostic_commands=commands())


@pytest.mark.parametrize('xy,inside', [((0,0),True),((159,99),True),((80,50),True),((160,50),False),((50,100),False),((-1,20),False)])
def test_actual_v3_region(patched,xy,inside):
    core=make_rig(patched,Elf(patched.data));touch(core,1,*xy)
    assert ('registerTimer' in names(core))==inside
    if inside:
        timer(core,ps.TIMER_ID);assert 'backlightOff' in names(core)
        touch(core,1,1700,650);assert 'backlightOn' in names(core)


def test_embedded_commands_and_pointer(patched):
    e=Elf(patched.data)
    for c in commands().values():assert c.encode()+b'\0' in patched.data
    assert b'while read -r dev encoded fs opts rest; do' in patched.data
    assert b'run.sh' not in patched.data[len((OTA_TREE/'lib/libzkgui.so').read_bytes()):]
    # The original log-thread load now targets START in the mapped new segment.
    ldr,add=0x1f1cc8,0x1f1cd0
    address=(add+8+e.u32(ldr+8+(e.u32(ldr)&0xfff)))&0xffffffff
    core=SoCore(patched.data)
    assert core.read_bytes(address,len(commands()['START']))==commands()['START'].encode()


@pytest.mark.parametrize('status',[0,1,2,255])
def test_ota_refusal_is_not_version_gate_or_bypassed(patched,status):
    assert patched.data[0x26b658:0x26b660]==bytes.fromhex('0c90d6e5000059e3')
    core=SoCore(patched.data);data=bytearray(16);data[11]=4;data[12]=status
    core.uc.reg_write(UC_ARM_REG_R6,core.write_scratch(data))
    core.exit_at(0x26b664,'accept');core.exit_at(0x26b290,'refuse')
    core.call(0x26b644)
    assert core.passthrough[0]==('accept' if status==0 else 'refuse')


def test_real_ota_hex_serializer_is_understood():
    from mods.canbus_diagnostics import rx_bytes,analyze_rx
    from emu.frames import encode
    e=(OTA_TREE/'lib/libzkgui.so').read_bytes();core=SoCore(e)
    raw=encode(0xDE,b'\x10\x04\x02')+encode(0x8D,b'\x01')
    core.write_scratch(raw);core.call(0x118108,r0=SCRATCH,r1=len(raw),r2=SCRATCH+0x400)
    text=bytes(core.uc.mem_read(SCRATCH+0x400,len(raw)*3)).decode()
    result=analyze_rx(rx_bytes('09-23 D/zkgui(123): '+text+'\n'))
    assert result['can_events'][0]['status']==2
    assert result['daynight_events'][0]['value']==1


def test_detail_functionality_and_focus_alignment(tmp_path):
    shutil.copytree(OTA_TREE/'ui',tmp_path/'ui');theme(tmp_path)
    before={n:ftu.decode(tmp_path/'ui'/f'{n}.ftu').data for n in ('main','btsetting','music','btMusic')}
    apply(tmp_path)
    for name in before:
        after=ftu.decode(tmp_path/'ui'/f'{name}.ftu').data
        assert semantic(before[name])==semantic(after)
        nodes={n['caption']:n for n in walk(after) if n.get('caption')}
        pairs={'music':[('PrevButton','SetMusicPrevRadioButton'),('ButtonPlay','SetMusicPlayRadioButtonRadioButton')],
               'btsetting':[('enableButton','SetBtSwitchRadioButton'),('DialRadioButton','SetBtDialRadioButton')],
               'btMusic':[('prevButton','BtMusicPrevRadioButton'),('pauseButton','BtMusicPauseRadioButton')]}
        for a,b in pairs.get(name,[]):assert nodes[a]['position']==nodes[b]['position']
