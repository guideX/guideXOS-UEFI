"""Compile the real R2 shim for a bounded Windows-hosted negative harness."""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'out/recovery4r5r7r1r1/hosted-handlers-4'
VCVARS = r'C:\Program Files\Microsoft Visual Studio\18\Community\VC\Auxiliary\Build\vcvars64.bat'
shim = ROOT / 'Tools/Recovery4R5R7R2/guidexos_experimental_shim.cpp'
harness = Path(__file__).with_name('handler_harness.cpp').resolve()
command = (f'call "{VCVARS}" >nul && cl /nologo /c /O1 /GS- /GR- /EHs-c- /Zl '
           f'/Gy /Gw /Oi- /Fo"{OUT / "shim.obj"}" "{shim}" && '
           f'cl /nologo /c /O1 /GS- /GR- /EHs-c- /Zl /Gy /Gw '
           f'/Fo"{OUT / "harness.obj"}" "{harness}" && '
           f'link /nologo /nodefaultlib /opt:ref /entry:HarnessEntry /subsystem:console '
           f'/out:"{OUT / "harness.exe"}" "{OUT / "shim.obj"}" "{OUT / "harness.obj"}" kernel32.lib')
if sys.argv[1:] != ['--existing']:
    OUT.mkdir(parents=True, exist_ok=False)
    with (OUT / 'build.log').open('xb') as log:
        subprocess.run(f'cmd.exe /d /s /c "{command}"', cwd=OUT,
                       stdout=log, stderr=subprocess.STDOUT, check=True)

results = []
for case, expected in [('v', 0), ('i', 0xc003), ('z', 0xc003),
                       ('r', 0xc005), ('g', 0xc004), ('e', 0), ('s', None)]:
    try:
        p = subprocess.run([str(OUT / 'harness.exe'), case], timeout=2, check=False)
        actual = p.returncode
        passed = expected is not None and actual == expected
    except subprocess.TimeoutExpired:
        actual = 'timeout'
        passed = expected is None
    results.append((case, expected, actual, passed))
    print(case, 'expected', expected, 'observed', actual, 'PASS' if passed else 'FAIL')
import json
if sys.argv[1:] != ['--existing']:
    (OUT / 'results.json').write_text(json.dumps(results, indent=2) + '\n')
if not all(r[3] for r in results):
    raise SystemExit(1)
