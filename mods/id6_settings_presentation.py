"""Align ALL settings rotary decorations to themed control geometry.

Decorations only: IDs, check state, focus order, callbacks, touch/input regions,
slider ranges and list templates are left unchanged. Native-size thin borders
avoid stretching a 62px border into a 380px opaque selection panel.
"""
from pathlib import Path
from PIL import Image,ImageDraw
from zkfw import ftu


TARGETS={
    22014:(50032,91001,50026),22015:(50032,91001,50026),22005:(50011,20009),
    22006:(50068,91002,50069),22007:(50068,91002,50069),22008:(50070,91003,50071),22009:(50070,91003,50071),
    22016:(50039,91007,50049),22017:(50039,91007,50049),22018:(50051,91008,50055),22019:(50051,91008,50055),
    22020:(50016,91011,50018),22021:(50016,91011,50018),22022:(50052,91009,50058),22023:(50052,91009,50058),
    22024:(80013,),22026:(80013,),
    22027:(80005,),22028:(80005,),22029:(80021,),22030:(80021,),22031:(80019,),22032:(80019,),
    22033:(80015,),22034:(80015,),22035:(80016,),22036:(80016,),22037:(20006,),22038:(22011,),22039:(22012,),
    22001:(50075,20011),22003:(50075,20011),22002:(50033,20012),22004:(50033,20012),
}
GROUPS=(94001,94004,94005,94006,94007)


def index(data):
    nodes={};absolute={};groups={}
    def visit(n,x=0,y=0,group=None):
        if not isinstance(n,dict):return
        pos=n.get('position',{});left=x+pos.get('left',0);top=y+pos.get('top',0)
        ident=n.get('id')
        if ident is not None:
            nodes[ident]=n;absolute[ident]=(left,top,pos.get('width',0),pos.get('height',0))
            if ident in GROUPS:group=ident
            if group is not None:groups[ident]=group
        for k,v in n.items():
            if isinstance(v,dict) and '__' in k:visit(v,left,top,group)
            elif k=='radiobuttons':
                for child in v:visit(child,left,top,group)
    visit(data)
    return nodes,absolute,groups


def border(size,editing=False):
    im=Image.new('RGBA',size);d=ImageDraw.Draw(im);w,h=size;thick=3 if editing else 2
    d.rectangle((0,0,w-1,h-1),outline=(238,71,44,255),width=thick)
    d.line((1,1,1,h-2),fill=(255,199,112,255),width=thick)
    return im


def apply(tree):
    ui=Path(tree)/'ui';changes=[];assets=set();pending=[]
    for path in sorted(ui.glob('settings*.ftu')):
        doc=ftu.decode(path);nodes,absolute,groups=index(doc.data)
        for ident,targets in TARGETS.items():
            n=nodes[ident];group=groups[ident];gx,gy,gw,gh=absolute[group]
            primary=path.name=='settings.ftu'
            # Resolution-specific activities reuse ordinary label IDs with
            # different meanings. Never apply primary-ID geometry to them.
            rects=[absolute[t] for t in targets] if primary else [absolute[ident]]
            # Lists/date fields need their exact rectangle; row controls need
            # padding around the actual label, slider and numeric readout.
            # Even a single date/list control can be painted AFTER the radio
            # group. Leave a small outside gutter, otherwise its opaque skin
            # would cover an exactly coincident focus border again.
            padx,pady=((8,10) if len(targets)>1 else (4,4)) if primary else (0,0)
            left=max(gx,min(r[0] for r in rects)-padx);top=max(gy,min(r[1] for r in rects)-pady)
            right=min(gx+gw,max(r[0]+r[2] for r in rects)+padx)
            bottom=min(gy+gh,max(r[1]+r[3] for r in rects)+pady)
            if right<=left or bottom<=top:raise ValueError((path.name,ident,'Invalid focus bounds'))
            w,h=right-left,bottom-top;edit=n.get('caption','').endswith('F')
            if not primary:
                left,top,w,h=absolute[ident];right,bottom=left+w,top+h
            resource=f'id6/r47/focus-{w}x{h}-{"edit" if edit else "nav"}.png'
            if resource not in assets:
                dest=ui/resource;dest.parent.mkdir(parents=True,exist_ok=True);border((w,h),edit).save(dest,optimize=True);assets.add(resource)
            n['position']={'left':left-gx,'top':top-gy,'width':w,'height':h}
            n['picTab']={k:(resource if v else v) for k,v in n['picTab'].items()}
            clipped=any(r[0]<gx or r[1]<gy or r[0]+r[2]>gx+gw or r[1]+r[3]>gy+gh for r in rects)
            changes.append(dict(layout=path.name,id=ident,group=group,targets=list(targets) if primary else [],resource=resource,editing=edit,
                                preexisting_target_outside_group=clipped))
        pending.append((path,ftu.encode(doc)))
    if len(changes)!=6*len(TARGETS):raise ValueError('Unexpected settings coverage')
    # Write only after every layout has validated. A failed schema check does
    # not leave a half-written FTU; generated unreferenced borders are harmless.
    for path,data in pending:path.write_bytes(data)
    return dict(layouts=6,states=len(changes),assets=sorted(assets),decorations=changes,
                changed_input_regions=False,changed_callbacks=False)
