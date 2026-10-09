"""Narrow OTA hooks for six-menu profile, model chooser, and screen card."""
import struct
from capstone import Cs,CS_ARCH_ARM,CS_MODE_ARM
from mods.elf32 import Elf
from mods.menu_port import Block,b_word


def patch(data,pristine,screen,dispatch):
    e=Elf(data);old=Elf(pristine);base=e.load_end();b=Block();edits=[];ext={'dispatch':dispatch}
    cs=Cs(CS_ARCH_ARM,CS_MODE_ARM)
    # Hook the actual registered virtual callbacks, not guessed widget offsets.
    callbacks=[]
    for symbol,at,size in old._dynsym:
        if not symbol.startswith('_ZN'):continue
        if 'settings' in symbol and symbol.endswith('7onClickEP6ZKBase'):
            callbacks.append((symbol,'settings'))
        elif symbol=='_ZN12mainActivity7onClickEP6ZKBase':
            callbacks.append((symbol,'main'))
        elif 'bg' in symbol and symbol.endswith('7onClickEP6ZKBase'):
            callbacks.append((symbol,'vehicle'))
        elif 'bg' in symbol and symbol.endswith('16onCheckedChangedEP12ZKRadioGroupi'):
            callbacks.append((symbol,'vehicle_radio'))
    callbacks.sort(key=lambda entry:entry[1]=='main')
    for number,(symbol,category) in enumerate(callbacks):
        kind=category+str(number)
        at=old.sym(symbol);ins=next(cs.disasm(old.data[at:at+4],at))
        assert ins.mnemonic=='push' and e.u32(at)==old.u32(at)
        b.L(kind);b.I('push {r0-r4, lr}');b.I('mov r0, r1' if category!='vehicle_radio' else 'mov r0, r2')
        if category!='vehicle_radio':b.I('bl #@getid')
        b.I('mov r4, r0')
        if category in ('vehicle','vehicle_radio'):
            from mods.id6_vehicle_catalog import MODELS
            for offset in (22100,22200):
                b.I(f'movw r0, #{offset}');b.I('sub r0, r4, r0')
                b.I(f'cmp r0, #{len(MODELS)}');b.I(f'blo #@{kind}_model')
            b.I(f'b #@{kind}_legacy')
            b.L(kind+'_model');b.I('add r0, r0, #100');b.I('ldr r1, [sp]')
            b.I('bl #@dispatch');b.I('str r0, [sp]');b.I('pop {r0-r4, pc}')
            b.L(kind+'_legacy')
        ids=({800020:20,800023:21,800021:1,800022:2} if category=='settings' else
             {800050:30,800051:31} if category=='main' else {22005+i:100+i for i in range(6)})
        if category=='vehicle_radio':ids.update({22040+i:100+i for i in range(6)})
        if category=='vehicle':ids.update({800058:18,800059:19,**{800060+i:160+i for i in range(10)}})
        for wid,action in ids.items():
            b.I(f'movw r0, #{wid&65535}')
            if wid>>16:b.I(f'movt r0, #{wid>>16}')
            b.I('cmp r4, r0');b.I(f'beq #@{kind}_{wid}')
        b.I(f'b #@{kind}_continue')
        for wid,action in ids.items():
            b.L(f'{kind}_{wid}');b.I('ldr r1, [sp]');b.I(f'mov r0, #{action}');b.I('bl #@dispatch')
            if category=='main':
                b.I('cmp r0, #0');b.I(f'beq #@{kind}_{wid}_done')
                b.G(2,'mainG');b.I(f'mov r1, #{0 if action==30 else 3}')
                b.I('str r1, [r2, #220]');b.I('ldr r0, [r2, #0x7c]')
                b.I(f'movw r1, #{22001 if action==30 else 22004}');b.I('bl #@check')
                b.I('mov r0, #1');b.L(f'{kind}_{wid}_done')
            b.I('str r0, [sp]');b.I('pop {r0-r4, pc}')
        b.L(f'{kind}_continue');b.I('pop {r0-r4, lr}');b.I(f'{ins.mnemonic} {ins.op_str}')
        ext[kind+'_body']=at+4;b.I(f'b #@{kind}_body');edits.append((at,kind))
    for number,(symbol,at,size) in enumerate(old._dynsym):
        if not symbol.startswith('_ZN') or 'bg' not in symbol or not symbol.endswith('8onResumeEv'):continue
        assert e.u32(at)==old.u32(at)
        ins=next(cs.disasm(old.data[at:at+4],at));assert ins.mnemonic=='push'
        label=f'bgresume{number}';b.L(label);b.I('push {r4, lr}');b.I('mov r4, r0')
        b.I('mov r1, r4');b.I('mov r0, #14');b.I('bl #@dispatch')
        b.I('mov r0, r4');b.I(f'bl #@{label}_original')
        b.I('mov r1, r4');b.I('mov r0, #13');b.I('bl #@dispatch');b.I('pop {r4, pc}')
        b.L(label+'_original');b.I(f'{ins.mnemonic} {ins.op_str}');b.I(f'b #@{label}_body')
        ext[label+'_body']=at+4;edits.append((at,label))
    # Preserve stock layout/resolution selection, replace only the returned FTU filename.
    getter=old.sym('_ZNK12mainActivity10getAppNameEv');assert e.u32(getter)==old.u32(getter)
    ins=next(cs.disasm(old.data[getter:getter+4],getter));assert ins.mnemonic=='push'
    b.L('layout');b.I('push {r4, lr}');b.I('bl #@layout_original');b.I('mov r4, r0')
    b.I('mov r1, r0');b.I('mov r0, #40');b.I('bl #@dispatch')
    b.I('cmp r0, #0');b.I('moveq r0, r4');b.I('pop {r4, pc}')
    b.L('layout_original');b.I(f'{ins.mnemonic} {ins.op_str}');b.I('b #@layout_body')
    ext['layout_body']=getter+4;edits.append((getter,'layout'))
    # Registered resolution-specific activities have their own virtual getter.
    # They do not call mainActivity::getAppName, so patch every verified leaf too.
    for number,(symbol,at,size) in enumerate(old._dynsym):
        if not symbol.startswith('_ZNK') or 'main_' not in symbol or not symbol.endswith('Activity10getAppNameEv'):continue
        code=list(cs.disasm(old.data[at:at+12],at))
        assert size==16 and [(i.mnemonic,i.op_str) for i in code]==[
            ('ldr','r0, [pc, #4]'),('add','r0, pc, r0'),('bx','lr')],symbol
        assert e.u32(at)==old.u32(at)
        name=at+12+old.u32(at+12)
        assert old.data[name:name+5]==b'main_',symbol
        label=f'layout_variant{number}';ext[label+'_name']=name
        b.L(label);b.I('push {r4, lr}');b.G(4,label+'_name')
        b.I('mov r1, r4');b.I('mov r0, #40');b.I('bl #@dispatch')
        b.I('cmp r0, #0');b.I('moveq r0, r4');b.I('pop {r4, pc}')
        edits.append((at,label))
    # Poll arrows on UI thread; vehicle picture is part of the slide itself.
    timer=old.sym('_ZN12mainActivity7onTimerEi');assert e.u32(timer)==b_word(14,timer,screen.timer_va)
    b.L('timer');b.I('cmp r1, #0x5600');b.I('beq #@refresh');b.I('b #@oldtimer')
    b.L('refresh');b.I('push {r4, lr}');b.I('mov r1, r0');b.I('mov r0, #10')
    b.I('bl #@dispatch');b.I('mov r0, #1');b.I('pop {r4, pc}');edits.append((timer,'timer'))
    ext['oldtimer']=screen.timer_va
    resume=old.sym('_ZN12mainActivity8onResumeEv');assert e.u32(resume)==old.u32(resume)
    ins=next(cs.disasm(old.data[resume:resume+4],resume));assert ins.mnemonic=='push'
    b.L('resume');b.I('push {r4, lr}');b.I('mov r4, r0');b.I('bl #@original_resume')
    b.I('mov r0, r4');b.I('mov r1, #0x5600');b.I('mov r2, #200');b.I('bl #@register')
    b.I('mov r1, r4');b.I('mov r0, #12');b.I('bl #@dispatch');b.I('pop {r4, pc}')
    b.L('original_resume');b.I(f'{ins.mnemonic} {ins.op_str}');b.I('b #@resume_body')
    ext['resume_body']=resume+4;edits.append((resume,'resume'))
    pause=old.sym('_ZN12mainActivity7onPauseEv');assert e.u32(pause)==old.u32(pause)
    ins=next(cs.disasm(old.data[pause:pause+4],pause));assert ins.mnemonic=='push'
    b.L('pause');b.I('push {r4, lr}');b.I('mov r4, r0')
    b.I('mov r1, #0x5600');b.I('bl #@unregister');b.I('mov r0, r4');b.I('pop {r4, lr}')
    b.I(f'{ins.mnemonic} {ins.op_str}');b.I('b #@pause_body')
    ext['pause_body']=pause+4;edits.append((pause,'pause'))
    # Screen card is the old bg target (six-menu slot 5 -> original slot 6).
    target=e.sym('_ZN12mainActivity16onSlideItemClickEP13ZKSlideWindowi')
    # Table and iDrive landings are verified by the original bgActivity string references.
    from mods.menu_anchors import find_anchors
    anc=find_anchors(old);table=anc.tile_funcs[1].table_at
    assert anc.menu_field_off==220, 'Re-derive arrow selection offset for a different OTA'
    word=e.u32(table+4*6);imm=word&0xffffff;imm=imm-(1<<24) if imm&(1<<23) else imm
    click=table+4*6+8+imm*4
    b.L('screen_click');b.G(1,'activity');b.I('ldr r1, [r1]');b.I('bl #@blank');b.I('pop {r4, pc}')
    edits.append((table+4*6,'screen_click'))
    # iDrive old bg landing branches into this same original activity-opening body.
    # Redirect the original bg open helper only if uniquely referenced in this body.
    landing=anc.chain_targets[4]
    b.L('screen_idrive');b.G(1,'activity');b.I('ldr r1, [r1]');b.I('bl #@blank');b.I('b #@exit')
    edits.append((landing,'screen_idrive'))
    b.L('blank');b.I('push {r4, lr}');b.I('mov r0, #4');b.I('bl #@dispatch')
    b.I('cmp r0, #0');b.I('beq #@blank_done');b.G(1,'state');b.I('mov r0, #1');b.I('str r0, [r1]')
    b.L('blank_done');b.I('pop {r4, pc}')
    # Activity pointer location is derived from mainActivity::onCreate.
    from mods.menu_anchors import widget_offsets
    _,_,activity_off=widget_offsets(old)
    ext.update(activity=anc.G+activity_off,state=screen.gstate_va,exit=anc.common_exit,
               mainG=anc.G,check=e.plt_stub('_ZN12ZKRadioGroup12setCheckedIDEi'),
               getid=e.plt_stub('_ZNK6ZKBase5getIDEv'),register=old.sym('_ZN12mainActivity17registerUserTimerEii'),
               unregister=old.sym('_ZN12mainActivity19unregisterUserTimerEi'))
    blob,labels=b.build(base,ext);out=bytearray(data+blob)
    for at,label in edits:struct.pack_into('<I',out,at,b_word(14,at,labels[label]))
    i,p=next((i,p) for i,p in enumerate(e.phdrs()) if p[0]==1 and p[1]+p[4]==len(data))
    phoff=struct.unpack_from('<I',out,0x1c)[0];size=struct.unpack_from('<H',out,0x2a)[0]
    struct.pack_into('<II',out,phoff+i*size+16,p[4]+len(blob),p[5]+len(blob))
    return bytes(out)
