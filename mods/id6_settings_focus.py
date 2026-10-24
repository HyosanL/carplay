"""Keep button labels visible underneath empty rotary confirmation markers."""
from pathlib import Path
from zkfw import ftu


def apply(tree):
    changed=[]
    paired_ids={50030:20041,50003:20007,50004:20008,50001:20001,50034:20004}
    def visit(container,layout):
        if not isinstance(container,dict):return
        children=[v for k,v in container.items() if isinstance(v,dict) and '__' in k]
        buttons=[v for k,v in container.items() if k.startswith('button__') and isinstance(v,dict) and v.get('text')]
        for node in children:
            if node.get('caption','').endswith('ConfirTextView') and not node.get('text') and node.get('backgroundPic'):
                pairs=[b for b in buttons if b.get('id')==paired_ids.get(node.get('id'))]
                if len(pairs)==1:
                    old=node['backgroundPic'];node['backgroundPic']='id6/r38/focus.png'
                    node['position']=dict(pairs[0]['position'])
                    changed.append(dict(layout=layout,marker=node['id'],button=pairs[0]['id'],old_picture=old))
            visit(node,layout)
    for path in sorted((Path(tree)/'ui').glob('settings*.ftu')):
        doc=ftu.decode(path);before=len(changed);visit(doc.data,path.name)
        if len(changed)>before:path.write_bytes(ftu.encode(doc))
    if not changed:raise ValueError('No paired opaque settings focus markers found')
    return dict(markers=changed,fix='transparent outline; original button labels/callbacks/progress retained')
