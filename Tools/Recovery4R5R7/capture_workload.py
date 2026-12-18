"""Inspect the compiled workload's two missing-symbol exception handlers."""
import hashlib
import json
import re
import subprocess
from pathlib import Path

root = Path(__file__).resolve().parents[2]
out = root / 'out/recovery4r5r7'
image = out / 'qualified-image/guideXOS.ExperimentalResolver.exe'
link_map = out / 'managed-proof-6/guidexos.map'
rows = []
for line in link_map.read_text(encoding='utf-8-sig').splitlines():
    fields = line.split()
    if len(fields) >= 3 and re.fullmatch(r'[0-9a-fA-F]{4}:[0-9a-fA-F]{8}', fields[0]) and re.fullmatch(r'[0-9a-fA-F]{16}', fields[2]):
        rows.append((int(fields[2], 16), fields[1]))
start = next(a for a, n in rows if n.endswith('ExperimentalResolver_Program__Main'))
end = min(a for a, _ in rows if a > start)
objdump = r'C:\mingw64\bin\objdump.exe'
disasm = subprocess.check_output([objdump, '-d', '-M', 'intel', '--no-show-raw-insn',
    f'--start-address={start:#x}', f'--stop-address={end:#x}', str(image)], text=True)
instructions = []
for line in disasm.splitlines():
    match = re.match(r'\s*[0-9a-fA-F]+:\s*(\S+)(?:\s+(.*))?$', line)
    if match:
        instructions.append((match[1], (match[2] or '').strip()))
markers = [i for i, (op, args) in enumerate(instructions)
           if op == 'mov' and args == 'ecx,0xc']
if len(markers) != 2:
    raise ValueError('Expected two exception observations')
tail = [(o, a) for o, a in instructions[markers[1]+1:markers[1]+5] if o != 'nop']
if len(tail) < 2 or tail[0][0] != 'call' or tail[1][0] != 'call':
    raise ValueError('Expected a repeated import call after the second observation')
target = tail[1][1]
if sum(op == 'call' and args == target for op, args in instructions) != 2:
    raise ValueError('Expected two calls to the same missing-symbol import')
(out / 'qualified-workload.disasm.txt').write_text(disasm, encoding='utf-8')
record = {'imageSha256': hashlib.sha256(image.read_bytes()).hexdigest().upper(),
          'mainAddress': hex(start), 'rangeEnd': hex(end), 'missingImportCallTarget': target,
          'catchHandlersCallingSameImport': 2, 'scope': 'static disassembly only'}
(out / 'qualified-workload.json').write_text(json.dumps(record, indent=2) + '\n', encoding='utf-8')
print('Compiled workload repeated missing-symbol call verified')
