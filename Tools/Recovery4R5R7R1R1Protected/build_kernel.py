"""Publish the separately selected experimental kernel with normal linking."""
import os
import subprocess
import sys
from pathlib import Path

root = Path(__file__).resolve().parents[2]
if sys.argv[1:] not in ([], ['--production']):
    raise SystemExit('Only --production is supported')
production = bool(sys.argv[1:])
out = root / 'out/recovery4r5r7r1r1/gs-protected' / ('production-phase26' if production else 'kernel-sites-3')
if out.exists():
    raise SystemExit('Refusing to replace an existing kernel build')
out.mkdir(parents=True)
vc = Path(r'C:\Program Files\Microsoft Visual Studio\18\Community\VC\Tools\MSVC\14.52.37025')
sdk = Path(r'C:\Program Files (x86)\Windows Kits\10')
versions = [p.name for p in (sdk / 'Lib').iterdir()
            if (p / 'ucrt/x64').is_dir() and (p / 'um/x64').is_dir()]
version = max(versions, key=lambda s: tuple(map(int, s.split('.'))))
env = os.environ.copy()
env.update({'DOTNET_CLI_HOME': str(out / 'dotnet-home'), 'DOTNET_GENERATE_ASPNET_CERTIFICATE': 'false',
            'DOTNET_CLI_TELEMETRY_OPTOUT': '1', 'MSBUILDDISABLENODEREUSE': '1',
            'SkipVCEnvInit': '1', 'VisualStudioVersion': '17.0',
            'VCToolsInstallDir': str(vc) + '\\', 'WindowsSdkDir': str(sdk) + '\\',
            'WindowsSDKVersion': version + '\\', 'UCRTVersion': version})
env['PATH'] = str(vc / 'bin/Hostx64/x64') + os.pathsep + env['PATH']
env['LIB'] = ';'.join(map(str, [vc / 'lib/x64', sdk / 'Lib' / version / 'ucrt/x64',
                                sdk / 'Lib' / version / 'um/x64']))
env['INCLUDE'] = ';'.join(map(str, [vc / 'include', sdk / 'Include' / version / 'ucrt',
                                    sdk / 'Include' / version / 'um', sdk / 'Include' / version / 'shared']))
args = ['dotnet', 'publish', str(root / 'guideXOS/guideXOS.csproj'), '-c', 'Release', '--no-restore',
        '-m:1', '-nr:false', '-p:UseSharedCompilation=false', '-p:SkipISO=true',
        '-p:IlcUseEnvironmentalTools=true',
        '-p:UefiDiagnosticMode=' + ('Ring3Phase26' if production else 'ExperimentalResolverEvidenceR1R1Protected'),
        f'-p:IntermediateOutputPath={out.as_posix()}/obj/', f'-p:BaseOutputPath={out.as_posix()}/bin/',
        f'-p:KernelLinkMapPath={out.as_posix()}/Kernel.map']
with (out / 'kernel-build.log').open('wb') as log:
    result = subprocess.run(args, cwd=root, env=env, stdout=log, stderr=subprocess.STDOUT)
raise SystemExit(result.returncode)
