"""Reproducible R29 preservation, verified overlay staging and evidence capture.

Never writes to a retained checkout. All records and clones must be new.
"""
import argparse
import hashlib
import json
from pathlib import Path
import shutil
import subprocess

BASE = '6fd111d52b601d2deb6050f133b5a34f4e018b11'
RUNTIME = '9d5a6a9aa463d6d10b0b0ba6d5982cc82f363dc3'


def sha(path):
    with Path(path).open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest().upper()


def git(path, *args):
    return subprocess.check_output(['git', '--no-optional-locks', '-C', str(path), *args],
                                   encoding='utf-8').strip()


def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8-sig'))


def write(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open('x', encoding='utf-8') as stream:
        stream.write(json.dumps(value, indent=2) + '\n')


def snapshot(paths):
    result = {}
    for path in sorted(set(paths)):
        root = Path(path).resolve()
        status = git(root, 'status', '--porcelain=v1')
        changed = subprocess.check_output(['git', '--no-optional-locks', '-C', str(root),
            'ls-files', '-z', '--modified', '--others', '--exclude-standard']).decode().split('\0')
        result[str(root)] = {
            'head': git(root, 'rev-parse', 'HEAD'),
            'branch': git(root, 'symbolic-ref', '-q', '--short', 'HEAD') if
                subprocess.run(['git', '-C', str(root), 'symbolic-ref', '-q', 'HEAD'],
                               stdout=subprocess.DEVNULL).returncode == 0 else None,
            'status': status,
            'statusSha256': hashlib.sha256(status.encode()).hexdigest().upper(),
            'changedFiles': {p: sha(root / p) if (root / p).is_file() else None
                             for p in sorted(set(changed)) if p}}
    return result


def main():
    p = argparse.ArgumentParser()
    sub = p.add_subparsers(dest='command', required=True)
    s = sub.add_parser('snapshot')
    s.add_argument('--repo', action='append', default=[])
    s.add_argument('--worktrees', action='append', default=[])
    s.add_argument('--output', required=True, type=Path)
    s = sub.add_parser('stage')
    s.add_argument('--r28', required=True, type=Path)
    s.add_argument('--source', required=True, type=Path)
    s.add_argument('--clone', required=True, type=Path)
    s.add_argument('--output', required=True, type=Path)
    s = sub.add_parser('collect')
    s.add_argument('--base', required=True, type=Path)
    s.add_argument('--output', required=True, type=Path)
    s.add_argument('--refresh', action='store_true')
    s = sub.add_parser('compare')
    s.add_argument('--before', required=True, type=Path)
    s.add_argument('--after', required=True, type=Path)
    s.add_argument('--active', required=True, type=Path)
    s.add_argument('--output', required=True, type=Path)
    a = p.parse_args()
    if a.command == 'snapshot':
        paths = list(a.repo)
        for repo in a.worktrees:
            paths.extend(line[9:] for line in git(repo, 'worktree', 'list', '--porcelain').splitlines()
                         if line.startswith('worktree '))
        write(a.output, snapshot(paths))
    elif a.command == 'stage':
        source, clone = a.source.resolve(), a.clone.resolve()
        if clone.exists() or source == clone or source in clone.parents or clone in source.parents:
            raise SystemExit('New independent clone required')
        if git(a.r28, 'rev-parse', 'HEAD') != BASE or git(source, 'rev-parse', 'HEAD') != RUNTIME:
            raise SystemExit('Baseline identity mismatch')
        evidence = a.r28 / 'docs/evidence/R28'
        files = read(evidence / 'runtime-stage.json')['files']
        files.update(read(evidence / 'owned-stage.json'))
        for name, entry in read(evidence / 'refreshed-headers.json').items():
            files[name] = entry['sha256']
        for name, expected in files.items():
            if Path(name).is_absolute() or '..' in Path(name).parts or sha(source / name) != expected:
                raise SystemExit('Overlay identity mismatch: ' + name)
        subprocess.run(['git', 'clone', '--no-hardlinks', '--no-checkout', str(source), str(clone)], check=True)
        subprocess.run(['git', '-C', str(clone), 'config', 'core.longpaths', 'true'], check=True)
        subprocess.run(['git', '-C', str(clone), 'checkout', '--detach', RUNTIME], check=True)
        for name, expected in files.items():
            target = clone / name
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(source / name, target)
            if sha(target) != expected:
                raise SystemExit('Copied overlay mismatch: ' + name)
        write(a.output, {'runtimeCommit': RUNTIME, 'source': str(source), 'clone': str(clone),
                         'files': files})
    elif a.command == 'compare':
        before, after = read(a.before), read(a.after)
        active = str(a.active.resolve())
        differences = {path: {'before': before.get(path), 'after': after.get(path)}
                       for path in sorted(set(before) | set(after))
                       if path != active and before.get(path) != after.get(path)}
        write(a.output, {'preservedCheckouts': len(before) - int(active in before),
                         'activeWorktreeExcluded': active, 'unchanged': not differences,
                         'differences': differences})
        if differences:
            raise SystemExit('Retained checkout changed; inspect preservation comparison')
    else:
        if a.output.exists():
            if not a.refresh:
                raise SystemExit('Evidence output already exists')
            # Refresh only our unchanged, inventoried copies. Never overwrite
            # an edited evidence file or modify original build outputs.
            for entry in read(a.output / 'inventory.json'):
                if sha(a.output / entry['path']) != entry['committedSha256']:
                    raise SystemExit('Evidence copy was edited: ' + entry['path'])
        inventory = []
        for path in sorted(a.base.rglob('*')):
            if not path.is_file() or path.suffix not in ('.json', '.log', '.rsp', '.cmd', '.txt'):
                continue
            relative = path.relative_to(a.base)
            if 'ilc-published' in relative.parts:
                continue
            # Full symbol/disassembly dumps remain in ignored output. Their
            # hashes and extracted provenance are sufficient committed evidence.
            if path.name.endswith('.symbols.txt') or path.name == 'coff-disassembly.txt':
                continue
            raw = path.read_bytes()
            encoding = 'utf-16' if raw.startswith((b'\xff\xfe', b'\xfe\xff')) else 'utf-8-sig'
            content = raw.decode(encoding, errors='replace')
            content = '\n'.join(line.rstrip() for line in content.splitlines()).rstrip('\n') + '\n'
            dest = a.output / relative
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_text(content, encoding='utf-8', newline='\n')
            inventory.append({'path': relative.as_posix(), 'bytes': len(raw),
                              'originalSha256': sha(path), 'committedSha256': sha(dest)})
        if a.refresh:
            (a.output / 'inventory.json').write_text(json.dumps(inventory, indent=2) + '\n',
                                                    encoding='utf-8', newline='\n')
        else:
            write(a.output / 'inventory.json', inventory)


if __name__ == '__main__':
    main()
