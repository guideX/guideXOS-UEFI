"""Add the installed MSVC x64 GS implementation to a fresh private pack."""
import hashlib
import json
import shutil
import struct
import subprocess
import zipfile
from pathlib import Path
from inventory import objects

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'out/recovery4r5r7r1r1/gs-pack-protected'
BASE = ROOT / 'out/recovery4r5r7r1r1/fatal-pack-2/packages'
VC = Path(r'C:\Program Files\Microsoft Visual Studio\18\Community\VC\Tools\MSVC\14.52.37025')
VCVARS = r'C:\Program Files\Microsoft Visual Studio\18\Community\VC\Auxiliary\Build\vcvars64.bat'
SHIM = ROOT / 'Tools/Recovery4R5R7R2/guidexos_experimental_shim.cpp'


def sha(data):
    return hashlib.sha256(data).hexdigest().upper()


def definitions(data):
    if len(data) < 20 or data[:2] != b'\x64\x86':
        return set()
    _, _, _, offset, count, _, _ = struct.unpack_from('<HHIIIHH', data)
    if not offset or offset + count * 18 + 4 > len(data):
        return set()
    strings = data[offset + count * 18:]
    found = set()
    i = 0
    while i < count:
        raw, _, section, _, _, aux = struct.unpack_from('<8sIhHBB', data, offset + i * 18)
        name = strings[struct.unpack_from('<I', raw, 4)[0]:].split(b'\0', 1)[0] if raw[:4] == bytes(4) else raw.split(b'\0', 1)[0]
        if section > 0:
            found.add(name)
        i += 1 + aux
    return found


def main():
    OUT.mkdir(parents=True, exist_ok=False)
    crt = VC / 'lib/x64/libcmt.lib'
    matches = [(n, b) for n, b in objects(crt.read_bytes())
               if b'__GSHandlerCheck' in b and {b'__GSHandlerCheck', b'__GSHandlerCheckCommon'} <= definitions(b)]
    if len(matches) != 1:
        raise ValueError('Ambiguous MSVC GS implementation')
    member, body = matches[0]
    gs = OUT / 'gshandler.obj'
    gs.write_bytes(body)
    source = SHIM.read_text(encoding='utf-8-sig')
    old = '__declspec(noreturn) void __GSHandlerCheck(...) { security_failure(0xC004); }'
    if source.count(old) != 1:
        raise ValueError('Unexpected experimental shim')
    source = source.replace(old, '// __GSHandlerCheck is supplied by the MSVC x64 runtime object.')
    # The entry initializes the cookie before any protected frame can use it.
    entry = 'extern "C" int ExperimentalEntry'
    if source.count(entry) != 1:
        raise ValueError('Unexpected entry definition')
    source = source.replace(entry, 'extern "C" __declspec(safebuffers) int ExperimentalEntry')

    source = source.replace('../Phase19/guidexos_nativeaot_pal_contract.h',
                            (ROOT / 'Tools/Phase19/guidexos_nativeaot_pal_contract.h').as_posix())
    shim = OUT / 'guidexos_experimental_shim.cpp'
    shim.write_text(source, encoding='utf-8')
    obj = OUT / 'guidexos_experimental_shim.obj'
    package_name = 'runtime.guidexos-x64.microsoft.dotnet.ilcompiler.9.0.0.nupkg'
    with zipfile.ZipFile(BASE / package_name) as z:
        archive = z.read('sdk/Runtime.WorkstationGC.lib')
    original = OUT / 'original.lib'
    original.write_bytes(archive)
    updated = OUT / 'Runtime.WorkstationGC.lib'
    command = (f'call "{VCVARS}" >nul && cl /nologo /c /O1 /GS /GR- /EHs-c- /Zl '
               f'/D_CRT_SECURE_NO_WARNINGS /Fo"{obj}" "{shim}" && '
               f'"{VC / "bin/Hostx64/x64/lib.exe"}" /nologo /out:"{updated}" "{original}" "{gs}"')
    (OUT / 'invocation.txt').write_text(command, encoding='utf-8')
    with (OUT / 'build.log').open('xb') as log:
        subprocess.run(f'cmd.exe /d /s /c "{command}"', check=True, cwd=OUT,
                       stdout=log, stderr=subprocess.STDOUT)
    feed = OUT / 'packages'
    shutil.copytree(BASE, feed)
    package = feed / package_name
    temp = OUT / 'replacement.zip'
    replacements = {'sdk/Runtime.WorkstationGC.lib': updated.read_bytes(),
                    'sdk/guidexos_link_shim.obj': obj.read_bytes()}
    with zipfile.ZipFile(package) as src, zipfile.ZipFile(temp, 'w') as dst:
        if '.signature.p7s' in src.namelist() or any(src.namelist().count(k) != 1 for k in replacements):
            raise ValueError('Unexpected runtime package')
        for info in src.infolist():
            dst.writestr(info, replacements.get(info.filename, src.read(info)))
    temp.replace(package)
    record = {'status': 'unapproved', 'crtLibrarySha256': sha(crt.read_bytes()), 'crtMember': member,
              'gsObjectSha256': sha(body), 'shimSourceSha256': sha(shim.read_bytes()),
              'shimObjectSha256': sha(obj.read_bytes()), 'archiveSha256': sha(updated.read_bytes()),
              'packageSha256': sha(package.read_bytes())}
    (OUT / 'record.json').write_text(json.dumps(record, indent=2) + '\n')
    print(json.dumps(record, indent=2))


if __name__ == '__main__':
    main()
