"""Execute the actual four patched rotary tables, touch and selector hooks."""
import struct
from pathlib import Path
import pytest
from unicorn import arm_const as arm
from emu.arm_so import SoCore,STACK_BASE,STACK_SIZE
from mods.elf32 import Elf
from mods.menu_anchors import find_anchors,widget_offsets
from mods.id6_grid import TABLES
from mods.id6_r39 import patch,target


@pytest.fixture(scope='module')
def binary():
    from mods.patch_screenoff import build
    from mods.id6_grid import patch_grid
    from mods.native_id6_patch import apply
    from mods.id6_device_features import patch as features
    old=Path('build/base_ota/lib/libzkgui.so').read_bytes()
    screen=build(old,diag=True,menu=True,screen_v5=True,screen_native=True,main_indices=(0,1,2,4,7,6))
    raw=patch_grid(screen.data,old,cols=3,item_count=6)
    raw,labels=apply(raw,old,screen);raw=features(raw,old,screen,labels['dispatch'])
    new,ui=patch(raw,old,labels['dispatch'])
    return new,old,raw,labels['dispatch'],ui


def core(binary,answer):
    data,old,raw,dispatch,ui=binary;e=Elf(data);anc=find_anchors(Elf(old));c=SoCore(data)
    c.uc.reg_write(arm.UC_ARM_REG_CP_REG,(15,0,0,1,0,0,2,0xf00000));c.uc.reg_write(arm.UC_ARM_REG_FPEXC,0x40000000)
    _,_,off=widget_offsets(Elf(old));c.write_u32(anc.G+off,0x60002000)
    c.write_u32(anc.G+0x7c,0x60001000);c.write_u32(anc.G+0x90,0x60003000)
    c.stub(dispatch,'native',fn=lambda a,b,d:42 if a==42 else answer)
    c.stub(e.plt_stub('_ZNK13ZKSlideWindow14getCurrentPageEv'),'page',ret=0)
    c.stub(e.plt_stub('_ZN13ZKSlideWindow14turnToNextPageEb'),'next',ret=0)
    c.stub(e.plt_stub('_ZN13ZKSlideWindow14turnToPrevPageEb'),'prev',ret=0)
    c.stub(e.plt_stub('_ZN12ZKRadioGroup12setCheckedIDEi'),'checked',ret=0)
    c.exit_at(anc.common_exit,'done');return c,anc,e


@pytest.mark.parametrize('direction',range(4))
@pytest.mark.parametrize('desired',range(8))
@pytest.mark.parametrize('answer',range(7))
def test_rotary_routes_separate_shortcut_and_all_original_tiles(binary,direction,desired,answer):
    c,anc,e=core(binary,answer);c.call(TABLES[direction]+4*desired)
    assert c.read_u32(anc.G+anc.menu_field_off)==(1 if answer==6 else answer)
    native=next(v for v in c.calls if v[0]=='native')
    assert native[1:3]==(50+(direction%2)*8+desired,0x60002000)
    checked=[v for v in c.calls if v[0]=='checked']
    assert checked[-1][2]==(22011 if answer==6 else (22001,22002,22003,22004,22009,22010)[answer])
    assert c.uc.reg_read(arm.UC_ARM_REG_SP)==STACK_BASE+STACK_SIZE-0x100


@pytest.mark.parametrize('direction',range(4))
@pytest.mark.parametrize('desired',range(8))
def test_submenu_fallback_preserves_existing_table_target(binary,direction,desired):
    c,anc,e=core(binary,-1);raw=Elf(binary[2]);at=TABLES[direction]+desired*4
    fallback=target(raw.u32(at),at);c.exit_at(fallback,'original_submenu');c.call(at)
    assert c.passthrough[0]=='original_submenu'


@pytest.mark.parametrize('handled',(0,1))
def test_press_uses_shortcut_only_when_separately_selected(binary,handled):
    c,anc,e=core(binary,handled);selector=target(Elf(binary[2]).u32(anc.chain_load),anc.chain_load)
    c.exit_at(selector,'original_selector');c.call(anc.chain_load)
    assert c.passthrough[0]==('done' if handled else 'original_selector')


def test_normal_navigation_branch_unchanged_and_touch_cancels_jog(binary):
    c,anc,e=core(binary,1);raw=Elf(binary[2]);at=next(a for i,a in anc.chain if i==1)
    assert e.u32(at)==raw.u32(at)
    entry=e.sym('_ZN12mainActivity16onSlideItemClickEP13ZKSlideWindowi');c.exit_at(entry+4,'original_touch')
    c.call(entry,r0=0x60002000,r1=0x60003000,r2=1)
    assert c.passthrough[0]=='original_touch'
    assert next(v for v in c.calls if v[0]=='native')[1:3]==(43,0x60002000)


def test_all_vehicle_layouts_keep_one_shortcut_and_seventh_focus():
    from zkfw import ftu
    from mods.id6_theme import walk
    tree=Path('build/id6-r39-ui-review')
    if not tree.exists():pytest.skip('Local UI review tree not generated; builder validates final layouts separately')
    for path in (tree/'ui').glob('main*.ftu'):
        nodes=list(walk(ftu.decode(path).data));short=[n for n in nodes if n.get('id')==800052]
        assert len(short)==1 and short[0]['picTab']['pic0'].endswith('-normal.png')
        radios=next(n for n in nodes if n.get('id')==94001)['radiobuttons']
        assert len(radios)==7 and radios[-1]['id']==22011
        assert radios[-1]['picTab']=={'pic2':'/id6/r39/empty.png'}
