"""Finalize and package a fresh GS-enabled workload build."""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
OUT = ROOT / 'out/recovery4r5r7r1r1/gs-protected'
TOOLS = ROOT / 'Tools/Recovery4R5R7R1R1Protected'
IMAGE = OUT / 'final-image-4/guideXOS.ExperimentalResolver.exe'
DESCRIPTOR = IMAGE.with_suffix('.gxmi')
KERNEL = OUT / 'kernel-sites-3'


def run(*args):
    subprocess.run([sys.executable, '-B', *map(str, args)], cwd=ROOT, check=True)


run(TOOLS / 'finalize_workload.py')
run('Tools/Phase26/build_phase26_descriptor.py', IMAGE, OUT / 'workload-4/guidexos.map', DESCRIPTOR)
run('Tools/Recovery4R5R6/generate_identity.py', IMAGE, DESCRIPTOR, TOOLS)
run(TOOLS / 'generate_sites.py')
run(TOOLS / 'verify_binary.py')
run(TOOLS / 'build_kernel.py')
run('Tools/pe_to_elf_v2.py', KERNEL / 'bin/Release/net7.0/win-x64/native/guideXOS.exe',
    KERNEL / 'kernel.elf', '--map', KERNEL / 'Kernel.map', '--symbol', 'KMain')
run(TOOLS / 'stage_package.py')
