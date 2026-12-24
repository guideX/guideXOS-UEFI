"""Host the genuine target-macro COFF manager, using its actual type definitions.

Windows ntdll is a reference dependency of this executable, not a target fix.
The registration export is excluded. No mapped managed code is executed.
"""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess


def sha(path):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest().upper()


def main():
    p = argparse.ArgumentParser()
    for name in ('runtime', 'fixture-root', 'output'):
        p.add_argument('--' + name, required=True, type=Path)
    a = p.parse_args()
    root = Path(__file__).resolve().parents[2]
    runtime = a.runtime.resolve()
    source_root = runtime / 'src/coreclr/nativeaot/Runtime'
    source = source_root / 'windows/CoffNativeCodeManager.cpp'
    if sha(source) != '867ABAFD8430253358C4792DD6D53523D984F878260C38676C69F99EA04836E5':
        raise SystemExit('Unexpected pinned manager source')
    out = a.output.resolve()
    out.mkdir(parents=True, exist_ok=False)
    commands = json.loads((runtime / 'artifacts/obj/coreclr/guidexos.x64.Release/compile_commands.json').read_text())
    entries = [e for e in commands if e['file'].endswith('/RuntimeInstance.cpp')
               and 'Runtime.WorkstationGC.dir' in e.get('output', '')]
    if len(entries) != 1:
        raise SystemExit('Expected one target RuntimeInstance compile command')
    original = source.read_text(encoding='utf-8')
    body, registration = original.split('extern "C"\nbool RhRegisterOSModule', 1)
    body = body.replace('#include <windows.h>',
        '#define WCHAR GUIDEXOS_PROBE_WINDOWS_WCHAR\n#include <windows.h>\n#undef WCHAR')
    consumer_path = root / 'Tests/NativeAotUnwind/code_manager_consumer_tests.cpp'
    consumer = consumer_path.read_text(encoding='utf-8')
    start = consumer.index('#pragma pack(push, 1)')
    end = consumer.index('struct MappedImage')
    # Remove all ABI replicas and the legacy registration interceptors. The
    # actual target types and implementation are in this same translation unit.
    consumer = consumer[:start] + consumer[end:]
    consumer = consumer.replace('#include <windows.h>', '')
    consumer = consumer.replace('../../Tools/Phase23/', str(root / 'Tools/Phase23').replace('\\', '/') + '/')
    consumer = consumer.replace('ehState.Pointer(1)', 'R29EhPointer(ehState, 1)')
    helper = '''
static uintptr_t R29EhPointer(const EHEnumState& state, size_t index) {
    uintptr_t value = 0;
    std::memcpy(&value, reinterpret_cast<const unsigned char*>(&state) + index * sizeof(value), sizeof(value));
    return value;
}
static_assert(sizeof(REGDISPLAY) == 304, "actual target REGDISPLAY ABI");
static_assert(sizeof(MethodInfo) == 72, "actual target MethodInfo ABI");
static_assert(sizeof(EHEnumState) == 24, "actual target EHEnumState ABI");
'''
    consumer = consumer.replace('struct MappedImage', helper + '\nstruct MappedImage', 1)
    tests = root / 'Tests/NativeAotUnwind/coff_preparation_r29_tests.cpp'
    consumer = consumer.replace('int main(int argc, char** argv)',
        '#include "' + tests.as_posix() + '"\nint main(int argc, char** argv)', 1)
    consumer = consumer.replace('const size_t originalImageSize = image.bytes.size();',
        'RunPreparationTests(image, argv[2]);\n        const size_t originalImageSize = image.bytes.size();', 1)
    staged = out / 'source_consumer.cpp'
    staged.write_text(body + '\n' + consumer, encoding='utf-8')
    entry = entries[0]
    command = entry['command']
    replaced = False
    for candidate in (entry['file'].replace('/', '\\'), entry['file']):
        if candidate in command:
            command = command.replace(candidate, '"' + str(staged) + '"', 1)
            replaced = True
            break
    if not replaced:
        raise SystemExit('Source substitution failed')
    command = re.sub(r'/Fo\S+', '/Fo"' + str(out / 'source_consumer.obj').replace('\\', '/') + '"', command)
    command = re.sub(r'/Fd\S+', '/Fd"' + str(out / 'source_consumer.pdb').replace('\\', '/') + '"', command)
    command = re.sub(r'(?<!\S)-c(?!\S)', '', command)
    command += (' /std:c++17 /D_HAS_STD_BYTE=0 /DNOMINMAX /EHsc /WX- /I"' + str(source_root) +
                '" /I"' + str(source_root / 'windows') + '" /I"' + str(root / 'Tools/Phase23') + '"')
    results = {'sourceSha256': sha(source), 'consumerSha256': sha(consumer_path),
               'testsSha256': sha(tests), 'generatedSourceSha256': sha(staged),
               'preparationHeaderSha256': sha(root / 'Tools/Phase23/coff_preparation_r29.h'),
               'compileCommandsSha256': sha(runtime / 'artifacts/obj/coreclr/guidexos.x64.Release/compile_commands.json'),
               'sourceTypes': 'actual pinned target headers; no copied ABI declarations',
               'targetMacros': ['TARGET_GUIDEXOS', 'TARGET_AMD64'],
               'hostedWindowsUnwindReference': True, 'productionRegistrationEnabled': False,
               'fixtureSha256': sha(a.fixture_root / 'publish/guideXOS.NativeAotGcEhFixture.exe'),
               'mapSha256': sha(a.fixture_root / 'gc-eh-fixture.map'), 'configurations': {}}
    vcvars = r'C:\Program Files\Microsoft Visual Studio\18\Community\VC\Auxiliary\Build\vcvars64.bat'
    for config, flags in (('Debug', '/Od /Zi'), ('Release', '/O2')):
        exe = out / (config + '.exe')
        batch = out / ('build-' + config + '.cmd')
        batch.write_text('@echo off\ncall "' + vcvars + '" >nul\nif errorlevel 1 exit /b %errorlevel%\n' +
            'cd /d "' + str(out) + '"\n' + command + ' ' + flags + ' /Fe:"' + str(exe) +
            '" /link ntdll.lib\nexit /b %errorlevel%\n', encoding='utf-8')
        with (out / ('build-' + config + '.log')).open('wb') as log:
            build = subprocess.run(['cmd.exe', '/d', '/s', '/c', str(batch)], stdout=log, stderr=subprocess.STDOUT).returncode
        result = {'buildExit': build}
        if build == 0:
            with (out / ('run-' + config + '.log')).open('wb') as log:
                result['runExit'] = subprocess.run([str(exe),
                    str((a.fixture_root / 'publish/guideXOS.NativeAotGcEhFixture.exe').resolve()),
                    str((a.fixture_root / 'gc-eh-fixture.map').resolve())], stdout=log, stderr=subprocess.STDOUT).returncode
            result['executableSha256'] = sha(exe)
        results['configurations'][config] = result
    (out / 'results.json').write_text(json.dumps(results, indent=2) + '\n', encoding='utf-8')
    if any(c.get('runExit', 1) != 0 for c in results['configurations'].values()):
        raise SystemExit('Source consumer qualification failed; see logs')


if __name__ == '__main__':
    main()
