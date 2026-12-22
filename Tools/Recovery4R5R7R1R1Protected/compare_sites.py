"""Match each retained call by function and instruction offset in the rebuild."""
import collections
import json
import re
import struct
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
E = ROOT / 'docs/evidence/recovery4r5r7r1r1'
OUT = ROOT / 'out/recovery4r5r7r1r1/gs-protected'


def mapping(path):
    result = {}
    for line in path.read_text(encoding='utf-8-sig').splitlines():
        f = line.split()
        if len(f) >= 3 and re.fullmatch(r'[0-9a-fA-F]{4}:[0-9a-fA-F]{8}', f[0]) and re.fullmatch(r'[0-9a-fA-F]{16}', f[2]):
            result[f[1]] = int(f[2], 16)
    return result


old = mapping(ROOT / 'out/recovery4r5r7/managed-proof-6/guidexos.map')
new = mapping(OUT / 'workload-4/guidexos.map')
data = (OUT / 'final-image-4/guideXOS.ExperimentalResolver.exe').read_bytes()
pe = struct.unpack_from('<I', data, 60)[0]
opt = pe + 24
base = struct.unpack_from('<Q', data, opt + 24)[0]
table = opt + struct.unpack_from('<H', data, pe + 20)[0]
sections = [struct.unpack_from('<IIII', data, table + i * 40 + 8)
            for i in range(struct.unpack_from('<H', data, pe + 6)[0])]


def read(va, length):
    for _, rva, size, raw in sections:
        delta = va - base - rva
        if 0 <= delta and delta + length <= size:
            return data[raw + delta:raw + delta + length]
    return b''


original = json.loads((E / 'r7-handler-inventory-v4.json').read_text())
rows = []
for row in original['calls']:
    matches = []
    for c in row['candidates']:
        function, symbol = c['function'], c['symbol']
        if function not in new or symbol not in new:
            continue
        offset = int(row['address'], 16) - old[function]
        site = new[function] + offset
        code = read(site, 5)
        if len(code) == 5 and code[0] == 0xe8 and site + 5 + struct.unpack_from('<i', code, 1)[0] == new[symbol]:
            matches.append({'symbol': symbol, 'function': function, 'newSite': hex(site),
                            'newDestination': hex(new[symbol])})
    rows.append({'originalSite': row['address'], 'matches': matches})
unwind = []
compiled = json.loads((E / 'protected/compiled-handlers.json').read_text())
new_gs = {entry['begin'] for entry in compiled['gsUnwind']}
for entry in original['gsUnwind']:
    functions = [n for n in entry['functions'] if n in new and hex(new[n]) in new_gs]
    unwind.append({'originalBegin': entry['begin'], 'newFunctions':
                   [{'name': n, 'begin': hex(new[n])} for n in functions]})
result = {'calls': rows, 'gsFunctions': unwind,
          'limits': 'Matching call bytes and function offsets establishes static correspondence. GS records require separate PE unwind verification.'}
path = E / 'protected/rebuilt-site-comparison.json'
encoded = (json.dumps(result, indent=2) + '\n').encode()
if path.exists() and path.read_bytes() != encoded:
    raise ValueError('Refusing to replace different evidence')
path.write_bytes(encoded)
print('Matched', sum(bool(r['matches']) for r in rows), 'of', len(rows),
      'calls and', sum(bool(r['newFunctions']) for r in unwind), 'of', len(unwind), 'GS functions')
