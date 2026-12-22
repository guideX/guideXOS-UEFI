"""Retain measured identities and relevant link-map excerpts."""
import hashlib
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'out/recovery4r5r7r1r1'
GS = OUT / 'gs'
E = ROOT / 'docs/evidence/recovery4r5r7r1r1/protected'


def put(name, data):
    path = E / name
    if path.exists():
        if path.read_bytes() != data:
            raise ValueError('Refusing to replace ' + name)
    else:
        path.write_bytes(data)


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest().upper()


files = {
    'gsObject': OUT / 'gs-pack-protected/gshandler.obj',
    'runtimeArchive': OUT / 'gs-pack-protected/Runtime.WorkstationGC.lib',
    'shimObject': OUT / 'gs-pack-protected/guidexos_experimental_shim.obj',
    'runtimePackage': OUT / 'gs-pack-protected/packages/runtime.guidexos-x64.microsoft.dotnet.ilcompiler.9.0.0.nupkg',
    'fatalObject': OUT / 'fatal-pack-2/gcenv.ee.obj',
    'workload': GS / 'final-image-4/guideXOS.ExperimentalResolver.exe',
    'descriptor': GS / 'final-image-4/guideXOS.ExperimentalResolver.gxmi',
    'kernelPe': GS / 'kernel-sites-3/bin/Release/net7.0/win-x64/native/guideXOS.exe',
    'kernelElf': GS / 'kernel-sites-3/kernel.elf',
    'productionPe': GS / 'production-phase26/bin/Release/net7.0/win-x64/native/guideXOS.exe',
    'workloadMap': GS / 'workload-4/guidexos.map',
    'kernelMap': GS / 'kernel-sites-3/Kernel.map',
    'hostedHarness': OUT / 'protected-hosted/harness.exe',
    'hostedUnwindHarness': OUT / 'gs-hosted-protected/harness.exe',
}
record = {'status': 'unapproved', 'sha256': {n: sha(p) for n, p in files.items()}}
put('identities.json', (json.dumps(record, indent=2) + '\n').encode())
for name in ('record.json',):
    put('gs-pack-' + name, (OUT / 'gs-pack-protected' / name).read_bytes())
    put('fatal-pack-' + name, (OUT / 'fatal-pack-2' / name).read_bytes())
put('gs-pack-invocation.txt', (OUT / 'gs-pack-protected/invocation.txt').read_bytes())
for name in ('package-evidence.json', 'rdsk-inventory.json', 'managed-audit.csv'):
    put(name, (GS / 'package-3' / name).read_bytes())

inventory = json.loads((E.parent / 'r7-handler-inventory-v4.json').read_text())
names = set(inventory['foldedAliases']) | {'__GSHandlerCheck', '__GSHandlerCheckCommon',
    'ExperimentalEntry', 'guidexos_pal_fail_fast'}
for entry in inventory['calls']:
    names.update(c['function'] for c in entry['candidates'])
for entry in inventory['gsUnwind']:
    names.update(entry['functions'])
for label, path in [('original', ROOT / 'out/recovery4r5r7/managed-proof-6/guidexos.map'),
                    ('rebuilt', files['workloadMap'])]:
    lines = []
    for line in path.read_text(encoding='utf-8-sig').splitlines():
        f = line.split()
        if len(f) >= 3 and f[1] in names:
            lines.append(line)
    put(label + '-map-excerpt.txt', ('\n'.join(lines) + '\n').encode())
print(json.dumps(record, indent=2))
