"""Reject mutations to each managed candidate ESP member."""
import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
PACKAGE = ROOT / 'out/recovery4r5r7r1r4/package-2'
SCRATCH = ROOT / 'out/recovery4r5r7r1r4/package-mutation-test'
ADMISSION = ROOT / 'Tools/Recovery4R5R7R1R2/admission.json'
if SCRATCH.exists():
    raise SystemExit('Refusing to replace existing R1R4 mutation scratch')
SCRATCH.mkdir(parents=True)
esp = SCRATCH / 'ESP'
shutil.copytree(PACKAGE / 'ESP', esp)
command = [sys.executable, '-B',
           str(ROOT / 'Tools/Recovery4R5R6/qualify_package.py')]
evidence = PACKAGE / 'package-evidence.json'


def verify():
    return subprocess.run([*command, str(esp), str(ADMISSION), str(evidence)],
                          cwd=ROOT, capture_output=True, text=True)


if verify().returncode:
    raise SystemExit('Unmodified R1R4 package failed verification')
results = []
for name in ('EFI/BOOT/BOOTX64.EFI', 'kernel.elf', 'ramdisk.img',
             'experimental-resolver.json'):
    path = esp / name
    original = path.read_bytes()
    changed = bytearray(original)
    changed[len(changed) // 2] ^= 1
    path.write_bytes(changed)
    result = verify()
    path.write_bytes(original)
    rejected = result.returncode != 0
    results.append({'member': name, 'rejected': rejected})
    if not rejected:
        raise SystemExit('Package mutation accepted: ' + name)
if verify().returncode:
    raise SystemExit('Restored R1R4 package failed verification')
(SCRATCH / 'results.json').write_text(json.dumps(results, indent=2) + '\n')
print('R1R4 package mutation checks: 4/4 rejected')
