"""Native ID6 detail layouts; keep widget IDs, callbacks and state unchanged."""
import copy
from PIL import Image, ImageDraw
from zkfw import ftu
from mods.id6_approved import background, chrome, semantic, icon
from mods.id6_theme import walk, font, INK


def pos(x,y,w,h): return dict(left=x,top=y,width=w,height=h)


def apply(tree, only=None):
    ui=tree/'ui'
    def save(rel,im): im.save(ui/rel)
    # The decoration is on the home-only background, not every screen's home key.
    home=background(); d=ImageDraw.Draw(home)
    home.alpha_composite(chrome((144,84)),(8,8))
    d.arc((62,18,98,54),-50,230,fill=INK,width=3)
    d.line((80,14,80,34),fill=INK,width=3)
    d.text((33,61),'HOLD 0.7s',font=font(18),fill=(183,188,189))
    save('id6/home-power.png',home)
    # Quiet list row and a translucent iDrive outline, so it never hides native text.
    save('id6/detail-row.png',chrome((340,80)))
    # Replace the remaining blue/purple action backgrounds with native-size chrome.
    for stem in ('bt_music','bt_set_unconnect','bt_set_connect'):
        for state in ('n','f') if stem!='bt_music' else ('','f'):
            filename=f'bt/{stem}{"_"+state if state else ""}.png'
            p=ui/filename
            if not p.exists():continue
            w,h=Image.open(p).size;im=chrome((w,h),state=='f');dd=ImageDraw.Draw(im)
            if stem=='bt_music':
                # Label is a native text widget, not baked into this background.
                pass
            else:
                cx=w//2;cy=h//2
                dd.rounded_rectangle((cx-29,cy-11,cx+6,cy+11),radius=10,outline=INK,width=3)
                dd.rounded_rectangle((cx-6,cy-11,cx+29,cy+11),radius=10,outline=INK,width=3)
                if 'unconnect' in stem:dd.line((cx-31,cy-22,cx+31,cy+22),fill=INK,width=3)
            save(filename,im)
    for name,size in [('nav',(340,80)),('transport',(170,80)),('action',(210,72))]:
        im=Image.new('RGBA',size); dd=ImageDraw.Draw(im)
        dd.rectangle((0,0,size[0]-1,size[1]-1),outline=(243,73,49),width=2)
        dd.line((2,2,2,size[1]-3),fill=(255,186,110),width=3)
        save(f'id6/{name}-focus.png',im)
    for name in ('main','btsetting','music','btMusic'):
        if only is not None and name not in only:continue
        path=ui/(name+'.ftu'); doc=ftu.decode(path); before=copy.deepcopy(doc.data)
        nodes={n['caption']:n for n in walk(doc.data) if n.get('caption')}
        def at(c,x,y,w,h):
            nodes[c]['position']=pos(x,y,w,h)
            if 'textPosition' in nodes[c]: nodes[c]['textPosition']=pos(0,0,w,h)
        def pair(control,focus,x,y,w=210,h=72):
            at(control,x,y,w,h); at(focus,x,y,w,h)
            nodes[focus]['picTab']={'pic2':'id6/action-focus.png'}
        if name=='main': nodes['HomeBgWindow']['backgroundPic']='/id6/home-power.png'
        if name=='btsetting':
            at('BtMenuWindow',60,145,340,462)
            nodes['BtMenuWindow']['backgroundPic']=''
            for c in ('BtRotarySelectRadioGroup','BtMenuRadioGroup'): at(c,0,0,340,462)
            menus=['DialRadioButton','BookRadioButton','RecordRadioButton','BtSettingRadioButton']
            focuses=['SetBtDialRadioButton','SettingBtBookRadioButton','SetBtRecordRadioButton','SetBtSettingButton']
            for i,(c,f) in enumerate(zip(menus,focuses)):
                pair(c,f,0,i*102,340,80)
                n=nodes[c]; n['fontSize']=28;n['alignment']=36
                n['iconPosition']=pos(0,0,340,80);n['textPosition']=pos(82,0,250,80)
                for selected in (False,True):
                    nav=chrome((340,80),selected);nd=ImageDraw.Draw(nav)
                    if i==0:
                        for gx in range(3):
                            for gy in range(4):nd.rectangle((26+gx*10,23+gy*9,30+gx*10,27+gy*9),fill=INK)
                    elif i==1:
                        nd.rectangle((24,21,58,59),outline=INK,width=2)
                        nd.ellipse((36,28,46,38),outline=INK,width=2)
                        nd.arc((30,39,52,59),180,360,fill=INK,width=2)
                    elif i==2:
                        nd.ellipse((23,21,61,59),outline=INK,width=2)
                        nd.line((42,28,42,41,53,46),fill=INK,width=2)
                    else:nav.alpha_composite(icon('settings',(40,40)),(22,20))
                    save(f'id6/bt-nav-{i}-{int(selected)}.png',nav)
                n['picTab']={'pic0':f'id6/bt-nav-{i}-0.png','pic1':f'id6/bt-nav-{i}-1.png','pic2':f'id6/bt-nav-{i}-1.png'}
                nodes[f]['picTab']={'pic2':'id6/nav-focus.png'}
            for c in ('DialWindow','BtContactWindow','BtRecardWindow','btSettingWindow'):
                at(c,440,145,1420,462)
            for c in ('RotaryDialRadioGroup','BtBookRadioGroup','BtRecardRadioGroup','RotaryBtSettingRadioGroup','btEnableWindow'):
                at(c,0,0,1420,462)
            # Phone settings: clean information rows, independent paired/device lists.
            coords={
                'BtIconTextView':(22,12,44,44),'connDevButton':(82,8,535,50),
                'devNameTipsTextView':(24,90,230,50),'btNameEditText':(270,90,375,50),
                'PingRemindTextView':(24,154,230,50),'pinCodeTextView':(270,154,200,50),
                'btSwitchTextView':(24,218,450,50),'AutoConnectTextView':(24,282,450,50),
                'TextView2':(24,282,450,50),'autoAnswerButton':(542,292,80,32),
                'matchTextView':(720,15,310,44),'scanDevTextView':(1070,15,310,44),
                'Window1':(720,85,310,320),'Window2':(1070,85,310,320),
                'matchedListView':(0,0,310,260),'btListView':(0,0,310,230),
                'barTextView':(675,10,2,430),
            }
            for c,p in coords.items():at(c,*p)
            info=Image.new('RGBA',(1420,462));di=ImageDraw.Draw(info)
            for x,label in [(720,'Paired devices'),(1070,'Available devices')]:
                info.alpha_composite(chrome((310,58)),(x,8))
                di.text((x+15,20),label,font=font(25),fill=INK)
                for y in (148,213,278,343):di.line((x,y,x+309,y),fill=(50,54,55))
            save('id6/bt-devices.png',info);nodes['btEnableWindow']['backgroundPic']='id6/bt-devices.png'
            for c in ('devNameTipsTextView','PingRemindTextView','btSwitchTextView','AutoConnectTextView','btNameEditText','pinCodeTextView'):
                nodes[c]['fontSize']=28;nodes[c]['alignment']=36
            for c,y in [('LineTextView1',145),('LineTextView2',209),('LineTextView3',273),('LineTextView4',337)]:at(c,20,y,630,1)
            pair('enableButton','SetBtSwitchRadioButton',530,219,100,48)
            pair('autoConnButton','SetAutoConnectRadioButton',530,283,100,48)
            pair('ConnectBtButton','SetBtConnectRadioButton',240,370)
            pair('BtMusicEnterButton','SetBtMusicRadioButton',20,370)
            at('scanButton',490,370,150,72)
            for c in ('matchedListView','btListView'):
                item=nodes[c]['item'];item['position']['width']=310
                if 'textPosition' in item:item['textPosition']=pos(12,0,245,item['position']['height'])
                for sub in walk(item):
                    if sub.get('caption')=='matchBarSubItem':sub['position']=pos(266,10,36,40)
                    elif sub.get('position',{}).get('width',0)>310:sub['position']['width']=310
                    if sub.get('iconPosition',{}).get('width',0)>310:sub['iconPosition']['width']=310
            # Move both touch keys and their matching rotary outlines by the same transform.
            for n in walk(nodes['DialWindow']):
                p=n.get('position',{})
                if n.get('id',0)//1000 in (20,22) and p.get('left',0)>=428:
                    p['left']=50+round((p['left']-428)*1.2); p['top']-=30
                    p['width']=220
                    if 'textPosition' in n:n['textPosition']=pos(0,0,220,p['height'])
            at('numTextView',55,34,1150,60)
            at('ContactListView',240,60,1120,360)
            pair('ContactDownloadButton','SetBtBookContactRadioButton',40,165,120,110)
            for c in ('recordsListView','CallInListView','CallMissListView'):at(c,320,120,1050,300)
            pair('RecardUpdateButton','SetRecardUpdateRadioButton',40,180,120,110)
            # Recard controls use local coordinates within the nested radio group.
            at('RecardBgRadioGroup',310,44,1080,64)
            for i,c in enumerate(('CallOutRadioButton','CallinRadioButton','CallMissRadioButton')):at(c,i*360,0,350,64)
            for i,prefix in enumerate(('SetCallOutRadioButton','SetCallInRadioButton','SetCallMissRadioButton')):
                for suffix in ('N','F'):at(prefix+suffix,310+i*360,44,350,64)
        if name in ('music','btMusic'):
            bt=name=='btMusic'; panel='BtMusicWindow' if bt else 'MusicWindow'
            at(panel,0,0,1920,720)
            # One consistent metadata panel and cover frame; runtime cover updates retained.
            surface=background(); dd=ImageDraw.Draw(surface)
            surface.alpha_composite(chrome((1800,86)),(60,617))
            surface.alpha_composite(chrome((1010,70)),(70,145))
            dd.text((95,160),'Bluetooth audio' if bt else 'Now playing',font=font(30),fill=INK)
            for y in (304,399,491):dd.line((80,y,1080,y),fill=(64,68,70))
            dd.rectangle((1274,154,1725,505),outline=(113,117,119),width=1)
            save(f'id6/{name}-player.png',surface);nodes[panel]['backgroundPic']=f'id6/{name}-player.png'
            cover='TextView1' if bt else 'picTextView';at(cover,1275,155,450,350)
            title='tittleTextView' if bt else 'titleTextView'
            for c,y in [(title,235),('artistTextView',330),('albumTextView',423)]:
                at(c,145,y,925,60);nodes[c]['fontSize']=34 if c==title else 30;nodes[c]['alignment']=36
            if bt:
                at('lyricTextView',1150,512,680,45)
                buttons=['prevButton','pauseButton','nextButton'];focuses=['BtMusicPrevRadioButton','BtMusicPauseRadioButton','BtMusicNextRadioButton']
                seek='musicSeekBar';cur='curposTextView';duration='durationTextView'
            else:
                for c,y in [('TextView1',241),('TextView2',337),('TextView3',429)]:at(c,82,y,42,42)
                at('MusicPlayTextView',60,617,1800,86)
                buttons=['PrevButton','ButtonPlay','NextButton','playModeButton','musicListButton']
                focuses=['SetMusicPrevRadioButton','SetMusicPlayRadioButtonRadioButton','SetMusicNextRadioButton','SetMusicPlayModeRadioButton','SetMusicBackListRadioButton']
                seek='PlayProgressSeekbar';cur='CurPosTextView';duration='DurationTextView'
            at(seek,210,563,1500,30);at(cur,85,558,110,40);at(duration,1730,558,110,40)
            for i,(c,f) in enumerate(zip(buttons,focuses)):
                x=(660+i*210) if bt else (470+i*210)
                pair(c,f,x,619,170,80)
                nodes[c]['iconPosition']=pos(55,10,60,60)
                nodes[f]['picTab']={'pic2':'id6/transport-focus.png'}
        assert semantic(before)==semantic(doc.data), name
        path.write_bytes(ftu.encode(doc))
