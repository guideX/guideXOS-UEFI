"""Apply the Phase 26 native adaptations and replace resolver log calls with traps.

Only the five calls to the measured observation helper in FixupMethodCell
are replaced. Each trap keeps the original five-byte instruction footprint.
The kernel derives the event from its address and checks the saved argument.
"""
import hashlib
import json
import re
import struct
import subprocess
from pathlib import Path

root = Path(__file__).resolve().parents[2]
out = root / 'out/recovery4r5r7r1r1/gs-protected'
work = out / 'workload-4'
dest = out / 'final-image-4'
if dest.exists():
    raise SystemExit('Refusing to replace final image')
image = bytearray((work / 'publish/guideXOS.ExperimentalResolver.exe').read_bytes())
rows = []
for line in (work / 'guidexos.map').read_text(encoding='utf-8-sig').splitlines():
    f = line.split()
    if len(f) >= 3 and re.fullmatch(r'[0-9a-fA-F]{4}:[0-9a-fA-F]{8}', f[0]) and re.fullmatch(r'[0-9a-fA-F]{16}', f[2]):
        rows.append((f[1], int(f[2], 16)))

def address(suffix):
    found = [a for n, a in rows if n.startswith('S_P_CoreLib_') and n.endswith(suffix)]
    if len(found) != 1:
        raise ValueError('Ambiguous symbol ' + suffix)
    return found[0]

pe = struct.unpack_from('<I', image, 0x3c)[0]
opt = pe + 24
base = struct.unpack_from('<Q', image, opt + 24)[0]
count = struct.unpack_from('<H', image, pe + 6)[0]
table = opt + struct.unpack_from('<H', image, pe + 20)[0]
sections = []
entry = base + struct.unpack_from('<I', image, opt + 16)[0]
if [a for n, a in rows if n == 'ExperimentalEntry'] != [entry]:
    raise ValueError('Experimental cookie initialization is not the PE entry')
for i in range(count):
    p = table + 40 * i
    name = bytes(image[p:p+8]).rstrip(b'\0')
    size, rva, rawsize, raw = struct.unpack_from('<IIII', image, p + 8)
    sections.append((name, size, rva, rawsize, raw))

def offset(va, length):
    for _, _, rva, size, raw in sections:
        delta = va - base - rva
        if 0 <= delta and delta + length <= size:
            return raw + delta
    raise ValueError('Address outside file-backed sections')

def unique(pattern):
    at = image.find(pattern)
    if at < 0 or image.find(pattern, at + 1) >= 0:
        raise ValueError('Missing or ambiguous Phase 26 patch')
    return at

managed = [s for s in sections if s[0] == b'.__manag']
if len(managed) != 1:
    raise ValueError('Missing managed section')
_, size, rva, _, _ = managed[0]
for pattern, target in ((bytes.fromhex('488d157dfbffff'), rva),
                        (bytes.fromhex('4c8d0597fbffff'), rva + size)):
    at = unique(pattern)
    section = next(s for s in sections if s[4] <= at < s[4] + s[3])
    instruction_rva = section[2] + at - section[4]
    struct.pack_into('<i', image, at + 3, target - instruction_rva - 7)
at = unique(bytes.fromhex('488b142500000000'))
image[at:at+8] = bytes.fromhex('4889c29090909090')

start = address('InteropHelpers__FixupMethodCell')
helper = address('InteropHelpers__ExperimentalObserve')
end = min(a for _, a in rows if a > start)
dis = subprocess.check_output([r'C:\mingw64\bin\objdump.exe', '-d', '-M', 'intel',
    '--no-show-raw-insn', f'--start-address={start:#x}', f'--stop-address={end:#x}',
    str(work / 'publish/guideXOS.ExperimentalResolver.exe')], text=True)
sites = []
for line in dis.splitlines():
    m = re.match(r'\s*([0-9a-fA-F]+):\s*call\s+(?:0x)?([0-9a-fA-F]+)\s*$', line)
    if m and int(m[2], 16) == helper:
        va = int(m[1], 16)
        pos = offset(va, 5)
        if image[pos] != 0xe8 or va + 5 + struct.unpack_from('<i', image, pos + 1)[0] != helper:
            raise ValueError('Unexpected resolver call encoding')
        sites.append(va)
        image[pos:pos+5] = bytes.fromhex('cc90909090')
if len(sites) != 5:
    raise ValueError(f'Expected five resolver observation sites, found {len(sites)}')
dest.mkdir()
(dest / 'guideXOS.ExperimentalResolver.exe').write_bytes(image)
(dest / 'sites.json').write_text(json.dumps({'imageSha256': hashlib.sha256(image).hexdigest().upper(),
    'sites': [hex(a) for a in sites], 'allowedCodes': [[2,7],[3,8],[4,9],[5],[10]]}, indent=2) + '\n')
print('Finalized resolver sites', [hex(a) for a in sites])
