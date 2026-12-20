"""Finalize and qualify the new artifacts after build_workload.py succeeds."""
import subprocess
import sys
from pathlib import Path

root = Path(__file__).resolve().parents[2]
out = root / 'out/recovery4r5r7r2'
tools = root / 'Tools/Recovery4R5R7R2'
image = out / 'final-image-4/guideXOS.ExperimentalResolver.exe'
descriptor = image.with_suffix('.gxmi')
kernel = out / 'kernel-sites-3'

def run(*args):
    subprocess.run([sys.executable, '-B', *map(str, args)], cwd=root, check=True)

run(tools / 'finalize_workload.py')
run('Tools/Phase26/build_phase26_descriptor.py', image, out / 'workload-4/guidexos.map', descriptor)
run('Tools/Recovery4R5R6/generate_identity.py', image, descriptor, tools)
run(tools / 'verify_binary.py')
run(tools / 'rebuild_kernel.py')
