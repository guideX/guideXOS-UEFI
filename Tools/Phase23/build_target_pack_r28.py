"""Repack the GUIDEXOS runtime with verified R28 native build outputs."""
import argparse
import hashlib
import json
from pathlib import Path
import zipfile

COMMIT = '9d5a6a9aa463d6d10b0b0ba6d5982cc82f363dc3'


def digest(data):
    return hashlib.sha256(data).hexdigest().upper()


def main():
    parser = argparse.ArgumentParser()
    for name in ('template', 'template-manifest', 'link-record', 'output'):
        parser.add_argument('--' + name, type=Path, required=True)
    parser.add_argument('--record-name', default='pack-r28.json')
    parser.add_argument('--template-sha256')
    args = parser.parse_args()
    if args.output.exists():
        raise SystemExit('Output already exists')
    if Path(args.record_name).name != args.record_name or not args.record_name.endswith('.json'):
        raise SystemExit('Manifest name must be a JSON basename')
    if args.template_sha256 and digest(args.template.read_bytes()) != args.template_sha256.upper():
        raise SystemExit('Template archive identity mismatch')
    template = json.loads(args.template_manifest.read_text(encoding='utf-8-sig'))
    link = json.loads(args.link_record.read_text(encoding='utf-8-sig'))
    if template['sourceCommit'] != COMMIT:
        raise SystemExit('Unexpected template source commit')
    replacements = {name: value for name, value in link['assets'].items()}
    replacements['Runtime.WorkstationGC.lib'] = {
        'path': link['runtimeLibrary'], 'sha256': link['runtimeSha256']}
    original = {asset['name']: asset['sha256'] for asset in template['assets']}
    if set(original) != set(replacements):
        raise SystemExit('Native asset set mismatch')
    payload = {}
    for name, asset in replacements.items():
        data = Path(asset['path']).read_bytes()
        if digest(data) != asset['sha256']:
            raise ValueError('Rebuilt asset mismatch: ' + name)
        payload['sdk/' + name] = data
    with zipfile.ZipFile(args.template) as source:
        names = source.namelist()
        if len(names) != len(set(names)):
            raise ValueError('Duplicate package entry')
        for name, expected in original.items():
            if digest(source.read('sdk/' + name)) != expected:
                raise ValueError('Template native asset mismatch: ' + name)
        for path, expected in link['managedInputs'].items():
            name = Path(path).name
            if name == 'guideXOS.UserManagedProof.dll':
                if digest(Path(path).read_bytes()) != expected:
                    raise ValueError('Managed proof mismatch')
                continue
            matches = [n for n in names if n in ('sdk/' + name, 'framework/' + name)]
            if len(matches) != 1 or digest(source.read(matches[0])) != expected:
                raise ValueError('Managed template input mismatch: ' + name)
        args.output.mkdir(parents=True)
        archive = args.output / 'runtime.guidexos-x64.microsoft.dotnet.ilcompiler.9.0.0.nupkg'
        hashes = {}
        with zipfile.ZipFile(archive, 'x') as dest:
            for info in source.infolist():
                data = payload.get(info.filename)
                if data is None:
                    data = source.read(info.filename)
                dest.writestr(info, data)
                hashes[info.filename] = digest(data)
        with zipfile.ZipFile(archive) as check:
            if check.testzip() is not None:
                raise ValueError('Package CRC failure')
            for name in payload:
                path = args.output / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(check.read(name))
                if digest(path.read_bytes()) != hashes[name]:
                    raise ValueError('Extracted asset mismatch: ' + name)
    record = {'sourceCommit': COMMIT, 'template': str(args.template.resolve()),
              'templateSha256': digest(args.template.read_bytes()),
              'archive': str(archive.resolve()), 'archiveSha256': digest(archive.read_bytes()),
              'nativeAssets': {n: hashes['sdk/' + n] for n in replacements},
              'entries': hashes, 'managedInputsRetainedFromTemplate': True}
    (args.output / args.record_name).write_text(json.dumps(record, indent=2) + '\n', encoding='utf-8')


if __name__ == '__main__':
    main()
