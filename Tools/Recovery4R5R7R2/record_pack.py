"""Record the private shim substitution without asserting provenance approval."""
import hashlib
import json
from pathlib import Path

root = Path(__file__).resolve().parents[2]
out = root / 'out/recovery4r5r7r2'
manifest = out / 'runtime-pack/guidexos-runtime-pack.manifest.json'
record = json.loads(manifest.read_text(encoding='utf-8-sig'))

def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest().upper()

record['experimentalSecurity'] = {
    'status': 'unapproved',
    'sourceSha256': sha(root / 'Tools/Recovery4R5R7R2/guidexos_experimental_shim.cpp'),
    'objectSha256': sha(out / 'guidexos_experimental_shim.obj'),
    'runtimePackageSha256': sha(out / 'runtime-pack/packages/runtime.guidexos-x64.microsoft.dotnet.ilcompiler.9.0.0.nupkg'),
    'entry': 'ExperimentalEntry',
}
manifest.write_text(json.dumps(record, indent=2) + '\n', encoding='utf-8')
