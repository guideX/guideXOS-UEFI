#!/usr/bin/env python3
"""Audit the pinned NativeAOT RhRegisterOSModule caller/provider boundary.

This is a source-contract audit, not a runtime registration test. It records the
ABI and startup ordering from the pinned runtime and identifies the target
implementation prerequisites that remain absent.
"""

from __future__ import annotations

import argparse
import json
import re
import subprocess
from pathlib import Path


PINNED_RUNTIME_COMMIT = "9d5a6a9aa463d6d10b0b0ba6d5982cc82f363dc3"


def fail(message: str) -> None:
    raise SystemExit(f"contract audit failed: {message}")


def matching_delimiter(text: str, open_at: int, opening: str, closing: str) -> int:
    depth = 0
    for index in range(open_at, len(text)):
        if text[index] == opening:
            depth += 1
        elif text[index] == closing:
            depth -= 1
            if depth == 0:
                return index
    fail(f"unterminated {opening}{closing} block")


def block_after(text: str, marker: str, opening: str = "{", closing: str = "}") -> str:
    marker_at = text.find(marker)
    if marker_at < 0:
        fail(f"missing source marker: {marker}")
    open_at = text.find(opening, marker_at + len(marker))
    if open_at < 0:
        fail(f"missing {opening} after {marker}")
    close_at = matching_delimiter(text, open_at, opening, closing)
    return text[open_at + 1 : close_at]


def split_top_level(text: str, delimiter: str = ",") -> list[str]:
    pieces: list[str] = []
    start = 0
    parens = braces = brackets = 0
    for index, char in enumerate(text):
        if char == "(":
            parens += 1
        elif char == ")":
            parens -= 1
        elif char == "{":
            braces += 1
        elif char == "}":
            braces -= 1
        elif char == "[":
            brackets += 1
        elif char == "]":
            brackets -= 1
        elif char == delimiter and parens == braces == brackets == 0:
            pieces.append(text[start:index].strip())
            start = index + 1
    tail = text[start:].strip()
    if tail:
        pieces.append(tail)
    return pieces


def without_comments(text: str) -> str:
    text = re.sub(r"/\*.*?\*/", "", text, flags=re.S)
    return re.sub(r"//.*", "", text)


def classlib_entries(array_body: str, objc_enabled: bool) -> list[str]:
    output: list[str] = []
    enabled = True
    condition_stack: list[tuple[bool, bool]] = []
    for line in array_body.splitlines():
        stripped = line.strip()
        if stripped == "#ifdef FEATURE_OBJCMARSHAL":
            condition_stack.append((enabled, objc_enabled))
            enabled = enabled and objc_enabled
            continue
        if stripped == "#else":
            if not condition_stack:
                fail("unmatched #else in class-library callback table")
            parent_enabled, condition = condition_stack[-1]
            enabled = parent_enabled and not condition
            continue
        if stripped == "#endif":
            if not condition_stack:
                fail("unmatched #endif in class-library callback table")
            parent_enabled, _ = condition_stack.pop()
            enabled = parent_enabled
            continue
        if enabled:
            output.append(line)
    if condition_stack:
        fail("unterminated preprocessor conditional in callback table")

    flattened = without_comments("\n".join(output))
    entries = [entry.strip() for entry in split_top_level(flattened) if entry.strip()]
    normalized: list[str] = []
    for entry in entries:
        match = re.fullmatch(r"&MANAGED_RUNTIME_EXPORT_NAME\((\w+)\)", entry)
        if match:
            normalized.append(match.group(1))
        elif entry == "nullptr":
            normalized.append(entry)
        else:
            fail(f"unrecognized class-library callback expression: {entry}")
    return normalized


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--runtime-root", required=True, type=Path)
    parser.add_argument("--output", type=Path)
    args = parser.parse_args()
    runtime_root = args.runtime_root.resolve()

    commit = subprocess.run(
        ["git", "-C", str(runtime_root), "rev-parse", "HEAD"],
        check=True,
        capture_output=True,
        text=True,
    ).stdout.strip()
    if commit != PINNED_RUNTIME_COMMIT:
        fail(f"runtime HEAD is {commit}, expected {PINNED_RUNTIME_COMMIT}")

    bootstrap_path = runtime_root / "src/coreclr/nativeaot/Bootstrap/main.cpp"
    bootstrap = bootstrap_path.read_text(encoding="utf-8")
    declaration = re.search(
        r'extern\s+"C"\s+bool\s+RhRegisterOSModule\s*\((.*?)\)\s*;',
        bootstrap,
        flags=re.S,
    )
    if declaration is None:
        fail("the C-linkage RhRegisterOSModule declaration was not found")
    parameter_text = re.sub(r"\s+", " ", declaration.group(1)).strip()
    expected_parameters = (
        "void * pModule, void * pvManagedCodeStartRange, uint32_t cbManagedCodeRange, "
        "void * pvUnboxingStubsStartRange, uint32_t cbUnboxingStubsRange, "
        "void ** pClasslibFunctions, uint32_t nClasslibFunctions"
    )
    if parameter_text != expected_parameters:
        fail(f"unexpected RhRegisterOSModule parameters: {parameter_text}")
    if re.search(r"\b(__stdcall|__cdecl|WINAPI|F_CALL_CONV)\b", parameter_text):
        fail("the caller declaration unexpectedly adds a calling-convention modifier")

    initialize_body = block_after(bootstrap, "static int InitializeRuntime()")
    initialize_at = initialize_body.find("if (!RhInitialize(")
    register_at = initialize_body.find("if (!RhRegisterOSModule(")
    modules_at = initialize_body.find("InitializeModules(osModule,")
    if min(initialize_at, register_at, modules_at) < 0 or not initialize_at < register_at < modules_at:
        fail("startup order is not RhInitialize -> RhRegisterOSModule -> InitializeModules")
    if "PalGetModuleHandleFromPointer((void*)&NATIVEAOT_ENTRYPOINT)" not in initialize_body:
        fail("the OS module handle is no longer derived from the native entry point")

    call_at = initialize_body.find("RhRegisterOSModule(", register_at)
    call_open = initialize_body.find("(", call_at)
    call_close = matching_delimiter(initialize_body, call_open, "(", ")")
    arguments = [re.sub(r"\s+", "", item) for item in split_top_level(initialize_body[call_open + 1 : call_close])]
    expected_arguments = [
        "osModule",
        "(void*)&__managedcode_a",
        "(uint32_t)((char*)&__managedcode_z-(char*)&__managedcode_a)",
        "(void*)&__unbox_a",
        "(uint32_t)((char*)&__unbox_z-(char*)&__unbox_a)",
        "(void**)&c_classlibFunctions",
        "_countof(c_classlibFunctions)",
    ]
    if arguments != expected_arguments:
        fail(f"unexpected RhRegisterOSModule arguments: {arguments}")

    failure_block = block_after(initialize_body, "if (!RhRegisterOSModule(")
    if "return -1;" not in failure_block:
        fail("registration failure no longer aborts startup")

    table = block_after(bootstrap, "static const pfn c_classlibFunctions[] =")
    table_variants = {
        "objc_disabled": classlib_entries(table, objc_enabled=False),
        "objc_enabled": classlib_entries(table, objc_enabled=True),
    }
    expected_common = [
        "GetRuntimeException",
        "RuntimeFailFast",
        "nullptr",
        "AppendExceptionStackFrame",
        "nullptr",
        "GetSystemArrayEEType",
        "OnFirstChanceException",
        "OnUnhandledException",
        "IDynamicCastableIsInterfaceImplemented",
        "IDynamicCastableGetInterfaceImplementation",
    ]
    expected_tail = [
        "ObjectiveCMarshalTryGetTaggedMemory",
        "ObjectiveCMarshalGetIsTrackedReferenceCallback",
        "ObjectiveCMarshalGetOnEnteredFinalizerQueueCallback",
        "ObjectiveCMarshalGetUnhandledExceptionPropagationHandler",
    ]
    if table_variants["objc_disabled"] != expected_common + ["nullptr"] * 4:
        fail(f"unexpected callback table with Objective-C marshalling off: {table_variants['objc_disabled']}")
    if table_variants["objc_enabled"] != expected_common + expected_tail:
        fail(f"unexpected callback table with Objective-C marshalling on: {table_variants['objc_enabled']}")

    runtime_instance_h = (runtime_root / "src/coreclr/nativeaot/Runtime/RuntimeInstance.h").read_text(encoding="utf-8")
    runtime_instance_cpp = (runtime_root / "src/coreclr/nativeaot/Runtime/RuntimeInstance.cpp").read_text(encoding="utf-8")
    runtime_cmake = (runtime_root / "src/coreclr/nativeaot/Runtime/CMakeLists.txt").read_text(encoding="utf-8")
    coff_manager = (runtime_root / "src/coreclr/nativeaot/Runtime/windows/CoffNativeCodeManager.cpp").read_text(encoding="utf-8")

    guidexos_branch = re.search(
        r"elseif\s*\(CLR_CMAKE_TARGET_GUIDEXOS\)(.*?)(?=elseif\s*\(|else\s*\()",
        runtime_cmake,
        flags=re.S,
    )
    if guidexos_branch is None:
        fail("GUIDEXOS runtime CMake branch was not found")
    if "CoffNativeCodeManager.cpp" in guidexos_branch.group(1):
        fail("the pinned GUIDEXOS CMake branch unexpectedly includes the COFF code manager")
    if "windows/CoffNativeCodeManager.cpp" not in runtime_cmake:
        fail("the upstream Windows COFF manager source reference was not found")

    if re.search(r"ICodeManager\s*\*\s*m_CodeManager\s*;", runtime_instance_h) is None:
        fail("RuntimeInstance code-manager storage changed; review its registration model")
    register_manager = block_after(runtime_instance_cpp, "void RuntimeInstance::RegisterCodeManager(")
    unboxing_register = block_after(runtime_instance_cpp, "bool RuntimeInstance::RegisterUnboxingStubs(")
    if "_ASSERTE(m_CodeManager == NULL)" not in register_manager:
        fail("the existing single-manager assertion changed; review publication semantics")
    if "new (nothrow) UnboxingStubsRegion()" not in unboxing_register:
        fail("the fallible unboxing-region allocation changed; review registration ordering")
    if "RtlVirtualUnwind(" not in coff_manager:
        fail("the COFF manager unwind implementation changed; requalify target unwind")

    imports = (runtime_root / "src/coreclr/nativeaot/System.Private.CoreLib/src/System/Runtime/RuntimeImports.cs").read_text(encoding="utf-8")
    runtime_instance_call = re.search(r"FCIMPL1\(void\*,\s*RhpRegisterOsModule,\s*HANDLE\s+hOsModule\)(.*?)FCIMPLEND", runtime_instance_cpp, re.S)
    if '[RuntimeImport(RuntimeLibrary, "RhpRegisterOsModule")]' not in imports:
        fail("the separate RhpRegisterOsModule runtime import was not found")
    if runtime_instance_call is None or "GetOsModuleList()->PushHeadInterlocked" not in runtime_instance_call.group(1):
        fail("the separate RhpRegisterOsModule OS-module-list behavior changed")

    result = {
        "outcome": "R19_REGISTRATION_CONTRACT_BLOCKED",
        "scope": "source-contract audit only; no provider or runtime behavior is tested",
        "runtimeCommit": commit,
        "caller": {
            "symbol": "RhRegisterOSModule",
            "linkage": "extern C",
            "returnType": "bool",
            "parameters": [
                "void* moduleBase",
                "void* managedCodeStart",
                "uint32_t managedCodeSize",
                "void* unboxingStubStart",
                "uint32_t unboxingStubSize",
                "void** classlibFunctionTable",
                "uint32_t classlibFunctionCount",
            ],
            "callingConvention": "Microsoft x64 ABI; caller declares no stdcall/cdecl modifier",
            "startupOrder": ["RhInitialize", "RhRegisterOSModule", "InitializeModules"],
            "registrationFailure": "returns -1 from InitializeRuntime before InitializeModules",
            "managedCodeRange": "[__managedcode_a, __managedcode_z)",
            "unboxingStubRange": "[__unbox_a, __unbox_z)",
            "moduleHandle": "PalGetModuleHandleFromPointer(&NATIVEAOT_ENTRYPOINT)",
            "classlibFunctionCount": len(table_variants["objc_disabled"]),
            "classlibTableVariants": table_variants,
        },
        "separateRuntimeOperation": "RhpRegisterOsModule(HANDLE) only adds an OS-module-list entry and returns the handle",
        "unmetRuntimePrerequisites": {
            "guidexosCmakeIncludesCoffManager": False,
            "coffManagerUsesUnboundedRtlVirtualUnwind": True,
            "codeManagerStorageIsSinglePerRuntimeInstance": True,
            "managerRegistrationCanFail": False,
            "unboxingRegistrationAllocatesAndCanFailAfterManagerPublication": True,
            "gcEnumerationHasStatusReturn": False,
            "runtimeBehaviorQualified": False,
        },
    }

    rendered = json.dumps(result, indent=2) + "\n"
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        args.output.write_text(rendered, encoding="utf-8")
    print(rendered, end="")


if __name__ == "__main__":
    main()
