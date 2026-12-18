"""Measure the compiled kernel selection and linker inputs without booting it."""
import hashlib
import json
import re
import subprocess
from pathlib import Path

root = Path(__file__).resolve().parents[2]
out = root / 'out/recovery4r5r7'
objdump = Path(r'C:\mingw64\bin\objdump.exe')


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest().upper()


def symbols(path):
    result = []
    for line in path.read_text(encoding='utf-8-sig', errors='replace').splitlines():
        fields = line.split()
        if len(fields) >= 3 and re.fullmatch(r'[0-9a-fA-F]{4}:[0-9a-fA-F]{8}', fields[0]) and re.fullmatch(r'[0-9a-fA-F]{16}', fields[2]):
            result.append((fields[1], int(fields[2], 16)))
    return result


def symbol(entries, suffix):
    found = [a for n, a in entries if n.startswith('guideXOS_guideXOS_') and n.endswith(suffix)]
    if len(set(found)) != 1:
        raise ValueError('Missing or ambiguous symbol ' + suffix)
    return found[0]


def disassemble(pe, entries, suffix, label):
    start = symbol(entries, suffix)
    end = min(a for _, a in entries if a > start)
    result = subprocess.check_output([str(objdump), '-d', '-M', 'intel',
        f'--start-address={start:#x}', f'--stop-address={end:#x}', str(pe)], text=True)
    (out / (label + '.disasm.txt')).write_text(result, encoding='utf-8')
    return result


record = {'schema': 'APP_MODEL_EXPERIMENTAL_KERNEL_BUILD/v1', 'status': 'unapproved'}
for mode in ('kernel-qualified-3', 'production-phase26'):
    directory = out / mode
    pe = directory / 'bin/Release/net7.0/win-x64/native/guideXOS.exe'
    entries = symbols(directory / 'Kernel.map')
    reader = disassemble(pe, entries, 'ManagedImageDescriptorReader__MatchesExpectedSha256', mode + '-reader')
    link = directory / 'obj/native/link.rsp'
    if re.search(r'(?i)(?:^|\s)[/-]force(?:[:\s]|$)', link.read_text(encoding='utf-8-sig')):
        raise ValueError('Forced unresolved linking is forbidden')
    if mode == 'kernel-qualified-3':
        identity = symbol(entries, 'ExperimentalResolverIdentity__Matches')
        diagnostic = disassemble(pe, entries, 'Ring3Proof__RunExperimentalResolver', 'experimental-diagnostic')
        contract = symbol(entries, 'ResolverEvidenceContract__Matches')
        if f'0x{identity:x}' not in reader or f'0x{contract:x}' not in diagnostic:
            raise ValueError('Compiled experimental selection not found')
    elif any('ExperimentalResolverIdentity__Matches' in n or 'ResolverEvidenceContract__Matches' in n for n, _ in entries):
        raise ValueError('Experimental code present in production policy build')
    rsp = directory / 'obj/native/guideXOS.ilc.rsp'
    refs = [Path(l[3:].strip('"')) for l in rsp.read_text(encoding='utf-8-sig').splitlines() if l.startswith('-r:')]
    if not refs or not all(p.is_file() for p in refs):
        raise ValueError('Missing kernel compiler reference')
    inventory = [{'path': str(p), 'sha256': sha(p)} for p in refs]
    ref_file = out / (mode + '-references.json')
    ref_file.write_text(json.dumps(inventory, indent=2) + '\n', encoding='utf-8')
    record[mode] = {'nativePeSha256': sha(pe), 'mapSha256': sha(directory / 'Kernel.map'),
                    'ilcResponseSha256': sha(rsp), 'linkResponseSha256': sha(link),
                    'referenceCount': len(refs), 'referenceInventorySha256': sha(ref_file),
                    'forcedLinking': False}
(out / 'kernel-build-evidence.json').write_text(json.dumps(record, indent=2) + '\n', encoding='utf-8')
print('Compiled kernel selection and reference inventory verified')
