import copy,shutil
from pathlib import Path
import pytest
from unicorn import arm_const as r
from emu.arm_so import SoCore,SCRATCH,STACK_BASE,STACK_SIZE
from mods.elf32 import Elf
from mods.id6_tunnel import patch,apply_ui,BUTTON,TIMER
from mods.id6_theme import walk
from zkfw import ftu

@pytest.mark.parametrize('button',[BUTTON,800021,800022,20005])
def test_tunnel_click_is_separate_from_regular_log_buttons(button):
    src=Path('build/id6-r47-20261024-220020-832901/pack-tree/lib/libzkgui.so').read_bytes()
    old=Path('build/base_ota/lib/libzkgui.so').read_bytes();data,l=patch(src,old,0x6c7be4);e=Elf(data);c=SoCore(data);seen=[]
    at=e.sym('_ZN16settingsActivity7onClickEP6ZKBase')
    c.stub(e.plt_stub('_ZNK6ZKBase5getIDEv'),'id',ret=button)
    c.stub(0x6c7be4,'native',fn=lambda a,b,d:seen.append((a,b)) or 1)
    # Original entry had a branch to the existing device-feature handler.
    word=Elf(src).u32(at);v=word&0xffffff;v=v-(1<<24) if v&(1<<23) else v
    if button!=BUTTON:c.exit_at(at+8+v*4,'previous')
    c.call(at,r0=SCRATCH+100,r1=SCRATCH+200,r2=19,r3=23,max_insns=4000)
    assert seen==([(88,SCRATCH+100)] if button==BUTTON else [])
    assert c.uc.reg_read(r.UC_ARM_REG_R2)==19 and c.uc.reg_read(r.UC_ARM_REG_SP)==STACK_BASE+STACK_SIZE-0x100

def test_tunnel_button_preserves_other_controls_and_fits_primary_grid(tmp_path):
    tree=tmp_path/'tree';ui=tree/'ui';ui.mkdir(parents=True);before={}
    for p in Path('build/id6-r47-20261024-220020-832901/pack-tree/ui').glob('settings*.ftu'):
        shutil.copyfile(p,ui/p.name);before[p.name]=ftu.decode(p).data
    report=apply_ui(tree);assert report['system_jog_items']==12
    for p in ui.glob('settings*.ftu'):
        data=ftu.decode(p).data;n={x.get('id'):x for x in walk(data)}
        parent=next(x for x in walk(data) if 'button__800023' in x);button=parent.pop('button__800023')
        assert button['id']==BUTTON and button['text']=='터널 진입 시작'
        assert button['position']['top']==n[800022]['position']['top']
        if p.name=='settings.ftu':
            a=button['position'];b=n[800022]['position'];assert a['left']>=b['left']+b['width']
            assert a['left']+a['width']<=parent['position']['width']
        old={x.get('id'):x for x in walk(before[p.name])}
        n[800022]['position']['width']=old[800022]['position']['width']
        assert data==before[p.name]

@pytest.mark.parametrize('timer',[TIMER,0,13,999])
def test_only_dedicated_ui_timer_refreshes_tunnel_caption(timer):
    src=Path('build/id6-r47-20261024-220020-832901/pack-tree/lib/libzkgui.so').read_bytes()
    old=Path('build/base_ota/lib/libzkgui.so').read_bytes();data,l=patch(src,old,0x6c7be4);e=Elf(data);c=SoCore(data);seen=[]
    at=e.sym('_ZN16settingsActivity7onTimerEi');word=Elf(src).u32(at);v=word&0xffffff;v=v-(1<<24) if v&(1<<23) else v
    c.stub(0x6c7be4,'native',fn=lambda a,b,d:seen.append((a,b)) or 0)
    if timer!=TIMER:c.exit_at(at+8+v*4,'previous')
    c.call(at,r0=SCRATCH+100,r1=timer,max_insns=2000)
    assert seen==([(89,SCRATCH+100)] if timer==TIMER else [])

def test_resume_registers_refresh_timer_and_pause_unregisters_it():
    src=Path('build/id6-r47-20261024-220020-832901/pack-tree/lib/libzkgui.so').read_bytes()
    old=Path('build/base_ota/lib/libzkgui.so').read_bytes();data,l=patch(src,old,0x6c7be4);e=Elf(data);c=SoCore(data);seen=[]
    resume=e.sym('_ZN16settingsActivity8onResumeEv');word=Elf(src).u32(resume);v=word&0xffffff;v=v-(1<<24) if v&(1<<23) else v
    c.stub(resume+8+v*4,'previous_resume',ret=0);c.stub(0x6c7be4,'native',ret=1)
    c.stub(e.sym('_ZN16settingsActivity17registerUserTimerEii'),'register',fn=lambda a,b,d:seen.append(('register',a,b,d)) or 1)
    c.stub(e.sym('_ZN16settingsActivity19unregisterUserTimerEi'),'unregister',fn=lambda a,b,d:seen.append(('unregister',a,b)) or 1)
    c.call(resume,r0=SCRATCH+100,max_insns=2000)
    pause=e.sym('_ZN16settingsActivity7onPauseEv');c.exit_at(pause+4,'original_pause')
    c.call(pause,r0=SCRATCH+100,max_insns=2000)
    assert seen==[('register',SCRATCH+100,TIMER,250),('unregister',SCRATCH+100,TIMER)]
