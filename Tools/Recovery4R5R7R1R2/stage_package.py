"""Stage and qualify the unapproved R1R2 package offline."""
import json
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'out/recovery4r5r7r1r2/package-2'
ESP_SOURCE = ROOT / 'out/recovery4r5r6/ramdisk-qualified-source'
ADMISSION = ROOT / 'Tools/Recovery4R5R7R1R2/admission.json'
CONFIG = ROOT / 'Tools/Recovery4R5R7R1R2/experimental-resolver.json'


def run(log, *args):
    with log.open('ab') as stream:
        subprocess.run([sys.executable, '-B', *map(str, args)], cwd=ROOT,
                       check=True, stdout=stream, stderr=subprocess.STDOUT)


def main():
    if OUT.exists():
        raise SystemExit('Refusing to replace existing R1R2 package')
    OUT.mkdir(parents=True)
    stage = OUT / 'ramdisk-source'
    esp = OUT / 'ESP'
    shutil.copytree(ESP_SOURCE, stage)
    esp.mkdir()
    admission = json.loads(ADMISSION.read_text(encoding='utf-8-sig'))
    for key, name in [('sourceImage', 'guideXOS.Phase26ManagedProof.exe'),
                      ('sourceDescriptor', 'guideXOS.Phase26ManagedProof.gxmi')]:
        shutil.copyfile(ROOT / admission[key], stage / 'Native' / name)
    loader = esp / 'EFI/BOOT/BOOTX64.EFI'
    loader.parent.mkdir(parents=True)
    shutil.copyfile(ROOT / 'out/recovery4r5r6/ESP/EFI/BOOT/BOOTX64.EFI', loader)
    shutil.copyfile(ROOT / 'out/recovery4r5r7r1r2/kernel-2/kernel.elf',
                    esp / 'kernel.elf')
    shutil.copyfile(CONFIG, esp / 'experimental-resolver.json')
    log = OUT / 'qualification.log'
    rdsk = esp / 'ramdisk.img'
    run(log, 'Tools/ramdisk_builder.py', '--version', '1', stage, rdsk)
    run(log, 'Tools/Recovery4R5R6/inventory_rdsk.py', stage, rdsk,
        OUT / 'rdsk-inventory.json')
    run(log, 'Tools/ManagedArtifacts/managed_artifacts.py',
        '--ramdisk-source', stage / 'Native',
        '--identity-source', ROOT / 'guideXOS/obj/ManagedArtifactIdentities.g.cs',
        '--ramdisk-image', rdsk, '--expected-version', '1', '--stage', 'after',
        '--audit-only', '--kernel-built', '--report-csv', OUT / 'managed-audit.csv')
    run(log, 'Tools/Recovery4R5R6/qualify_package.py', esp, ADMISSION,
        OUT / 'package-evidence.json', '--write-record')
    run(log, 'Tools/Recovery4R5R6/qualify_package.py', esp, ADMISSION,
        OUT / 'package-evidence.json')
    print('Unapproved R1R2 ESP staged:', esp)


if __name__ == '__main__':
    main()
