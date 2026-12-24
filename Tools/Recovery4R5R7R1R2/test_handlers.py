"""Exercise the compiled R1R2 shim and context hook on the Windows host."""
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'out/recovery4r5r7r1r2/hosted-hook-tests-3'
PACK = ROOT / 'out/recovery4r5r7r1r2/runtime-pack-5'
GS = ROOT / 'out/recovery4r5r7r1r1/gs-pack-protected/gshandler.obj'
SOURCE = ROOT / 'Tools/Recovery4R5R7R1R2/handler_harness.cpp'
VCVARS = r'C:\Program Files\Microsoft Visual Studio\18\Community\VC\Auxiliary\Build\vcvars64.bat'
if OUT.exists():
    raise SystemExit('Refusing to replace existing hosted hook tests')
OUT.mkdir(parents=True)
command = (f'call "{VCVARS}" >nul && cl /nologo /c /O1 /GS /GR- /EHs-c- /Zl '
           f'/Fo"{OUT / "harness.obj"}" "{SOURCE}" && '
           f'link /nologo /nodefaultlib /opt:ref /entry:HarnessEntry /subsystem:console '
           f'/out:"{OUT / "harness.exe"}" "{OUT / "harness.obj"}" '
           f'"{PACK / "guidexos_link_shim.obj"}" "{GS}" kernel32.lib')
with (OUT / 'build.log').open('xb') as stream:
    subprocess.run(f'cmd.exe /d /s /c "{command}"', cwd=OUT, check=True,
                   stdout=stream, stderr=subprocess.STDOUT)

cases = [('v', 0), ('i', 0xC003), ('z', 0xC003), ('r', 0xC005),
         ('s', None), ('p', 0), ('n', 0xC006)]
for mode, expected in cases:
    try:
        process = subprocess.run([str(OUT / 'harness.exe'), mode], timeout=2)
        passed = expected is not None and process.returncode == expected
    except subprocess.TimeoutExpired:
        passed = expected is None
    print(mode, 'PASS' if passed else f'FAIL (expected {expected}, got {process.returncode if expected is not None else "timeout"})')
    if not passed:
        raise SystemExit(1)
print(f'compiled shim/context tests: {len(cases)}/{len(cases)} passed')
