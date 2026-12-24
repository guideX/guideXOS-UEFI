"""Build the Phase 26 V2 resolver with the private R1R2 runtime pack."""
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'out/recovery4r5r7r1r2/workload-2'
FEED = ROOT / 'out/recovery4r5r7r1r2/runtime-pack-5/packages'
VC = Path(r'C:\Program Files\Microsoft Visual Studio\18\Community\VC\Tools\MSVC\14.52.37025\bin\Hostx64\x64')
PROJECT = ROOT / 'Tests/Phase26/ExperimentalResolver/guideXOS.ExperimentalResolver.csproj'


def main():
    if OUT.exists():
        raise SystemExit('Refusing to replace existing R1R2 workload build')
    if not FEED.is_dir():
        raise SystemExit('R1R2 runtime pack is missing')
    OUT.mkdir(parents=True)
    template = (ROOT / 'Tools/Phase23/NuGet.Phase23.config').read_text()
    (OUT / 'NuGet.Config').write_text(
        template.replace('__PHASE23_FEED__', str(FEED)), encoding='utf-8')
    common = [
        '-p:Phase23Guidexos=true', '-p:ExperimentalSecurityEntry=true',
        '-p:RuntimeIdentifier=guidexos-x64', '-p:RuntimeFrameworkVersion=9.0.0',
        '-p:TargetLatestRuntimePatch=false', '-p:UseAppHost=false',
        '-p:PublishAot=true', '-p:SelfContained=true',
        '-p:IlcUseEnvironmentalTools=true', '-p:UseSharedCompilation=false',
        f'-p:Phase23LinkMap={OUT / "guidexos.map"}',
        f'-p:CppLinker={VC / "link.exe"}', f'-p:CppLibCreator={VC / "lib.exe"}',
        f'-p:BaseIntermediateOutputPath={OUT / "obj"}/',
        f'-p:OutputPath={OUT / "bin"}/', f'-p:PublishDir={OUT / "publish"}/',
        f'-p:RestorePackagesPath={OUT / "packages-cache"}',
    ]
    commands = [
        ('restore', ['dotnet', 'restore', str(PROJECT), '--configfile',
                     str(OUT / 'NuGet.Config'), '--force-evaluate', '--no-cache',
                     *common]),
        ('publish', ['dotnet', 'publish', str(PROJECT), '--no-restore', *common]),
    ]
    for name, command in commands:
        with (OUT / (name + '.log')).open('xb') as stream:
            subprocess.run(command, cwd=ROOT, check=True, stdout=stream,
                           stderr=subprocess.STDOUT)
    print('R1R2 workload published:', OUT)


if __name__ == '__main__':
    main()
