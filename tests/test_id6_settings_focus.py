from pathlib import Path
import copy
from PIL import Image
from zkfw import ftu
from mods.id6_theme import walk
from mods.id6_settings_focus import apply
from sim.id6_render import native


def test_empty_settings_focus_markers_do_not_hide_button_labels(tmp_path):
    source=Path('build/id6-focus-review-20261024-120312-6a61cb/pack-tree')
    (tmp_path/'ui').mkdir();before={}
    for path in (source/'ui').glob('settings*.ftu'):
        before[path.name]=ftu.decode(path).data;(tmp_path/'ui'/path.name).write_bytes(path.read_bytes())
    report=apply(tmp_path);assert len(report['markers'])==30
    for name,old in before.items():
        changed=ftu.decode(tmp_path/'ui'/name).data;restored=copy.deepcopy(changed)
        a={n.get('id'):n for n in walk(old)}
        for marker in [x for x in report['markers'] if x['layout']==name]:
            node=next(n for n in walk(restored) if n.get('id')==marker['marker'])
            assert node['backgroundPic']=='id6/r38/focus.png' and not node.get('text')
            assert node.get('visible') is False and node.get('touchable') is False
            node['backgroundPic']=a[node['id']]['backgroundPic']
            node['position']=a[node['id']]['position']
        assert restored==old # IDs, commands, visibility and progress semantics unchanged.
    art=Image.open(source/'ui/id6/r38/focus.png').convert('RGBA')
    assert art.getpixel((art.width//2,art.height//2))[3]==0
