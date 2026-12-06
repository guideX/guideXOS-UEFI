#!/usr/bin/env python3
"""Clear MinGW's empty import directory after proving its table is all zero."""

from __future__ import annotations

import argparse
import hashlib
import json
import struct
from pathlib import Path


def u16(data: bytes, offset: int) -> int:
    return struct.unpack_from("<H", data, offset)[0]


def u32(data: bytes, offset: int) -> int:
    return struct.unpack_from("<I", data, offset)[0]


def normalize(path: Path) -> dict[str, object]:
    data = bytearray(path.read_bytes())
    if len(data) < 0x40 or data[:2] != b"MZ":
        raise ValueError("not a PE executable")
    pe = u32(data, 0x3C)
    if pe + 24 > len(data) or data[pe : pe + 4] != b"PE\0\0":
        raise ValueError("missing or truncated PE signature")
    coff = pe + 4
    if u16(data, coff) != 0x8664:
        raise ValueError("launcher is not AMD64")
    section_count = u16(data, coff + 2)
    optional_size = u16(data, coff + 16)
    optional = coff + 20
    if optional + optional_size > len(data) or u16(data, optional) != 0x20B:
        raise ValueError("launcher is not a complete PE32+ image")
    if u16(data, optional + 68) != 10:
        raise ValueError("launcher PE subsystem is not EFI_APPLICATION")
    import_dir = optional + 112 + 8
    import_rva = u32(data, import_dir)
    import_size = u32(data, import_dir + 4)

    if import_rva == 0 and import_size == 0:
        pass
    else:
        if import_rva == 0 or import_size == 0 or import_size > 4096:
            raise ValueError("MinGW emitted a malformed import directory")
        section_table = optional + optional_size
        raw_offset = None
        for index in range(section_count):
            section = section_table + index * 40
            if section + 40 > len(data):
                raise ValueError("truncated PE section table")
            virtual_size = u32(data, section + 8)
            virtual_address = u32(data, section + 12)
            raw_size = u32(data, section + 16)
            raw_pointer = u32(data, section + 20)
            span = max(virtual_size, raw_size)
            if virtual_address <= import_rva < virtual_address + span:
                candidate = raw_pointer + import_rva - virtual_address
                if candidate + import_size <= len(data):
                    raw_offset = candidate
                break
        if raw_offset is None:
            raise ValueError("import directory does not map to a file section")
        if any(data[raw_offset : raw_offset + import_size]):
            raise ValueError("refusing to clear a non-empty import table")
        struct.pack_into("<II", data, import_dir, 0, 0)

    path.write_bytes(data)
    return {
        "path": str(path.resolve()),
        "sha256": hashlib.sha256(data).hexdigest().upper(),
        "import_directory": {"rva": 0, "size": 0},
        "empty_import_table_proven": True,
    }


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("efi", type=Path)
    args = parser.parse_args()
    try:
        print(json.dumps(normalize(args.efi), indent=2))
    except (OSError, ValueError, struct.error) as error:
        raise SystemExit(f"Launcher PE normalization failed: {error}") from error
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
