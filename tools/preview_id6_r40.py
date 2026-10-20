"""Render actual draft assets; not a device screenshot or a packaged IMG."""
from pathlib import Path
from sim.id6_approved_render import home
from tools.preview_id6_r39 import compose


def export(tree,output):
    tree=Path(tree);output=Path(output);output.mkdir(parents=True,exist_ok=True)
    for name,ident in [('navigation',30003),('connections',30002),('media',30004)]:
        home(tree,ident,focus='none').save(output/(name+'.png'))
    compose(tree,output/'overview.jpg',back_label='커뮤니티 원본 금속 뒤로 아이콘')
    (output/'PREVIEW-NOTE.txt').write_text(
        'r40 UI-only draft. Actual FTU/PNG assets statically rendered; NOT a device screenshot.\n'
        'Connected/focus states are preview fixtures. No new flashable IMG generated.\n'
        'Community back artwork reused; not an original BMW ID6 card graphic.\n',encoding='utf8')


if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser();p.add_argument('tree');p.add_argument('output');a=p.parse_args();export(a.tree,a.output)
