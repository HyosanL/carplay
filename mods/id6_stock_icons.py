"""User-requested rollback to actual OTA icons, not ID6 redraws."""
import shutil
from PIL import Image
from mods.id6_v4 import OTA_TREE, LABELS, WIDTH, HEIGHT, label


def card(stem,selected=False):
    original=OTA_TREE/'ui/HomePage'/f'{stem}_{"s" if selected else "n"}.png'
    src=Image.open(original).convert('RGBA')
    # Preserve the original illustration's proportions; only fit the 5-column cell.
    src.thumbnail((WIDTH,HEIGHT),Image.Resampling.LANCZOS)
    im=Image.new('RGBA',(WIDTH,HEIGHT),(8,10,12))
    im.alpha_composite(src,((WIDTH-src.width)//2,(HEIGHT-src.height)//2))
    # Korean title remains pinned at the top, not dependent on the native font baseline.
    label(im,LABELS[stem][0],18,18,27,WIDTH-36)
    return im


def restore(tree,*,include_home=True):
    ui=tree/'ui';source=OTA_TREE/'ui'
    if include_home:
        for stem in LABELS:
            for state in ('n','s'):card(stem,state=='s').save(ui/'HomePage'/f'{stem}_{state}.png')
    restored=[]
    # Only icon/illustration files; keep revised layout, rails and flat list surfaces.
    patterns={'setting':['set_'+kind+'_*' for kind in ('light','audio','language','date','back','system')],
              'status':['home_home_*'],
              'MusicPlayer':['music_btn_*','music_title.png','music_artist.png','music_albunm.png','music_defaultcover.png']}
    for folder,globs in patterns.items():
        for pattern in globs:
            for p in (source/folder).glob(pattern):
                if p.is_file():
                    rel=p.relative_to(source);shutil.copyfile(p,ui/rel);restored.append(str(rel))
    return restored
