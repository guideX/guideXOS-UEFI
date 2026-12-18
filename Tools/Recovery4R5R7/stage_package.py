"""Stage and audit a fresh experimental ESP using the supported RDSK builder."""
import hashlib
import json
import shutil
import subprocess
import sys
from pathlib import Path

root = Path(__file__).resolve().parents[2]
out = root / 'out/recovery4r5r7/package-qualified-2'
if out.exists():
    raise SystemExit('Refusing to replace an existing package')
out.mkdir(parents=True)
stage = out / 'ramdisk-source'
esp = out / 'ESP'
shutil.copytree(root / 'out/recovery4r5r6/ramdisk-qualified-source', stage)
esp.mkdir()
admission = root / 'Tools/Recovery4R5R7/admission.json'
record = json.loads(admission.read_text(encoding='utf-8-sig'))
for key, name in [('sourceImage', 'guideXOS.Phase26ManagedProof.exe'),
                  ('sourceDescriptor', 'guideXOS.Phase26ManagedProof.gxmi')]:
    shutil.copyfile(root / record[key], stage / 'Native' / name)
loader = esp / 'EFI/BOOT/BOOTX64.EFI'
loader.parent.mkdir(parents=True)
shutil.copyfile(root / 'out/recovery4r5r6/ESP/EFI/BOOT/BOOTX64.EFI', loader)
shutil.copyfile(root / 'out/recovery4r5r7/kernel-qualified-3/kernel.elf', esp / 'kernel.elf')
configuration = json.loads((root / 'Tools/Recovery4R5R7/experimental-resolver.json').read_text())
(esp / 'experimental-resolver.json').write_text(json.dumps(configuration, indent=2) + '\n')


def run(*args):
    with (out / 'qualification.log').open('ab') as log:
        subprocess.run([sys.executable, '-B', *map(str, args)], cwd=root, check=True,
                       stdout=log, stderr=subprocess.STDOUT)


rdsk = esp / 'ramdisk.img'
run('Tools/ramdisk_builder.py', '--version', '1', stage, rdsk)
run('Tools/Recovery4R5R6/inventory_rdsk.py', stage, rdsk, out / 'rdsk-inventory.json')
run('Tools/ManagedArtifacts/managed_artifacts.py', '--ramdisk-source', stage / 'Native',
    '--identity-source', root / 'guideXOS/obj/ManagedArtifactIdentities.g.cs',
    '--ramdisk-image', rdsk, '--expected-version', '1', '--stage', 'after', '--audit-only',
    '--kernel-built', '--report-csv', out / 'managed-audit.csv')
run('Tools/Recovery4R5R6/qualify_package.py', esp, admission, out / 'package-evidence.json', '--write-record')
run('Tools/Recovery4R5R6/qualify_package.py', esp, admission, out / 'package-evidence.json')
print('Experimental package staged and checked:', out)
