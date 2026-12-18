"""Hash evaluated source items for the experimental kernel and CoreLib.

Generated items added during targets are inventoried separately.
"""
import hashlib
import json
import os
import subprocess
import sys
from pathlib import Path

root = Path(__file__).resolve().parents[2]
out = root / 'out/recovery4r5r7'
runtime = out / 'runtime-source'
project = runtime / 'src/coreclr/nativeaot/System.Private.CoreLib/src/System.Private.CoreLib.csproj'
env = os.environ.copy()
env.update(DOTNET_GENERATE_ASPNET_CERTIFICATE='false', DOTNET_CLI_TELEMETRY_OPTOUT='1',
           DOTNET_CLI_HOME=str(out / 'kernel/dotnet-home'))
jobs = [
    ('kernel', ['dotnet', 'msbuild', str(root / 'guideXOS/guideXOS.csproj'), '-p:Configuration=Release',
                '-p:UefiDiagnosticMode=ExperimentalResolverEvidence', '-p:SkipISO=true'], root),
    ('corelib', [str(root / 'out/rt/.dotnet/dotnet.exe'), 'msbuild', str(project),
                 '-p:Configuration=Release', '-p:TargetOS=guidexos', '-p:TargetArchitecture=x64',
                 '-p:TargetsWindows=true', '-p:TargetsGuidexos=true', '-p:BuildArchitecture=x64',
                 '-p:HostOS=windows', '-p:Platform=x64', '-p:CoreCLRConfiguration=Release',
                 f'-p:RuntimeBinDir={out / "runtime-pack-6/_phase26-build/corelib-output"}\\',
                 f'-p:IntermediatesDir={runtime / "artifacts/obj/coreclr/guidexos.x64.Release"}'], runtime)]
for label, args, cwd in jobs:
    if '--kernel-only' in sys.argv and label != 'kernel' or '--corelib-only' in sys.argv and label != 'corelib':
        continue
    job_env = env.copy()
    if label == 'corelib':
        job_env.pop('DOTNET_CLI_HOME', None)
    data = subprocess.check_output(args + ['-nologo', '-v:q', '-getItem:Compile'], cwd=cwd,
                                   env=job_env, text=True, timeout=120)
    items = json.loads(data)['Items']['Compile']
    paths = sorted({Path(item['FullPath']) for item in items}, key=str)
    missing = [str(p) for p in paths if not p.is_file()]
    if missing:
        raise ValueError('Missing evaluated source items: ' + repr(missing))
    result = [{'path': p.relative_to(root).as_posix() if p.is_relative_to(root) else str(p),
               'sha256': hashlib.sha256(p.read_bytes()).hexdigest().upper()} for p in paths]
    (out / (label + '-compile-items.json')).write_text(json.dumps(result, indent=2) + '\n', encoding='utf-8')
    print(label, len(result), 'evaluated source items')
