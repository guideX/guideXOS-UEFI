"""Collect selected R28 evidence without altering any retained checkout."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess


def sha(path):
    h = hashlib.sha256()
    with path.open('rb') as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b''):
            h.update(block)
    return h.hexdigest().upper()


def git(root, *args):
    return subprocess.check_output(['git', '--no-optional-locks', '-C', str(root), *args],
                                   text=True).strip()


def main():
    p = argparse.ArgumentParser()
    for arg in ('root', 'original-runtime', 'clone', 'output'):
        p.add_argument('--' + arg, type=Path, required=True)
    p.add_argument('--preserved-checkout', action='append', default=[], metavar='NAME=PATH')
    p.add_argument('--pack-supplement', action='store_true')
    a = p.parse_args()
    root, out = a.root.resolve(), a.output.resolve()
    if out.exists():
        raise SystemExit('Evidence directory already exists')
    out.mkdir(parents=True)
    base = root / 'out/r28'
    selections = [
        'powershell-parse-final.json', 'coff-walk-qualified/probe.json',
        'coff-walk-qualified/compile.log', 'owned-instance-probe/owned-record.json',
        'owned-instance-probe/compile.log', 'owned-registration/run-Debug.log',
        'owned-registration/run-Release.log', 'authentic-final/run-Debug.log',
        'authentic-final/run-Release.log', 'authentic-final/fixture-audit.json',
        'authentic-epilogues-diagnose/run-Debug.log',
        'runtime-stage.json', 'owned-stage.json', 'refreshed-headers.json', 'runtime-build/build-results.json',
        'runtime-build/native-build.log', 'runtime-build/pack-build.log',
        'runtime-build/ilc-build.log', 'rebuild-focused.log', 'ilc-retry/ilc-build.log',
        'final-build-identities-v2.json', 'link-ordinary-final/link-results.json',
        'link-ordinary-final/fixed.log', 'link-ordinary-final/relocatable.log',
        'link-ordinary-final/fixed.rsp', 'link-ordinary-final/relocatable.rsp',
        'link-ordinary-final/target-proof.ilc.rsp', 'link-ordinary-final/ilc.log',
        'link-coff-qualified/link-results.json', 'link-coff-qualified/fixed.log',
        'link-coff-qualified/relocatable.log', 'link-coff-qualified/fixed.rsp',
        'link-coff-qualified/relocatable.rsp', 'regressions-final/results.json',
        'regressions-final/r24.log', 'regressions-final/r25.log',
        'regressions-final/r23-debug.log', 'regressions-final/r23-release.log',
        'regressions-final/eh25.log', 'regressions-final/r26.log',
        'regressions-final/bits27.log', 'regressions-final/transaction27.log',
        'regressions-final/pe27.log', 'regressions-final/consumer27.log',
        'regressions-final/consumer27/run.log',
        'regressions-final/ManagedArtifacts.log', 'regressions-final/Phase19BuildPrerequisites.log',
        'regressions-final/Phase22BuildPrerequisites.log', 'x64-unwind-regression.log',
        'x64-unwind-final.log', 'symbols-qualified/symbol-provenance.log'
    ]
    if a.pack_supplement:
        selections = ['runtime-pack/pack-r28.json', 'pack-build-identities.json']
        for folder in ('pack-link-ordinary', 'pack-link-coff'):
            selections.extend(folder + '/' + name for name in (
                'link-results.json', 'fixed.log', 'relocatable.log', 'fixed.rsp',
                'relocatable.rsp', 'target-proof.ilc.rsp', 'ilc.log'))
    inventory = []
    for name in selections:
        src = base / name
        if not src.is_file():
            raise SystemExit('Missing evidence: ' + name)
        inventory.append({'path': name, 'bytes': src.stat().st_size, 'sha256': sha(src)})
        raw = src.read_bytes()
        encoding = 'utf-16' if raw.startswith((b'\xff\xfe', b'\xfe\xff')) else 'utf-8-sig'
        text = raw.decode(encoding, errors='replace')
        lines = [line.rstrip() for line in text.splitlines()]
        if name.endswith('build.log'):
            lines = ['[Final 200 lines of original log]'] + lines[-200:]
        dest = out / name.replace('/', '__')
        dest.write_text('\n'.join(lines).rstrip('\n') + '\n', encoding='utf-8')
    if a.pack_supplement:
        (out / 'artifacts.json').write_text(json.dumps(inventory, indent=2) + '\n', encoding='utf-8')
        return
    status = git(a.original_runtime, 'status', '--porcelain=v1')
    sources = {}
    for name in ('src/coreclr/nativeaot/Bootstrap/main.cpp',
                 'src/coreclr/nativeaot/Runtime/windows/CoffNativeCodeManager.cpp',
                 'src/coreclr/nativeaot/Runtime/windows/CoffNativeCodeManager.h',
                 'src/coreclr/nativeaot/Runtime/RuntimeInstance.cpp',
                 'src/coreclr/nativeaot/Runtime/RuntimeInstance.h',
                 'src/coreclr/nativeaot/Runtime/guidexos/owned_registration_r28.h',
                 'src/coreclr/nativeaot/Runtime/guidexos/code_registration_r25.h',
                 'src/coreclr/nativeaot/Runtime/guidexos/bounded_gc_bits_r27.h'):
        path = a.clone / name
        if path.is_file():
            sources[name] = sha(path)
    reference = json.loads((root / 'docs/evidence/R27/identities.json').read_text(encoding='utf-8-sig'))
    status_hash = hashlib.sha256(status.encode()).hexdigest().upper()
    preserved = {}
    for entry in a.preserved_checkout:
        name, path = entry.split('=', 1)
        path = Path(path).resolve()
        checkout_status = git(path, 'status', '--porcelain=v1')
        preserved[name] = {'path': str(path), 'commit': git(path, 'rev-parse', 'HEAD'),
                           'statusEntries': len(checkout_status.splitlines()),
                           'statusSha256': hashlib.sha256(checkout_status.encode()).hexdigest().upper()}
    identities = {
        'baselineCommit': git(root, 'rev-parse', 'HEAD'),
        'runtimeCommit': git(a.clone, 'rev-parse', 'HEAD'),
        'originalRuntimeCommit': git(a.original_runtime, 'rev-parse', 'HEAD'),
        'originalRuntimeStatusEntries': len(status.splitlines()),
        'originalRuntimeStatusSha256': status_hash,
        'matchesR27RecordedStatus': status_hash == reference['runtimeStatusSha256'],
        'preservedCheckouts': preserved,
        'sourceSha256': sources,
        'note': 'Log copies are normalized; build logs retain their final 200 lines. Hashes below cover original files.'
    }
    (out / 'identities.json').write_text(json.dumps(identities, indent=2) + '\n', encoding='utf-8')
    (out / 'artifacts.json').write_text(json.dumps(inventory, indent=2) + '\n', encoding='utf-8')
    (out / 'original-runtime-status.txt').write_text(status + '\n', encoding='utf-8')


if __name__ == '__main__':
    main()
