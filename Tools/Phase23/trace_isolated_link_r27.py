"""Recompile the retained proof with the isolated ILC and link the rebuilt runtime."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import subprocess


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest().upper()


def main():
    parser = argparse.ArgumentParser()
    for name in ("baseline", "ilc", "runtime-library", "linker", "output"):
        parser.add_argument("--" + name, required=True, type=Path)
    parser.add_argument("--coff-probe", type=Path)
    parser.add_argument("--asset", action="append", default=[], metavar="NAME=PATH")
    a = parser.parse_args()
    assets = {}
    for item in a.asset:
        name, path = item.split("=", 1)
        resolved = Path(path).resolve()
        if not resolved.is_file() or name in assets:
            raise ValueError("Missing or duplicate asset: " + name)
        assets[name] = resolved
    out = a.output.resolve()
    out.mkdir(parents=True, exist_ok=False)
    baseline = a.baseline.resolve()
    library = a.runtime_library.resolve()
    ilc = a.ilc.resolve()
    rsp = (baseline / "target-proof.ilc.rsp").read_text(encoding="utf-8-sig")
    for old, new in (("target-proof.obj", "target-proof.obj"),
                     ("target-proof.map.xml", "target-proof.map.xml"),
                     ("target-proof.def", "target-proof.def")):
        rsp = rsp.replace(str(baseline / old), str(out / new))
    if str(out / "target-proof.obj") not in rsp:
        raise ValueError("ILC output seam missing")
    inputs = {}
    for line in rsp.splitlines():
        candidate = line[3:] if line.startswith("-r:") else line
        path = Path(candidate)
        if candidate.lower().endswith(".dll") and path.is_file():
            inputs[str(path)] = digest(path)
        elif candidate.lower().endswith(".dll"):
            raise ValueError("Missing managed input: " + candidate)
    ilc_rsp = out / "target-proof.ilc.rsp"
    ilc_rsp.write_text(rsp, encoding="utf-8")
    with (out / "ilc.log").open("wb") as log:
        ilc_exit = subprocess.run([str(ilc), "@" + str(ilc_rsp)], stdout=log,
                                  stderr=subprocess.STDOUT).returncode
    results = {"ilcExit": ilc_exit, "ilc": str(ilc), "ilcSha256": digest(ilc),
               "runtimeLibrary": str(library), "runtimeSha256": digest(library),
               "managedInputs": inputs,
               "assets": {name: {"path": str(path), "sha256": digest(path)}
                          for name, path in assets.items()},
               "links": []}
    if a.coff_probe:
        results["coffProbe"] = {"path": str(a.coff_probe.resolve()), "sha256": digest(a.coff_probe)}
    obj = out / "target-proof.obj"
    if ilc_exit == 0 and obj.exists():
        results["objectSha256"] = digest(obj)
        for variant, source in (("fixed", "target-fixed"), ("relocatable", "target-probe")):
            lines = (baseline / (source + ".rsp")).read_text(encoding="utf-8-sig").splitlines()
            if any(re.search(r"/force|/alternatename|/defaultlib", line, re.I) for line in lines):
                raise ValueError("Forbidden link option")
            replaced = 0
            seen = set()
            for i, line in enumerate(lines):
                if "Runtime.WorkstationGC.lib" in line:
                    lines[i] = '"' + str(library) + '"'
                    replaced += 1
                elif any(('\\' + name + '"') in line for name in assets):
                    name = next(name for name in assets if ('\\' + name + '"') in line)
                    lines[i] = '"' + str(assets[name]) + '"'
                    seen.add(name)
                elif line.startswith("/OUT:"):
                    lines[i] = '/OUT:"' + str(out / (variant + ".exe")) + '"'
                elif line.startswith("/MAP:"):
                    lines[i] = '/MAP:"' + str(out / (variant + ".map")) + '"'
                else:
                    for name in ("target-proof.obj", "target-proof.def"):
                        lines[i] = lines[i].replace(str(baseline / name), str(out / name))
            if replaced != 1:
                raise ValueError("Runtime library seam missing")
            if seen != set(assets):
                raise ValueError("Unused assets: " + str(set(assets) - seen))
            if a.coff_probe:
                lines.append('"' + str(a.coff_probe.resolve()) + '"')
            link_rsp = out / (variant + ".rsp")
            link_rsp.write_text("\n".join(lines) + "\n", encoding="ascii")
            log_path = out / (variant + ".log")
            with log_path.open("wb") as log:
                code = subprocess.run([str(a.linker.resolve()), "@" + str(link_rsp)],
                                      stdout=log, stderr=subprocess.STDOUT).returncode
            log_text = log_path.read_text(errors="replace")
            exe = out / (variant + ".exe")
            results["links"].append({"variant": variant, "exit": code,
                "unresolved": sorted(set(re.findall(r"LNK2019: unresolved external symbol (\S+)", log_text))),
                "imageSha256": digest(exe) if exe.exists() else None})
    (out / "link-results.json").write_text(json.dumps(results, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
