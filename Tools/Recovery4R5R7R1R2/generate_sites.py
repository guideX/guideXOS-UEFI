"""Bind the kernel's site table to the finalized resolver image."""
import json
import re
import struct
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'out/recovery4r5r7r1r2'
IMAGE_PATH = OUT / 'final-image-2/guideXOS.ExperimentalResolver.exe'
IMAGE = IMAGE_PATH.read_bytes()
record = json.loads((OUT / 'final-image-2/sites.json').read_text())
if __import__('hashlib').sha256(IMAGE).hexdigest().upper() != record['imageSha256']:
    raise SystemExit('Resolver image identity mismatch')
pe = struct.unpack_from('<I', IMAGE, 0x3C)[0]
opt = pe + 24
base = struct.unpack_from('<Q', IMAGE, opt + 24)[0]
table = opt + struct.unpack_from('<H', IMAGE, pe + 20)[0]
sections = []
for index in range(struct.unpack_from('<H', IMAGE, pe + 6)[0]):
    at = table + index * 40
    _, rva, size, raw = struct.unpack_from('<IIII', IMAGE, at + 8)
    flags = struct.unpack_from('<I', IMAGE, at + 36)[0]
    sections.append((rva, size, raw, flags))
sites = [int(address, 16) for address in record['sites']]
codes = record['allowedCodes']
if len(sites) != 5 or len(set(sites)) != 5 or \
        codes != [[2, 7], [3, 8], [4, 9], [5], [10]]:
    raise SystemExit('Unexpected resolver-site contract')

symbols = {}
map_path = OUT / 'workload-2/guidexos.map'
for line in map_path.read_text(encoding='utf-8-sig').splitlines():
    fields = line.split()
    if len(fields) >= 3 and re.fullmatch(r'[0-9a-fA-F]{4}:[0-9a-fA-F]{8}', fields[0]) and \
            re.fullmatch(r'[0-9a-fA-F]{16}', fields[2]):
        symbols[fields[1]] = int(fields[2], 16)
target = symbols['QueryPerformanceFrequency']
pal = symbols['PalGetProcAddress']
dis = subprocess.check_output([r'C:\mingw64\bin\objdump.exe', '-d', '-M', 'intel',
    '--no-show-raw-insn', f'--start-address={sites[1] + 5:#x}',
    f'--stop-address={sites[2]:#x}', str(IMAGE_PATH)], text=True)
if f'call   {pal:#x}' not in dis or not re.search(r'mov\s+r14,rax', dis):
    raise SystemExit('Resolver PAL call/result-register contract changed')

for address in sites:
    matches = [(rva, size, raw, flags) for rva, size, raw, flags in sections
               if base + rva <= address and address + 5 <= base + rva + size]
    if len(matches) != 1:
        raise SystemExit('Resolver site is outside a file-backed section')
    rva, size, raw, flags = matches[0]
    pos = raw + address - base - rva
    if not flags & 0x20000000 or flags & 0x80000000 or \
            IMAGE[pos:pos + 5] != bytes.fromhex('cc90909090'):
        raise SystemExit('Resolver trap must be read-only executable code')
lines = ['// Generated from finalized R1R2 experimental image.\nnamespace guideXOS.Misc {',
         '    internal static class ResolverSiteAddresses {',
         f'        internal const ulong FrequencyTarget = 0x{target:X}UL;',
         '        internal static bool Allows(ulong site, uint code) {']
for address, allowed in zip(sites, codes):
    condition = ' || '.join(f'code == {code}U' for code in allowed)
    lines.append(f'            if (site == 0x{address:X}UL) return {condition};')
lines += ['            return false;', '        }', '    }', '}']
(ROOT / 'Tools/Recovery4R5R7R1R2/ResolverSites.g.cs').write_text(
    '\n'.join(lines) + '\n', encoding='utf-8')
print('Bound resolver sites:', [hex(address) for address in sites])
