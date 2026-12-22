"""Inspect the final image and compiled security handlers without running it."""
import hashlib
import json
import re
import struct
import subprocess
from pathlib import Path

root = Path(__file__).resolve().parents[2]
out = root / 'out/recovery4r5r7r1r1/gs-protected'
image = out / 'final-image-4/guideXOS.ExperimentalResolver.exe'
data = image.read_bytes()
pe = struct.unpack_from('<I', data, 60)[0]
base = struct.unpack_from('<Q', data, pe + 24 + 24)[0]
entry = base + struct.unpack_from('<I', data, pe + 24 + 16)[0]
rows = []
for line in (out / 'workload-4/guidexos.map').read_text(encoding='utf-8-sig').splitlines():
    f = line.split()
    if len(f) >= 3 and re.fullmatch(r'[0-9a-fA-F]{4}:[0-9a-fA-F]{8}', f[0]) and re.fullmatch(r'[0-9a-fA-F]{16}', f[2]):
        rows.append((f[1], int(f[2], 16)))

def symbol(name):
    values = [a for n, a in rows if n == name]
    if len(values) != 1:
        raise ValueError('Missing or ambiguous symbol ' + name)
    return values[0]

if entry != symbol('ExperimentalEntry'):
    raise ValueError('Cookie initializer is not the image entry')
failure_targets = set()
for name in ('ExperimentalEntry', '__security_check_cookie',
             '__report_rangecheckfailure'):
    start = symbol(name)
    end = min(a for _, a in rows if a > start)
    dis = subprocess.check_output([r'C:\mingw64\bin\objdump.exe', '-d', '-M', 'intel',
        '--no-show-raw-insn', f'--start-address={start:#x}', f'--stop-address={end:#x}', str(image)], text=True)
    if name == 'ExperimentalEntry' and ('rdrand' not in dis or 'cpuid' not in dis):
        raise ValueError('Missing hardware cookie initialization')
    if name == '__security_check_cookie' and ('cmp    rcx,rax' not in dis or
            'test   rax,rax' not in dis or '0xc003' not in dis):
        raise ValueError('Cookie comparison or failure path missing')
    if name in ('__GSHandlerCheck', '__report_rangecheckfailure') and re.search(r'\bret\b', dis):
        raise ValueError('Failure handler unexpectedly returns')
    if name != 'ExperimentalEntry':
        calls = re.findall(r'\bcall\s+(0x[0-9a-f]+)', dis)
        if len(calls) != 1:
            raise ValueError('Unexpected failure path in ' + name)
        failure_targets.add(calls[0])
    (out / (name + '.disasm.txt')).write_text(dis, encoding='utf-8')
if len(failure_targets) != 1:
    raise ValueError('Security handlers do not share the failure path')
gs = symbol('__GSHandlerCheck')
common = symbol('__GSHandlerCheckCommon')
gs_dis = subprocess.check_output([r'C:\mingw64\bin\objdump.exe', '-d', '-M', 'intel',
    '--no-show-raw-insn', f'--start-address={gs:#x}', f'--stop-address={common:#x}', str(image)], text=True)
if f'call   {common:#x}' not in gs_dis or 'mov    eax,0x1' not in gs_dis or 'ret' not in gs_dis:
    raise ValueError('GS handler does not validate and continue search')
record = json.loads((out / 'final-image-4/sites.json').read_text())
if hashlib.sha256(data).hexdigest().upper() != record['imageSha256']:
    raise ValueError('Final image differs from site record')
print('Entry, hardware cookie initialization and image identity verified')
