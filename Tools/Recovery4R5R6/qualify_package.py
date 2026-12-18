"""Check experimental package closure against a separately supplied evidence record.

The record is a comparison baseline, not an authorization or trust anchor.
"""
import argparse
import hashlib
import json
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "ManagedArtifacts"))
from compare_ramdisks import read_ramdisk


def sha(data):
    return hashlib.sha256(data).hexdigest().upper()


def inventory(root):
    return {p.relative_to(root).as_posix(): sha(p.read_bytes())
            for p in sorted(root.rglob("*")) if p.is_file()}


def tree_hash(files):
    # Sorted UTF-8 path, NUL, raw SHA-256, for every file.
    return sha(b"".join(name.encode() + b"\0" + bytes.fromhex(files[name])
                        for name in sorted(files)))


def validate_elf(data):
    if len(data) < 64 or data[:7] != b"\x7fELF\x02\x01\x01":
        raise ValueError("Invalid ELF64 header")
    typ, machine = struct.unpack_from("<HH", data, 16)
    entry, offset = struct.unpack_from("<QQ", data, 24)
    size, count = struct.unpack_from("<HH", data, 54)
    if typ != 2 or machine != 62 or size != 56 or not count or offset + size * count > len(data):
        raise ValueError("Invalid ELF program headers")
    executable_entry = False
    loads = 0
    for i in range(count):
        kind, flags, pos, va, _, disk, memory, align = struct.unpack_from("<IIQQQQQQ", data, offset + i * size)
        if kind != 1:
            continue
        loads += 1
        if disk > memory or pos + disk > len(data) or align != 4096 or pos % align != va % align:
            raise ValueError("Invalid ELF load segment")
        executable_entry |= bool(flags & 1 and va <= entry < va + memory)
    if not loads or not executable_entry:
        raise ValueError("ELF entry is outside executable load segments")
    return {"entry": hex(entry), "loadSegments": loads}


def validate_loader(data):
    if len(data) < 64 or data[:2] != b"MZ":
        raise ValueError("Invalid loader")
    pe = struct.unpack_from("<I", data, 60)[0]
    if pe + 94 > len(data) or data[pe:pe+4] != b"PE\0\0":
        raise ValueError("Invalid loader PE")
    if struct.unpack_from("<H", data, pe+4)[0] != 0x8664 or struct.unpack_from("<H", data, pe+24+68)[0] != 10:
        raise ValueError("Loader is not x64 EFI application")


def check_files(files, expected):
    if files != expected:
        raise ValueError("ESP inventory differs from evidence record")


def validate_payload(exe, gxmi, admission):
    if sha(exe) != admission["imageSha256"] or sha(gxmi) != admission["descriptorSha256"]:
        raise ValueError("Experimental payload identity mismatch")
    if (len(gxmi) < 116 or gxmi[:4] != b"GXMI" or
            struct.unpack_from("<I", gxmi, 16)[0] != 31 or
            struct.unpack_from("<I", gxmi, 20)[0] != len(exe) or
            gxmi[84:116] != hashlib.sha256(exe).digest()):
        raise ValueError("Experimental descriptor contract mismatch")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("esp", type=Path)
    parser.add_argument("admission", type=Path)
    parser.add_argument("record", type=Path)
    parser.add_argument("--write-record", action="store_true")
    args = parser.parse_args()
    admission = json.loads(args.admission.read_text(encoding="utf-8"))
    files = inventory(args.esp)
    expected_names = {"EFI/BOOT/BOOTX64.EFI", "kernel.elf", "ramdisk.img", "experimental-resolver.json"}
    if set(files) != expected_names:
        raise ValueError("Unexpected ESP file set")
    elf = validate_elf((args.esp / "kernel.elf").read_bytes())
    validate_loader((args.esp / "EFI/BOOT/BOOTX64.EFI").read_bytes())
    entries = read_ramdisk(args.esp / "ramdisk.img")
    exe = entries["Native/guideXOS.Phase26ManagedProof.exe"]
    gxmi = entries["Native/guideXOS.Phase26ManagedProof.gxmi"]
    validate_payload(exe, gxmi, admission)
    record = {"schema": "APP_MODEL_EXPERIMENTAL_PACKAGE_EVIDENCE/v1", "status": "unapproved",
              "espFiles": files, "espTreeSha256": tree_hash(files), "elf": elf,
              "rdskFiles": len(entries), "imageSha256": sha(exe), "descriptorSha256": sha(gxmi)}
    if args.write_record:
        args.record.write_text(json.dumps(record, indent=2) + "\n", encoding="utf-8")
    else:
        expected = json.loads(args.record.read_text(encoding="utf-8"))
        check_files(files, expected["espFiles"])
        if record != expected:
            raise ValueError("Package evidence mismatch")
        # Exercise byte substitution detection against each actual file identity.
        for name in files:
            changed = dict(files)
            changed[name] = sha((args.esp / name).read_bytes() + b"\0")
            try:
                check_files(changed, expected["espFiles"])
            except ValueError:
                continue
            raise ValueError("Substitution was accepted: " + name)
    print(json.dumps(record, indent=2))


if __name__ == "__main__":
    try:
        main()
    except (ValueError, KeyError, OSError, struct.error) as error:
        raise SystemExit(str(error)) from error
