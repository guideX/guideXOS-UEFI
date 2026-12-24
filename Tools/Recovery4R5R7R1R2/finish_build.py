"""Build, verify and package the R1R2 candidate without guest execution."""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TOOLS = ROOT / 'Tools/Recovery4R5R7R1R2'
OUT = ROOT / 'out/recovery4r5r7r1r2'


def run(*args):
    subprocess.run([sys.executable, '-B', *map(str, args)], cwd=ROOT,
                   check=True)


run(TOOLS / 'build_runtime_pack.py')
run(TOOLS / 'build_workload.py')
run(TOOLS / 'finalize_workload.py')
image = OUT / 'final-image-2/guideXOS.ExperimentalResolver.exe'
descriptor = image.with_suffix('.gxmi')
run('Tools/Phase26/build_phase26_descriptor.py', image,
    OUT / 'workload-2/guidexos.map', descriptor)
run('Tools/Recovery4R5R6/generate_identity.py', image, descriptor, TOOLS)
run(TOOLS / 'generate_sites.py')
run(TOOLS / 'verify_compiled_runtime.py')
run(TOOLS / 'build_kernel.py')
run('Tools/pe_to_elf_v2.py',
    OUT / 'kernel-2/bin/Release/net7.0/win-x64/native/guideXOS.exe',
    OUT / 'kernel-2/kernel.elf', '--map', OUT / 'kernel-2/Kernel.map',
    '--symbol', 'KMain')
run(TOOLS / 'build_kernel.py', '--production')
run(TOOLS / 'verify_kernel.py')
run(TOOLS / 'stage_package.py')
print('R1R2 offline build and package completed:', OUT)
