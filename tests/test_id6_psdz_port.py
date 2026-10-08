import hashlib
import json
import struct
from pathlib import Path
import pytest
from PIL import Image
from mods.id6_psdz_port import Originals,semantics,contained
from zkfw import ftu


def fixture(root,broken=False):
    png=root/'image.png';Image.new('RGBA',(20,10),(110,120,130,255)).save(png)
    raw=png.read_bytes();sha=hashlib.sha256(raw).hexdigest()
    header='TargetPath=/fs/sda0/repository/istep/opt/hmi/ID5/data/ro/bmw/id6l/test/;Name=image.png;Tag=FIL;CPU=Omap;'
    prefix=header.encode()+b'\x04'+struct.pack('<HI',97,len(raw)+(1 if broken else 0))+b'\x01\x00'
    binary=root/'source.bin';binary.write_bytes(prefix+raw)
    for n in ('2719','2720'):
        folder=root/n;folder.mkdir();(folder/(sha+'.png')).write_bytes(raw)
        (folder/'inspection.json').write_text(json.dumps(dict(input=str(binary),resources=[dict(
            preceding_header=header,offset=len(prefix),size=len(raw),sha256=sha,
            file=sha+'.png',width=20,height=10)])))


def test_direct_fil_file_index_is_variable_and_original_is_immutable(tmp_path):
    fixture(tmp_path);before=(tmp_path/'source.bin').read_bytes()
    o=Originals(tmp_path)
    try:assert o.get('test/image.png').size==(20,10)
    finally:o.close()
    assert (tmp_path/'source.bin').read_bytes()==before


def test_nearest_header_is_not_sufficient_ownership(tmp_path):
    fixture(tmp_path,broken=True);o=Originals(tmp_path)
    try:
        with pytest.raises(ValueError,match='FIL-owned'):o.get('test/image.png')
    finally:o.close()


def test_no_bitmap_enlargement_and_functional_fields_not_ignored():
    im=contained(Image.new('RGBA',(20,10),'white'),(200,100))
    assert im.getbbox()==(90,45,110,55)
    a=dict(id=1,visible=False,touchable=True,checked=True,progress=60,min=1,max=100,
           caption='Brightness',position=dict(left=4),text='@brightness',picTab={'pic0':'old.png'})
    b=dict(a,picTab={'pic0':'new.png'})
    assert semantics(a)==semantics(b)
    for k in ('id','visible','touchable','checked','progress','min','max','caption','position','text'):
        c=dict(b);c.pop(k)
        assert semantics(a)!=semantics(c)


@pytest.mark.skipif(not Path('build/id6-r17-psdz-port-final-tree/ui').exists(),reason='local OEM cache not bundled')
def test_port_all_layouts_preserves_functional_tree_and_native_binary():
    old=Path('build/id6-r16-review-final-tree');new=Path('build/id6-r17-psdz-port-final-tree')
    for p in (old/'ui').glob('*.ftu'):
        assert semantics(ftu.decode(p).data)==semantics(ftu.decode(new/'ui'/p.name).data),p.name
    for p in (old/'lib').glob('*'):
        if p.is_file():assert p.read_bytes()==(new/'lib'/p.name).read_bytes()


@pytest.mark.skipif(not Path('build/id6-r17-psdz-port-final/manifest.json').exists(),reason='local OEM cache not bundled')
def test_original_and_generated_art_provenance_are_separate():
    root=Path('build/id6-r17-psdz-port-final-tree/ui')
    m=json.loads(Path('build/id6-r17-psdz-port-final/manifest.json').read_text(encoding='utf-8'))
    assets=m['resources']
    assert {x['file'] for x in assets['generated_art']}=={'android-auto.png','airplay.png'}
    assert any(x['path'].endswith('id6hero_f20.png') for x in assets['original_pngs'])
    assert any(x['path'].endswith('cp_nav_3d_buildings.png') for x in assets['original_pngs'])
    for r in assets['original_pngs']:
        assert hashlib.sha256((root/'id6/psdz-original'/r['path']).read_bytes()).hexdigest()==r['sha256']
    assert len(assets['layouts'])==len(list(root.glob('*.ftu')))
