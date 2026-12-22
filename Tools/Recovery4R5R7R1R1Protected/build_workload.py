"""Publish the experimental workload into a fresh isolated directory."""
import subprocess
from pathlib import Path

root = Path(__file__).resolve().parents[2]
out = root / 'out/recovery4r5r7r1r1/gs-protected/workload-4'
out.parent.mkdir(parents=True, exist_ok=True)
if out.exists():
    raise SystemExit('Refusing to replace an existing workload build')
out.mkdir(parents=True)
feed = root / 'out/recovery4r5r7r1r1/gs-pack-protected/packages'
template = (root / 'Tools/Phase23/NuGet.Phase23.config').read_text()
(out / 'NuGet.Config').write_text(template.replace('__PHASE23_FEED__', str(feed)), encoding='utf-8')
vc = Path(r'C:\Program Files\Microsoft Visual Studio\18\Community\VC\Tools\MSVC\14.52.37025\bin\Hostx64\x64')
project = root / 'Tests/Phase26/ExperimentalResolver/guideXOS.ExperimentalResolver.csproj'
common = ['-p:Phase23Guidexos=true', '-p:ExperimentalSecurityEntry=true',
    '-p:RuntimeIdentifier=guidexos-x64', '-p:RuntimeFrameworkVersion=9.0.0',
    '-p:TargetLatestRuntimePatch=false', '-p:UseAppHost=false', '-p:PublishAot=true',
    '-p:SelfContained=true', '-p:IlcUseEnvironmentalTools=true', '-p:UseSharedCompilation=false',
    f'-p:Phase23LinkMap={out / "guidexos.map"}', f'-p:CppLinker={vc / "link.exe"}',
    f'-p:CppLibCreator={vc / "lib.exe"}', f'-p:BaseIntermediateOutputPath={out / "obj"}/',
    f'-p:OutputPath={out / "bin"}/', f'-p:PublishDir={out / "publish"}/',
    f'-p:RestorePackagesPath={out / "packages-cache"}']
for name, args in [('restore', ['dotnet', 'restore', str(project), '--configfile',
        str(out / 'NuGet.Config'), '--force-evaluate', '--no-cache', *common]),
        ('publish', ['dotnet', 'publish', str(project), '--no-restore', *common])]:
    with (out / (name + '.log')).open('wb') as log:
        subprocess.run(args, cwd=root, check=True, stdout=log, stderr=subprocess.STDOUT)
print('Workload published:', out)
