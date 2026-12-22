"""Generate kernel site addresses from the finalized, identity-bound image."""
import hashlib
import json
import struct
import re
import subprocess
from pathlib import Path

root = Path(__file__).resolve().parents[2]
out = root / 'out/recovery4r5r7r1r1/gs-protected/final-image-4'
image = (out / 'guideXOS.ExperimentalResolver.exe').read_bytes()
record = json.loads((out / 'sites.json').read_text())
if hashlib.sha256(image).hexdigest().upper() != record['imageSha256']:
    raise SystemExit('Image identity mismatch')
pe = struct.unpack_from('<I', image, 0x3c)[0]
opt = pe + 24
base = struct.unpack_from('<Q', image, opt + 24)[0]
table = opt + struct.unpack_from('<H', image, pe + 20)[0]
sections = []
for i in range(struct.unpack_from('<H', image, pe + 6)[0]):
    p = table + i * 40
    _, rva, size, raw = struct.unpack_from('<IIII', image, p + 8)
    flags = struct.unpack_from('<I', image, p + 36)[0]
    sections.append((rva, size, raw, flags))
sites = [int(s, 16) for s in record['sites']]
codes = record['allowedCodes']
if len(sites) != 5 or len(set(sites)) != 5 or codes != [[2,7],[3,8],[4,9],[5],[10]]:
    raise SystemExit('Unexpected site contract')
symbols = {}
for line in (root / 'out/recovery4r5r7r1r1/gs-protected/workload-4/guidexos.map').read_text(
        encoding='utf-8-sig').splitlines():
    f = line.split()
    if len(f) >= 3 and re.fullmatch(r'[0-9a-fA-F]{4}:[0-9a-fA-F]{8}', f[0]) and re.fullmatch(r'[0-9a-fA-F]{16}', f[2]):
        symbols[f[1]] = int(f[2], 16)
target = symbols['QueryPerformanceFrequency']
pal = symbols['PalGetProcAddress']
dis = subprocess.check_output([r'C:\mingw64\bin\objdump.exe', '-d', '-M', 'intel',
    '--no-show-raw-insn', f'--start-address={sites[1]+5:#x}',
    f'--stop-address={sites[2]:#x}', str(out / 'guideXOS.ExperimentalResolver.exe')], text=True)
if f'call   {pal:#x}' not in dis or not re.search(r'mov\s+r14,rax', dis):
    raise SystemExit('PAL result register contract changed')
for va in sites:
    matches = [(rva, size, raw, flags) for rva, size, raw, flags in sections
               if base + rva <= va and va + 5 <= base + rva + size]
    if len(matches) != 1:
        raise SystemExit('Site outside file-backed section')
    rva, size, raw, flags = matches[0]
    pos = raw + va - base - rva
    if not flags & 0x20000000 or flags & 0x80000000 or image[pos:pos+5] != bytes.fromhex('cc90909090'):
        raise SystemExit('Site must be in read-only executable code')
lines = ['// Generated from the finalized experimental image.\nnamespace guideXOS.Misc {',
         '    internal static class ResolverSiteAddresses {',
         f'        internal const ulong FrequencyTarget = 0x{target:X}UL;',
         '        internal static bool Allows(ulong site, uint code) {']
for va, allowed in zip(sites, codes):
    condition = ' || '.join(f'code == {c}U' for c in allowed)
    lines.append(f'            if (site == 0x{va:X}UL) return {condition};')
lines += ['            return false;', '        }', '    }', '}']
(root / 'Tools/Recovery4R5R7R1R1Protected/ResolverSites.g.cs').write_text('\n'.join(lines) + '\n')
