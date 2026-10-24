"""Original settings branches to new focus adapter; no actual destructive actions."""
import shutil
from pathlib import Path
import pytest
from unicorn import arm_const as r
from emu.arm_so import SoCore,BASE,SCRATCH,STACK_BASE,STACK_SIZE
from mods.elf32 import Elf
from mods.id6_settings_jog import patch,apply_ui,BUTTONS
from zkfw import ftu
from mods.id6_theme import walk


@pytest.fixture(scope='module')
def binary():
    old=Path('build/base_ota/lib/libzkgui.so').read_bytes()
    data=Path('build/id6-r43-20261024-144013-fdef34/pack-tree/lib/libzkgui.so').read_bytes()
    return patch(data,old,0x6c7be4)


@pytest.mark.parametrize('action',range(80,85))
@pytest.mark.parametrize('handled',[False,True])
def test_adapter_preserves_state_and_replays_or_handles_verified_branch(binary,action,handled):
    data,labels=binary;e=Elf(data);c=SoCore(data);g=labels['global_base'];seen=[];clicks=[]
    c.uc.reg_write(r.UC_ARM_REG_CP_REG,(15,0,0,1,0,0,2,0xf00000));c.uc.reg_write(r.UC_ARM_REG_FPEXC,0x40000000)
    c.uc.reg_write(r.UC_ARM_REG_CPSR,0xa0000010);c.uc.reg_write(r.UC_ARM_REG_FPSCR,0x1000000)
    c.write_u32(g+0x460,SCRATCH+100);c.write_u32(g+0x388,10)
    def native(tag,args,unused):
        seen.append((tag,c.read_u32(args-BASE),c.read_u32(args-BASE+4)))
        return (800022 if tag==83 else 1) if handled else 0
    c.stub(0x6c7be4,'native',fn=native)
    c.stub(e.plt_stub('_ZN7BaseApp15findControlByIDEi'),'find',ret=SCRATCH+200)
    c.stub(e.sym('_ZN16settingsActivity7onClickEP6ZKBase'),'click',fn=lambda a,b,_:clicks.append((a,b)) or 1)
    at,_,_=next(s for s in labels['sites'] if s[1]==action)
    c.exit_at(0x26b290 if handled else at+4,'exit')
    c.call(at,r0=13,r1=17,r2=19,max_insns=20000)
    assert seen==[(action,SCRATCH+100,BASE+g+0x388)]
    assert clicks==([(SCRATCH+100,SCRATCH+200)] if handled and action==83 else [])
    assert c.uc.reg_read(r.UC_ARM_REG_R0)==13 and c.uc.reg_read(r.UC_ARM_REG_R1)==17
    assert c.uc.reg_read(r.UC_ARM_REG_SP)==STACK_BASE+STACK_SIZE-0x100
    assert c.uc.reg_read(r.UC_ARM_REG_CPSR)&0xf0000000==0xa0000000
    assert c.uc.reg_read(r.UC_ARM_REG_FPSCR)==0x1000000
    if handled and action in (80,84):assert c.read_bytes(g+0x385,1)==bytes([action==80])


@pytest.mark.parametrize('button',[20041,20005,20086,800020,800021,800022])
def test_press_uses_existing_activity_callback_with_selected_control(binary,button):
    data,labels=binary;e=Elf(data);c=SoCore(data);g=labels['global_base'];finds=[];clicks=[]
    c.uc.reg_write(r.UC_ARM_REG_CP_REG,(15,0,0,1,0,0,2,0xf00000));c.uc.reg_write(r.UC_ARM_REG_FPEXC,0x40000000)
    c.write_u32(g+0x460,SCRATCH+100)
    c.stub(0x6c7be4,'native',ret=button)
    c.stub(e.plt_stub('_ZN7BaseApp15findControlByIDEi'),'find',fn=lambda a,b,_:finds.append((a,b)) or SCRATCH+200)
    c.stub(e.sym('_ZN16settingsActivity7onClickEP6ZKBase'),'click',fn=lambda a,b,_:clicks.append((a,b)) or 1)
    c.exit_at(0x26b290,'exit');c.call(0x26c5e8,max_insns=20000)
    assert finds==[(SCRATCH+100,button)] and clicks==[(SCRATCH+100,SCRATCH+200)]


@pytest.mark.parametrize('name,id', [('touch',80001),('touch',80002),('resume',0)])
def test_left_list_touch_and_resume_clear_right_mode_without_consuming_original_callback(binary,name,id):
    data,labels=binary;e=Elf(data);c=SoCore(data);g=labels['global_base'];seen=[]
    c.uc.reg_write(r.UC_ARM_REG_CP_REG,(15,0,0,1,0,0,2,0xf00000));c.uc.reg_write(r.UC_ARM_REG_FPEXC,0x40000000)
    c.write_u32(g+0x460,SCRATCH+100);c.uc.mem_write(BASE+g+0x385,b'\1')
    c.stub(e.plt_stub('_ZNK6ZKBase5getIDEv'),'getid',ret=id)
    c.stub(0x6c7be4,'native',fn=lambda tag,a,_:seen.append(tag) or 1)
    at,_=next(v for v in labels['callbacks'] if v[1]==name)
    c.exit_at(at+4,'original');c.call(at,r0=11,r1=13,r2=17,r3=19,max_insns=20000)
    expect=name=='resume' or id==80001
    assert seen==([84] if expect else [])
    assert c.read_bytes(g+0x385,1)==bytes([not expect])
    assert c.uc.reg_read(r.UC_ARM_REG_R0)==11 and c.uc.reg_read(r.UC_ARM_REG_R1)==13


def test_all_six_layouts_get_same_parent_noninteractive_frame_and_keep_buttons(tmp_path):
    tree=tmp_path/'tree';(tree/'ui').mkdir(parents=True)
    source=Path('build/id6-r43-20261024-144013-fdef34/pack-tree/ui')
    before={}
    for p in source.glob('settings*.ftu'):
        shutil.copyfile(p,tree/'ui'/p.name);before[p.name]=ftu.decode(p).data
    report=apply_ui(tree);assert len(report['layouts'])==6
    for p in (tree/'ui').glob('settings*.ftu'):
        data=ftu.decode(p).data
        parent=next(n for n in walk(data) if 'button__800054' in n)
        frame=parent.pop('button__800054')
        assert frame['id']==800054 and not frame['visible'] and not frame['touchable']
        assert {v.get('id') for v in parent.values() if isinstance(v,dict)}.issuperset(BUTTONS)
        assert data==before[p.name]
