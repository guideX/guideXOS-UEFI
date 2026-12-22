"""Build the hosted GS/SEH harness using the exact selected MSVC object."""
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'out/recovery4r5r7r1r1/gs-hosted-protected'
OUT.mkdir(parents=True, exist_ok=False)
vcvars = r'C:\Program Files\Microsoft Visual Studio\18\Community\VC\Auxiliary\Build\vcvars64.bat'
source = Path(__file__).with_name('gs_harness.cpp').resolve()
gs = ROOT / 'out/recovery4r5r7r1r1/gs-pack-protected/gshandler.obj'
command = (f'call "{vcvars}" >nul && cl /nologo /Od /GS /MT /EHsc '
           f'/Fo"{OUT / "harness.obj"}" /Fe"{OUT / "harness.exe"}" "{source}" "{gs}" '
           f'/link /opt:ref /map:"{OUT / "harness.map"}"')
with (OUT / 'build.log').open('xb') as log:
    subprocess.run(f'cmd.exe /d /s /c "{command}"', cwd=OUT, check=True,
                   stdout=log, stderr=subprocess.STDOUT)
print('Hosted harness built', OUT)
