"""Verify linked security destinations and unwind records without booting."""
import collections
import hashlib
import json
import re
import struct
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'out/recovery4r5r7r1r1/gs-protected'
IMAGE = OUT / 'final-image-4/guideXOS.ExperimentalResolver.exe'
MAP = OUT / 'workload-4/guidexos.map'
EVIDENCE = ROOT / 'docs/evidence/recovery4r5r7r1r1/protected'
data = IMAGE.read_bytes()
pe = struct.unpack_from('<I', data, 60)[0]
opt = pe + 24
base = struct.unpack_from('<Q', data, opt + 24)[0]
for index in (1, 13):
    if any(struct.unpack_from('<II', data, opt + 112 + index * 8)):
        raise ValueError('Unexpected Windows import directory')
table = opt + struct.unpack_from('<H', data, pe + 20)[0]
sections = []
for i in range(struct.unpack_from('<H', data, pe + 6)[0]):
    _, rva, size, raw = struct.unpack_from('<IIII', data, table + i * 40 + 8)
    sections.append((rva, size, raw))


def read(va, size):
    for rva, length, raw in sections:
        offset = va - base - rva
        if 0 <= offset and offset + size <= length:
            return data[raw + offset:raw + offset + size]
    raise ValueError('Unbacked address')


symbols = {}
for line in MAP.read_text(encoding='utf-8-sig').splitlines():
    f = line.split()
    if len(f) >= 3 and re.fullmatch(r'[0-9a-fA-F]{4}:[0-9a-fA-F]{8}', f[0]) and re.fullmatch(r'[0-9a-fA-F]{16}', f[2]):
        symbols[f[1]] = int(f[2], 16)

tool = r'C:\mingw64\bin\objdump.exe'
dis = subprocess.check_output([tool, '-d', '-M', 'intel', '--no-show-raw-insn', str(IMAGE)], text=True)
calls = collections.defaultdict(list)
for line in dis.splitlines():
    m = re.match(r'\s*([0-9a-f]+):\s+call\s+0x([0-9a-f]+)\b', line)
    if m:
        site, target = int(m[1], 16), int(m[2], 16)
        if read(site, 1) != b'\xe8' or site + 5 + struct.unpack('<i', read(site + 1, 4))[0] != target:
            raise ValueError('Disassembly disagrees with image')
        calls[target].append(hex(site))

names = ['__security_check_cookie', '__report_rangecheckfailure', '__GSHandlerCheck', '__GSHandlerCheckCommon',
         '?HandleFatalError@GCToEEInterface@@SAXI@Z']
if len({symbols[n] for n in names}) != len(names):
    raise ValueError('Security destinations unexpectedly folded')
records = {}
for name in names:
    start = symbols[name]
    end = min(a for a in symbols.values() if a > start)
    body = subprocess.check_output([tool, '-d', '-M', 'intel', '--no-show-raw-insn',
        f'--start-address={start:#x}', f'--stop-address={end:#x}', str(IMAGE)], text=True)
    if name.startswith('?HandleFatalError'):
        if f'call   {symbols["guidexos_pal_fail_fast"]:#x}' not in body or re.search(r'\bret\b', body):
            raise ValueError('Fatal policy does not call fail-fast without returning')
    if name == '__security_check_cookie' and not all(x in body for x in ('cmp    rcx,rax', 'test   rax,rax')):
        raise ValueError('Cookie check missing')
    if name == '__GSHandlerCheck' and (f'call   {symbols["__GSHandlerCheckCommon"]:#x}' not in body
            or 'mov    eax,0x1' not in body or 'ret' not in body):
        raise ValueError('GS handler does not validate and continue search')
    if name == '__GSHandlerCheckCommon' and f'jmp    {symbols["__security_check_cookie"]:#x}' not in body:
        raise ValueError('GS common handler does not reach cookie check')
    if name == '__report_rangecheckfailure' and re.search(r'\bret\b', body):
        raise ValueError('Failure handler returns')
    records[name] = {'address': hex(start), 'directCalls': calls[start], 'disassembly': body}

exc, size = struct.unpack_from('<II', data, opt + 112 + 3 * 8)
if size % 12:
    raise ValueError('Invalid exception directory')
unwind = []
for begin, end, info in struct.iter_unpack('<III', read(base + exc, size)):
    header = read(base + info, 4)
    if header[0] >> 3 & 3:
        handler = struct.unpack('<I', read(base + info + 4 + ((header[2] + 1) & ~1) * 2, 4))[0]
        if base + handler == symbols['__GSHandlerCheck']:
            unwind.append({'begin': hex(base + begin), 'end': hex(base + end), 'info': hex(base + info)})

result = {'imageSha256': hashlib.sha256(data).hexdigest().upper(),
          'mapSha256': hashlib.sha256(MAP.read_bytes()).hexdigest().upper(),
          'handlers': records, 'gsUnwind': unwind}
EVIDENCE.mkdir(parents=True, exist_ok=True)
path = EVIDENCE / 'compiled-handlers.json'
encoded = (json.dumps(result, indent=2) + '\n').encode()
if path.exists() and path.read_bytes() != encoded:
    raise ValueError('Refusing to replace evidence')
path.write_bytes(encoded)
print('Direct calls', {n: len(records[n]['directCalls']) for n in names}, 'GS unwind', len(unwind))
