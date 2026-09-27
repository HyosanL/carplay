import shutil
import pytest
from PIL import Image
from zkfw import ftu
from mods.id6_theme import walk
from mods.id6_v4 import OTA_TREE, home_layout
from mods.id6_approved import theme
from mods.id6_v5_theme import apply as base
from mods.id6_community_visuals import apply,card,SOURCE,sports_preview


@pytest.fixture(scope='module')
def visual(tmp_path_factory):
    p=tmp_path_factory.mktemp('community-visual')
    shutil.copytree(OTA_TREE/'ui',p/'ui');theme(p);home_layout(p);base(p)
    before={f.name:ftu.decode(f).data for f in (p/'ui').glob('*.ftu')}
    apply(p)
    return p,before


def test_community_source_and_card_geometry():
    assert 'ext_ui' in str(SOURCE)
    for stem in ('home_icon_zlink','home_icon_carlife','carlife','home_icon_carinfo'):
        assert card(stem).size==(320,470)
        assert card(stem,True).tobytes()!=card(stem).tobytes()


def test_widget_ids_and_behavior_preserved(visual):
    p,before=visual
    protected=('caption','id','visible','checked','touchable','max','min','maxValue','minValue','text','format')
    def fields(doc):
        return sorted((str(n.get('id')),str(n.get('caption')),repr({k:n[k] for k in protected if k in n}))
                      for n in walk(doc) if 'id' in n)
    for name,doc in before.items():
        assert fields(doc)==fields(ftu.decode(p/'ui'/name).data),name


def test_actual_back_button_reparented_left(visual):
    p,before=visual
    doc=ftu.decode(p/'ui/settings.ftu').data
    backs=[n for n in doc.values() if isinstance(n,dict) and n.get('caption','').endswith('BackButton')]
    assert len(backs)==1
    n=backs[0];assert 100<=n['position']['left']<180
    assert n['position']['top']>200
    assert (p/'ui'/n['picTab']['pic0']).exists()


def test_sports_is_not_relabelled_live_dashboard(visual):
    p,before=visual
    assert ftu.decode(p/'ui/dash.ftu').data==before['dash.ftu']
    assert sports_preview().size==(1920,720)
