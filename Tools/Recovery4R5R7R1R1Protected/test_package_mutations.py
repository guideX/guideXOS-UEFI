"""Reject changes to each packaged ESP member using an isolated copy."""
import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'out/recovery4r5r7r1r1/gs-protected'
PACKAGE = OUT / 'package-3'
SCRATCH = OUT / 'mutation-test'
SCRATCH.mkdir(exist_ok=False)
esp = SCRATCH / 'ESP'
shutil.copytree(PACKAGE / 'ESP', esp)
command = [sys.executable, '-B', str(ROOT / 'Tools/Recovery4R5R6/qualify_package.py')]
admission = ROOT / 'Tools/Recovery4R5R7R1R1Protected/admission.json'
record = PACKAGE / 'package-evidence.json'


def verify():
    return subprocess.run([*command, str(esp), str(admission), str(record)], cwd=ROOT,
                          capture_output=True, text=True)


if verify().returncode:
    raise ValueError('Unmodified package failed verification')
results = []
for name in ('EFI/BOOT/BOOTX64.EFI', 'kernel.elf', 'ramdisk.img', 'experimental-resolver.json'):
    path = esp / name
    # Only the newly created scratch copy is modified.
    original = path.read_bytes()
    changed = bytearray(original)
    changed[len(changed) // 2] ^= 1
    path.write_bytes(changed)
    result = verify()
    path.write_bytes(original)
    results.append({'member': name, 'rejected': result.returncode != 0})
    if result.returncode == 0:
        raise ValueError('Mutation accepted: ' + name)
if verify().returncode:
    raise ValueError('Restored scratch package failed verification')
(SCRATCH / 'results.json').write_text(json.dumps(results, indent=2) + '\n')
print('Package mutation rejections', len(results), 'PASS')
