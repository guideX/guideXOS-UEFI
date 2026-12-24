"""Audit actual R29 link inputs, COFF provenance, contracts and retained evidence."""
import argparse
import json
from pathlib import Path
import re
import subprocess
from qualify_r29 import read, sha, write


def main():
    p = argparse.ArgumentParser()
    p.add_argument('--runtime', required=True, type=Path)
    p.add_argument('--r28', required=True, type=Path)
    p.add_argument('--output', required=True, type=Path)
    a = p.parse_args()
    root = Path(__file__).resolve().parents[2]
    base = root / 'out/r29'
    out = a.output.resolve()
    out.mkdir(parents=True, exist_ok=False)
    tools = Path(r'C:\Program Files\Microsoft Visual Studio\18\Community\VC\Tools\MSVC\14.52.37025\bin\Hostx64\x64')
    commands = []

    def run(args, name, cwd=root):
        data = subprocess.run([str(x) for x in args], cwd=cwd, stdout=subprocess.PIPE,
                              stderr=subprocess.STDOUT)
        (out / name).write_bytes(data.stdout)
        commands.append({'argv': [str(x) for x in args], 'cwd': str(cwd),
                         'exit': data.returncode, 'log': name, 'sha256': sha(out / name)})
        if data.returncode:
            raise RuntimeError('Audit command failed: ' + name)
        return data.stdout.decode('utf-8', errors='replace')

    staged = read(base / 'runtime-stage.json')
    for name, expected in staged['files'].items():
        if sha(a.runtime / name) != expected:
            raise RuntimeError('Runtime source changed: ' + name)
    prior = []
    for inventory, folder in (('artifacts.json', ''), ('pack/artifacts.json', '')):
        for entry in read(a.r28 / 'docs/evidence/R28' / inventory):
            path = a.r28 / 'out/r28' / folder / entry['path']
            prior.append({'path': str(path), 'expected': entry['sha256'],
                          'actual': sha(path), 'match': sha(path) == entry['sha256']})
    write(out / 'r28-evidence-verification.json', prior)
    if not all(e['match'] for e in prior):
        raise RuntimeError('Retained R28 evidence differs from its inventory')

    ordinary = read(base / 'pack-link-ordinary/link-results.json')
    diagnostic = read(base / 'pack-link-coff/link-results.json')
    assert ordinary['objectSha256'] == diagnostic['objectSha256'] == read(root / 'docs/evidence/R27/lazy-fixups.json')['objectSha256']
    assert ordinary['ilcExit'] == diagnostic['ilcExit'] == 0
    assert all(v['exit'] == 1120 and v['unresolved'] == ['RhRegisterOSModule']
               and v['imageSha256'] is None for v in ordinary['links'])
    assert all(v['exit'] == 1120 and v['unresolved'] == ['RhRegisterOSModule', '__imp_RtlVirtualUnwind']
               and v['imageSha256'] is None for v in diagnostic['links'])
    assets = {name: Path(e['path']) for name, e in ordinary['assets'].items()}
    assets['Runtime.WorkstationGC.lib'] = Path(ordinary['runtimeLibrary'])
    assets['target-proof.obj'] = base / 'pack-link-ordinary/target-proof.obj'
    assets['CoffNativeCodeManager.obj'] = Path(diagnostic['coffProbe']['path'])
    symbols = {}
    imports = {}
    special = {}
    lazy = {'methods': [], 'modules': []}
    for name, path in assets.items():
        content = run([tools / 'dumpbin.exe', '/nologo', '/symbols', path], name + '.symbols.txt')
        selected = []
        extra = []
        owner = str(path)
        for line in content.splitlines():
            if 'Archive member name' in line:
                owner = line.strip()
            if 'RhRegisterOSModule' in line or '__imp_RtlVirtualUnwind' in line:
                selected.append({'member': owner, 'symbol': line.strip()})
            if re.search(r'\| (?:__imp_|_tls|__tls|g_guidexos_tls)', line):
                extra.append({'member': owner, 'symbol': line.strip(),
                              'kind': 'undefined' if 'UNDEF' in line else 'defined'})
        symbols[name] = {'sha256': sha(path), 'findings': selected}
        imports[name] = sorted(set(re.findall(r'\| (__imp_\S+)', content)))
        special[name] = extra
        if name == 'target-proof.obj':
            lazy['methods'] = sorted(set(re.findall(r'\| (__pinvoke_\S+)', content)))
            lazy['modules'] = sorted(set(re.findall(r'\| (__nativemodule_\S+)', content)))
    assert not any('__imp_RtlVirtualUnwind' in v for n, v in imports.items() if n != 'CoffNativeCodeManager.obj')
    reference = read(root / 'docs/evidence/R27/lazy-fixups.json')
    assert lazy['methods'] == sorted(reference['methods']) and lazy['modules'] == sorted(reference['modules'])
    lazy.update({'objectSha256': ordinary['objectSha256'], 'methodCount': len(lazy['methods']),
                 'moduleCount': len(lazy['modules']), 'productionImportSemanticsQualified': False})
    write(out / 'lazy-fixups.json', lazy)
    write(out / 'symbol-provenance.json', symbols)
    write(out / 'coff-import-references.json', imports)
    write(out / 'coff-special-symbols.json', special)
    disasm = run([tools / 'dumpbin.exe', '/nologo', '/disasm:nobytes', assets['CoffNativeCodeManager.obj']], 'coff-disassembly.txt')
    caller = ''
    calls = []
    for line in disasm.splitlines():
        if line and not line.startswith(' ') and line.endswith(':'):
            caller = line[:-1]
        if 'call' in line and '__imp_RtlVirtualUnwind' in line:
            calls.append({'caller': caller, 'instruction': line.strip()})
    assert len(calls) == 3
    write(out / 'unwind-callers.json', calls)
    # Ordinary /verbose:lib runs use the same responses and preserve failure.
    for kind in ('ordinary', 'coff'):
        args = [tools / 'link.exe', '@' + str(base / ('pack-link-' + kind) / 'fixed.rsp'), '/verbose:lib']
        with (out / ('verbose-' + kind + '.log')).open('wb') as log:
            code = subprocess.run([str(x) for x in args], stdout=log, stderr=subprocess.STDOUT).returncode
        commands.append({'argv': [str(x) for x in args], 'cwd': str(root), 'exit': code,
                         'log': 'verbose-' + kind + '.log'})
        assert code == 1120

    spans = {
        'src/coreclr/nativeaot/Bootstrap/main.cpp': [(95, 105), (136, 166), (179, 211)],
        'src/coreclr/nativeaot/Runtime/CMakeLists.txt': [(115, 162)],
        'src/coreclr/nativeaot/Runtime/RuntimeInstance.cpp': [(98, 120), (201, 263), (278, 300)],
        'src/coreclr/nativeaot/Runtime/regdisplay.h': [(12, 48)],
        'src/coreclr/nativeaot/Runtime/windows/CoffNativeCodeManager.cpp':
            [(570, 607), (768, 805), (833, 847), (903, 929), (1174, 1210)],
        'src/coreclr/nativeaot/Runtime/StackFrameIterator.cpp': [(1557, 1573), (1852, 1878)],
        'src/coreclr/nativeaot/Runtime/GcEnum.cpp': [(125, 147)],
        'src/coreclr/nativeaot/Runtime/EHHelpers.cpp': [(36, 58)],
    }
    contracts = {}
    for name, ranges in spans.items():
        lines = (a.runtime / name).read_text(encoding='utf-8').splitlines()
        contracts[name] = {'sha256': sha(a.runtime / name),
            'source': [{'line': i, 'text': lines[i-1]} for start, end in ranges
                       for i in range(start, min(end, len(lines)) + 1)]}
    name = 'Tools/Phase23/guidexos_link_shim.cpp'
    lines = (root / name).read_text().splitlines()
    contracts[name] = {'sha256': sha(root / name),
        'source': [{'line': i, 'text': lines[i-1]} for i in range(216, 234)]}
    write(out / 'runtime-contracts.json', contracts)
    hashes = {str(tools / n): sha(tools / n) for n in ('cl.exe', 'link.exe', 'dumpbin.exe')}
    assert hashes[str(tools / 'cl.exe')] == 'D8C46A127D398EBA987CAECDA686EC54F8563774535D364A784AAFFAC7DAADEE'
    assert hashes[str(tools / 'link.exe')] == '5AAF9365FABD86EB2A7F3FCCD85C835E1453C462A93D44270058BA583414C276'
    batch = out / 'toolchain.cmd'
    batch.write_text('@echo off\ncall "C:\\Program Files\\Microsoft Visual Studio\\18\\Community\\VC\\Auxiliary\\Build\\vcvars64.bat" >nul\n'
                     'set VCToolsVersion\nset WindowsSDKVersion\nset WindowsSdkDir\nwhere cl\nwhere dotnet\n'
                     '"C:\\Program Files\\dotnet\\dotnet.exe" --info\n', encoding='utf-8')
    info = run(['cmd.exe', '/d', '/s', '/c', batch], 'toolchain.log', a.runtime)
    sdk = re.search(r'WindowsSDKVersion=([^\r\n]+)', info).group(1).rstrip('\\')
    sdkroot = Path(re.search(r'WindowsSdkDir=([^\r\n]+)', info).group(1))
    for suffix in ('um/winnt.h', 'um/winnt.rh', 'ucrt/stdlib.h'):
        header = sdkroot / 'Include' / sdk / suffix
        if header.is_file():
            hashes[str(header)] = sha(header)
    for suffix in ('um/x64/ntdll.lib', 'ucrt/x64/libucrt.lib'):
        lib = sdkroot / 'Lib' / sdk / suffix
        if lib.is_file():
            hashes[str(lib)] = sha(lib)
    for sdkfile in (Path(r'C:\Program Files\dotnet\dotnet.exe'),
                    Path(r'C:\Program Files\dotnet\sdk\11.0.101\MSBuild.dll'),
                    Path(r'C:\Program Files\dotnet\sdk\11.0.101\Roslyn\bincore\csc.dll')):
        hashes[str(sdkfile)] = sha(sdkfile)
    write(out / 'toolchain-hashes.json', hashes)
    for record in (ordinary, diagnostic):
        for path, expected in record['managedInputs'].items():
            assert sha(path) == expected
        assert sha(record['ilc']) == record['ilcSha256']
        for asset in record['assets'].values():
            assert sha(asset['path']) == asset['sha256']
    write(out / 'commands.json', commands)
    write(out / 'result.json', {'outcome': 'R29_RUNTIME_CONTRACT_BLOCKED',
        'verifiedStagedFiles': len(staged['files']), 'verifiedR28EvidenceFiles': len(prior),
        'ordinaryUnwindImportAbsent': True, 'targetMacroManagerUnwindCallSites': len(calls),
        'unwindDependencyClassification': 'absent from current ordinary inputs; genuine COFF manager needs it; hosted references also use it',
        'targetPeProduced': False, 'productionRegistrationEnabled': False,
        'reason': 'no loader-attested mapping or walked-thread stack lifetime; GC live-map and EH failure contracts not connected'})


if __name__ == '__main__':
    main()
