#!/usr/bin/env python3
"""Exercise extracted production methods in an isolated hosted harness.

This is not a target runtime or a kernel execution test. Output is created in
an exclusive, previously nonexistent directory under this checkout's out/.
"""
from pathlib import Path
import argparse
import subprocess
import sys

ROOT = Path(__file__).resolve().parents[2]
BASE = ROOT / "out" / "recovery4r5r4"


def method(source: str, signature: str) -> str:
    start = source.index(signature)
    opening = source.index("{", start)
    depth = 0
    for i in range(opening, len(source)):
        if source[i] == "{":
            depth += 1
        elif source[i] == "}":
            depth -= 1
            if depth == 0:
                return source[start:i + 1]
    raise ValueError(f"Unclosed method: {signature}")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-name", default="hosted-final", help="new single directory name below out/recovery4r5r4")
    name = parser.parse_args().output_name
    if not name or name in (".", "..") or Path(name).name != name or ":" in name or "/" in name or "\\" in name:
        parser.error("output-name must be a single directory name")
    OUT = BASE / name
    OUT.mkdir(parents=True, exist_ok=False)
    resolver = (ROOT / "docs/evidence/recovery4r5/phase26-resolver-v2/InteropHelpers.phase26-resolver-v2.cs").read_text(encoding="utf-8")
    kernel = (ROOT / "Kernel/Misc/ManagedImage.cs").read_text(encoding="utf-8")
    constants = kernel[kernel.index("        internal const uint DescriptorMagic"):kernel.index("    internal sealed class ManagedImageSection")]
    constants = constants[:constants.rindex("    }")]
    types = kernel[kernel.index("    internal sealed class ManagedImageSection"):kernel.index("    [StructLayout(LayoutKind.Sequential, Pack = 1)]")]
    reader = kernel[kernel.index("    internal static unsafe class ManagedImageDescriptorReader"):kernel.index("    internal static class ManagedImageDiagnostics")]
    methods = "\n".join(method(resolver, name) for name in (
        "private static unsafe int GetGuidexosProcNameLength(",
        "internal static unsafe IntPtr ResolvePInvoke(",
        "internal static unsafe IntPtr ResolvePInvokeSlow(",
        "internal static unsafe void FixupModuleCell(",
        "internal static unsafe void FixupMethodCell(",
    ))
    identity = method(kernel, "private static bool MatchesExpectedSha256(")
    read_u32 = method(kernel, "private static uint U32(byte[] data, int offset)")
    template = (ROOT / "Tests/Phase26/recovery4r5r4_hosted.cs.txt").read_text(encoding="utf-8")
    source = template.replace("// INSERT_CONSTANTS", constants).replace("// INSERT_KERNEL_TYPES", types + reader).replace("// INSERT_KERNEL_METHODS", identity + "\n" + read_u32).replace("// INSERT_RESOLVER_METHODS", methods)
    (OUT / "Program.cs").write_text(source, encoding="utf-8")
    (OUT / "ManagedArtifactIdentities.g.cs").write_bytes((ROOT / "guideXOS/obj/ManagedArtifactIdentities.g.cs").read_bytes())
    (OUT / "SHA256.cs").write_bytes((ROOT / "Kernel/Misc/SHA256.cs").read_bytes())
    (OUT / "Hosted.csproj").write_text('<Project Sdk="Microsoft.NET.Sdk"><PropertyGroup><OutputType>Exe</OutputType><TargetFramework>net11.0</TargetFramework><AllowUnsafeBlocks>true</AllowUnsafeBlocks><DefineConstants>TARGET_GUIDEXOS</DefineConstants></PropertyGroup></Project>', encoding="utf-8")
    return subprocess.run(["dotnet", "run", "--project", str(OUT / "Hosted.csproj"), "--", str(ROOT)], cwd=OUT).returncode


if __name__ == "__main__":
    sys.exit(main())
