"""Bounded, read-only firmware URL probe; never download full large objects."""
import concurrent.futures
import json
import re
import struct
import urllib.error
import urllib.request

BASE = 'https://szhj-ota.oss-cn-hongkong.aliyuncs.com/'
PATHS = [
    '?list-type=2&prefix=t113-hp%2Fcan&max-keys=100',
    't113-hp/can_tk668_bmw.mce', 't113-hp/can_tk668_bmw-new.mce',
    't113-hp/can_tk668_bmw_hd44.mce', 't113-hp/can_tk668_bmw113.mce',
    't113-hp/can_tk668_bmw123.mce', 't113-hp/can_tk668_bmw.mce.zip',
    't113-hp/can_tk668_bmw.zip', 't113-hp/canUpdate_tk668_bmw.mce',
    't113-hp/mcuUpdate_tk1130_05.mce', 't113-hp/107update.bin',
    't113-hp/ota_version.xml', 't113-hp/ota_version-new.xml',
]


def range_bytes(url, byte_range, limit):
    request = urllib.request.Request(url, headers={'Range': 'bytes=' + byte_range})
    with urllib.request.urlopen(request, timeout=15) as response:
        # Even a server ignoring Range is read only to this limit then closed.
        data = response.read(limit)
        return response.status, dict(response.headers.items()), data


def probe(path):
    try:
        status, headers, data = range_bytes(BASE + path, '0-511', 512)
        content_range = headers.get('Content-Range', '')
        total = int(content_range.rsplit('/', 1)[-1]) if content_range else int(headers.get('Content-Length', 0))
        result = {'path': path, 'status': status, 'total_bytes': total,
                  'last_modified': headers.get('Last-Modified'), 'etag': headers.get('ETag'),
                  'sample_bytes': len(data), 'mce_magic': data[:8] == bytes.fromhex('0400000055aa55aa'),
                  'zip_magic': data.startswith(b'PK\x03\x04')}
        if path.endswith('.xml'):
            result['app_versions'] = re.findall(rb'T113-[0-9-]+', data)
            result['app_versions'] = [v.decode('ascii') for v in result['app_versions']]
        return result
    except urllib.error.HTTPError as error:
        return {'path': path, 'status': error.code}
    except (OSError, ValueError) as error:
        return {'path': path, 'error': str(error)}


def inspect_zip_directory():
    url = BASE + 't113-hp/can_tk668_bmw.mce'
    status, headers, data = range_bytes(url, '-65536', 65536)
    if status != 206 or not headers.get('Content-Range'):
        raise ValueError('Tail Range unsupported; refusing full ZIP download')
    pos = data.rfind(b'PK\x05\x06')
    if pos < 0:
        raise ValueError('ZIP directory footer absent')
    _, disk, start_disk, local_count, count, size, offset, comment = struct.unpack_from('<4s4H2IH', data, pos)
    if disk or start_disk or count != local_count or not 0 < size <= 131072:
        raise ValueError('Unsupported/big ZIP directory')
    status, headers, directory = range_bytes(url, f'{offset}-{offset + size - 1}', size)
    if status != 206 or len(directory) != size:
        raise ValueError('ZIP directory Range mismatch')
    names = []; cursor = 0
    while cursor < len(directory):
        if directory[cursor:cursor + 4] != b'PK\x01\x02':
            raise ValueError('Invalid ZIP directory record')
        length, extra, comment = struct.unpack_from('<HHH', directory, cursor + 28)
        names.append(directory[cursor + 46:cursor + 46 + length].lower())
        cursor += 46 + length + extra + comment
    if len(names) != count:
        raise ValueError('ZIP directory entry count mismatch')
    return {'entries': count, 'directory_bytes': size,
            'pdf_files': sum(name.endswith(b'.pdf') for name in names),
            'firmware_files': sum(name.endswith((b'.mce', b'.bin', b'.hex')) for name in names),
            'note': 'Directory ending .mce/ is not a firmware file. Contents not downloaded.'}


if __name__ == '__main__':
    with concurrent.futures.ThreadPoolExecutor(max_workers=4) as executor:
        results = list(executor.map(probe, PATHS))
    try:
        directory = inspect_zip_directory()
    except (OSError, ValueError) as error:
        directory = {'error': str(error)}
    print(json.dumps({'probes': results, 'zip_directory': directory,
                      'scope': 'Listed names only; AccessDenied listing means undiscovered objects cannot be excluded.'}, indent=2))
