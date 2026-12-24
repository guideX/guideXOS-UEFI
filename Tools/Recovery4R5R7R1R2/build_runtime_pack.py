"""Build a private R1R2 NativeAOT pack with bounded hook corrections."""
import hashlib
import json
import os
import re
import shutil
import subprocess
import zipfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'out/recovery4r5r7r1r2/runtime-pack-5'
BASE_FEED = ROOT / 'out/recovery4r5r7r1r1/gs-pack-protected/packages'
SHIM_SOURCE = ROOT / 'out/recovery4r5r7r1r1/gs-pack-protected/guidexos_experimental_shim.cpp'
GC_SOURCE = ROOT / 'out/recovery4r5r7/runtime-source/src/coreclr/gc/guidexos/gcenv.guidexos.cpp'
GC_TEMPLATE = ROOT / 'out/recovery4r5r7/runtime-pack-6/_phase26-build/gcenv.phase26.cmd'
PACKAGE_NAME = 'runtime.guidexos-x64.microsoft.dotnet.ilcompiler.9.0.0.nupkg'
VC = Path(r'C:\Program Files\Microsoft Visual Studio\18\Community\VC\Tools\MSVC\14.52.37025')
VCVARS = r'C:\Program Files\Microsoft Visual Studio\18\Community\VC\Auxiliary\Build\vcvars64.bat'
LIB = VC / 'bin/Hostx64/x64/lib.exe'
SHIM_SHA256 = 'AB5CD5E301732BC8AE67271174C7F7EB8F1F11E6A65A5BC1049CDC1DF62230B1'
GC_SHA256 = '7156A75D08C166E552309EA389D1BD779837BE1D2A9114C8A1B50EF994D7E5B0'


def sha(data):
    return hashlib.sha256(data).hexdigest().upper()


def run(command, cwd, log):
    with log.open('xb') as stream:
        subprocess.run(command, cwd=cwd, check=True, stdout=stream,
                       stderr=subprocess.STDOUT)


def main():
    if OUT.exists():
        raise SystemExit('Refusing to replace existing R1R2 runtime pack')
    if sha(SHIM_SOURCE.read_bytes()) != SHIM_SHA256 or \
            sha(GC_SOURCE.read_bytes()) != GC_SHA256:
        raise SystemExit('Pinned runtime source changed')
    OUT.mkdir(parents=True)

    shim = SHIM_SOURCE.read_text(encoding='utf-8-sig')
    old = 'void PopulateControlSegmentRegisters(void*) { }'
    new = '''struct GuidexosContextSegments {
    unsigned char homesAndFlags[56];
    unsigned short SegCs;
    unsigned short SegDs;
    unsigned short SegEs;
    unsigned short SegFs;
    unsigned short SegGs;
    unsigned short SegSs;
};
static_assert(offsetof(GuidexosContextSegments, SegCs) == 56,
              "AMD64 CONTEXT SegCs offset changed");
static_assert(offsetof(GuidexosContextSegments, SegSs) == 66,
              "AMD64 CONTEXT SegSs offset changed");
void PopulateControlSegmentRegisters(void* rawContext)
{
    if (rawContext == 0) security_failure(0xC006);
    GuidexosContextSegments* context =
        (GuidexosContextSegments*)rawContext;
    context->SegCs = 0x1B;
    context->SegSs = 0x23;
}'''
    if shim.count(old) != 1:
        raise SystemExit('Unexpected PopulateControlSegmentRegisters source')
    shim = shim.replace('#include <intrin.h>',
                        '#include <intrin.h>\n#include <stddef.h>', 1)
    shim = shim.replace(old, new)
    shim = shim.replace('../Phase19/guidexos_nativeaot_pal_contract.h',
                        (ROOT / 'Tools/Phase19/guidexos_nativeaot_pal_contract.h').as_posix())
    shim_path = OUT / 'guidexos_experimental_shim.cpp'
    shim_path.write_text(shim, encoding='utf-8')
    shim_obj = OUT / 'guidexos_link_shim.obj'
    command = (f'call "{VCVARS}" >nul && cl /nologo /c /O1 /GS /GR- '
               f'/EHs-c- /Zl /D_CRT_SECURE_NO_WARNINGS '
               f'/Fo"{shim_obj}" "{shim_path}"')
    (OUT / 'shim-invocation.txt').write_text(command, encoding='utf-8')
    run(f'cmd.exe /d /s /c "{command}"', OUT, OUT / 'shim-build.log')

    gc = GC_SOURCE.read_text(encoding='utf-8-sig')
    old_debug_break = 'void GCToOSInterface::DebugBreak()\n{\n}\n'
    new_debug_break = '''void GCToOSInterface::DebugBreak()
{
    guidexos_pal_fail_fast(0x47584442u, nullptr);
    for (;;)
    {
        YieldProcessor();
    }
}
'''
    if gc.count(old_debug_break) != 1:
        raise SystemExit('Unexpected GC DebugBreak source')
    gc = gc.replace(old_debug_break, new_debug_break)
    gc_path = OUT / 'gcenv.guidexos.cpp'
    gc_path.write_text(gc, encoding='utf-8')
    gc_obj = OUT / 'gcenv.guidexos.phase26.obj'
    template = GC_TEMPLATE.read_text(encoding='utf-8-sig')
    line = next((entry for entry in template.splitlines()
                 if 'cl.exe' in entry and ' -c ' in entry), None)
    if line is None:
        raise SystemExit('GC compiler command not found')
    line = re.sub(r'/Fo"[^"]*"', lambda _: f'/Fo"{gc_obj}"', line)
    line = re.sub(r'/Fd"[^"]*"',
                  lambda _: f'/Fd"{OUT / "gcenv.guidexos.pdb"}"', line)
    old_source = str(GC_SOURCE)
    if line.count(old_source) != 1:
        raise SystemExit('GC compiler source path changed')
    line = line.replace(old_source, str(gc_path))
    (OUT / 'gc-invocation.txt').write_text(line + '\n', encoding='utf-8')
    gc_command = f'call "{VCVARS}" 10.0.26100.0 >nul && {line}'
    run(f'cmd.exe /d /s /c "{gc_command}"', OUT,
        OUT / 'gc-build.log')

    source_package = BASE_FEED / PACKAGE_NAME
    feed = OUT / 'packages'
    shutil.copytree(BASE_FEED, feed)
    package = feed / PACKAGE_NAME
    with zipfile.ZipFile(source_package) as archive:
        runtime_lib = archive.read('sdk/Runtime.WorkstationGC.lib')
    original_lib = OUT / 'Runtime.WorkstationGC.original.lib'
    original_lib.write_bytes(runtime_lib)
    listing = subprocess.check_output([str(LIB), '/nologo', '/list',
                                       str(original_lib)], text=True)
    names = [line.strip() for line in listing.splitlines()
             if line.strip().endswith('gcenv.guidexos.phase26.obj')]
    if len(names) != 1:
        raise SystemExit('Ambiguous original GUIDEXOS GC environment member')
    updated_lib = OUT / 'Runtime.WorkstationGC.lib'
    run([str(LIB), '/nologo', f'/out:{updated_lib}',
         f'/remove:{names[0]}', str(original_lib), str(gc_obj)],
        OUT, OUT / 'archive-build.log')

    temporary = OUT / 'replacement.nupkg'
    with zipfile.ZipFile(package) as src, zipfile.ZipFile(temporary, 'w') as dst:
        replacements = {
            'sdk/Runtime.WorkstationGC.lib': updated_lib.read_bytes(),
            'sdk/guidexos_link_shim.obj': shim_obj.read_bytes(),
        }
        if '.signature.p7s' in src.namelist() or any(
                src.namelist().count(name) != 1 for name in replacements):
            raise SystemExit('Unexpected or signed input package')
        for info in src.infolist():
            dst.writestr(info, replacements.get(info.filename, src.read(info)))
    temporary.replace(package)
    record = {
        'schema': 'APP_MODEL_R1R2_PRIVATE_RUNTIME_PACK/v1',
        'status': 'proposed-unapproved',
        'inputPackageSha256': sha(source_package.read_bytes()),
        'sourceShimSha256': sha(SHIM_SOURCE.read_bytes()),
        'patchedShimSha256': sha(shim_path.read_bytes()),
        'shimObjectSha256': sha(shim_obj.read_bytes()),
        'sourceGcSha256': sha(GC_SOURCE.read_bytes()),
        'patchedGcSha256': sha(gc_path.read_bytes()),
        'gcObjectSha256': sha(gc_obj.read_bytes()),
        'archiveSha256': sha(updated_lib.read_bytes()),
        'packageSha256': sha(package.read_bytes()),
        'compiler': 'MSVC 14.52.37025 / Windows SDK 10.0.26100.0',
        'changes': ['PopulateControlSegmentRegisters writes the fixed GUIDEXOS user CS/SS selectors',
                    'GCToOSInterface::DebugBreak calls PAL fail-fast and cannot return'],
    }
    (OUT / 'record.json').write_text(json.dumps(record, indent=2) + '\n',
                                     encoding='utf-8')
    print(json.dumps(record, indent=2))


if __name__ == '__main__':
    main()
