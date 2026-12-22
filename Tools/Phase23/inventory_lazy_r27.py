"""Compare the rebuilt COFF object's lazy fixups with the R25 inventory."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--object", required=True, type=Path)
    p.add_argument("--dumpbin", required=True, type=Path)
    p.add_argument("--output", required=True, type=Path)
    a = p.parse_args()
    prior = json.loads(Path("docs/evidence/R25/lazy-provider-inventory.json").read_text(encoding="utf-8-sig"))
    output = subprocess.check_output([str(a.dumpbin), "/nologo", "/symbols", str(a.object)],
                                     text=True, errors="replace")
    methods = sorted(set(re.findall(r"\b__pinvoke_[A-Za-z0-9_]+", output)))
    modules = sorted(set(re.findall(r"\b__nativemodule_[A-Za-z0-9_]+", output)))
    expected = sorted(item["symbol"] for item in prior["methods"])
    if methods != expected or modules != sorted(prior["modules"]):
        raise SystemExit("Rebuilt fixups differ from R25")
    unmapped = [item["expectedProvider"] for item in prior["methods"] if not item["shimNameMappingLines"]]
    result = {"objectSha256": hashlib.sha256(a.object.read_bytes()).hexdigest().upper(),
              "methodCount": len(methods), "moduleCount": len(modules),
              "methods": methods, "modules": modules, "noShimNameMapping": unmapped,
              "qualification": "Name mappings do not establish provider semantics or reachability."}
    a.output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
