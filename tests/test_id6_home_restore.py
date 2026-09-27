import shutil
from PIL import Image
from zkfw import ftu
from mods.id6_v4 import OTA_TREE,card,LABELS
from mods.id6_home_restore import restore_home,hide_back_buttons
from mods.id6_community_visuals import backdrop
from mods.id6_theme import walk


def test_restored_home_has_original_art_and_no_power(tmp_path):
    shutil.copytree(OTA_TREE/'ui',tmp_path/'ui');(tmp_path/'ui/id6').mkdir(exist_ok=True)
    restore_home(tmp_path)
    for stem in LABELS:
        lines=('차량 정보','차량 상태 보기') if stem=='home_icon_carinfo' else None
        for state in ('n','s'):
            expected=card(stem,state=='s',lines=lines)
            actual=Image.open(tmp_path/'ui/HomePage'/f'{stem}_{state}.png').convert('RGBA')
            assert actual.tobytes()==expected.tobytes()
    assert (tmp_path/'ui/id6/background.png').read_bytes()==(tmp_path/'ui/id6/home-power.png').read_bytes()


def test_back_buttons_hidden_without_removing_callbacks(tmp_path):
    shutil.copytree(OTA_TREE/'ui',tmp_path/'ui')
    old={p.name:ftu.decode(p).data for p in (tmp_path/'ui').glob('*.ftu')}
    hidden=hide_back_buttons(tmp_path);assert hidden
    for name,doc in old.items():
        for n in walk(doc):
            if n.get('caption','').lower().endswith('backbutton'):
                n['visible']=False;n['touchable']=False
        assert doc==ftu.decode(tmp_path/'ui'/name).data


def test_subpage_no_decorative_rail():
    im=backdrop(sub=True)
    for x in range(48,112):
        assert im.getpixel((x,200))==im.getpixel((x,600))
        assert max(abs(a-b) for a,b in zip(im.getpixel((x,200)),im.getpixel((x+1,200))))<=1
