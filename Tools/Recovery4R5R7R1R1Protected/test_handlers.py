"""Exercise the actual /GS-enabled private shim with a hosted PAL exit."""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'out/recovery4r5r7r1r1/protected-hosted'
PACK = ROOT / 'out/recovery4r5r7r1r1/gs-pack-protected'
source = Path(__file__).with_name('handler_harness.cpp').resolve()
vcvars = r'C:\Program Files\Microsoft Visual Studio\18\Community\VC\Auxiliary\Build\vcvars64.bat'
if sys.argv[1:] != ['--existing']:
    OUT.mkdir(exist_ok=False)
    command = (f'call "{vcvars}" >nul && cl /nologo /c /O1 /GS /GR- /EHs-c- /Zl '
               f'/Fo"{OUT / "harness.obj"}" "{source}" && '
               f'link /nologo /nodefaultlib /opt:ref /entry:HarnessEntry /subsystem:console '
               f'/out:"{OUT / "harness.exe"}" "{OUT / "harness.obj"}" '
               f'"{PACK / "guidexos_experimental_shim.obj"}" "{PACK / "gshandler.obj"}" kernel32.lib')
    with (OUT / 'build.log').open('xb') as log:
        subprocess.run(f'cmd.exe /d /s /c "{command}"', check=True, cwd=OUT,
                       stdout=log, stderr=subprocess.STDOUT)

for case, expected in [('v', 0), ('i', 0xc003), ('z', 0xc003),
                       ('r', 0xc005), ('e', 0), ('s', None)]:
    try:
        p = subprocess.run([str(OUT / 'harness.exe'), case], timeout=2)
        passed = expected is not None and p.returncode == expected
    except subprocess.TimeoutExpired:
        passed = expected is None
    print(case, 'PASS' if passed else 'FAIL')
    if not passed:
        raise SystemExit(1)
