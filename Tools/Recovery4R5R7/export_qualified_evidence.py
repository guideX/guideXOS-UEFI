"""Export evidence for the repeated-failure candidate without replacing prior evidence."""
import shutil
from pathlib import Path

root = Path(__file__).resolve().parents[2]
out = root / 'out/recovery4r5r7'
dest = root / 'docs/evidence/recovery4r5r7/qualified'
if dest.exists():
    raise SystemExit('Refusing to replace existing review evidence')
dest.mkdir(parents=True)
files = {
    'source-evidence-qualified.json': 'source-evidence.json',
    'runtime-replay-comparison.json': 'runtime-replay-comparison.json',
    'generated-input-inventory.json': 'generated-input-inventory.json',
    'kernel-build-evidence.json': 'kernel-build-evidence.json',
    'kernel-qualified-3-references.json': 'kernel-references.json',
    'kernel-compile-items.json': 'kernel-compile-items.json',
    'corelib-compile-items.json': 'corelib-compile-items.json',
    'package-qualified-2/package-evidence.json': 'package-evidence.json',
    'package-qualified-2/rdsk-inventory.json': 'rdsk-inventory.json',
    'package-qualified-2/managed-audit.csv': 'managed-audit.csv',
    'compiled-path-qualified/compiled-path.json': 'compiled-path.json',
    'compiled-path-qualified/FixupMethodCell.disasm.txt': 'FixupMethodCell.disasm.txt',
    'compiled-path-qualified/ResolvePInvokeSlow.disasm.txt': 'ResolvePInvokeSlow.disasm.txt',
    'experimental-diagnostic.disasm.txt': 'experimental-diagnostic.disasm.txt',
    'kernel-qualified-3-reader.disasm.txt': 'experimental-reader.disasm.txt',
    'production-phase26-reader.disasm.txt': 'production-reader.disasm.txt',
    'qualified-workload.disasm.txt': 'qualified-workload.disasm.txt',
    'qualified-workload.json': 'qualified-workload.json',
    'inherited-shim.disasm.txt': 'inherited-shim.disasm.txt',
    'inherited-shim-review.json': 'inherited-shim-review.json',
}
for source, target in files.items():
    shutil.copyfile(out / source, dest / target)
print('Exported', len(files), 'files to', dest)
