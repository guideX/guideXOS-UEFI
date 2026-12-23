"""Verify and record the final focused build and link inputs."""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess


def sha(path):
    with path.open('rb') as stream:
        return hashlib.file_digest(stream, 'sha256').hexdigest().upper()


def main():
    parser = argparse.ArgumentParser()
    for name in ('runtime', 'ordinary', 'diagnostic', 'output'):
        parser.add_argument('--' + name, type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        raise SystemExit('Output already exists')
    links = [json.loads(p.read_text(encoding='utf-8-sig'))
             for p in (args.ordinary, args.diagnostic)]
    files = {}

    def verify(path, expected=None):
        path = Path(path).resolve()
        actual = sha(path)
        if expected and actual != expected.upper():
            raise ValueError('Hash mismatch: ' + str(path))
        files[str(path)] = actual

    for link in links:
        verify(link['ilc'], link['ilcSha256'])
        verify(link['runtimeLibrary'], link['runtimeSha256'])
        for asset in link['assets'].values():
            verify(asset['path'], asset['sha256'])
        for path, digest in link['managedInputs'].items():
            verify(path, digest)
        if 'coffProbe' in link:
            verify(link['coffProbe']['path'], link['coffProbe']['sha256'])
        ilc_dir = Path(link['ilc']).parent
        for name in ('ilc.dll', 'jitinterface_x64.dll'):
            if (ilc_dir / name).is_file():
                verify(ilc_dir / name)
    commit = subprocess.check_output(['git', '--no-optional-locks', '-C', str(args.runtime),
                                      'rev-parse', 'HEAD'], text=True).strip()
    result = {'runtimeCommit': commit, 'verifiedFiles': files,
              'ordinaryProofObjectSha256': links[0]['objectSha256'],
              'diagnosticProofObjectSha256': links[1]['objectSha256'],
              'ordinaryLinkExits': [v['exit'] for v in links[0]['links']],
              'diagnosticLinkExits': [v['exit'] for v in links[1]['links']]}
    args.output.write_text(json.dumps(result, indent=2) + '\n', encoding='utf-8')


if __name__ == '__main__':
    main()
