"""Stage the verified R27 runtime overlay into a new independent R28 clone."""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess

COMMIT = '9d5a6a9aa463d6d10b0b0ba6d5982cc82f363dc3'
MANIFEST_HASH = 'ADD700C218342D55CCC14B80850AC9311BF247FFA4498CA315609E2B6C61E64D'
RUNTIME = 'src/coreclr/nativeaot/Runtime'


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest().upper()


def git(root, *args):
    return subprocess.check_output(['git', '-C', str(root), *args], text=True).strip()


def main():
    p = argparse.ArgumentParser()
    for name in ('source', 'clone', 'manifest', 'identities', 'record'):
        p.add_argument('--' + name, required=True, type=Path)
    a = p.parse_args()
    source, clone = a.source.resolve(), a.clone.resolve()
    if source == clone or source in clone.parents or clone in source.parents or a.record.exists():
        raise SystemExit('Independent clone and new record required')
    if not (clone / '.git').is_dir() or git(source, 'rev-parse', 'HEAD') != COMMIT or git(clone, 'rev-parse', 'HEAD') != COMMIT:
        raise SystemExit('Runtime identity mismatch')
    if git(clone, 'status', '--porcelain', '--untracked-files=all'):
        raise SystemExit('Clone must be clean')
    if digest(a.manifest) != MANIFEST_HASH:
        raise SystemExit('Unexpected overlay manifest')
    identities = json.loads(a.identities.read_text(encoding='utf-8-sig'))
    entries = {e['path']: e['sha256'] for e in json.loads(a.manifest.read_text(encoding='utf-8-sig'))}
    entries.update({RUNTIME + '/' + name: sha for name, sha in identities['stagedRuntimeFiles'].items()})
    copies = []
    for name, expected in entries.items():
        relative = Path(name)
        src, dst = (source / relative).resolve(), (clone / relative).resolve()
        if relative.is_absolute() or '..' in relative.parts or source not in src.parents or clone not in dst.parents:
            raise SystemExit('Invalid overlay path')
        if digest(src) != expected:
            raise SystemExit('Overlay hash mismatch: ' + name)
        copies.append((src, dst, expected))
    for src, dst, expected in copies:
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(src, dst)
        if digest(dst) != expected:
            raise SystemExit('Copy verification failed: ' + str(dst))
    a.record.parent.mkdir(parents=True, exist_ok=True)
    a.record.write_text(json.dumps({'runtimeCommit': COMMIT, 'source': str(source),
        'clone': str(clone), 'manifestSha256': MANIFEST_HASH, 'files': entries}, indent=2) + '\n',
        encoding='utf-8')


if __name__ == '__main__':
    main()
