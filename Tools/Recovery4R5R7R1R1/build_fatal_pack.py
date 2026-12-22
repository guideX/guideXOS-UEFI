"""Build an isolated runtime pack with the GC fatal policy made non-returning.

Uses the retained compiler invocation and full original translation unit.
No historical pack, source tree or object is modified.
"""
import hashlib
import json
import re
import shutil
import subprocess
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'out/recovery4r5r7r1r1/fatal-pack-2'
OLD = ROOT / 'out/recovery4r5r7r2/runtime-pack/packages'
SOURCE = ROOT / 'out/recovery4r5r7/runtime-source/src/coreclr/nativeaot/Runtime/gcenv.ee.cpp'
TEMPLATE = ROOT / 'out/recovery4r5r7/runtime-pack-6/_phase26-build/gcenv.phase26.cmd'
VCVARS = r'C:\Program Files\Microsoft Visual Studio\18\Community\VC\Auxiliary\Build\vcvars64.bat'
LIB = r'C:\Program Files\Microsoft Visual Studio\18\Community\VC\Tools\MSVC\14.52.37025\bin\Hostx64\x64\lib.exe'


def sha(data):
    return hashlib.sha256(data).hexdigest().upper()


def main():
    OUT.mkdir(parents=True, exist_ok=False)
    original = SOURCE.read_text(encoding='utf-8-sig')
    old = ('void GCToEEInterface::HandleFatalError(unsigned int exitCode)\n'
           '{\n    UNREFERENCED_PARAMETER(exitCode);\n    EEPOLICY_HANDLE_FATAL_ERROR(exitCode);\n}')
    if original.count(old) != 1:
        raise ValueError('Unexpected fatal policy source')
    new = ('extern "C" void guidexos_pal_fail_fast(unsigned int, void*);\n'
           'void GCToEEInterface::HandleFatalError(unsigned int exitCode)\n'
           '{\n    guidexos_pal_fail_fast(exitCode, nullptr);\n    for (;;) { }\n}')
    source = OUT / 'gcenv.ee.cpp'
    source.write_text(original.replace(old, new), encoding='utf-8')
    obj = OUT / 'gcenv.ee.obj'
    line = next(l for l in TEMPLATE.read_text().splitlines() if 'cl.exe"' in l and ' -c ' in l)
    line = re.sub(r'/Fo"[^"]*"', lambda _: f'/Fo"{obj}"', line)
    line = re.sub(r'/Fd"[^"]*"', lambda _: f'/Fd"{OUT / "gcenv.ee.pdb"}"', line)
    line = line.split(' -c ', 1)[0] + f' /I"{SOURCE.parent}" -c "{source}"'
    # The archive is rebuilt with the original member removed by the librarian.
    package_name = 'runtime.guidexos-x64.microsoft.dotnet.ilcompiler.9.0.0.nupkg'
    package = OLD / package_name
    member = 'sdk/Runtime.WorkstationGC.lib'
    with zipfile.ZipFile(package) as z:
        archive = z.read(member)
    before = OUT / 'original.lib'
    before.write_bytes(archive)
    listing = subprocess.check_output([LIB, '/nologo', '/list', str(before)], text=True)
    names = [s.strip() for s in listing.splitlines() if s.strip().endswith('gcenv.ee.cpp.obj')]
    if len(names) != 1:
        raise ValueError('Ambiguous original GC environment member')
    after = OUT / 'Runtime.WorkstationGC.lib'
    command = (f'call "{VCVARS}" 10.0.26100.0 >nul && {line} && '
               f'"{LIB}" /nologo /out:"{after}" /remove:"{names[0]}" "{before}" "{obj}"')
    (OUT / 'invocation.txt').write_text(command, encoding='utf-8')
    with (OUT / 'build.log').open('xb') as log:
        subprocess.run(f'cmd.exe /d /s /c "{command}"', cwd=OUT, check=True,
                       stdout=log, stderr=subprocess.STDOUT)
    feed = OUT / 'packages'
    shutil.copytree(OLD, feed)
    dest = feed / package_name
    temporary = OUT / 'replacement.zip'
    with zipfile.ZipFile(dest) as src, zipfile.ZipFile(temporary, 'w') as dst:
        if src.namelist().count(member) != 1 or '.signature.p7s' in src.namelist():
            raise ValueError('Unexpected or signed private package')
        for info in src.infolist():
            dst.writestr(info, after.read_bytes() if info.filename == member else src.read(info))
    temporary.replace(dest)
    record = {'status': 'unapproved', 'sourceSha256': sha(source.read_bytes()),
              'originalSourceSha256': sha(SOURCE.read_bytes()), 'objectSha256': sha(obj.read_bytes()),
              'archiveSha256': sha(after.read_bytes()), 'packageSha256': sha(dest.read_bytes())}
    (OUT / 'record.json').write_text(json.dumps(record, indent=2) + '\n')
    print(json.dumps(record, indent=2))


if __name__ == '__main__':
    main()
