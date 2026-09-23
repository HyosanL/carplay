import pytest
from PIL import Image

from mods.build_ota_tree import merged_main_ftu, OTA_TREE
from mods.id6_theme import apply_theme, walk, TILES, tile, build
from zkfw import ftu


@pytest.fixture(scope='module')
def themed(tmp_path_factory):
    """Small native test tree: retain all layouts/assets, no 17 MB library needed."""
    import shutil
    dest=tmp_path_factory.mktemp('id6')
    shutil.copytree(OTA_TREE/'ui',dest/'ui')
    (dest/'ui/main.ftu').write_bytes(merged_main_ftu(OTA_TREE)[0])
    before={p.name:ftu.decode(p).data for p in (dest/'ui').glob('*.ftu')}
    apply_theme(dest)
    return dest,before


def functional_shape(value):
    """Ignore only the explicitly allowed presentation changes."""
    if isinstance(value,dict):
        return {k:functional_shape(v) for k,v in value.items()
                if k not in {'backgroundPic','colorTab','fontSize','iconSize','iconTextPadding'}}
    if isinstance(value,list): return [functional_shape(v) for v in value]
    return value


def test_all_layout_ids_positions_actions_and_states_preserved(themed):
    dest,before=themed
    for name,data in before.items():
        after=ftu.decode(dest/'ui'/name).data
        assert functional_shape(data)==functional_shape(after),name


def test_main_is_four_columns_and_original_eight_actions(themed):
    dest,before=themed
    main=ftu.decode(dest/'ui/main.ftu').data
    n=next(n for n in walk(main) if n.get('id')==30001)
    assert n['cols']==4 and n['rows']==1 and len(n['items'])==8
    assert n['iconSize']=={'width':425,'height':580}
    assert [i['text'] for i in n['items']]==['My BMW','Navigation','Connected Drive','Dash Board','Media','EQ','Style','Settings']
    for node in walk(main):
        if node.get('id') in (30001,30002,30003,30004):
            for item in node['items']:
                for rel in item['picTab'].values():
                    assert Image.open(dest/'ui'/rel).size==(425,580)


def test_theme_paths_resolve_and_safety_semantics_preserved(themed):
    dest,before=themed
    for name,data in before.items():
        after=ftu.decode(dest/'ui'/name).data
        for n in walk(after):
            path=n.get('backgroundPic','')
            if path.startswith('/id6/'):
                assert (dest/'ui'/path.lstrip('/')).is_file()
        if name.startswith(('backcarwindow','doorDisplay','airControl','dash','car')):
            assert [n.get('colorTab') for n in walk(data)]==[n.get('colorTab') for n in walk(after)]


@pytest.mark.parametrize('stem',list(TILES))
def test_tile_states_have_same_geometry_and_distinct_selection(stem):
    kind,title,desc=TILES[stem]
    a,b=tile(kind,title,desc),tile(kind,title,desc,True)
    assert a.size==b.size==(425,580)
    assert a.getpixel((20,550))!=b.getpixel((20,550))


def test_builder_refuses_existing_destination(tmp_path):
    marker=tmp_path/'keep.txt'; marker.write_text('keep')
    with pytest.raises(FileExistsError): build(tmp_path,tmp_path/'preview')
    assert marker.read_text()=='keep'
