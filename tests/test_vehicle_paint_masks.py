import pytest
from PIL import Image
from mods.vehicle_paint_masks import LANDMARKS,make_mask,encode_mask
from mods.id6_vehicle_catalog import MODELS

@pytest.mark.parametrize('model',MODELS)
def test_every_model_has_bounded_body_mask_and_protected_landmarks(model):
    mask,points=make_mask(model,Image.new('RGBA',(378,243),(128,128,128,255)))
    encoded=encode_mask(mask)
    assert len(encoded)==11490 and encoded[:8]==b'ID6M\x7a\x01\xf3\x00'
    for x,y in points:
        bit=y*378+x
        assert not (encoded[8+bit//8]>>(bit%8))&1
    assert sum(bool(p) for p in mask.getdata())>4000

def test_mask_catalog_matches_native_model_selection():
    assert set(LANDMARKS)==set(MODELS)

@pytest.mark.parametrize('model',MODELS)
def test_transparency_and_chrome_never_receive_paint(model):
    with pytest.raises(AssertionError):make_mask(model,Image.new('RGBA',(378,243),(128,128,128,0)))
    with pytest.raises(AssertionError):make_mask(model,Image.new('RGBA',(378,243),(250,250,250,255)))
