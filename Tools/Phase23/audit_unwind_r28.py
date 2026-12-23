"""Inspect an on-disk AMD64 PE exception table without executing the image."""
import argparse
from collections import Counter
import hashlib
import json
from pathlib import Path
import re
import struct


def audit(path, map_path=None):
    data = path.read_bytes()
    def u16(offset):
        return struct.unpack_from('<H', data, offset)[0]
    def u32(offset):
        return struct.unpack_from('<I', data, offset)[0]
    if len(data) < 64 or data[:2] != b'MZ':
        raise ValueError('Not a DOS image')
    pe = u32(60)
    if pe + 24 > len(data) or data[pe:pe+4] != b'PE\0\0' or u16(pe+4) != 0x8664:
        raise ValueError('Not an AMD64 PE')
    opt = pe + 24
    opt_size = u16(pe+20)
    if opt_size < 144 or opt + opt_size > len(data) or u16(opt) != 0x20b or u32(opt+108) < 4:
        raise ValueError('Invalid PE32+ optional header')
    table = opt + opt_size
    count = u16(pe+6)
    if not count or count > 96 or table + count*40 > len(data):
        raise ValueError('Invalid section table')
    sections = []
    for i in range(count):
        s = table + i*40
        sections.append((u32(s+12), u32(s+16), u32(s+20)))
    def offset(rva, length):
        matches = [raw + rva - start for start, size, raw in sections
                   if start <= rva and rva-start <= size and length <= size-(rva-start)]
        if len(matches) != 1 or matches[0] + length > len(data):
            raise ValueError(f'Unmapped or ambiguous RVA {rva:#x}+{length:#x}')
        return matches[0]
    rva, size = u32(opt+136), u32(opt+140)
    if not rva or not size or size % 12:
        raise ValueError('Invalid exception directory')
    entries = offset(rva, size)
    ranges = {}
    if map_path:
        base = struct.unpack_from('<Q', data, opt+24)[0]
        symbols = {}
        for line in map_path.read_text(encoding='utf-8-sig', errors='replace').splitlines():
            match = re.search(r'\?(__managedcode_[az]|__unbox_[az])@@\S+\s+([0-9a-fA-F]+)', line)
            if match:
                symbols[match[1]] = int(match[2], 16) - base
        for name in ('__managedcode', '__unbox'):
            if name+'_a' not in symbols or name+'_z' not in symbols or symbols[name+'_a'] >= symbols[name+'_z']:
                raise ValueError('Missing or invalid map range: ' + name)
            ranges[name] = (symbols[name+'_a'], symbols[name+'_z'])
    flags, versions, opcodes = Counter(), Counter(), Counter()
    by_range = {name: Counter() for name in ranges}
    examples = {}
    for i in range(size//12):
        begin, end, unwind = struct.unpack_from('<III', data, entries+i*12)
        if begin >= end or unwind & 3:
            raise ValueError('Invalid runtime function')
        pos = offset(unwind, 4)
        version, flag, slots = data[pos] & 7, data[pos] >> 3, data[pos+2]
        versions[version] += 1
        flags[flag] += 1
        for name, (low, high) in ranges.items():
            if low <= begin < high:
                by_range[name][f'version={version},flags={flag}'] += 1
        examples.setdefault(str(flag), {'beginRva': hex(begin), 'unwindRva': hex(unwind)})
        offset(unwind, 4 + slots*2)
        j = 0
        while j < slots:
            op = data[pos+5+2*j] & 15
            info = data[pos+5+2*j] >> 4
            opcodes[op] += 1
            extra = (1 if info == 0 else 2) if op == 1 else (1 if op in (4, 8) else 2 if op in (5, 9) else 0)
            j += 1 + extra
        if j != slots:
            raise ValueError('Truncated unwind operation')
    return {'path': str(path.resolve()), 'sha256': hashlib.sha256(data).hexdigest().upper(),
            'runtimeFunctions': size//12, 'versions': dict(versions), 'flags': dict(flags),
            'opcodes': dict(opcodes), 'examplesByFlag': examples,
            'ranges': ranges, 'rangeUnwind': by_range}


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('image', type=Path)
    parser.add_argument('--map', type=Path)
    args = parser.parse_args()
    print(json.dumps(audit(args.image, args.map), indent=2))
