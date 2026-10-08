"""Fetch selected original PNG resources, never execute upstream code.

Upstream is an NBT EVO J29 extraction, NOT a licensed BMW F20 asset release.
Keep provenance and upstream blob hashes; do not call adapted artwork identical.
"""
import argparse
import hashlib
import json
import io
import zipfile
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.request import Request,urlopen

REPO='FarazzShaikh/j29-supra-id6-assets'
PATTERNS=('widgetasset/hero_', 'widgetasset/pad/', 'widgetasset/pad_date_background/',
          'widgetasset/cursor/', 'widgetasset/checkbox/', 'widgetasset/sliders/',
          'widgetasset/stripline', 'widgetasset/background/', 'widgetasset/backgroundAZList/',
          'widgetasset/id5_sport_instruments/', 'widgetasset/AppleCarPlay_Pad/',
          'assetDB/Domains/Entertainment/DefaultCover/', 'widgetasset/progressbar_player_asset/',
          'widgetasset/equalizer/', 'widgetasset/small_equalizer/')
PATTERNS += ('widgetasset/navi_startup/', 'widgetasset/navi_startup_pad/',
             'widgetasset/connected_drive_pad_mask/')


def read(url):
    with urlopen(Request(url,headers={'User-Agent':'carplay-resource-inspection'}),timeout=60) as r:
        return r.read()


def fetch(dest, *, archive=False):
    dest=Path(dest);dest.mkdir(parents=True,exist_ok=True)
    commit=json.loads(read(f'https://api.github.com/repos/{REPO}/commits/main'))['sha']
    tree=json.loads(read(f'https://api.github.com/repos/{REPO}/git/trees/{commit}?recursive=1'))
    if tree.get('truncated'):raise ValueError('Truncated upstream tree')
    files=[e for e in tree['tree'] if e['path'].endswith('.png') and e['path'].startswith(PATTERNS)]
    upstream=None
    if archive:
        upstream=zipfile.ZipFile(io.BytesIO(read(f'https://codeload.github.com/{REPO}/zip/{commit}')))
        prefix=upstream.namelist()[0]
    def one(e):
        p=dest/e['path'];p.parent.mkdir(parents=True,exist_ok=True)
        data=(p.read_bytes() if p.exists() else upstream.read(prefix+e['path']) if upstream
              else read(f'https://raw.githubusercontent.com/{REPO}/{commit}/{e["path"]}'))
        digest=hashlib.sha1(f'blob {len(data)}\0'.encode()+data).hexdigest()
        if digest!=e['sha']:raise ValueError('Upstream blob mismatch: '+e['path'])
        if not p.exists():p.write_bytes(data)
        return dict(path=e['path'],blob_sha1=digest,sha256=hashlib.sha256(data).hexdigest())
    with ThreadPoolExecutor(max_workers=6) as pool:items=list(pool.map(one,files))
    (dest/'provenance.json').write_text(json.dumps(dict(repository=REPO,commit=commit,
        source='NBT EVO J29 id6l extraction; common resources only; no redistribution license established',files=items),indent=2),encoding='utf-8')
    print(f'VERIFIED_ORIGINAL_PNGS={len(items)} COMMIT={commit}')


if __name__=='__main__':
    ap=argparse.ArgumentParser();ap.add_argument('dest');ap.add_argument('--archive',action='store_true')
    args=ap.parse_args();fetch(args.dest,archive=args.archive)
