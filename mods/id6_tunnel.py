"""One settings button: bounded tunnel capture toggle, preserved stock callbacks."""
import copy,struct
from pathlib import Path
from capstone import Cs,CS_ARCH_ARM,CS_MODE_ARM
from mods.elf32 import Elf
from mods.menu_port import Block,b_word
from mods.id6_theme import walk
from zkfw import ftu

BUTTON=800023
TIMER=0x5648

def apply_ui(tree):
    changes=[]
    for path in sorted((Path(tree)/'ui').glob('settings*.ftu')):
        doc=ftu.decode(path);nodes={n.get('id'):n for n in walk(doc.data)}
        if BUTTON in nodes:raise ValueError('Tunnel button already exists')
        parent=next(n for n in walk(doc.data) if any(isinstance(v,dict) and v.get('id')==800022 for v in n.values()))
        button=copy.deepcopy(nodes[800022]);button.update(id=BUTTON,caption='ID6TunnelMeasureButton',text='터널 진입 시작')
        button['position']['left']=nodes[20001]['position']['left']
        button['position']['width']=nodes[20001]['position']['width']
        # The old export control spans the last TWO grid columns. Give each
        # button one column; retain the original export ID/callback/text.
        nodes[800022]['position']['width']=nodes[20001]['position']['width']
        parent['button__800023']=button
        path.write_bytes(ftu.encode(doc));changes.append(path.name)
    if len(changes)!=6:raise ValueError('Expected six settings layouts')
    return dict(layouts=changes,button=BUTTON,action=88,system_jog_items=12)

def patch(data,pristine,dispatch):
    e=Elf(data);old=Elf(pristine);b=Block();base=e.load_end();edits=[]
    ext={'dispatch':dispatch,'getid':e.plt_stub('_ZNK6ZKBase5getIDEv'),
         'register':old.sym('_ZN16settingsActivity17registerUserTimerEii'),
         'unregister':old.sym('_ZN16settingsActivity19unregisterUserTimerEi')}
    originals=[]
    for kind,symbol in [('click','_ZN16settingsActivity7onClickEP6ZKBase'),('resume','_ZN16settingsActivity8onResumeEv'),
                        ('timer','_ZN16settingsActivity7onTimerEi'),('pause','_ZN16settingsActivity7onPauseEv')]:
        at=old.sym(symbol);word=e.u32(at)
        if word>>24==0xea:
            delta=word&0xffffff;delta=delta-(1<<24) if delta&(1<<23) else delta
            ext[kind+'_previous']=at+8+delta*4
        else:
            ins=next(Cs(CS_ARCH_ARM,CS_MODE_ARM).disasm(data[at:at+4],at))
            if kind!='pause' or word!=old.u32(at) or ins.mnemonic!='push':raise ValueError('Unexpected callback entry')
            originals.append((kind,ins,at+4))
        b.L(kind)
        if kind=='click':
            b.I('push {r0-r4, lr}');b.I('mov r0, r1');b.I('bl #@getid')
            b.I(f'movw r1, #{BUTTON&65535}');b.I(f'movt r1, #{BUTTON>>16}');b.I('cmp r0, r1')
            b.I('bne #@click_fallback');b.I('ldr r1, [sp]');b.I('mov r0, #88');b.I('bl #@dispatch')
            b.I('str r0, [sp]');b.I('pop {r0-r4, pc}')
            b.L('click_fallback');b.I('pop {r0-r4, lr}');b.I('b #@click_previous')
        elif kind=='resume':
            b.I('push {r4, lr}');b.I('mov r4, r0');b.I('bl #@resume_previous')
            b.I('mov r1, r4');b.I('mov r0, #89');b.I('bl #@dispatch')
            b.I('mov r0, r4');b.I(f'movw r1, #{TIMER}');b.I('mov r2, #250');b.I('bl #@register');b.I('pop {r4, pc}')
        elif kind=='timer':
            b.I(f'movw r12, #{TIMER}');b.I('cmp r1, r12');b.I('bne #@timer_previous')
            b.I('push {r4, lr}');b.I('mov r1, r0');b.I('mov r0, #89');b.I('bl #@dispatch')
            b.I('mov r0, #1');b.I('pop {r4, pc}')
        else:
            b.I('push {r4, lr}');b.I('mov r4, r0');b.I(f'movw r1, #{TIMER}');b.I('bl #@unregister')
            b.I('mov r0, r4');b.I('pop {r4, lr}');b.I('b #@pause_previous')
        edits.append((at,kind))
    for kind,ins,body in originals:
        b.L(kind+'_previous');b.I(ins.mnemonic+' '+ins.op_str);ext[kind+'_body']=body;b.I('b #@'+kind+'_body')
    blob,labels=b.build(base,ext);out=bytearray(data+blob)
    for at,kind in edits:struct.pack_into('<I',out,at,b_word(14,at,labels[kind]))
    i,p=next((i,p) for i,p in enumerate(e.phdrs()) if p[0]==1 and p[1]+p[4]==len(data))
    struct.pack_into('<II',out,e.u32(0x1c)+i*struct.unpack_from('<H',data,0x2a)[0]+16,p[4]+len(blob),p[5]+len(blob))
    return bytes(out),dict(labels,sites=edits)
