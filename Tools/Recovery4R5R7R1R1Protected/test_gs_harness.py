"""Verify the hosted fixture's actual GS metadata before exercising it."""
import ctypes
import re
import struct
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'out/recovery4r5r7r1r1/gs-hosted-protected'
image = OUT / 'harness.exe'
mapping = (OUT / 'harness.map').read_text(encoding='utf-8-sig')


def address(name):
    found = re.findall(r'^\s*[0-9a-fA-F]{4}:[0-9a-fA-F]{8}\s+' + re.escape(name) +
                       r'\s+([0-9a-fA-F]{16})\b', mapping, re.M)
    if len(found) != 1:
        raise ValueError('Missing or ambiguous symbol ' + name)
    return int(found[0], 16)


trigger = address('?Trigger@@YAX_N@Z')
handler = address('__GSHandlerCheck')
dis = subprocess.check_output([r'C:\mingw64\bin\objdump.exe', '-d', '-M', 'intel',
    '--no-show-raw-insn', f'--start-address={trigger:#x}', f'--stop-address={trigger+128:#x}',
    str(image)], text=True)
buffer = re.search(r'lea\s+rcx,\[rsp\+0x([0-9a-f]+)\]', dis)
cookie_store = re.search(r'mov\s+QWORD PTR \[rsp\+0x([0-9a-f]+)\],rax', dis)
if not buffer or not cookie_store or int(cookie_store[1], 16) - int(buffer[1], 16) != 128:
    raise ValueError('Cookie is not at the verified buffer offset')
if not re.search(r'xor\s+rax,rsp', dis):
    raise ValueError('Missing compiler cookie encoding')

data = image.read_bytes()
pe = struct.unpack_from('<I', data, 60)[0]
opt = pe + 24
base = struct.unpack_from('<Q', data, opt + 24)[0]
table = opt + struct.unpack_from('<H', data, pe + 20)[0]
sections = [struct.unpack_from('<IIII', data, table + i * 40 + 8)
            for i in range(struct.unpack_from('<H', data, pe + 6)[0])]


def read(rva, length):
    for _, start, size, raw in sections:
        if 0 <= rva - start and rva - start + length <= size:
            return data[raw + rva - start:raw + rva - start + length]
    raise ValueError('Unbacked RVA')


exc, size = struct.unpack_from('<II', data, opt + 112 + 3 * 8)
entries = [e for e in struct.iter_unpack('<III', read(exc, size)) if base + e[0] == trigger]
if len(entries) != 1:
    raise ValueError('Missing trigger unwind entry')
info = entries[0][2]
header = read(info, 4)
if header[0] >> 3 & 3 != 3:
    raise ValueError('Trigger lacks exception and unwind handling')
target = struct.unpack('<I', read(info + 4 + ((header[2] + 1) & ~1) * 2, 4))[0]
if base + target != handler:
    raise ValueError('Trigger does not use the selected GS handler')

ctypes.windll.kernel32.SetErrorMode(0x8003)
for mode, expected in [('valid', 0), ('corrupt', 0xc0000409)]:
    p = subprocess.run([str(image), mode], timeout=10, capture_output=True)
    print(mode, hex(p.returncode), 'PASS' if p.returncode == expected else 'FAIL')
    if p.returncode != expected:
        raise SystemExit(1)
