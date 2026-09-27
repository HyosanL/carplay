from pathlib import Path
import shutil
import pytest
from zkfw import ftu
from mods.id6_theme import walk
from mods.id6_gauges import apply, SECONDARY_READOUTS, GAUGE_Y_OFFSET
from mods.id6_gauges import dial_background
from mods.id6_approved import background
from PIL import ImageChops


def test_gauge_captions_removed_from_lower_background():
    box=(250,550,1680,640)
    assert ImageChops.difference(dial_background().crop(box).convert('RGB'),
                                background().crop(box).convert('RGB')).getbbox() is None


def test_footer_hidden_without_removing_native_widgets(tmp_path):
    source=Path('build/id6-v5-r10-open-tree/ui')
    if not source.exists():source=Path('build/id6-v5-r14-final-tree/ui')
    if not source.exists():pytest.skip('build or unpack the release tree first')
    (tmp_path/'ui/dash').mkdir(parents=True)
    layouts=list(source.glob('dash*.ftu'))
    assert len(layouts)>=6
    for p in layouts:shutil.copyfile(p,tmp_path/'ui'/p.name)
    apply(tmp_path)
    for p in layouts:
        old={n['id']:n for n in walk(ftu.decode(p).data) if 'id' in n}
        doc=ftu.decode(tmp_path/'ui'/p.name).data
        new={n['id']:n for n in walk(doc) if 'id' in n}
        assert old.keys()==new.keys()
        for n in new.values():
            if n.get('caption') in SECONDARY_READOUTS:
                assert n['visible'] is False
                assert n['position']['left']>=doc['position']['width']
                assert n['position']['top']>=doc['position']['height']
            elif n.get('caption') in ('speedTextView','rotateTextView'):
                assert n==old[n['id']]
            elif n.get('caption') in ('SpeedDisplayTextView','RotateDisplayTextView'):
                assert n['position']['top']==round((115+GAUGE_Y_OFFSET)*doc['position']['height']/720)
