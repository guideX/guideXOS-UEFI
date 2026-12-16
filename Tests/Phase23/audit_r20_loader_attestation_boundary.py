#!/usr/bin/env python3
"""Record whether the checked-in UEFI path attests a NativeAOT PE image.

This is a fail-closed source audit, not a runtime test.  A successful audit
means the documented R20 blocker was reproduced against the pinned inputs; it
does not mean that image bounds or metadata have been authenticated.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import pathlib
import subprocess
import sys


PINNED_RUNTIME_COMMIT = "9d5a6a9aa463d6d10b0b0ba6d5982cc82f363dc3"
PINNED_COFF_MANAGER_SHA256 = (
    "867ABAFD8430253358C4792DD6D53523D984F878260C38676C69F99EA04836E5"
)


def sha256(path: pathlib.Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as source:
        for block in iter(lambda: source.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest().upper()


def git(runtime_root: pathlib.Path, *arguments: str) -> str:
    completed = subprocess.run(
        ["git", "-C", str(runtime_root), *arguments],
        check=True,
        text=True,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    return completed.stdout.strip()


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--repo-root", required=True, type=pathlib.Path)
    parser.add_argument("--runtime-root", required=True, type=pathlib.Path)
    parser.add_argument("--output", required=True, type=pathlib.Path)
    args = parser.parse_args()

    repo_root = args.repo_root.resolve(strict=True)
    runtime_root = args.runtime_root.resolve(strict=True)
    loader_main_path = repo_root / "guideXOSBootLoader" / "main.cpp"
    loader_elf_path = repo_root / "guideXOSBootLoader" / "elf.cpp"
    boot_info_path = repo_root / "guideXOSBootLoader" / "guidexOSBootInfo.h"
    bootstrap_path = (
        runtime_root / "src/coreclr/nativeaot/Bootstrap/main.cpp"
    )
    manager_path = (
        runtime_root
        / "src/coreclr/nativeaot/Runtime/windows/CoffNativeCodeManager.cpp"
    )
    interface_path = runtime_root / "src/coreclr/nativeaot/Runtime/ICodeManager.h"
    preflight_path = repo_root / "Tools/Phase23/target_pe_preflight.h"

    for path in (
        loader_main_path,
        loader_elf_path,
        boot_info_path,
        bootstrap_path,
        manager_path,
        interface_path,
        preflight_path,
    ):
        require(path.is_file(), f"required source is missing: {path}")

    runtime_commit = git(runtime_root, "rev-parse", "HEAD")
    require(
        runtime_commit == PINNED_RUNTIME_COMMIT,
        f"runtime source is not pinned: {runtime_commit}",
    )
    manager_hash = sha256(manager_path)
    require(
        manager_hash == PINNED_COFF_MANAGER_SHA256,
        f"pinned COFF manager bytes differ: {manager_hash}",
    )

    loader_main = loader_main_path.read_text(encoding="utf-8", errors="replace")
    loader_elf = loader_elf_path.read_text(encoding="utf-8", errors="replace")
    boot_info = boot_info_path.read_text(encoding="utf-8", errors="replace")
    bootstrap = bootstrap_path.read_text(encoding="utf-8", errors="replace")
    manager = manager_path.read_text(encoding="utf-8", errors="replace")
    interface = interface_path.read_text(encoding="utf-8", errors="replace")
    preflight = preflight_path.read_text(encoding="utf-8", errors="replace")

    require(
        'LoadFile(&KernelFile, (CHAR16*)L"kernel.elf"' in loader_main,
        "UEFI loader no longer selects kernel.elf through LoadFile",
    )
    require(
        "LoadElf(SystemTable, KernelFile" in loader_main,
        "UEFI loader no longer calls the ELF loader for the kernel",
    )
    require(
        "EFI_LOADED_IMAGE_PROTOCOL" in loader_main
        and "LoadedImage->ImageBase" in loader_main
        and "LoadedImage->ImageSize" in loader_main,
        "the current loader-image protocol use changed; re-audit its owner",
    )
    require(
        "uint64_t Reserved[3];" in boot_info
        and "GUIDEXOS_BOOTINFO_VERSION = 1" in boot_info,
        "BootInfo v1 shape changed; re-audit its bounds and provenance",
    )
    for descriptor_field in (
        "NativeAot",
        "ImageBase",
        "ImageSize",
        "ManagedCode",
        "Unboxing",
        "ExceptionDirectory",
        "GcInfo",
        "EhInfo",
    ):
        require(
            descriptor_field not in boot_info,
            f"BootInfo gained {descriptor_field}; re-audit loader provenance",
        )
    require(
        "e_phnum" in loader_elf and "PT_LOAD" in loader_elf,
        "ELF load-segment parsing changed; re-audit its layout contract",
    )
    require(
        "PalGetModuleHandleFromPointer((void*)&NATIVEAOT_ENTRYPOINT)" in bootstrap,
        "NativeAOT module-base derivation changed; re-audit the caller ABI",
    )
    require(
        "request.Image.AccessibleSize" in preflight
        and "candidate.GcEhMetadataValidated = false;" in preflight
        and "candidate.ManagerConstructionAllowed = false;" in preflight
        and "candidate.PublicationAllowed = false;" in preflight,
        "PE preflight no longer clearly separates structural checks from trust",
    )
    require(
        "RtlVirtualUnwind(" in manager,
        "the pinned manager unwind path changed; re-audit target dependencies",
    )
    require(
        "virtual void EnumGcRefs(" in interface
        and "virtual bool EHEnumInit(" in interface
        and "virtual bool EHEnumNext(" in interface,
        "ICodeManager failure-reporting signatures changed; re-audit propagation",
    )

    status_lines = git(runtime_root, "status", "--porcelain=v1").splitlines()
    result = {
        "schema": 1,
        "audit": "source-only; not runtime or provenance qualification",
        "outcome": "R20_RUNTIME_CONTRACT_BLOCKED",
        "runtime": {
            "commit": runtime_commit,
            "preexistingStatusEntryCount": len(status_lines),
            "coffNativeCodeManagerSha256": manager_hash,
        },
        "sourceFiles": {
            "uefiLoaderMainSha256": sha256(loader_main_path),
            "uefiElfLoaderSha256": sha256(loader_elf_path),
            "bootInfoSha256": sha256(boot_info_path),
            "nativeAotBootstrapSha256": sha256(bootstrap_path),
            "targetPePreflightSha256": sha256(preflight_path),
        },
        "findings": {
            "productionKernelInput": "kernel.elf loaded with LoadElf",
            "nativeAotImageDescriptorInBootInfo": False,
            "efiLoadedImageExtentOwner": "bootloader ImageHandle, not kernel.elf",
            "nativeAotBootstrapExtent": "bare module base and linker ranges",
            "pePreflightAuthenticatesLoaderProvenance": False,
            "targetManagerUsesWindowsUnwinder": True,
            "gcEnumReturnsStatus": False,
            "ehEnumerationDistinguishesErrorFromEnd": False,
        },
        "limitations": [
            "Structural PE parsing cannot authenticate the backing allocation or owner.",
            "The production loader transfers an ELF kernel and has no NativeAOT PE descriptor.",
            "The pinned COFF manager still uses RtlVirtualUnwind and unbounded metadata pointers.",
            "Legacy GC/EH interfaces cannot safely propagate malformed-metadata failures.",
        ],
    }

    output = args.output.resolve()
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
    print(json.dumps(result, indent=2))
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, subprocess.CalledProcessError, ValueError) as error:
        print(f"FAIL: {error}", file=sys.stderr)
        raise SystemExit(1)
