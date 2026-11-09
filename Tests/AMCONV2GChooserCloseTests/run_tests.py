#!/usr/bin/env python3
"""Offline forensic and production-source regression checks for chooser close."""

from __future__ import annotations

import re
import struct
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
EVIDENCE = ROOT / "out" / "amconv2g-r4r4-20261108"
KERNEL = EVIDENCE / "candidate-a" / "ESP" / "kernel.elf"
MAP = ROOT / "out" / "amconv2g-r4r3" / "package-pipeline" / "guideXOS" / "Kernel.map"
RIP = 0x100A3DD6
EXPECTED_KERNEL_SHA256 = "B4625386E177A0749D647E7FD3A18C06FCE7D5C5D82CE8E838100D56D9F8AE05"


def require(condition: bool, message: str, checks: list[int]) -> None:
    checks[0] += 1
    if not condition:
        raise AssertionError(message)


def method_body(source: str, signature: str) -> str:
    start = source.index(signature)
    open_brace = source.index("{", start)
    depth = 0
    for index in range(open_brace, len(source)):
        if source[index] == "{":
            depth += 1
        elif source[index] == "}":
            depth -= 1
            if depth == 0:
                return source[open_brace + 1:index]
    raise AssertionError(f"Unclosed method body: {signature}")


def parse_elf_load_segments(data: bytes) -> tuple[int, list[tuple[int, int, int, int]]]:
    if data[:4] != b"\x7fELF" or data[4] != 2 or data[5] != 1:
        raise AssertionError("retained kernel is not ELF64 little-endian")
    e_type, machine = struct.unpack_from("<HH", data, 16)
    entry = struct.unpack_from("<Q", data, 24)[0]
    phoff = struct.unpack_from("<Q", data, 32)[0]
    phentsize, phnum = struct.unpack_from("<HH", data, 54)
    if e_type != 2 or machine != 0x3E:
        raise AssertionError("retained kernel is not fixed-address x86-64 ET_EXEC")
    segments = []
    for index in range(phnum):
        offset = phoff + index * phentsize
        p_type, _flags, file_offset, vaddr, _paddr, filesz, _memsz, _align = \
            struct.unpack_from("<IIQQQQQQ", data, offset)
        if p_type == 1:
            segments.append((file_offset, vaddr, filesz, _memsz))
    return entry, segments


def fault_record(serial: str) -> dict[str, str]:
    match = re.search(r"EXCEPTION_RECORD_BEGIN\n(.*?)EXCEPTION_RECORD_END", serial, re.S)
    if match is None:
        raise AssertionError("guest serial has no bounded exception record")
    return dict(re.findall(r"^([A-Z0-9_]+)=(.*)$", match.group(1), re.M))


def main() -> int:
    checks = [0]
    files = (ROOT / "guideXOS" / "DefaultApps" / "ComputerFiles.cs").read_text(
        encoding="utf-8-sig"
    )
    window = (ROOT / "guideXOS" / "GUI" / "Window.cs").read_text(
        encoding="utf-8-sig"
    )
    manager = (ROOT / "guideXOS" / "GUI" / "WindowManager.cs").read_text(
        encoding="utf-8-sig"
    )
    factories = (ROOT / "guideXOS" / "OS" / "ApplicationFactories.cs").read_text(
        encoding="utf-8-sig"
    )
    instances = (ROOT / "guideXOS" / "OS" / "ApplicationInstance.cs").read_text(
        encoding="utf-8-sig"
    )
    services = (ROOT / "guideXOS" / "OS" / "ApplicationServiceRegistry.cs").read_text(
        encoding="utf-8-sig"
    )
    model = (ROOT / "guideXOS" / "OS" / "ModernAppModel.cs").read_text(
        encoding="utf-8-sig"
    )

    dispose = method_body(files, "public override void Dispose()")
    require(re.match(r"\s*//.*?(?:\r?\n\s*//.*?)*\s*if \(IsDisposed\) return;", dispose, re.S) is not None,
            "ComputerFiles checks the base disposed state before touching derived resources", checks)
    require(dispose.index("if (IsDisposed) return;") < dispose.index("Keyboard.OnKeyChanged -=") <
            dispose.index("ClearEntriesCache()") < dispose.index("_drives.Count"),
            "the repeated close cannot touch event, cache, or freed drive-list state", checks)

    close = method_body(window, "protected virtual void BeginFadeOutClose()")
    base_dispose = method_body(window, "public virtual new void Dispose()")
    cleanup = method_body(manager, "private static void CleanupClosedWindowsCore()")
    require("case TitleButton.Close: BeginFadeOutClose(); break;" in window and
            "if (!UISettings.EnableFadeAnimations)" in close and "Dispose();" in close,
            "the ordinary title-bar close can dispose synchronously in the production window path", checks)
    require("Windows.RemoveAt(i);" in cleanup and "ApplicationInstanceRegistry.OnWindowClosed(w);" in cleanup and
            "w.Dispose();" in cleanup,
            "the later manager cleanup still removes, detaches, and disposes the closed window", checks)
    require(base_dispose.index("if (_disposed) return;") < base_dispose.index("_disposed = true") <
            base_dispose.index("FreeOwnerMemory(_ownerId)"),
            "Window's idempotence guard and owner-memory release order are retained", checks)

    drive_ctor_start = files.index("internal ComputerFiles(int X, int Y, int W, int H,")
    drive_ctor_end = files.index("private void Keyboard_OnKeyChanged", drive_ctor_start)
    drive_ctor = files[drive_ctor_start:drive_ctor_end]
    root_ctor_start = files.index("internal ComputerFiles(int x, int y, int w, int h, FileSystem fs,\n                               string folderTitle")
    root_ctor_end = files.index("public ComputerFiles(int X, int Y, int W = 640", root_ctor_start)
    root_ctor = files[root_ctor_start:root_ctor_end]
    require("RefreshDrives();" in drive_ctor and 'Name = "Hard Disk"' in files and
            "DriveInfo.DriveType.USB" in files,
            "the ordinary chooser continues to build Hard Disk and USB drive entries", checks)
    require("_mountLease = mountLease;" in root_ctor and "RefreshDrives();" not in root_ctor and
            "mountLease.Dispose();" in dispose,
            "typed Root retains its independent mount-lease cleanup path", checks)
    require('RegisterInitial("gxos.builtin.files",\n                new ComputerFilesApplicationFactory())' in factories and
            '"gxos.builtin.files"' in model and
            "ApplicationInstancePolicy.MultiInstance" in model,
            "Computer Files factory registration and MultiInstance policy remain intact", checks)
    require("files = new ComputerFiles(300, 200, 540, 380,\n                        serviceContext, services);" in factories and
            "request.ShellTargetValue, folderPath, false," in factories,
            "the factory retains distinct ordinary chooser and typed-folder construction paths", checks)
    require("private static void CloseAndDetachOwnedWindows" in instances and
            "window.CloseForApplicationTermination();" in instances and
            "public static bool TryTerminate(ApplicationInstanceHandle handle" in instances,
            "generation-safe instance termination and normal close semantics remain present", checks)
    require('secondHandle == firstHandle' in services and
            'GetOwnedWindowAt(0) is ComputerFiles' in services and
            "mount.MountLeaseCount == baselineMountLeases" in services,
            "the production typed Root self-test still covers independent instances and lease balance", checks)

    kernel_data = KERNEL.read_bytes()
    import hashlib

    kernel_hash = hashlib.sha256(kernel_data).hexdigest().upper()
    require(kernel_hash == EXPECTED_KERNEL_SHA256,
            "both R4R4 candidates share the expected retained kernel identity", checks)
    candidate_b = (EVIDENCE / "candidate-b" / "ESP" / "kernel.elf").read_bytes()
    require(hashlib.sha256(candidate_b).hexdigest().upper() == kernel_hash,
            "Candidate A and B fault addresses use the same exact kernel binary", checks)
    entry, segments = parse_elf_load_segments(kernel_data)
    segment = next((item for item in segments if item[1] <= RIP < item[1] + item[2]), None)
    require(entry == 0x1004DF78 and segment is not None,
            "ELF entry and PT_LOAD address mapping contain the recorded fault RIP", checks)
    file_offset, vaddr, _filesz, _memsz = segment
    rip_offset = file_offset + RIP - vaddr
    require(kernel_data[rip_offset:rip_offset + 2] == b"\x39\x09",
            "the exact ELF instruction at RIP is cmp dword ptr [rcx], ecx", checks)

    map_text = MAP.read_text(encoding="utf-8", errors="replace")
    require("Preferred load address is 0000000010000000" in map_text and
            "guideXOS_guideXOS_DefaultApps_ComputerFiles__Dispose 00000000100a3d38" in map_text,
            "the matching NativeAOT map places ComputerFiles.Dispose at the load-adjusted address", checks)
    require(0x100A3D38 <= RIP < 0x100A4008,
            "the fault RIP falls inside ComputerFiles.Dispose and before the next mapped function", checks)

    records = []
    for candidate in ("candidate-a", "candidate-b"):
        serial = (EVIDENCE / candidate / "serial.log").read_text(
            encoding="utf-8", errors="replace"
        )
        record = fault_record(serial)
        records.append(record)
        require(record.get("EXCEPTION_VECTOR") == "0x0D" and
                record.get("EXCEPTION_ERROR_CODE") == "0x0000000000000000" and
                record.get("RIP") == "0x00000000100A3DD6",
                f"{candidate} records the same #GP vector, error code, and RIP", checks)
        require(record.get("CS") == "0x0000000000000008" and
                record.get("RSP") == "0x000000000027F7C0" and
                record.get("REG_RBP") == "0x000000000027FAD0" and
                record.get("REG_RCX") == "0x0036003100000002",
                f"{candidate} retains matching selector, stack, and invalid list-field pointer", checks)
        require("FAULT_FRAME;index=0000000000000000;rbp=0x000000000027FAD0;previous=0x000000000027FBA0;return=0x000000001009B421" in serial,
                f"{candidate} retains the same bounded top frame-chain return address", checks)
        window_dispose_begin = serial.rfind("WINDOW_CLEANUP_DISPOSE_BEGIN;", 0, serial.index("EXCEPTION_RECORD_BEGIN"))
        cleanup_excerpt = serial[window_dispose_begin:serial.index("EXCEPTION_RECORD_BEGIN")]
        window_remove_end = serial.rfind("WINDOW_CLEANUP_REMOVE_END;", 0, window_dispose_begin)
        require(window_dispose_begin >= 0 and "type=ComputerFiles" in cleanup_excerpt and
                "disposed=1" in cleanup_excerpt and window_remove_end >= 0,
                f"{candidate} reaches a second ComputerFiles disposal after window removal", checks)
        require("APP_RUNTIME_INSTANCE_TERMINATED=" in serial[:window_dispose_begin],
                f"{candidate} records instance termination before manager disposal", checks)

    require(records[0].get("REG_RCX") == records[1].get("REG_RCX") and
            records[0].get("RIP") == records[1].get("RIP"),
            "the two independent guest faults converge on the same invalid load", checks)

    print(f"AMCONV2G_CHOOSER_CLOSE_FORENSIC_AND_SOURCE_ASSERTIONS={checks[0]}/{checks[0]}")
    print("Scope: retained guest forensics and production-source contracts; no GUI or guest execution is claimed.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
