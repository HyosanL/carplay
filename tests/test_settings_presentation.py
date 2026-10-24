import copy,shutil
from pathlib import Path
from PIL import Image
from zkfw import ftu
from mods.id6_settings_presentation import apply,index,TARGETS


def test_every_settings_focus_state_is_transparent_aligned_and_semantics_preserved(tmp_path):
    src=Path('build/id6-r46-20261024-204516-c1d858/pack-tree/ui');ui=tmp_path/'ui';ui.mkdir()
    before={}
    for p in src.glob('settings*.ftu'):
        shutil.copyfile(p,ui/p.name);before[p.name]=ftu.decode(p).data
    report=apply(tmp_path);assert report['states']==204 and report['layouts']==6
    for path in ui.glob('settings*.ftu'):
        data=ftu.decode(path).data;nodes,abspos,groups=index(data)
        restored=copy.deepcopy(data);old,_,_=index(before[path.name]);rn,_,_=index(restored)
        for ident,targets in TARGETS.items():
            n=nodes[ident];im=Image.open(ui/n['picTab']['pic2']).convert('RGBA');w,h=im.size
            assert (w,h)==(n['position']['width'],n['position']['height'])
            assert im.crop((4,4,w-4,h-4)).getextrema()[3]==(0,0)
            assert n.get('checked')==old[ident].get('checked')
            gx,gy,gw,gh=abspos[groups[ident]];x,y,w,h=abspos[ident]
            if path.name!='settings.ftu':assert n['position']==old[ident]['position']
            else:assert gx<=x<x+w<=gx+gw and gy<=y<y+h<=gy+gh
            for target in targets if path.name=='settings.ftu' else []:
                tx,ty,tw,th=abspos[target]
                # Some legacy small-resolution controls already overflow their
                # parent. Decorate only their visible intersection; do not move
                # their touch regions as part of a focus-only repair.
                assert x<=max(gx,tx)<min(gx+gw,tx+tw)<=x+w,(path.name,ident,target)
                assert y<=max(gy,ty)<min(gy+gh,ty+th)<=y+h,(path.name,ident,target)
                if path.name=='settings.ftu':assert gx<=tx and gy<=ty and tx+tw<=gx+gw and ty+th<=gy+gh
                if path.name=='settings.ftu' and len(targets)==1:
                    assert y<ty and ty+th<y+h  # survives opaque controls drawn later
            rn[ident]['position']=copy.deepcopy(old[ident]['position']);rn[ident]['picTab']=copy.deepcopy(old[ident]['picTab'])
        assert restored==before[path.name]
    assert len(report['assets'])<100


def test_borders_do_not_obscure_text_even_when_drawn_above_controls():
    from mods.id6_settings_presentation import border
    for w,h in [(1230,61),(134,75),(1258,300),(135,239)]:
        for editing in (False,True):
            bg=Image.new('RGBA',(w,h),(60,80,90,255));im=bg.copy();im.alpha_composite(border((w,h),editing))
            assert im.crop((4,4,w-4,h-4)).tobytes()==bg.crop((4,4,w-4,h-4)).tobytes()
