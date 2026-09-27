import copy
import shutil
from pathlib import Path
import pytest
from zkfw import ftu
from mods.id6_r9_finish import apply,card,KINDS
from mods.id6_gauges import apply as gauges
from mods.id6_theme import walk
from mods.id6_approved import semantic


@pytest.fixture(scope='module')
def theme(tmp_path_factory):
    source=Path('build/id6-v5-r8-final-tree')
    if not source.exists():pytest.skip('r8 comparison tree unavailable')
    root=tmp_path_factory.mktemp('r9');shutil.copytree(source/'ui',root/'ui')
    before={p.name:ftu.decode(p).data for p in (root/'ui').glob('*.ftu')}
    apply(root);gauges(root)
    return root,before


def test_bt_functional_schema_unchanged_except_static_headings(theme):
    root,before=theme
    for filename,old in before.items():
        if not filename.lower().startswith(('bt','calling')):continue
        new=ftu.decode(root/'ui'/filename).data
        old=copy.deepcopy(old);new=copy.deepcopy(new)
        for doc in (old,new):
            for n in walk(doc):
                if n.get('caption') in ('matchTextView','scanDevTextView'):
                    n.pop('text',None);n.pop('visible',None)
        assert semantic(old)==semantic(new),filename


def test_gauges_keep_native_ids_and_numeric_values(theme):
    root,before=theme
    for name,old in before.items():
        if not name.startswith('dash'):continue
        new=ftu.decode(root/'ui'/name).data
        a={n['id']:n for n in walk(old) if 'id' in n}
        b={n['id']:n for n in walk(new) if 'id' in n}
        assert a.keys()==b.keys()
        for ident in (50004,50005):assert a[ident]['text']==b[ident]['text']
        for n in b.values():
            if n.get('backgroundPic'):assert (root/'ui'/n['backgroundPic'].lstrip('/')).exists()
    assert len(list((root/'ui/id6/gauges').glob('speed-*.png')))==131
    assert len(list((root/'ui/id6/gauges').glob('rpm-*.png')))==121


def test_cards_back_route_and_power_unchanged(theme):
    root,before=theme
    assert ftu.decode(root/'ui/main.ftu').data==before['main.ftu']
    assert (root/'ui/id6/background.png').read_bytes()==(root/'ui/id6/home-power.png').read_bytes()
    for stem in KINDS:assert card(stem).size==(320,470)


def test_system_buttons_fit_panel(theme):
    root,_=theme
    nodes={n.get('caption'):n for n in walk(ftu.decode(root/'ui/settings.ftu').data)}
    for cap in ('testButton','mcuUpadate2Button','mcuUpadate3Button','enterFactoryButton','RebootButton','otaButton','linkAdjustButton','resetFactoryButton'):
        p=nodes[cap]['position'];assert p['left']+p['width']<=1280
        assert nodes[cap]['fontSize']>=24
