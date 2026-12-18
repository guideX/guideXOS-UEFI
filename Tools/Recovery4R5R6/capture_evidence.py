"""Capture static build evidence. This does not authenticate source provenance."""
import hashlib
import json
import re
import subprocess
from pathlib import Path

root = Path(__file__).resolve().parents[2]
out = root / "out/recovery4r5r6"
dumpbin = Path(r"C:\Program Files\Microsoft Visual Studio\18\Community\VC\Tools\MSVC\14.52.37025\bin\Hostx64\x64\dumpbin.exe")


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest().upper()


def symbol_range(map_path, symbol):
    raw = map_path.read_bytes()
    text = raw.decode("utf-16" if raw.startswith((b"\xff\xfe", b"\xfe\xff")) else
                      "utf-16-le" if b"\0" in raw[:100] else "utf-8", errors="replace")
    matches = []
    for line in text.splitlines():
        fields = line.split()
        if len(fields) >= 3 and re.fullmatch(r"[0-9A-Fa-f]{4}:[0-9A-Fa-f]{8}", fields[0]) and re.fullmatch(r"[0-9A-Fa-f]{16}", fields[2]):
            matches.append((fields[1], int(fields[2], 16)))
    index = next((i for i, (name, _) in enumerate(matches) if name.endswith(symbol)), None)
    if index is None:
        raise ValueError(f"Missing {symbol} in {map_path}; prefix {raw[:80]!r}, size {len(raw)}; matching lines: " +
                         repr([line[:200] for line in text.splitlines() if symbol in line][:3]))
    start = matches[index][1]
    end = next(address for _, address in matches[index+1:] if address > start)
    return start, end


def disassemble(pe, map_path, symbol, label):
    start, end = symbol_range(map_path, symbol)
    result = subprocess.run([str(dumpbin), "/nologo", "/disasm", f"/range:{start:#x},{end:#x}", str(pe)],
                            check=True, stdout=subprocess.PIPE).stdout
    (out / (label + ".txt")).write_bytes(result)
    return result.decode(errors="replace")


experimental_pe = out / "bin/x64/Release/net7.0/win-x64/native/guideXOS.exe"
production_pe = out / "production-phase26/bin/Release/net7.0/win-x64/native/guideXOS.exe"
identity = disassemble(experimental_pe, out / "Kernel.map", "ExperimentalResolverIdentity__Matches", "identity-disassembly")
reader = disassemble(experimental_pe, out / "Kernel.map", "ManagedImageDescriptorReader__MatchesExpectedSha256", "admission-disassembly")
production_map = out / "production-phase26/Kernel.map"
try:
    production = disassemble(production_pe, production_map, "ManagedImageDescriptorReader__MatchesExpectedSha256", "production-admission-disassembly")
except ValueError:
    production = disassemble(production_pe, production_map, "ManagedImageDescriptorReader__TryValidate", "production-admission-disassembly")
if "ExperimentalResolverIdentity__Matches" not in reader or "ExperimentalResolverIdentity" in production:
    raise SystemExit("Compiled admission selection differs from expected")
if "0D3C6181Dh" not in identity or "89153708h" not in production:
    raise SystemExit("Compiled identity comparison not found")

inputs = [root / "Tools/Phase21/apply_phase21_patch.ps1", root / "Tools/Phase22/apply_phase22_patch.ps1",
          root / "Tools/Phase23/apply_phase23_ilc_patch.ps1", root / "Tools/Phase26/phase26_resolver_v2.transform.json",
          root / "Tools/Phase26/replay_phase26_resolver_v2.py", root / "Tools/Recovery4R5R6/ExperimentalResolverIdentity.g.cs",
          root / "guideXOS/obj/ManagedArtifactIdentities.g.cs", root / "out/recovery4r5r3/test-image-final/guideXOS.TargetRuntimeResolver.exe",
          root / "out/recovery4r5r3/test-image-final/guideXOS.TargetRuntimeResolver.gxmi",
          root / "out/recovery4r5/qualification-build3/phase26-runtime-pack/guidexos-runtime-pack.manifest.json",
          experimental_pe, production_pe, out / "Kernel.map", production_map,
          out / "obj/native/guideXOS.ilc.rsp", out / "obj/native/link.rsp", out / "kernel-build-final.log",
          out / "production-phase26/kernel-build.log"]
inputs += [root / p for p in ("Kernel/Misc/EntryPoint.cs", "Kernel/Misc/ManagedImage.cs", "Kernel/Misc/Process.cs",
                              "guideXOS/guideXOS.csproj", "Tools/Recovery4R5R6/ExperimentalResolverDiagnostic.cs",
                              "Tools/Recovery4R5R6/experimental-resolver.json",
                              "Tests/Phase26/TargetRuntimeResolver/Program.cs",
                              "Tools/Phase23/runtime-source-cache-recovery.lock.json",
                              "out/recovery4r5r3/managed-proof-final/user-managed-proof-build.json")]
pack = root / "out/recovery4r5/qualification-build3/phase26-runtime-pack"
inputs += [pack / p for p in (
    "packages/runtime.guidexos-x64.microsoft.dotnet.ilcompiler.9.0.0.nupkg",
    "_phase26-build/corelib-output/aotsdk/System.Private.CoreLib.dll",
    "_phase26-build/guidexos_nativeaot_pal_contract.obj", "_phase26-build/guidexos_link_shim.obj",
    "_phase26-build/guidexos_phase26_syscall.obj")]
inputs += [root / "Tests/Phase26/TargetRuntimeResolver/guideXOS.TargetRuntimeResolver.csproj",
           root / "out/recovery4r5r3/compiled-path-final/compiled-path.json"]
compiler = Path.home() / ".nuget/packages/runtime.win-x64.microsoft.dotnet.ilcompiler/7.0.0-alpha.1.22074.1"
toolchain = [compiler / "tools/ilc.exe", compiler / "sdk/Runtime.WorkstationGC.lib",
             compiler / "sdk/bootstrapper.lib",
             Path(r"C:\Program Files\Microsoft Visual Studio\18\Community\VC\Tools\MSVC\14.52.37025\bin\Hostx64\x64\link.exe")]
inputs += toolchain
response = (out / "obj/native/guideXOS.ilc.rsp").read_text(encoding="utf-8-sig")
references = []
for line in response.splitlines():
    if line.startswith("-r:"):
        path = Path(line[3:].strip('"'))
        if path.is_file():
            references.append({"path": str(path), "sha256": digest(path)})
(out / "kernel-reference-inventory.json").write_text(json.dumps(references, indent=2) + "\n", encoding="utf-8")
def label(path):
    return path.relative_to(root).as_posix() if path.is_relative_to(root) else str(path)


missing = [label(p) for p in inputs if not p.is_file()]
record = {"schema": "APP_MODEL_EXPERIMENTAL_BUILD_EVIDENCE/v1", "status": "provisional-unapproved",
          "sourceHead": subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=root, text=True).strip(),
          "inputs": {label(p): digest(p) for p in inputs if p.is_file()},
          "missingInputs": missing,
          "kernelReferenceInventorySha256": digest(out / "kernel-reference-inventory.json"),
          "runtimeRevision": "9d5a6a9aa463d6d10b0b0ba6d5982cc82f363dc3",
          "compiledChecks": {"experimentalIdentitySymbol": True, "experimentalReaderCallsIdentity": True,
                             "productionReaderHasHistoricalComparison": True},
          "limitations": ["No independent clean source-to-artifact replay", "No target resolver execution",
                          "No runtime resolver/PAL instrumentation", "Historical runtime source lock remains unresolved"]}
(out / "build-evidence.json").write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
print(json.dumps(record, indent=2))
