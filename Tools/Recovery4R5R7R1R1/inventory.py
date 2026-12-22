"""Recover linked R7 handler calls from COFF relocations and PE bytes."""
import collections
import hashlib
import json
import re
import struct
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
R7 = ROOT / 'out/recovery4r5r7'
SDK = R7 / 'managed-proof-6/packages-cache/runtime.guidexos-x64.microsoft.dotnet.ilcompiler/9.0.0/sdk'
IMAGE = R7 / 'qualified-image/guideXOS.ExperimentalResolver.exe'
MAP = R7 / 'managed-proof-6/guidexos.map'
OBJ = R7 / 'managed-proof-6/obj/Release/net9.0/guidexos-x64/native/guideXOS.ExperimentalResolver.obj'
OUT = ROOT / 'docs/evidence/recovery4r5r7r1r1'
TARGETS = ('__security_check_cookie', '__report_rangecheckfailure', '__GSHandlerCheck')


def digest(data):
    return hashlib.sha256(data).hexdigest().upper()


def objects(data):
    if not data.startswith(b'!<arch>\n'):
        yield 'standalone', data
        return
    pos = 8
    names = b''
    while pos < len(data):
        header = data[pos:pos + 60]
        if len(header) != 60 or header[58:] != b'`\n':
            raise ValueError('Invalid archive header')
        size = int(header[48:58])
        name = header[:16].decode('ascii').strip()
        body = data[pos + 60:pos + 60 + size]
        if len(body) != size:
            raise ValueError('Truncated archive')
        pos += 60 + size + (size & 1)
        if name == '//':
            names = body
        elif name not in ('/', '/SYM64/'):
            if name.startswith('/') and name[1:].isdigit():
                name = names[int(name[1:]):].split(b'\0', 1)[0].split(b'\n', 1)[0].rstrip(b'/').decode(errors='replace')
            yield name.rstrip('/'), body


def coff_references(data, targets):
    if len(data) < 20 or struct.unpack_from('<H', data)[0] != 0x8664:
        return
    _, nsec, _, symoff, nsym, opt, _ = struct.unpack_from('<HHIIIHH', data)
    if not symoff or symoff + nsym * 18 + 4 > len(data):
        raise ValueError('Invalid COFF symbols')
    strings = data[symoff + nsym * 18:]

    def name(raw):
        if raw[:4] == bytes(4):
            offset = struct.unpack_from('<I', raw, 4)[0]
            return strings[offset:].split(b'\0', 1)[0].decode(errors='replace')
        return raw.split(b'\0', 1)[0].decode(errors='replace')

    symbols = {}
    sections = collections.defaultdict(list)
    i = 0
    while i < nsym:
        raw, value, section, typ, storage, aux = struct.unpack_from('<8sIhHBB', data, symoff + i * 18)
        symbol = name(raw)
        symbols[i] = symbol
        if section > 0 and storage in (2, 3) and not symbol.startswith('.'):
            sections[section].append((symbol, value))
        i += 1 + aux
    for section in range(1, nsec + 1):
        off = 20 + opt + (section - 1) * 40
        rawsize, rawptr, relptr = struct.unpack_from('<III', data, off + 16)
        nrel = struct.unpack_from('<H', data, off + 32)[0]
        for j in range(nrel):
            at, index, typ = struct.unpack_from('<IIH', data, relptr + j * 10)
            target = symbols.get(index)
            if target not in targets or typ != 4:
                continue
            if not (0 < at < rawsize) or data[rawptr + at - 1] != 0xe8:
                continue
            preceding = [(n, v) for n, v in sections[section] if v <= at - 1]
            nearest = max((v for _, v in preceding), default=-1)
            yield target, at - 1, [(n, v) for n, v in preceding if v == nearest]


def main():
    image = IMAGE.read_bytes()
    if digest(image) != 'F697FEA7E7093950F088F12F95657BE2C423E827372CE6E9897770D687D330E7':
        raise ValueError('Unexpected retained image')
    symbols = {}
    for line in MAP.read_text(encoding='utf-8-sig').splitlines():
        f = line.split()
        if len(f) >= 3 and re.fullmatch(r'[0-9a-fA-F]{4}:[0-9a-fA-F]{8}', f[0]) and re.fullmatch(r'[0-9a-fA-F]{16}', f[2]):
            symbols[f[1]] = int(f[2], 16)
    pe = struct.unpack_from('<I', image, 60)[0]
    opt = pe + 24
    base = struct.unpack_from('<Q', image, opt + 24)[0]
    nsec = struct.unpack_from('<H', image, pe + 6)[0]
    optsize = struct.unpack_from('<H', image, pe + 20)[0]
    ranges = []
    for i in range(nsec):
        vsize, rva, size, raw = struct.unpack_from('<IIII', image, opt + optsize + 40 * i + 8)
        ranges.append((rva, size, raw))

    def read(va, size):
        rva = va - base
        for start, length, raw in ranges:
            if start <= rva and rva + size <= start + length:
                return image[raw + rva - start:raw + rva - start + size]
        raise ValueError('Unbacked address')

    dis = subprocess.check_output([r'C:\mingw64\bin\objdump.exe', '-d', '-M', 'intel',
                                   '--no-show-raw-insn', str(IMAGE)], text=True)
    folded = symbols['__security_check_cookie']
    aliases = {name for name, address in symbols.items() if address == folded}
    calls = {}
    for line in dis.splitlines():
        m = re.match(r'\s*([0-9a-f]+):\s+call\s+0x([0-9a-f]+)\b', line)
        if m and int(m[2], 16) == folded:
            calls[int(m[1], 16)] = []
    sources = [SDK / 'Runtime.WorkstationGC.lib', OBJ, SDK / 'bootstrapper.obj']
    for path in sources:
        for member, body in objects(path.read_bytes()):
            for target, offset, functions in coff_references(body, aliases):
                for name, value in functions:
                    if name not in symbols or value > offset:
                        continue
                    site = symbols[name] + offset - value
                    if site not in calls:
                        continue
                    code = read(site, 5)
                    if code[0] != 0xe8 or site + 5 + struct.unpack_from('<i', code, 1)[0] != symbols[target]:
                        continue
                    calls[site].append({'symbol': target, 'function': name, 'input': path.name,
                                        'member': member, 'sectionOffset': offset})
    exc_rva, exc_size = struct.unpack_from('<II', image, opt + 112 + 3 * 8)
    if exc_size % 12:
        raise ValueError('Invalid exception directory')
    unwind = []
    for begin, end, info in struct.iter_unpack('<III', read(base + exc_rva, exc_size)):
        header = read(base + info, 4)
        if header[0] >> 3 & 3:
            handler = struct.unpack('<I', read(base + info + 4 + ((header[2] + 1) & ~1) * 2, 4))[0]
            if base + handler == symbols['__GSHandlerCheck']:
                unwind.append({'begin': hex(base + begin), 'end': hex(base + end),
                               'unwind': hex(base + info), 'handler': '__GSHandlerCheck',
                               'functions': sorted(n for n, a in symbols.items() if a == base + begin),
                               'flags': header[0] >> 3})
    rows = [{'address': hex(site), 'candidates': candidates} for site, candidates in sorted(calls.items())]
    result = {'imageSha256': digest(image), 'mapSha256': digest(MAP.read_bytes()),
              'foldedAliases': sorted(aliases),
              'inputs': {p.name: digest(p.read_bytes()) for p in sources},
              'calls': rows, 'gsUnwind': unwind,
              'limitations': ['COFF candidates require a linked function address and matching PE call target.',
                              'Aliases and folded functions can yield multiple candidates.',
                              'Static sites do not establish execution or complete call graph reachability.']}
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / 'r7-handler-inventory-v4.json'
    encoded = (json.dumps(result, indent=2) + '\n').encode()
    if path.exists() and path.read_bytes() != encoded:
        raise ValueError('Refusing to replace different evidence')
    path.write_bytes(encoded)
    print('Calls', len(rows), 'attributed', sum(bool(r['candidates']) for r in rows),
          'GS unwind', len(unwind), 'symbols', dict(collections.Counter(
              c['symbol'] for r in rows for c in r['candidates'])))


if __name__ == '__main__':
    main()
