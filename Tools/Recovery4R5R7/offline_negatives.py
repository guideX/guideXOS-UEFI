"""Exercise package validators on mutations of the measured candidate.

All mutations are in memory except the isolated allowlist test copy.
"""
import hashlib
import json
import subprocess
import sys
import zipfile
from pathlib import Path

root = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(root / 'Tools/Recovery4R5R6'))
import qualify_package as q

out = root / 'out/recovery4r5r7/package-qualified-2'
esp = out / 'ESP'
admission = json.loads((root / 'Tools/Recovery4R5R7/admission.json').read_text(encoding='utf-8-sig'))
record = json.loads((out / 'package-evidence.json').read_text())
entries = q.read_ramdisk(esp / 'ramdisk.img')
exe = entries['Native/guideXOS.Phase26ManagedProof.exe']
gxmi = entries['Native/guideXOS.Phase26ManagedProof.gxmi']
passed = []


def rejects(name, call):
    try:
        call()
    except ValueError:
        passed.append(name)
        return
    raise AssertionError(name + ' was accepted')


def change(data):
    return bytes([data[0] ^ 1]) + data[1:]


q.validate_payload(exe, gxmi, admission)
rejects('changed executable', lambda: q.validate_payload(change(exe), gxmi, admission))
unknown = dict(admission, imageSha256='00' * 32)
rejects('unknown identity', lambda: q.validate_payload(exe, gxmi, unknown))
rejects('changed descriptor', lambda: q.validate_payload(exe, change(gxmi), admission))
wrong = dict(admission, descriptorSha256='00' * 32)
rejects('wrong descriptor identity', lambda: q.validate_payload(exe, gxmi, wrong))
for name in record['espFiles']:
    files = dict(record['espFiles'])
    files[name] = q.sha(change((esp / name).read_bytes()))
    rejects('changed ESP file ' + name, lambda: q.check_files(files, record['espFiles']))

pack = next((root / 'out/recovery4r5r7/runtime-pack-6/packages').glob('runtime.guidexos-x64*.nupkg'))
with zipfile.ZipFile(pack) as z:
    core = z.read('sdk/System.Private.CoreLib.dll')
expected = q.sha(core)
def check_core(data):
    if q.sha(data) != expected:
        raise ValueError('CoreLib identity mismatch')
check_core(core)
rejects('modified CoreLib member', lambda: check_core(change(core)))

# Run the actual managed artifact audit against a changed generated identity.
identity = root / 'guideXOS/obj/ManagedArtifactIdentities.g.cs'
bad = out / 'mutated-identity-word.cs'
source = identity.read_bytes()
import re
match = re.search(rb'ReadU32\(hash, 0\) == (0x[0-9A-Fa-f]{8}U)', source)
if not match:
    raise AssertionError('No generated identity word')
word = match.group(1)
replacement = b'0x00000000U' if word != b'0x00000000U' else b'0x00000001U'
mutated = source[:match.start(1)] + replacement + source[match.end(1):]
if bad.exists() and bad.read_bytes() != mutated:
    raise SystemExit('Refusing to replace a different negative-test artifact')
bad.write_bytes(mutated)
result = subprocess.run([sys.executable, '-B', 'Tools/ManagedArtifacts/managed_artifacts.py',
                         '--ramdisk-source', str(out / 'ramdisk-source/Native'), '--identity-source', str(bad),
                         '--ramdisk-image', str(esp / 'ramdisk.img'), '--expected-version', '1',
                         '--audit-only', '--kernel-built'], cwd=root, capture_output=True, text=True)
if result.returncode == 0:
    raise AssertionError('Modified managed allowlist accepted')
passed.append('modified managed allowlist rejected by audit')
print(json.dumps({'passed': passed, 'scope': 'offline mutations only'}, indent=2))
