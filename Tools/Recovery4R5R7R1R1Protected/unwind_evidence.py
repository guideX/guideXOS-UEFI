"""Record the x64 unwind headers and handler data for both generations."""
import hashlib
import json
import struct
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
E = ROOT / 'docs/evidence/recovery4r5r7r1r1/protected'
original = json.loads((E.parent / 'r7-handler-inventory-v4.json').read_text())
compiled = json.loads((E / 'compiled-handlers.json').read_text())


def inspect(path, entries, handler):
    data = path.read_bytes()
    pe = struct.unpack_from('<I', data, 60)[0]
    opt = pe + 24
    base = struct.unpack_from('<Q', data, opt + 24)[0]
    table = opt + struct.unpack_from('<H', data, pe + 20)[0]
    sections = [struct.unpack_from('<IIII', data, table + i * 40 + 8)
                for i in range(struct.unpack_from('<H', data, pe + 6)[0])]

    def read(rva, size):
        for _, start, length, raw in sections:
            if 0 <= rva - start and rva - start + size <= length:
                return data[raw + rva - start:raw + rva - start + size]
        raise ValueError('Unbacked unwind data')

    rows = []
    for entry in entries:
        info = int(entry['info'], 16) - base
        header = read(info, 4)
        flags, slots = header[0] >> 3, header[2]
        at = info + 4 + ((slots + 1) & ~1) * 2
        if not flags & 3 or base + struct.unpack('<I', read(at, 4))[0] != handler:
            raise ValueError('Unexpected GS handler')
        rows.append({'begin': entry['begin'], 'info': entry['info'], 'version': header[0] & 7,
                     'flags': flags, 'codeSlots': slots, 'headerAndCodes': read(info, at - info).hex(),
                     'handler': hex(handler), 'followingBytesPrefix': read(at + 4, 12).hex()})
    return {'sha256': hashlib.sha256(data).hexdigest().upper(), 'records': rows}


old = [{**r, 'info': r['unwind']} for r in original['gsUnwind']]
result = {'original': inspect(ROOT / 'out/recovery4r5r7/qualified-image/guideXOS.ExperimentalResolver.exe',
                              old, 0x401000001f1c),
          'rebuilt': inspect(ROOT / 'out/recovery4r5r7r1r1/gs-protected/final-image-4/guideXOS.ExperimentalResolver.exe',
                             compiled['gsUnwind'], int(compiled['handlers']['__GSHandlerCheck']['address'], 16)),
          'note': 'Following bytes are a prefix, not a decoded or independently sized GS payload.'}
path = E / 'unwind-records.json'
encoded = (json.dumps(result, indent=2) + '\n').encode()
if path.exists() and path.read_bytes() != encoded:
    raise ValueError('Refusing to replace evidence')
path.write_bytes(encoded)
print('Unwind records', len(result['original']['records']), len(result['rebuilt']['records']))
