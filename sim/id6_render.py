"""Static render of the shipped FTU/PNG assets; not a runtime/device screenshot.

Dynamic list data, media metadata and time are intentionally not invented.
Native layout positions and visibility are used; selected subpanels are named
explicitly. Rendering is an approximation of the closed-source text engine.
"""
from __future__ import annotations

import json
import re
from pathlib import Path

from PIL import Image, ImageDraw

from mods.id6_theme import font, INK, MUTED, walk
from zkfw import ftu


def home(tree, menu_id=30001, page=0):
    ui=tree/'ui'
    doc=ftu.decode(ui/'main.ftu').data
    node=next(n for n in walk(doc) if n.get('id')==menu_id)
    stage=Image.open(ui/'id6/background.png').convert('RGBA')
    d=ImageDraw.Draw(stage)
    p=node['position']; iw=node['iconSize']['width']; ih=node['iconSize']['height']
    pitch=p['width']/node['cols']
    for i,item in enumerate(node['items'][page*4:page*4+4]):
        x=round(p['left']+pitch*i+(pitch-iw)/2); y=p['top']
        stage.alpha_composite(Image.open(ui/item['picTab']['pic0']).convert('RGBA'),(x,y))
        if i==0:
            stage.alpha_composite(Image.open(ui/'HomePage/home_right_biao.png').convert('RGBA'),(x,y))
        f=font(node['fontSize']); text=item['text']
        width=d.textlength(text,font=f)
        d.text((x+(iw-width)/2,y+node['iconTextPadding']['top']),text,font=f,fill=INK)
    return stage.convert('RGB')


def native(tree,layout,panel=None,*,list_fixtures=None,language='en_US',font_fn=font,overrides=None):
    ui=tree/'ui'
    doc=ftu.decode(ui/(layout+'.ftu')).data
    for n in walk(doc):
        if overrides and n.get('caption') in overrides:n.update(overrides[n['caption']])
        if layout=='btsetting' and panel:
            tabs={'DialRadioButton':'DialWindow','BookRadioButton':'BtContactWindow',
                  'RecordRadioButton':'BtRecardWindow','BtSettingRadioButton':'btSettingWindow'}
            if n.get('caption') in tabs:n['checked']=tabs[n['caption']]==panel
    tr=json.loads((tree/'tr'/f'{language}.json').read_text(encoding='utf-8'))
    canvas=doc.get('position',{'width':1920,'height':720})
    root_color=doc.get('backgroundColor',-1)
    root_fill=((root_color>>16)&255,(root_color>>8)&255,root_color&255) if root_color>=0 else (8,13,21)
    stage=Image.new('RGBA',(canvas['width'],canvas['height']),root_fill)
    d=ImageDraw.Draw(stage)
    def pic(path,x,y,w,h):
        f=ui/path.lstrip('/')
        if f.is_file() and w>0 and h>0:
            stage.alpha_composite(Image.open(f).convert('RGBA').resize((w,h)),(x,y))
    def node(n,ox=0,oy=0,root=False):
        caption=n.get('caption','')
        if panel and root and caption not in (panel,'headWindow','Menu1Window','BtMenuWindow') and not caption.endswith(('BgWindow','BackButton')) and not caption.startswith('ID6'):
            return
        if n.get('visible') is False and caption!=panel: return
        p=n.get('position',{}); x=ox+p.get('left',0); y=oy+p.get('top',0)
        w=p.get('width',0); h=p.get('height',0)
        if w<=0 or h<=0: return
        color=n.get('backgroundColor',-1)
        if color>=0:d.rectangle((x,y,x+w-1,y+h-1),fill=((color>>16)&255,(color>>8)&255,color&255))
        bg=n.get('backgroundPic')
        if bg: pic(bg,x,y,w,h)
        if list_fixtures and caption in list_fixtures:
            import copy
            entries,selected=list_fixtures[caption]
            template=n['item']; item_h=template['position']['height']
            spacing=n.get('rowSpacing',0)
            for index,entry in enumerate(entries):
                if caption!='SettingListView':
                    child=copy.deepcopy(template);child['position']['left']=0;child['position']['top']=0
                    child['text']=entry if isinstance(entry,str) else entry.get('text','')
                    child['checked']=index==selected
                    if index==selected and child.get('picTab',{}).get('pic1'):
                        child['picTab']['pic0']=child['picTab']['pic1']
                    node(child,x,y+index*(item_h+spacing))
                    for sub in child.get('subItem',[]):
                        sub['checked']=index==selected
                        if isinstance(entry,dict) and sub.get('caption') in entry:sub['text']=entry[sub['caption']]
                        node(sub,x,y+index*(item_h+spacing))
                    continue
                for sub in template.get('subItem',[]):
                    child=copy.deepcopy(sub)
                    if child.get('caption')=='settingTextSub':
                        child['text']=entry
                    if index==selected and child.get('picTab',{}).get('pic1'):
                        child['picTab']['pic0']=child['picTab']['pic1']
                    if child.get('caption')=='SettingpicSub':
                        names=('light','audio','language','date','back','system')
                        child['picTab']={'pic0':f'setting/set_{names[index]}_n.png'}
                    node(child,x,y+index*(item_h+spacing))
            return
        state='pic2' if n.get('checked') else 'pic0'
        art=n.get('picTab',{}).get(state)
        if art:
            ip=n.get('iconPosition',{'left':0,'top':0,'width':w,'height':h})
            pic(art,x+ip.get('left',0),y+ip.get('top',0),ip.get('width',w),ip.get('height',h))
        # Render slider geometry without implying a measured/device value.
        if 'progressPic' in n:
            thumb=n.get('thumb',{})
            if thumb.get('normalPic'):
                size=thumb.get('size',{'width':20,'height':h})
                pic(thumb['normalPic'],x,y-(size['height']-h)//2,size['width'],size['height'])
        t=n.get('text','')
        if caption=='AppVersionRemindTextView':
            # Vendor FTU contains an obsolete design-time string. Runtime replaces it.
            t='[runtime app version]'
        if layout=='btsetting' and caption=='connDevButton': t='[연결 상태]'
        if layout=='btsetting' and caption=='btNameEditText': t='[기기 이름]'
        if isinstance(t,str) and t:
            t=tr.get(t[1:],t[1:]) if t.startswith('@') else t
            if isinstance(t,dict): t=str(t)
            tp=n.get('textPosition',{'left':0,'top':0,'width':w,'height':h})
            tx=x+tp.get('left',0); ty=y+tp.get('top',0)
            tw=tp.get('width',w); th=tp.get('height',h)
            f=font_fn(n.get('fontSize',26)); a=n.get('alignment',36)
            width=d.textlength(t,font=f)
            # ZK text alignments: bit 0 center, bit 1 right, bit 2 left.
            if a&1: tx+=(tw-width)/2
            elif a&2: tx+=tw-width
            else: tx+=5
            ty+=(th-n.get('fontSize',26))/2-3
            colors=n.get('colorTab',{});col=colors.get('color2' if n.get('checked') else 'color0',colors.get('color0',0xE7ECF2))
            fill=((col>>16)&255,(col>>8)&255,col&255)
            d.text((tx,ty),t,font=f,fill=fill)
        for key,value in n.items():
            if isinstance(value,dict) and re.search(r'__\d+$',key): node(value,x,y)
            elif key=='radiobuttons':
                for child in value: node(child,x,y)
    if doc.get('backgroundPic'):pic(doc['backgroundPic'],0,0,canvas['width'],canvas['height'])
    for key,value in doc.items():
        if isinstance(value,dict) and re.search(r'__\d+$',key): node(value,root=True)
    return stage.convert('RGB')


def export(tree,out):
    tree=Path(tree); out=Path(out); out.mkdir(parents=True,exist_ok=True)
    pages=[('01-home',home(tree)),('02-home',home(tree,page=1)),
           ('03-navigation',home(tree,30003)),('04-connectivity',home(tree,30002)),
           ('05-media-menu',home(tree,30004))]
    for name,layout,panel in [('06-display','settings','lightWnd'),('07-sound','settings','soundWnd'),
                              ('08-system','settings','SystemWnd'),('09-bluetooth','btsetting',None),
                              ('10-music','music','MusicWindow'),('11-equalizer','eq',None),
                              ('12-factory','factory','FactoryWindow')]:
        pages.append((name,native(tree,layout,panel)))
    sheet=Image.new('RGB',(1280,12*265//2),(14,20,29))
    sd=ImageDraw.Draw(sheet)
    for i,(name,im) in enumerate(pages):
        im.save(out/(name+'.png'))
        x=(i%2)*640; y=(i//2)*265
        sheet.paste(im.resize((640,240)),(x,y+25))
        sd.text((x+10,y+2),name+' | static FTU render',font=font(16),fill=INK)
    sheet.save(out/'overview.jpg',quality=94)
    (out/'PREVIEW-NOTE.txt').write_text(
        'Static rendering of the actual packaged FTU/PNG files, NOT device screenshots.\n'
        'Closed-source runtime visibility, dynamic lists, translated fonts, clock, connection states,\n'
        'media metadata and slider values require on-device verification.\n'
        'Four native menu columns preserve touch/iDrive IDs. Subpages retain their functional layout.\n',encoding='utf-8')


if __name__=='__main__':
    import sys
    export(Path(sys.argv[1]),Path(sys.argv[2]))
