"""Copy measured, unapproved evidence into the review directory."""
import gzip
import hashlib
import shutil
import sys
from pathlib import Path

root = Path(__file__).resolve().parents[2]
out = root / 'out/recovery4r5r7'
final = '--final' in sys.argv
dest = root / 'docs/evidence/recovery4r5r7'
if final:
    dest = dest / 'final'
if dest.exists():
    raise SystemExit('Refusing to replace an existing review directory')
dest.mkdir(parents=True)
files = {
    'source-evidence.json': 'source-evidence.json',
    'runtime-replay-comparison.json': 'runtime-replay-comparison.json',
    'generated-input-inventory.json': 'generated-input-inventory.json',
    'kernel-build-evidence.json': 'kernel-build-evidence.json',
    'kernel-references.json': 'kernel-references.json',
    'package/package-evidence.json': 'package-evidence.json',
    'package/rdsk-inventory.json': 'rdsk-inventory.json',
    'package/managed-audit.csv': 'managed-audit.csv',
    'compiled-path/compiled-path.json': 'compiled-path.json',
    'compiled-path/FixupMethodCell.disasm.txt': 'FixupMethodCell.disasm.txt',
    'compiled-path/ResolvePInvokeSlow.disasm.txt': 'ResolvePInvokeSlow.disasm.txt',
    'experimental-diagnostic.disasm.txt': 'experimental-diagnostic.disasm.txt',
    'kernel-reader.disasm.txt': 'experimental-reader.disasm.txt',
    'production-phase26-reader.disasm.txt': 'production-reader.disasm.txt',
}
if final:
    files.update({
        'source-evidence-final.json': 'source-evidence.json',
        'package-final/package-evidence.json': 'package-evidence.json',
        'package-final/rdsk-inventory.json': 'rdsk-inventory.json',
        'package-final/managed-audit.csv': 'managed-audit.csv',
        'kernel-final-reader.disasm.txt': 'experimental-reader.disasm.txt',
        'kernel-final-references.json': 'kernel-references.json',
        'kernel-compile-items.json': 'kernel-compile-items.json',
    })
    if (out / 'corelib-compile-items.json').is_file():
        files['corelib-compile-items.json'] = 'corelib-compile-items.json'
for src, name in files.items():
    shutil.copyfile(out / src, dest / name)
if not final:
    data = (out / 'runtime-source-inventory.json').read_bytes()
    compressed = gzip.compress(data, mtime=0)
    assert hashlib.sha256(gzip.decompress(compressed)).digest() == hashlib.sha256(data).digest()
    (dest / 'runtime-source-inventory.json.gz').write_bytes(compressed)
print('Review evidence exported to', dest)
