#!/usr/bin/env python3
"""Check the emitted Phase 26 NativeAOT resolver path against its linker map."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import subprocess
import sys
from pathlib import Path


FIXUP_SYMBOL = "S_P_CoreLib_Internal_Runtime_CompilerHelpers_InteropHelpers__FixupMethodCell"
SLOW_SYMBOL = "S_P_CoreLib_Internal_Runtime_CompilerHelpers_InteropHelpers__ResolvePInvokeSlow"
PAL_SYMBOL = "PalGetProcAddress"
WINDOWS_FALLBACK_SYMBOLS = (
    "S_P_CoreLib_Internal_Runtime_CompilerHelpers_InteropHelpers__GetProcAddressWithMangling",
    "S_P_CoreLib_Internal_Runtime_CompilerHelpers_InteropHelpers__GetProcAddressWithSuffix",
    "S_P_CoreLib_Interop_Kernel32__GetProcAddress",
)


class BinaryVerificationError(RuntimeError):
    pass


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest().upper()


def parse_map(path: Path) -> list[tuple[int, int, int, str]]:
    entries = []
    pattern = re.compile(r"^\s*([0-9A-Fa-f]+):([0-9A-Fa-f]+)\s+(\S+)\s+([0-9A-Fa-f]{16})\b")
    for line in path.read_text(encoding="utf-8", errors="replace").splitlines():
        match = pattern.match(line)
        if match:
            entries.append(
                (
                    int(match.group(1), 16),
                    int(match.group(2), 16),
                    int(match.group(4), 16),
                    match.group(3),
                )
            )
    if not entries:
        raise BinaryVerificationError("No address-bearing linker map entries were parsed.")
    return entries


def one_symbol(entries: list[tuple[int, int, int, str]], name: str) -> tuple[int, int, int, str]:
    found = [entry for entry in entries if entry[3] == name]
    if len(found) != 1:
        raise BinaryVerificationError(f"Expected one map entry for {name}; found {len(found)}.")
    return found[0]


def disassemble_function(objdump: str, image: Path, start: int, end: int) -> str:
    result = subprocess.run(
        [objdump, "-d", "-M", "intel", f"--start-address=0x{start:x}", f"--stop-address=0x{end:x}", str(image)],
        check=True,
        capture_output=True,
        text=True,
    )
    if "Disassembly of section" not in result.stdout:
        raise BinaryVerificationError("objdump produced no disassembly for the mapped function range.")
    return result.stdout


def verify(image: Path, map_path: Path, objdump: str, output_dir: Path) -> dict:
    entries = parse_map(map_path)
    fixup = one_symbol(entries, FIXUP_SYMBOL)
    slow = one_symbol(entries, SLOW_SYMBOL)
    pal = one_symbol(entries, PAL_SYMBOL)
    later = [entry[2] for entry in entries if entry[2] > fixup[2]]
    if not later:
        raise BinaryVerificationError("No following linker symbol bounds FixupMethodCell.")
    fixup_end = min(later)
    disassembly = disassemble_function(objdump, image, fixup[2], fixup_end)
    slow_later = [entry[2] for entry in entries if entry[2] > slow[2]]
    if not slow_later:
        raise BinaryVerificationError("No following linker symbol bounds ResolvePInvokeSlow.")
    slow_end = min(slow_later)
    slow_disassembly = disassemble_function(objdump, image, slow[2], slow_end)
    error_restore_stores = re.findall(
        r"mov\s+eax,DWORD PTR \[rbp-[^\]]+\].*?mov\s+DWORD PTR \[[^\]]+\],eax",
        slow_disassembly,
        flags=re.DOTALL | re.IGNORECASE,
    )
    if len(error_restore_stores) < 2:
        raise BinaryVerificationError(
            "ResolvePInvokeSlow does not show distinct normal and exception-path P/Invoke error restores."
        )
    calls = {
        int(target, 16)
        for target in re.findall(r"\b(?:call|jmp)\s+(?:0x)?([0-9A-Fa-f]+)\b", disassembly)
    }
    if pal[2] not in calls:
        raise BinaryVerificationError("FixupMethodCell does not directly call the mapped PAL resolver.")
    fallback_addresses = {}
    for name in WINDOWS_FALLBACK_SYMBOLS:
        matches = [entry for entry in entries if entry[3] == name]
        if len(matches) > 1:
            raise BinaryVerificationError(f"Linker map contains duplicate entries for {name}.")
        if matches:
            fallback_addresses[name] = matches[0][2]
    reached_fallbacks = [name for name, address in fallback_addresses.items() if address in calls]
    if reached_fallbacks:
        raise BinaryVerificationError(
            "FixupMethodCell can reach a Windows resolver helper: " + ", ".join(reached_fallbacks)
        )

    imports_dump = subprocess.run(
        [objdump, "-p", str(image)], check=True, capture_output=True, text=True
    ).stdout
    imports = re.findall(r"(?m)^\s*DLL Name:\s*(.+?)\s*$", imports_dump)
    if imports:
        raise BinaryVerificationError("The GUIDEXOS proof image has native DLL imports: " + ", ".join(imports))

    output_dir.mkdir(parents=True, exist_ok=True)
    disassembly_path = output_dir / "FixupMethodCell.disasm.txt"
    slow_disassembly_path = output_dir / "ResolvePInvokeSlow.disasm.txt"
    report_path = output_dir / "compiled-path.json"
    report = {
        "schema": "APP_MODEL_RECOVERY4R5_PHASE26_COMPILED_PATH/v1",
        "image": str(image.resolve()),
        "imageSha256": sha256(image),
        "map": str(map_path.resolve()),
        "mapSha256": sha256(map_path),
        "fixupMethodCell": {"symbol": FIXUP_SYMBOL, "virtualAddress": f"0x{fixup[2]:016X}"},
        "palResolver": {"symbol": PAL_SYMBOL, "virtualAddress": f"0x{pal[2]:016X}"},
        "fixupRangeEnd": f"0x{fixup_end:016X}",
        "resolvePInvokeSlow": {"symbol": SLOW_SYMBOL, "virtualAddress": f"0x{slow[2]:016X}"},
        "directPalCallVerified": True,
        "normalAndExceptionalErrorRestoreVerified": True,
        "nativeErrorRestoreStoreCount": len(error_restore_stores),
        "reachableWindowsFallbacks": reached_fallbacks,
        "nativeDllImports": imports,
        "compiledPathVerified": True,
        "disassembly": str(disassembly_path.resolve()),
        "resolvePInvokeSlowDisassembly": str(slow_disassembly_path.resolve()),
    }
    report["disassemblySha256"] = hashlib.sha256(disassembly.encode("utf-8")).hexdigest().upper()
    report["resolvePInvokeSlowDisassemblySha256"] = hashlib.sha256(slow_disassembly.encode("utf-8")).hexdigest().upper()
    for path, data in (
        (disassembly_path, disassembly.encode("utf-8")),
        (slow_disassembly_path, slow_disassembly.encode("utf-8")),
        (report_path, (json.dumps(report, indent=2) + "\n").encode("utf-8")),
    ):
        if path.exists() and path.read_bytes() != data:
            raise BinaryVerificationError(f"Refusing to overwrite different verification evidence: {path}")
        path.write_bytes(data)
    return report


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--image", required=True, type=Path)
    parser.add_argument("--map", required=True, type=Path)
    parser.add_argument("--objdump", required=True)
    parser.add_argument("--output-dir", required=True, type=Path)
    args = parser.parse_args(argv)
    try:
        print(json.dumps(verify(args.image, args.map, args.objdump, args.output_dir), indent=2))
    except (OSError, subprocess.CalledProcessError, BinaryVerificationError) as exc:
        print(f"compiled-path verification failed: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
