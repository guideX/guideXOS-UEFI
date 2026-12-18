"""Inventory retained generated inputs and selected native/compiler files."""
import hashlib
import json
import re
from pathlib import Path

root = Path(__file__).resolve().parents[2]
out = root / 'out/recovery4r5r7'
runtime = out / 'runtime-source'
pack = out / 'runtime-pack-6'
proof = out / 'managed-proof-6'
objects = runtime / 'artifacts/obj'
paths = set((objects / 'nativeaot/System.Private.CoreLib/guidexos.x64.Release').rglob('*.cs'))
paths.update([objects / 'runtime_version.h', objects / '_version.h',
              objects / 'coreclr/guidexos.x64.Release/nativeaot/Runtime/Full/AsmOffsets.cs',
              objects / 'coreclr/guidexos.x64.Release/compile_commands.json',
              objects / 'coreclr/windows.x64.Release/compile_commands.json', runtime / 'global.json'])
paths.update((pack / '_phase26-build').glob('*.cpp'))
paths.update((pack / '_phase26-build').glob('*.obj'))
paths.update((proof / 'packages-cache').rglob('ilc.exe'))
paths.update((proof / 'packages-cache').rglob('*.nupkg'))
for rsp in (next(proof.rglob('link.rsp')), next((out / 'kernel-qualified-3').rglob('link.rsp'))):
    paths.add(rsp)
    for line in rsp.read_text(encoding='utf-8-sig').splitlines():
        match = re.fullmatch(r'"(.+\.(?:obj|lib))"', line, re.I)
        if match and Path(match.group(1)).is_file():
            paths.add(Path(match.group(1)))
missing = [str(p) for p in paths if not p.is_file()]
if missing:
    raise ValueError('Missing generated input: ' + repr(missing))
entries = []
for p in sorted(paths, key=str):
    label = p.relative_to(root).as_posix() if p.is_relative_to(root) else str(p)
    entries.append({'path': label, 'sha256': hashlib.sha256(p.read_bytes()).hexdigest().upper()})
record = {'schema': 'APP_MODEL_RETAINED_GENERATED_INPUTS/v1', 'status': 'provisional-unapproved',
          'scope': 'Retained generated CoreLib files, native overlays, package and response inputs',
          'limitations': 'Compiler source-to-binary reproduction and complete transitive native include closure remain unverified',
          'files': entries}
(out / 'generated-input-inventory.json').write_text(json.dumps(record, indent=2) + '\n', encoding='utf-8')
print('Generated and selected input files:', len(entries))
