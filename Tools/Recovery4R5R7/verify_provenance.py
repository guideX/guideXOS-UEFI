"""Verify available source edges against pinned Git objects and actual bytes.

The output is evidence for review. It grants no admission authority.
"""
import argparse
import hashlib
import json
import subprocess
import sys
import zipfile
from pathlib import Path

root = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(root / 'Tools/Phase26'))
sys.path.insert(0, str(root / 'Tools/Recovery4R5R7'))
import replay_phase26_resolver_v2 as v2
import instrument_corelib as instrumentation


def sha(data):
    return hashlib.sha256(data).hexdigest().upper()


def git(*args):
    return subprocess.check_output(['git', *map(str, args)], cwd=root)


def require(condition, description):
    if not condition:
        raise ValueError(description)


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--pack', type=Path, required=True)
    p.add_argument('--proof', type=Path, required=True)
    p.add_argument('--kernel', type=Path, required=True)
    p.add_argument('--output', type=Path, required=True)
    a = p.parse_args()
    upstream = root / 'out/rt'
    commit = git('-C', upstream, 'rev-parse', 'HEAD').decode().strip()
    require(commit == v2.PINNED_COMMIT, 'Unexpected upstream revision')
    blob = git('-C', upstream, 'rev-parse', f'{commit}:{v2.SOURCE_PATH}').decode().strip()
    require(blob == v2.PINNED_BLOB_SHA1, 'Unexpected upstream blob')
    original = git('-C', upstream, 'cat-file', 'blob', blob)
    require(sha(original) == v2.PINNED_SOURCE_SHA256, 'Unexpected upstream source')
    transform = (root / 'Tools/Phase26/phase26_resolver_v2.transform.json').read_bytes()
    corrected = v2.apply_transform(original.replace(b'\n', b'\r\n'), transform)
    instrumented = instrumentation.instrument(corrected)
    source = root / 'out/recovery4r5r7/runtime-source' / instrumentation.SOURCE
    require(source.read_bytes() == instrumented, 'Instrumented CoreLib source differs from replay')
    expected_patches = {
        'Tools/Phase21/apply_phase21_patch.ps1': '069F38F74C5CC47D465701D5A83D47C8DA7496EC45FF3C1D04DA69744E0064EB',
        'Tools/Phase22/apply_phase22_patch.ps1': '573C6E35D43C7151B6EEBE137B1805F35F21FC7A2DF01697F8FB45E546B4672E',
        'Tools/Phase23/apply_phase23_ilc_patch.ps1': 'A40664B56853F4D6795BE215CF16DB50315DA37DDF5BDDE9C93A8FEB1D78169D',
    }
    for name, digest in expected_patches.items():
        require(sha((root / name).read_bytes()) == digest, 'Changed historical patch: ' + name)
    core = a.pack / '_phase26-build/corelib-output/aotsdk/System.Private.CoreLib.dll'
    package = next((a.pack / 'packages').glob('runtime.guidexos-x64*.nupkg'))
    with zipfile.ZipFile(package) as z:
        require(z.read('sdk/System.Private.CoreLib.dll') == core.read_bytes(), 'Pack CoreLib differs')
    rsp = next(a.proof.rglob('*.ilc.rsp'))
    raw_rsp = rsp.read_bytes()
    text = raw_rsp.decode('utf-16' if raw_rsp.startswith((b'\xff\xfe', b'\xfe\xff')) else 'utf-8-sig')
    core_refs = [Path(line[3:].strip('"')) for line in text.splitlines()
                 if line.startswith('-r:') and line.endswith('System.Private.CoreLib.dll')]
    require(len(core_refs) == 1 and core_refs[0].is_file() and
            core_refs[0].read_bytes() == core.read_bytes(), 'Selected CoreLib differs from built CoreLib')
    sdk = core_refs[0].parent
    with zipfile.ZipFile(package) as z:
        for name in ('guidexos_nativeaot_pal_contract.obj', 'guidexos_link_shim.obj', 'guidexos_phase26_syscall.obj'):
            require(z.read('sdk/' + name) == (sdk / name).read_bytes(), 'Selected native input differs: ' + name)
    exe = next((a.proof / 'publish').glob('*.exe'))
    kernel = a.kernel
    paths = [source, core, package, rsp, core_refs[0], exe, kernel,
             next(a.proof.rglob('link.rsp')),
             root / 'out/recovery4r5r7/qualified-image/guideXOS.ExperimentalResolver.exe',
             root / 'out/recovery4r5r7/qualified-image/guideXOS.ExperimentalResolver.gxmi',
             root / 'Tools/Recovery4R5R7/instrument_corelib.py',
             root / 'Tools/Phase26/phase26_resolver_v2.transform.json',
             root / 'Tests/Phase26/ExperimentalResolver/Program.cs',
             root / 'Tests/Phase26/ExperimentalResolver/guideXOS.ExperimentalResolver.csproj',
             root / 'Tools/Phase26/complete_phase26_test_image.ps1']
    record = {'schema': 'APP_MODEL_RUNTIME_SOURCE_EVIDENCE/v1', 'status': 'provisional-unapproved',
              'upstreamCommit': commit, 'upstreamBlob': blob, 'upstreamSha256': sha(original),
              'orderedPatchFiles': expected_patches, 'v2SourceSha256': sha(corrected),
              'instrumentedSourceSha256': sha(instrumented),
              'files': {str(x.resolve().relative_to(root)).replace('\\', '/'): sha(x.read_bytes()) for x in paths},
              'limitations': ['Patch files verified, complete independent Phase 21–23 replay not established',
                              'Complete runtime/generated input closure and independent binary rebuild not established',
                              'Selected CoreLib and native package members match the measured build outputs',
                              'No owner-approved trust root or guest execution']}
    a.output.write_text(json.dumps(record, indent=2) + '\n', encoding='utf-8')
    print('Pinned source replay and pack member comparison passed')


if __name__ == '__main__':
    main()
