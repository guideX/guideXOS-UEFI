"""Generate the resolver site contract and build its isolated package."""
import subprocess
import sys
from pathlib import Path

root = Path(__file__).resolve().parents[2]
tools = root / 'Tools/Recovery4R5R7R1R1'
kernel = root / 'out/recovery4r5r7r1r1/kernel-sites-3'

def run(*args):
    subprocess.run([sys.executable, '-B', *map(str, args)], cwd=root, check=True)

run(tools / 'generate_sites.py')
run(tools / 'build_kernel.py')
run('Tools/pe_to_elf_v2.py', kernel / 'bin/Release/net7.0/win-x64/native/guideXOS.exe',
    kernel / 'kernel.elf', '--map', kernel / 'Kernel.map', '--symbol', 'KMain')
run(tools / 'stage_package.py')
