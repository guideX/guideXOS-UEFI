"""Extend the R25 staged runtime with bounded GC descriptor validation."""
import argparse
from pathlib import Path
import shutil
import subprocess
import sys

parser = argparse.ArgumentParser()
parser.add_argument("--runtime", required=True, type=Path)
parser.add_argument("--output", required=True, type=Path)
args = parser.parse_args()
here = Path(__file__).resolve().parent
subprocess.run([sys.executable, str(here / "stage_registration_r25.py"),
                "--runtime", str(args.runtime), "--output", str(args.output)], check=True)
path = args.output / "RuntimeInstance.cpp"
text = path.read_text(encoding="utf-8")
old = "!guidexos::eh25::ValidateRoots(*record))"
if text.count(old) != 1:
    raise SystemExit("R25 publication seam mismatch")
text = text.replace(old, "!guidexos::eh25::ValidateRoots(*record) ||\n        !guidexos::gc27::ValidateDescriptors(*record))")
text = text.replace('#include "guidexos/bounded_eh_r25.h"',
                    '#include "guidexos/bounded_eh_r25.h"\n#include "guidexos/gc_metadata_r27.h"')
path.write_text(text, encoding="utf-8", newline="\r\n")
for name in ("gc_metadata_r27.h", "bounded_gc_bits_r27.h"):
    shutil.copyfile(here / name, args.output / "guidexos" / name)
