#!/usr/bin/env python3
"""Create the Phase 19 runtime/PAL dependency-control manifest.

This deliberately reports an honest gate when only the contract object exists.
It never converts the stock win-x64 import list into a guideXOS result.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
from pathlib import Path
from typing import Any


EXPECTED_EXTERNAL_PAL_SYMBOLS = 20
WINDOWS_MARKERS = ("windows", "kernel32", "advapi", "ole32", "bcrypt", "crt", "win32", "loadlibrary", "getprocaddress")


def run_git(root: Path, *args: str) -> str | None:
    try:
        result = subprocess.run(
            ["git", "-C", str(root), *args],
            check=True,
            capture_output=True,
            text=True,
        )
    except (OSError, subprocess.CalledProcessError):
        return None
    return result.stdout.strip()


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def hex_number(value: Any) -> int | None:
    if value is None:
        return None
    try:
        return int(str(value), 0)
    except (TypeError, ValueError):
        return None


def load_json(path: Path) -> dict[str, Any]:
    with path.open("r", encoding="utf-8") as stream:
        value = json.load(stream)
    if not isinstance(value, dict):
        raise ValueError(f"Expected a JSON object: {path}")
    return value


def canonical_import_identities(imports: list[dict[str, Any]]) -> tuple[set[tuple[str, str]], list[tuple[str, str]]]:
    """Return (identity set, duplicate identities), normalizing only DLL case."""
    if not isinstance(imports, list):
        raise ValueError("Import manifest must contain an imports list")
    identities: set[tuple[str, str]] = set()
    duplicates: list[tuple[str, str]] = []
    for entry in imports:
        if not isinstance(entry, dict):
            raise ValueError("Import manifest contains a non-object DLL entry")
        dll = entry.get("dll", "")
        names = entry.get("names", [])
        if not isinstance(dll, str) or not dll or dll != dll.strip() or not isinstance(names, list):
            raise ValueError("Import manifest has an invalid DLL entry")
        for raw_name in names:
            if not isinstance(raw_name, str):
                raise ValueError(f"Import manifest has a non-string symbol identity for {dll}")
            name = raw_name
            if not name or name != name.strip():
                raise ValueError(f"Import manifest has an empty or malformed symbol for {dll}")
            identity = (dll.casefold(), name)
            if identity in identities:
                duplicates.append(identity)
            identities.add(identity)
    return identities, duplicates


def display_import_identity(identity: tuple[str, str]) -> str:
    return f"{identity[0]}!{identity[1]}"


def require_import_identity_match(
    actual: set[tuple[str, str]], expected: set[tuple[str, str]]
) -> None:
    missing_imports = expected - actual
    unexpected_imports = actual - expected
    if missing_imports or unexpected_imports:
        missing_text = ", ".join(display_import_identity(item) for item in sorted(missing_imports)) or "none"
        unexpected_text = ", ".join(display_import_identity(item) for item in sorted(unexpected_imports)) or "none"
        raise ValueError(
            "Stock import identity set changed: "
            f"unexpected=[{unexpected_text}]; missing=[{missing_text}]"
        )


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--stock-manifest", required=True, type=Path)
    parser.add_argument("--stock-import-lock", type=Path, default=Path(__file__).with_name("stock-imports.lock.json"))
    parser.add_argument("--pal-contract", required=True, type=Path)
    parser.add_argument("--output", required=True, type=Path)
    parser.add_argument("--target", default="guidexos-x64")
    parser.add_argument("--repository", type=Path)
    parser.add_argument("--contract-source", type=Path)
    parser.add_argument("--contract-object", type=Path)
    parser.add_argument("--contract-archive", type=Path)
    args = parser.parse_args()

    stock = load_json(args.stock_manifest)
    import_lock = load_json(args.stock_import_lock)
    contract = load_json(args.pal_contract)
    imports = stock.get("imports", [])
    actual_identities, duplicate_actual = canonical_import_identities(imports)
    dll_count = len({entry["dll"].casefold() for entry in imports})
    locked_entries = import_lock.get("imports", [])
    if not isinstance(locked_entries, list):
        raise ValueError("Stock import lock must contain an imports list")
    if any(not isinstance(item, dict) for item in locked_entries):
        raise ValueError("Stock import lock contains a non-object import identity")
    expected_imports = [{"dll": item.get("dll", ""), "names": [item.get("name", "")]} for item in locked_entries]
    expected_identities, duplicate_expected = canonical_import_identities(expected_imports)
    if duplicate_expected:
        raise ValueError("Stock import lock contains duplicate import identities")
    if duplicate_actual:
        duplicate_text = ", ".join(display_import_identity(item) for item in sorted(set(duplicate_actual)))
        raise ValueError(f"Stock manifest contains duplicate import identities: {duplicate_text}")
    require_import_identity_match(actual_identities, expected_identities)
    import_count = len(actual_identities)
    expected_dll_count = int(import_lock.get("expectedDllCount", 0))
    locked_dll_count = len({dll for dll, _ in expected_identities})
    if import_count != len(locked_entries) or locked_dll_count != expected_dll_count or dll_count != expected_dll_count:
        raise ValueError(
            "Stock import identity lock is internally inconsistent: "
            f"identities={len(locked_entries)}, DLLs={expected_dll_count}"
        )
    external_symbols = [
        symbol
        for category in contract.get("categories", [])
        for symbol in category.get("symbols", [])
    ]
    symbol_names = [str(symbol.get("name", "")) for symbol in external_symbols]
    local_helpers = contract.get("localHelpers", [])
    forbidden = [name for name in symbol_names if any(marker in name.lower() for marker in WINDOWS_MARKERS)]

    if args.target != contract.get("targetIdentity"):
        raise ValueError(f"Target mismatch: {args.target} != {contract.get('targetIdentity')}")
    if len(symbol_names) != EXPECTED_EXTERNAL_PAL_SYMBOLS:
        raise ValueError(f"PAL contract symbol count changed: expected {EXPECTED_EXTERNAL_PAL_SYMBOLS}, got {len(symbol_names)}")
    if len(set(symbol_names)) != len(symbol_names):
        raise ValueError("PAL contract contains duplicate symbols")
    if forbidden:
        raise ValueError(f"PAL contract contains forbidden Windows-looking symbols: {forbidden}")

    repository = args.repository or args.stock_manifest.resolve().parents[2]
    status = run_git(repository, "status", "--short", "--branch")
    git = {
        "repository": str(repository),
        "branch": run_git(repository, "branch", "--show-current"),
        "head": run_git(repository, "rev-parse", "HEAD"),
        "subject": run_git(repository, "show", "-s", "--format=%s", "HEAD"),
        "upstream": run_git(repository, "rev-parse", "--abbrev-ref", "--symbolic-full-name", "@{upstream}"),
        "aheadBehind": run_git(repository, "rev-list", "--left-right", "--count", "HEAD...@{upstream}"),
        "worktreeStatus": status,
        "detachedHead": not bool(run_git(repository, "branch", "--show-current")),
    }

    artifact_files: dict[str, Any] = {}
    for label, path in (
        ("source", args.contract_source),
        ("object", args.contract_object),
        ("archive", args.contract_archive),
    ):
        if path is not None and path.exists():
            artifact_files[label] = {"path": str(path), "sha256": sha256(path), "bytes": path.stat().st_size}
        else:
            artifact_files[label] = None

    map_evidence = stock.get("mapEvidence", {})
    tls = stock.get("tls", {})
    tls_start = hex_number(tls.get("start"))
    tls_end = hex_number(tls.get("end"))
    tls_template_bytes = tls_end - tls_start if tls_start is not None and tls_end is not None and tls_end >= tls_start else None
    output = {
        "schemaVersion": 1,
        "phase": 19,
        "generatedBy": "Tools/Phase19/phase19_runtime_audit.py",
        "outcome": "Outcome C - bounded CoreCLR/NativeAOT runtime source-build prerequisite",
        "status": "CONTRACT_BUILT_SOURCE_RUNTIME_REQUIRED",
        "target": {
            "identity": args.target,
            "architecture": contract.get("architecture"),
            "privateRepositoryTarget": True,
            "standardRidClaim": False,
            "freestandingSemantics": True,
        },
        "stockComparison": {
            "manifest": str(args.stock_manifest),
            "sha256": stock.get("sha256"),
            "importCount": import_count,
            "dllCount": dll_count,
            "expectedImportCount": len(locked_entries),
            "expectedDllCount": expected_dll_count,
            "identitySetMatch": True,
            "identities": [
                {"dll": dll, "name": name}
                for dll, name in sorted(actual_identities)
            ],
            "importLock": str(args.stock_import_lock),
            "importLockSha256": sha256(args.stock_import_lock),
            "importLockEvidence": import_lock.get("evidence"),
            "nativeToolchain": import_lock.get("nativeToolchain"),
            "dlls": [{"dll": entry.get("dll"), "count": len(entry.get("names", []))} for entry in imports],
            "helperCount": map_evidence.get("entryCount"),
            "writableStaticCount": len(map_evidence.get("writableStaticSections", [])),
            "gcEvidenceCount": len(map_evidence.get("gcSections", [])),
            "tlsEvidenceCount": len(map_evidence.get("tlsSections", [])),
            "readyToRunHelperCount": len(map_evidence.get("readyToRunHelpers", [])),
            "tlsTemplatePresent": tls.get("present"),
            "tlsTemplateBytes": tls_template_bytes,
            "exceptionDirectoryBytes": stock.get("directoriesSummary", {}).get("exception", [0, 0])[1],
            "rwxSections": [section.get("name") for section in stock.get("sections", []) if section.get("permissions") == "RWX"],
        },
        "customPayload": {
            "status": "NOT_BUILT",
            "reason": "The installed .NET 9 package selects Microsoft.NETCore.Native.Windows.targets, Windows SDK libraries, and Windows PAL/runtime objects. Source adaptation is required before a guideXOS artifact can be generated.",
            "managedEntry": "not attempted",
            "externalDependencyCount": None,
            "windowsDllImports": None,
            "comDependency": "not present in the PAL contract; custom payload not yet built",
            "dynamicLoaderDependency": "not admitted by the PAL contract; custom payload not yet built",
        },
        "palContract": {
            "path": str(args.pal_contract),
            "externalSymbolCount": len(symbol_names),
            "externalSymbols": symbol_names,
            "localHelperCount": len(local_helpers),
            "localHelpers": [helper.get("name") for helper in local_helpers],
            "categories": [category.get("name") for category in contract.get("categories", [])],
            "synchronizationExternalSymbols": contract.get("synchronization", {}).get("externalSymbols", []),
            "forbiddenWindowsLookingSymbols": forbidden,
        },
        "runtimeOwnership": contract.get("ownership"),
        "artifacts": artifact_files,
        "loaderCompatibility": {
            "descriptorContract": "Phase 17 descriptor remains the basis; custom image probe awaits custom payload",
            "customArtifactProbe": "not-run",
            "stockArtifactProbe": "run separately by Tools/phase17_loader_probe.py",
            "rwx": "contract policy rejects RWX; custom image not yet available",
            "bss": "contract policy retains deterministic zero-fill; custom image not yet available",
            "hostMapping": "not-run on custom image",
            "teardown": "contract-only; no pages allocated",
        },
        "negativeValidation": {
            "contractHasNoWindowsSymbolNames": not forbidden,
            "contractObjectUndefinedSymbols": "verified by build script with dumpbin /symbols",
            "stockWindowsDependenciesRemainInComparisonOnly": True,
            "customArtifactValidation": "not-run",
        },
        "git": git,
        "sourceBuildGate": {
            "required": True,
            "sourceAreas": [
                "src/coreclr/nativeaot/Runtime/Full",
                "src/coreclr/nativeaot/Runtime/windows",
                "src/coreclr/gc/windows/gcenv.windows.cpp",
                "src/libraries/System.Private.CoreLib/src/Interop/Windows",
                "eng/native and runtime-pack packaging targets",
            ],
            "largeForkApproved": False,
            "nextProof": "Build a pinned, small source adaptation; package guidexos-x64; rebuild Main() => 42; then inspect and run the existing no-execute loader probe.",
        },
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("w", encoding="utf-8", newline="\n") as stream:
        json.dump(output, stream, indent=2, ensure_ascii=False)
        stream.write("\n")
    print(json.dumps({"output": str(args.output), "outcome": output["outcome"], "status": output["status"]}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
