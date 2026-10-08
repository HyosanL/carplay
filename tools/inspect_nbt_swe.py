"""Read-only NBT SWE input inspection; validated PNG carving, not a full decoder.

Only uncompressed XML segments are inspected. Never treats a failed compressed
segment as decoded, executes firmware, or modifies the supplied package.
"""
import argparse
import binascii
import hashlib
import json
import mmap
import re
import struct
import xml.etree.ElementTree as ET
from pathlib import Path

PNG = b'\x89PNG\r\n\x1a\n'
EXPECTED = {'2719': (512983324, 0x920882C2),
            '2720': (758420888, 0xB305E1EA)}


def png_end(data, start, limit):
    """Validate all chunk CRCs through IEND; bound malicious/corrupt lengths."""
    offset = start + 8
    first = True
    while offset + 12 <= limit:
        size = struct.unpack_from('>I', data, offset)[0]
        kind = data[offset + 4:offset + 8]
        end = offset + 12 + size
        if end > limit or size > 32 * 1024 * 1024:
            return None
        if first and (kind != b'IHDR' or size != 13):
            return None
        first = False
        if binascii.crc32(data[offset + 4:end - 4]) & 0xffffffff != struct.unpack_from('>I', data, end - 4)[0]:
            return None
        if kind == b'IEND':
            return end if size == 0 else None
        offset = end
    return None


def inspect(binpath, xmlpath, out):
    if out.exists():
        raise FileExistsError('Use a fresh output directory: ' + str(out))
    root = ET.parse(xmlpath).getroot()
    for element in root.iter():
        element.tag = element.tag.split('}')[-1]
    segments = []
    for segment in root.findall('.//FLASH-SEGMENT'):
        def value(name, default=''):
            return segment.findtext(name, default).strip()
        segments.append(dict(name=value('SHORT-NAME'), long_name=value('LONG-NAME'),
                             start=int(value('SOURCE-START-ADDRESS'), 16),
                             end=int(value('SOURCE-END-ADDRESS'), 16) + 1,
                             status=segment.get('COMPRESSION-STATUS', ''),
                             method=value('COMPRESSION-METHOD')))
    if not segments:
        raise ValueError('No XML flash segments')
    size = binpath.stat().st_size
    digest = hashlib.sha256()
    crc = 0
    with binpath.open('rb') as stream:
        while chunk := stream.read(8 * 1024 * 1024):
            digest.update(chunk)
            crc = binascii.crc32(chunk, crc)
    number = re.search(r'swfl_0000(2719|2720)\.bin\.007_051_002$', binpath.name)
    if number and (size, crc & 0xffffffff) != EXPECTED[number[1]]:
        raise ValueError('Archive entry size/CRC mismatch: ' + binpath.name)
    if any(not 0 <= s['start'] < s['end'] <= size for s in segments):
        raise ValueError('XML segment outside input bounds')
    out.mkdir(parents=True)
    report = dict(input=str(binpath.resolve()), xml=str(xmlpath.resolve()),
                  size=size, sha256=digest.hexdigest(), crc32=f'{crc & 0xffffffff:08X}',
                  segments=segments, resources=[], target_paths=[],
                  limitation='PNG carving only; not an NBT container/Append/scene decoder')
    with binpath.open('rb') as stream, mmap.mmap(stream.fileno(), 0, access=mmap.ACCESS_READ) as data:
        for segment in segments:
            if segment['status'] != 'UNCOMPRESSED':
                segment['inspection'] = 'Needs verified decompression; skipped'
                continue
            start, end = segment['start'], segment['end']
            paths = []
            offset = start
            while (offset := data.find(b'TargetPath=', offset, end)) != -1:
                header_end = min(offset + 2048, end)
                header = data[offset:header_end].split(b'\x04', 1)[0]
                header = header.split(b'\x00', 1)[0].decode('ascii', errors='replace')
                paths.append((offset, header))
                offset += 11
            report['target_paths'].extend(dict(offset=p, header=h) for p, h in paths)
            offset = start
            path_index = -1
            while (offset := data.find(PNG, offset, end)) != -1:
                result = png_end(data, offset, end)
                if result:
                    while path_index + 1 < len(paths) and paths[path_index + 1][0] < offset:
                        path_index += 1
                    payload = data[offset:result]
                    checksum = hashlib.sha256(payload).hexdigest()
                    filename = checksum + '.png'
                    target = out / filename
                    if not target.exists():
                        target.write_bytes(payload)
                    width, height = struct.unpack_from('>II', payload, 16)
                    report['resources'].append(dict(offset=offset, size=len(payload),
                        width=width, height=height, sha256=checksum, file=filename,
                        preceding_header=paths[path_index][1] if path_index >= 0 else '',
                        header_relation='nearest preceding header; not proven file ownership'))
                    offset = result
                else:
                    offset += len(PNG)
    (out / 'inspection.json').write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    print(f"{binpath.name}: CRC_OK PNGS={len(report['resources'])} HEADERS={len(report['target_paths'])}", flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('bin', type=Path)
    parser.add_argument('xml', type=Path)
    parser.add_argument('out', type=Path)
    args = parser.parse_args()
    inspect(args.bin, args.xml, args.out)
