"""Inventory R24 lazy P/Invoke nodes against pinned source and the local shim."""
import argparse
import json
from pathlib import Path
import re
import subprocess

def main():
    p = argparse.ArgumentParser()
    p.add_argument("--runtime", type=Path, required=True)
    p.add_argument("--output", type=Path, required=True)
    args = p.parse_args()
    root = Path(__file__).resolve().parents[2]
    audit = json.loads((root / "docs/evidence/R24/nativeaot-audit.json").read_text(encoding="utf-8-sig"))
    symbols = audit["targetPInvokeFixups"]["PInvokeMethodFixup"]
    entries = []
    names = [s.rsplit("__", 1)[1] for s in symbols]
    pattern = "|".join(re.escape(n) for n in names)
    result = subprocess.run(["git", "-C", str(args.runtime), "grep", "-n", "-I", "-E", pattern,
        "--", "src/libraries/Common/src/Interop", "src/coreclr/nativeaot",
        "src/libraries/System.Private.CoreLib"], text=True, encoding="utf-8", capture_output=True)
    if result.returncode not in (0, 1):
        raise SystemExit(result.stderr)
    declarations = {name: [] for name in names}
    for line in result.stdout.splitlines():
        if not (".cs:" in line and re.search(r"\b(extern|partial|LibraryImport|DllImport)\b", line)):
            continue
        for name in names:
            if re.search(r"\b" + re.escape(name) + r"\s*\(", line) or ('EntryPoint = "' + name + '"') in line:
                declarations[name].append(line.split(":", 2)[:2])
    shim = (root / "Tools/Phase23/guidexos_link_shim.cpp").read_text(encoding="utf-8").splitlines()
    for symbol, name in zip(symbols, names):
        module = re.search(r"__Module__(.*?)_2050__", symbol).group(1).replace("_dll", ".dll")
        hits = [i for i, line in enumerate(shim, 1) if 'shim_name_is(functionName, "' + name + '")' in line]
        entries.append({
            "symbol": symbol, "referencingObject": "target-proof.obj (ILC PInvokeMethodFixup)",
            "expectedProvider": module + "!" + name, "abi": "Microsoft x64, Windows declaration",
            "sourceDeclarationCandidates": [":".join(hit) for hit in declarations[name]],
            "shimNameMappingLines": hits,
            "prerequisites": "A real module resolver and a provider with the declared API semantics",
            "transitiveDependencies": "PalGetProcAddress and module ownership/lifetime",
            "osAssumptions": "Windows DLL and its service contract",
            "guidexosImplementation": "Name mapping only; semantics unqualified" if hits else "No name mapping found",
            "integration": "Qualify a bounded GUIDEXOS service or remove the reachable dependency at source",
        })
    args.output.write_text(json.dumps({"scope": "ILC lazy fixups, not linker unresolved symbols",
        "sourceCommit": "9d5a6a9aa463d6d10b0b0ba6d5982cc82f363dc3",
        "methods": entries, "modules": audit["targetPInvokeFixups"]["PInvokeModuleFixup"]},
        indent=2) + "\n", encoding="utf-8")

if __name__ == "__main__":
    main()
