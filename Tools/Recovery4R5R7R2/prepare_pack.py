"""Create an isolated experimental package feed with the hardened shim."""
import hashlib
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

root = Path(__file__).resolve().parents[2]
out = root / 'out/recovery4r5r7r2'
pack = out / 'runtime-pack'
if (pack / 'packages').exists():
    raise SystemExit('Refusing to replace an existing pack')
pack.mkdir(parents=True, exist_ok=True)
source = root / 'Tools/Recovery4R5R7R2/guidexos_experimental_shim.cpp'
obj = out / 'guidexos_experimental_shim.obj'
vcvars = Path(r'C:\Program Files\Microsoft Visual Studio\18\Community\VC\Auxiliary\Build\vcvars64.bat')
command = f'call "{vcvars}" >nul && cl /nologo /c /O1 /GS- /GR- /EHs-c- /Zl /D_CRT_SECURE_NO_WARNINGS /Fo"{obj}" "{source}"'
with (out / 'shim-build-3.log').open('xb') as log:
    subprocess.run(f'cmd.exe /d /s /c "{command}"', check=True,
                   stdout=log, stderr=subprocess.STDOUT)
original = root / 'out/recovery4r5r7/runtime-pack-6'
shutil.copytree(original / 'packages', pack / 'packages')
shutil.copyfile(original / 'guidexos-runtime-pack.manifest.json',
                pack / 'guidexos-runtime-pack.manifest.json')
package = pack / 'packages/runtime.guidexos-x64.microsoft.dotnet.ilcompiler.9.0.0.nupkg'
temporary = out / 'patched-package.zip'
with zipfile.ZipFile(package) as src, zipfile.ZipFile(temporary, 'w') as dst:
    member = 'sdk/guidexos_link_shim.obj'
    if src.namelist().count(member) != 1:
        raise SystemExit('Unexpected shim package layout')
    for info in src.infolist():
        if info.filename == '.signature.p7s':
            raise SystemExit('Refusing to modify a signed package')
        dst.writestr(info, obj.read_bytes() if info.filename == member else src.read(info))
temporary.replace(package)
print('Experimental shim SHA256', hashlib.sha256(obj.read_bytes()).hexdigest().upper())
subprocess.run([sys.executable, '-B', str(Path(__file__).with_name('record_pack.py'))], check=True)
