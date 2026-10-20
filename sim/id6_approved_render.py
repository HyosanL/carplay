"""Preview v2 native resources. Fixtures are explicitly separate from device data."""
from pathlib import Path
from PIL import Image, ImageDraw
from mods import id6_theme as old
from sim.id6_render import native
from zkfw import ftu


def home(tree,menu_id=30001,page=0,focus='touch',connected=None,shortcut_state='normal'):
    ui=tree/'ui'; doc=ftu.decode(ui/'main.ftu').data
    n=next(n for n in old.walk(doc) if n.get('id')==menu_id)
    bg=next(n for n in old.walk(doc) if n.get('caption')=='HomeBgWindow')['backgroundPic']
    if not bg:
        bg='id6/background.png'
    stage=Image.open(ui/bg.lstrip('/')).convert('RGBA')
    d=ImageDraw.Draw(stage); p=n['position']; iw=n['iconSize']['width']
    if menu_id==30001:
        for arrow in old.walk(doc):
            if arrow.get('id')==(800051 if page==0 else 800050):
                a=arrow['position'];pic=Image.open(ui/arrow['picTab']['pic0']).convert('RGBA')
                stage.alpha_composite(pic.resize((a['width'],a['height'])),(a['left'],a['top']))
    cols=n['cols']
    for i,item in enumerate(n['items'][page*cols:page*cols+cols]):
        x=round(p['left']+i*p['width']/n['cols']+(p['width']/n['cols']-iw)/2); y=p['top']
        variant='pic1' if i==0 and focus=='touch' and shortcut_state=='normal' else 'pic0'
        stage.alpha_composite(Image.open(ui/item['picTab'][variant]).convert('RGBA'),(x,y))
        # The text stays native, above the pressed image just as in FTU.
        pad=n['iconTextPadding']
        d.text((x+pad['left'],y+pad['top']),item['text'],font=old.font(n['fontSize']),fill=old.INK)
        if i==0 and focus=='idrive':
            if (ui/'id6/r38/focus.png').exists():
                pic=Image.open(ui/'id6/r38/focus.png').convert('RGBA')
                stage.alpha_composite(pic.resize((iw,round(62*p['height']/(570 if menu_id==30001 else 470))),Image.Resampling.LANCZOS),(x,y))
            else:
                overlay=ui/('id6/r19/home-focus.png' if menu_id==30001 and (ui/'id6/r19/home-focus.png').exists() else 'HomePage/home_right_biao.png')
                stage.alpha_composite(Image.open(overlay).convert('RGBA'),(x,y))
    if menu_id==30001 and page==0 and connected in ('carplay','android-auto'):
        shortcut=next((c for c in old.walk(doc) if c.get('id')==800052),None)
        if shortcut:
            path=ui/f'id6/r39/shortcut-{connected}-{"normal" if shortcut_state=="normal" else "selected"}.png'
            if not path.exists():path=ui/f'id6/r38/shortcut-{connected}.png'
            a=shortcut['position'];pic=Image.open(path).convert('RGBA')
            stage.alpha_composite(pic.resize((a['width'],a['height']),Image.Resampling.LANCZOS),(a['left'],a['top']))
    if menu_id==30001 and page==0:
        control=next((c for c in old.walk(doc) if c.get('id')==800040),None)
        if control and control.get('caption')=='ID6VehicleImage':
            a=control['position'];pic=Image.open(ui/control['backgroundPic'].lstrip('/')).convert('RGBA')
            stage.alpha_composite(pic.resize((a['width'],a['height'])),(a['left'],a['top']))
    return stage.convert('RGB')


def export(tree,out):
    tree=Path(tree);out=Path(out);out.mkdir(parents=True,exist_ok=True)
    pages=[('01-home-page1',home(tree)),('02-home-page2',home(tree,page=1)),
           ('03-navigation',home(tree,30003)),('04-connectivity',home(tree,30002)),
           ('05-media-menu',home(tree,30004))]
    labels=['Display','Sound','Language','Date & time','Reversing','System']
    for index,panel in enumerate(['lightWnd','soundWnd','languageWnd','timeDateWnd','backCarWnd','SystemWnd']):
        fixtures={'SettingListView':(labels,index)}
        pages.append((f'{6+index:02d}-settings-{labels[index].split()[0].lower()}',native(tree,'settings',panel,list_fixtures=fixtures)))
    for name,layout,panel in [('12-bluetooth','btsetting',None),('13-music','music','MusicWindow'),
                              ('14-equalizer','eq',None),('15-factory','factory','FactoryWindow'),
                              ('16-video','video',None),('17-wallpaper','bg',None),
                              ('18-phone-help','linkhelp',None),('19-wifi','wifisetting',None)]:
        pages.append((name,native(tree,layout,panel)))
    pages.append(('20-home-idrive-focus',home(tree,focus='idrive')))
    sheet=Image.new('RGB',(1440,290*((len(pages)+1)//2)),(8,10,11)); d=ImageDraw.Draw(sheet)
    for i,(name,im) in enumerate(pages):
        im.save(out/(name+'.png'))
        x=(i%2)*720;y=(i//2)*290
        sheet.paste(im.resize((720,270)),(x,y+20))
        d.text((x+8,y),name+' | native-resource preview',font=old.font(14),fill=old.INK)
    sheet.save(out/'overview.jpg',quality=94)
    # Short inspection sheet suitable for chat; every page remains individually available.
    highlights=[0,1,5,6,11,12]
    compact=Image.new('RGB',(1440,870),(8,10,11)); d=ImageDraw.Draw(compact)
    for i,j in enumerate(highlights):
        x=(i%2)*720;y=(i//2)*290
        compact.paste(pages[j][1].resize((720,270)),(x,y+20))
        d.text((x+8,y),pages[j][0],font=old.font(14),fill=old.INK)
    compact.save(out/'preview-highlights.jpg',quality=95)
    (out/'PREVIEW-NOTE.txt').write_text(
        'Actual packaged FTU/PNG assets, statically rendered; NOT device screenshots.\n'
        'Settings list labels/selection are explicit preview fixtures for the native list template.\n'
        'Other runtime data remains empty or retains design-time placeholders.\n'
        'The first main-page tile is shown in native pressed state; image 20 shows iDrive overlay separately.\n'
        'Translations, live state, focus timing and proprietary font rendering require device validation.\n',encoding='utf-8')


if __name__=='__main__':
    import sys
    export(Path(sys.argv[1]),Path(sys.argv[2]))
