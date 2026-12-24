"""Build the R1R4 experimental and production-policy kernels offline."""
import os
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
if sys.argv[1:] not in ([], ['--production']):
    raise SystemExit('Only --production is supported')
production = bool(sys.argv[1:])
OUT = ROOT / 'out/recovery4r5r7r1r4' / (
    'production-kernel' if production else 'kernel')
if OUT.exists():
    raise SystemExit('Refusing to replace existing R1R4 kernel build')
OUT.mkdir(parents=True)
VC = Path(r'C:\Program Files\Microsoft Visual Studio\18\Community\VC\Tools\MSVC\14.52.37025')
SDK = Path(r'C:\Program Files (x86)\Windows Kits\10')
versions = [path.name for path in (SDK / 'Lib').iterdir()
            if (path / 'ucrt/x64').is_dir() and (path / 'um/x64').is_dir()]
version = max(versions, key=lambda value: tuple(map(int, value.split('.'))))
env = os.environ.copy()
env.update({'DOTNET_CLI_HOME': str(OUT / 'dotnet-home'),
            'DOTNET_GENERATE_ASPNET_CERTIFICATE': 'false',
            'DOTNET_CLI_TELEMETRY_OPTOUT': '1',
            'MSBUILDDISABLENODEREUSE': '1', 'SkipVCEnvInit': '1',
            'VisualStudioVersion': '17.0', 'VCToolsInstallDir': str(VC) + '\\',
            'WindowsSdkDir': str(SDK) + '\\', 'WindowsSDKVersion': version + '\\',
            'UCRTVersion': version})
env['PATH'] = str(VC / 'bin/Hostx64/x64') + os.pathsep + env['PATH']
env['LIB'] = ';'.join(map(str, [VC / 'lib/x64', SDK / 'Lib' / version / 'ucrt/x64',
                                SDK / 'Lib' / version / 'um/x64']))
env['INCLUDE'] = ';'.join(map(str, [VC / 'include', SDK / 'Include' / version / 'ucrt',
                                    SDK / 'Include' / version / 'um',
                                    SDK / 'Include' / version / 'shared']))
mode = 'Ring3Phase26' if production else 'ExperimentalResolverEvidenceR1R2'
(OUT / 'build-mode.txt').write_text(mode + '\n', encoding='utf-8')
command = ['dotnet', 'publish', str(ROOT / 'guideXOS/guideXOS.csproj'),
           '-c', 'Release', '--no-restore', '-m:1', '-nr:false',
           '-p:UseSharedCompilation=false', '-p:SkipISO=true',
           '-p:IlcUseEnvironmentalTools=true', '-p:UefiDiagnosticMode=' + mode,
           f'-p:IntermediateOutputPath={OUT.as_posix()}/obj/',
           f'-p:BaseOutputPath={OUT.as_posix()}/bin/',
           f'-p:KernelLinkMapPath={OUT.as_posix()}/Kernel.map']
with (OUT / 'kernel-build.log').open('xb') as log:
    result = subprocess.run(command, cwd=ROOT, env=env, stdout=log,
                            stderr=subprocess.STDOUT)
if result.returncode:
    raise SystemExit(result.returncode)
subprocess.run([sys.executable, '-B', str(ROOT / 'Tools/pe_to_elf_v2.py'),
                str(OUT / 'bin/Release/net7.0/win-x64/native/guideXOS.exe'),
                str(OUT / 'kernel.elf'), '--map', str(OUT / 'Kernel.map'),
                '--symbol', 'KMain'], cwd=ROOT, check=True)
