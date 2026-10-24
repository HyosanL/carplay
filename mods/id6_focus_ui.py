"""Replace the shared RadioButton artwork with one noninteractive root frame.

Existing IDs, touch routes, slide item order, shortcut and blank layer survive.
This does not change Bluetooth, projection transport, MCU or CAN firmware.
"""
from pathlib import Path

from zkfw import ftu
from mods.id6_theme import walk


def apply(tree):
    paths = sorted((Path(tree) / 'ui').glob('main*.ftu'))
    if not paths:
        raise ValueError('No main layouts')
    for path in paths:
        doc = ftu.decode(path)
        nodes = {n.get('id'): n for n in walk(doc.data)}
        if 800053 in nodes:
            raise ValueError('Focus overlay already exists: ' + str(path))
        assert len(nodes[94001]['radiobuttons']) == 7
        for radio in nodes[94001]['radiobuttons']:
            radio['picTab'] = {'pic2': '/id6/r39/empty.png'}
        # A root control's position is in root coordinates. All existing slide
        # ancestors are checked below; no hidden offset conversion is guessed.
        def ancestors(value, offset=(0, 0)):
            if not isinstance(value, dict):
                return
            if value.get('id') in (30001, 30002, 30003, 30004):
                assert offset == (0, 0), (path.name, value['id'], offset)
            p = value.get('position', {})
            delta = (offset[0] + p.get('left', 0), offset[1] + p.get('top', 0))
            for child in value.values():
                if isinstance(child, dict):
                    ancestors(child, delta)
        ancestors(doc.data)
        main = nodes[30001]
        p, size = main['position'], main['iconSize']
        frame = dict(id=800053, caption='ID6RootJogFocus', visible=False,
                     touchable=False, beepEnable=False, text='', backgroundColor=-1,
                     backgroundPic='id6/r38/focus.png',
                     position=dict(left=p['left'] + (p['width']//main['cols'] - size['width'])//2,
                                   top=p['top'], width=size['width'],
                                   height=round(p['height']*62/570)))
        # Paint above cards/shortcut, but strictly below the opaque blank layer.
        key = next(k for k, n in doc.data.items() if isinstance(n, dict) and n.get('id') == 800016)
        blank = doc.data.pop(key)
        doc.data['button__800053'] = frame
        doc.data[key] = blank
        path.write_bytes(ftu.encode(doc))
    return dict(layouts=len(paths), focus='one root-level noninteractive frame',
                logical_radios='unchanged IDs; transparent picture',
                paired_native_action=45, physical_device_verified=False)
