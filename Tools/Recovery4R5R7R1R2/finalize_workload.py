"""Replace the five CoreLib observer helper calls with bounded int3 sites."""
import hashlib
import json
import re
import struct
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'out/recovery4r5r7r1r2'
WORK = OUT / 'workload-2'
IMAGE = WORK / 'publish/guideXOS.ExperimentalResolver.exe'
DEST = OUT / 'final-image-2'
OBJDUMP = r'C:\mingw64\bin\objdump.exe'


def main():
    if DEST.exists():
        raise SystemExit('Refusing to replace final R1R2 image')
    data = bytearray(IMAGE.read_bytes())
    rows = []
    for line in (WORK / 'guidexos.map').read_text(encoding='utf-8-sig').splitlines():
        fields = line.split()
        if len(fields) >= 3 and re.fullmatch(r'[0-9a-fA-F]{4}:[0-9a-fA-F]{8}', fields[0]) and \
                re.fullmatch(r'[0-9a-fA-F]{16}', fields[2]):
            rows.append((fields[1], int(fields[2], 16)))

    def symbol(suffix):
        found = [address for name, address in rows
                 if name.startswith('S_P_CoreLib_') and name.endswith(suffix)]
        if len(found) != 1:
            raise ValueError('Ambiguous symbol ' + suffix)
        return found[0]

    pe = struct.unpack_from('<I', data, 0x3C)[0]
    opt = pe + 24
    base = struct.unpack_from('<Q', data, opt + 24)[0]
    count = struct.unpack_from('<H', data, pe + 6)[0]
    table = opt + struct.unpack_from('<H', data, pe + 20)[0]
    sections = []
    entry = base + struct.unpack_from('<I', data, opt + 16)[0]
    if [address for name, address in rows if name == 'ExperimentalEntry'] != [entry]:
        raise ValueError('Experimental cookie initializer is not PE entry')
    for index in range(count):
        at = table + 40 * index
        name = bytes(data[at:at + 8]).rstrip(b'\0')
        virtual_size, rva, raw_size, raw = struct.unpack_from('<IIII', data, at + 8)
        sections.append((name, virtual_size, rva, raw_size, raw))

    def file_offset(address, length):
        for _, _, rva, size, raw in sections:
            delta = address - base - rva
            if 0 <= delta and delta + length <= size:
                return raw + delta
        raise ValueError('Address outside a file-backed section')

    def unique(pattern):
        at = data.find(pattern)
        if at < 0 or data.find(pattern, at + 1) >= 0:
            raise ValueError('Missing or ambiguous NativeAOT patch')
        return at

    managed = [section for section in sections if section[0] == b'.__manag']
    if len(managed) != 1:
        raise ValueError('Missing managed section')
    _, size, rva, _, _ = managed[0]
    for pattern, target in ((bytes.fromhex('488d157dfbffff'), rva),
                            (bytes.fromhex('4c8d0597fbffff'), rva + size)):
        at = unique(pattern)
        section = next(s for s in sections if s[4] <= at < s[4] + s[3])
        instruction_rva = section[2] + at - section[4]
        struct.pack_into('<i', data, at + 3, target - instruction_rva - 7)
    at = unique(bytes.fromhex('488b142500000000'))
    data[at:at + 8] = bytes.fromhex('4889c29090909090')

    start = symbol('InteropHelpers__FixupMethodCell')
    helper = symbol('InteropHelpers__ExperimentalObserve')
    end = min(address for _, address in rows if address > start)
    dis = subprocess.check_output([OBJDUMP, '-d', '-M', 'intel', '--no-show-raw-insn',
        f'--start-address={start:#x}', f'--stop-address={end:#x}', str(IMAGE)], text=True)
    sites = []
    for line in dis.splitlines():
        match = re.match(r'\s*([0-9a-fA-F]+):\s*call\s+(?:0x)?([0-9a-fA-F]+)\s*$', line)
        if not match or int(match[2], 16) != helper:
            continue
        address = int(match[1], 16)
        at = file_offset(address, 5)
        if data[at] != 0xE8 or address + 5 + struct.unpack_from('<i', data, at + 1)[0] != helper:
            raise ValueError('Unexpected resolver observer call encoding')
        sites.append(address)
        data[at:at + 5] = bytes.fromhex('cc90909090')
    if len(sites) != 5 or len(set(sites)) != 5:
        raise ValueError('Expected five unique resolver observer sites')

    DEST.mkdir()
    final = DEST / IMAGE.name
    final.write_bytes(data)
    record = {'imageSha256': hashlib.sha256(data).hexdigest().upper(),
              'sites': [hex(address) for address in sites],
              'allowedCodes': [[2, 7], [3, 8], [4, 9], [5], [10]]}
    (DEST / 'sites.json').write_text(json.dumps(record, indent=2) + '\n')
    print('Final R1R2 image', record['imageSha256'])


if __name__ == '__main__':
    main()
