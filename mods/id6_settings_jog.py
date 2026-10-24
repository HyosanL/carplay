"""Pinned primary settings activity: all system buttons + consistent back/touch.

Only replaces verified system-panel input branches. Other panel editing and
original destructive-action confirmations remain in the original callbacks.
"""
import struct
from pathlib import Path
from capstone import Cs,CS_ARCH_ARM,CS_MODE_ARM
from mods.elf32 import Elf
from mods.menu_port import Block,b_word
from zkfw import ftu
from mods.id6_theme import walk


BUTTONS=(20041,20007,20008,20001,20004,20005,20080,20086,800020,800021,800022)


def apply_ui(tree):
    changes=[]
    for path in sorted((Path(tree)/'ui').glob('settings*.ftu')):
        doc=ftu.decode(path);panel=next(n for n in walk(doc.data) if n.get('id')==110004)
        parent=next(n for n in walk(panel) if {v.get('id') for v in n.values() if isinstance(v,dict)}.issuperset(BUTTONS))
        assert not any(n.get('id')==800054 for n in walk(doc.data))
        first=next(n for n in walk(parent) if n.get('id')==BUTTONS[0])
        parent['button__800054']={'caption':'ID6SystemJogFrame','id':800054,
            'position':dict(first['position']),'visible':False,'touchable':False,
            'backgroundPic':'id6/r38/focus.png','text':''}
        path.write_bytes(ftu.encode(doc));changes.append(path.name)
    if len(changes)!=6:raise ValueError('Unexpected settings layout count')
    return dict(layouts=changes,button_ids=list(BUTTONS),frame=800054,
                input_activity='settingsActivity (primary 1920x720 device route)',
                rotate_only_changes_focus=True)


def global_base(old):
    # Original forward-system branch loads this global table via a PIC literal.
    assert old.u32(0x26be88)==0xe59f227c
    return (0x26be94+old.u32(0x26c10c))&0xffffffff


def patch(data,pristine,dispatch):
    e=Elf(data);old=Elf(pristine);base=e.load_end();b=Block();cs=Cs(CS_ARCH_ARM,CS_MODE_ARM)
    g=global_base(old)
    ext={'dispatch':dispatch,'g':g,'done':0x26b290,
         'find':e.plt_stub('_ZN7BaseApp15findControlByIDEi'),
         'getid':e.plt_stub('_ZNK6ZKBase5getIDEv'),
         'click':e.sym('_ZN16settingsActivity7onClickEP6ZKBase')}
    sites=[(0x26e048,80,'enter'),(0x26be88,81,'forward'),(0x26e620,82,'reverse'),
           (0x26c5e8,83,'press'),(0x26de60,84,'back')]
    expected=[0xe59f4404,0xe59f227c,0xe51f217c,0xe51f3478,0xe59f45b0]

    def save():
        b.I('vpush {d0-d7}');b.I('push {r0-r12, lr}');b.I('mrs r12, cpsr')
        b.I('sub sp, sp, #24');b.I('str r12, [sp]');b.I('vmrs r12, fpscr');b.I('str r12, [sp, #4]')

    def invoke(action):
        b.G(3,'g');b.I('ldr r1, [r3, #0x460]');b.I('str r1, [sp, #8]')
        b.I('add r1, r3, #0x388');b.I('str r1, [sp, #12]')
        b.I(f'mov r0, #{action}');b.I('add r1, sp, #8');b.I('bl #@dispatch')

    def restore():
        b.I('ldr r12, [sp, #4]');b.I('vmsr fpscr, r12');b.I('ldr r12, [sp]');b.I('msr cpsr_f, r12')
        b.I('add sp, sp, #24');b.I('pop {r0-r12, lr}');b.I('vpop {d0-d7}')

    def replay_literal(at):
        word=old.u32(at);reg=(word>>12)&15;offset=word&4095
        lit=at+8+(offset if word&(1<<23) else -offset);value=old.u32(lit)
        b.I(f'movw r{reg}, #{value&65535}');b.I(f'movt r{reg}, #{value>>16}')

    for (at,action,label),word in zip(sites,expected):
        assert old.u32(at)==e.u32(at)==word,(hex(at),hex(e.u32(at)))
        b.L(label);save();invoke(action);b.I('cmp r0, #0');b.I('beq #@'+label+'_fallback')
        if action==80:
            b.G(3,'g');b.I('mov r2, #1');b.I('strb r2, [r3, #0x385]')
            b.I('mov r2, #0');b.I('strb r2, [r3, #0x386]')
        elif action==84:
            b.G(3,'g');b.I('mov r2, #0');b.I('strb r2, [r3, #0x385]')
            b.I('strb r2, [r3, #0x386]')
        elif action==83:
            b.I('cmp r0, #1');b.I('ble #@'+label+'_handled')
            b.I('mov r1, r0');b.G(3,'g');b.I('ldr r0, [r3, #0x460]');b.I('bl #@find')
            b.I('cmp r0, #0');b.I('beq #@'+label+'_handled');b.I('mov r1, r0')
            b.G(3,'g');b.I('ldr r0, [r3, #0x460]');b.I('bl #@click')
        b.L(label+'_handled');restore();b.I('b #@done')
        b.L(label+'_fallback');restore();replay_literal(at)
        ext[label+'_resume']=at+4;b.I('b #@'+label+'_resume')

    # Touching the left list must reset the right-side input mode. Returning
    # from the chooser/subactivity also starts on the left, without stale focus.
    callbacks=[]
    for name,kind in [('_ZN16settingsActivity11onItemClickEP10ZKListViewii','touch'),
                      ('_ZN16settingsActivity8onResumeEv','resume')]:
        at=old.sym(name);assert old.u32(at)==e.u32(at)
        first=next(cs.disasm(old.data[at:at+4],at));assert first.mnemonic=='push'
        b.L(kind);save()
        if kind=='touch':
            b.I('ldr r0, [sp, #28]');b.I('bl #@getid');b.I('movw r1, #14465');b.I('movt r1, #1') # 80001
            b.I('cmp r0, r1');b.I('bne #@'+kind+'_continue')
        invoke(84);b.I('cmp r0, #0');b.I('beq #@'+kind+'_continue')
        b.G(3,'g');b.I('mov r2, #0');b.I('strb r2, [r3, #0x385]')
        b.I('strb r2, [r3, #0x386]')
        b.L(kind+'_continue');restore();b.I(first.mnemonic+' '+first.op_str)
        ext[kind+'_resume']=at+4;b.I('b #@'+kind+'_resume');callbacks.append((at,kind))
    blob,labels=b.build(base,ext);out=bytearray(data+blob)
    for at,_,label in sites:struct.pack_into('<I',out,at,b_word(14,at,labels[label]))
    for at,label in callbacks:struct.pack_into('<I',out,at,b_word(14,at,labels[label]))
    i,p=next((i,p) for i,p in enumerate(e.phdrs()) if p[0]==1 and p[1]+p[4]==len(data))
    struct.pack_into('<II',out,e.u32(0x1c)+i*struct.unpack_from('<H',data,0x2a)[0]+16,p[4]+len(blob),p[5]+len(blob))
    return bytes(out),dict(labels,global_base=g,sites=sites,callbacks=callbacks)
