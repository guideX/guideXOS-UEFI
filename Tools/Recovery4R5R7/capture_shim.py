"""Record inherited runtime veneer limitations from the selected workload."""
import hashlib
import json
import re
import subprocess
from pathlib import Path

root = Path(__file__).resolve().parents[2]
out = root / 'out/recovery4r5r7'
image = out / 'qualified-image/guideXOS.ExperimentalResolver.exe'
link_map = out / 'managed-proof-6/guidexos.map'
source = root / 'Tools/Phase23/guidexos_link_shim.cpp'
text = link_map.read_text(encoding='utf-8-sig')
symbols = {}
for name in ('__security_check_cookie', '__report_rangecheckfailure', '__GSHandlerCheck'):
    found = re.findall(r'^\s*[0-9a-fA-F]{4}:[0-9a-fA-F]{8}\s+' + re.escape(name) +
                       r'\s+([0-9a-fA-F]{16})\b', text, re.M)
    if len(set(found)) != 1:
        raise ValueError('Missing or ambiguous ' + name)
    symbols[name] = int(found[0], 16)
objdump = r'C:\mingw64\bin\objdump.exe'
disasm = ''
for name, address in symbols.items():
    disasm += name + '\n' + subprocess.check_output([objdump, '-d', '-M', 'intel',
        f'--start-address={address:#x}', f'--stop-address={address+24:#x}', str(image)], text=True) + '\n'
(out / 'inherited-shim.disasm.txt').write_text(disasm, encoding='utf-8')
sha = lambda b: hashlib.sha256(b).hexdigest().upper()
record = {'status': 'review-required', 'imageSha256': sha(image.read_bytes()),
          'source': source.relative_to(root).as_posix(), 'sourceSha256': sha(source.read_bytes()),
          'symbols': {k: hex(v) for k, v in symbols.items()},
          'finding': 'Inherited source defines no-op security cookie and range failure handlers. Linker folding aliases addresses. Full reachability and security impact require review.',
          'scope': 'Static source and compiled symbol inspection only'}
(out / 'inherited-shim-review.json').write_text(json.dumps(record, indent=2) + '\n', encoding='utf-8')
print('Inherited shim review recorded')
