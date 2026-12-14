"""Prepare a disposable GPT/UEFI boot candidate from a freshly built ESP."""

from __future__ import annotations

import argparse
import importlib.util
import json
import os
import shutil
import struct
import tempfile
import uuid
import zlib
from pathlib import Path

from inspect_candidate import (
    ESP_BYTES,
    GPT_ENTRY_COUNT,
    GPT_ENTRY_SIZE,
    IMAGE_BYTES,
    LINUX_FS_TYPE,
    SECTOR_SIZE,
    ESP_TYPE,
    CandidateInvalid,
    inspect_candidate,
)


IMAGE_NAME = "guidexos-uefi-installer1.img"
FAT_LABEL = "GXOSUEFI1  "  # exactly 11 uppercase ASCII characters
ESP_START_LBA = 2048
ESP_SECTORS = ESP_BYTES // SECTOR_SIZE
PENDING_ROOT_START_LBA = 264192
MIN_PENDING_ROOT_SECTORS = 8192
DEFAULT_ARTIFACT_ROOT = Path(r"D:\dev\UEFI_INSTALLER1_ARTIFACTS")


def plan_layout(total_sectors: int) -> dict:
    if total_sectors < 1 or total_sectors > 0xFFFFFFFFFFFFFFFF:
        raise CandidateInvalid("disk capacity is outside supported GPT limits")
    last_usable = total_sectors - 34
    root_sectors = last_usable - PENDING_ROOT_START_LBA + 1
    if root_sectors < MIN_PENDING_ROOT_SECTORS:
        raise CandidateInvalid("disk capacity is too small for the ESP and pending root partition")
    if ESP_START_LBA % 2048 or PENDING_ROOT_START_LBA % 2048:
        raise CandidateInvalid("partition start is not aligned to 1 MiB")
    return {
        "total_sectors": total_sectors,
        "first_usable_lba": 34,
        "last_usable_lba": last_usable,
        "esp_first_lba": ESP_START_LBA,
        "esp_last_lba": ESP_START_LBA + ESP_SECTORS - 1,
        "pending_root_first_lba": PENDING_ROOT_START_LBA,
        "pending_root_last_lba": last_usable,
    }


def _canonical_artifact_root(root: Path) -> Path:
    root = Path(root)
    if not root.is_absolute() or not root.is_dir() or root.is_symlink():
        raise CandidateInvalid("artifact root must be an existing absolute directory")
    resolved = root.resolve(strict=True)
    if resolved.name != "UEFI_INSTALLER1_ARTIFACTS":
        raise CandidateInvalid("artifact root must be named UEFI_INSTALLER1_ARTIFACTS")
    if os.path.normcase(str(resolved)) != os.path.normcase(str(root.absolute())):
        raise CandidateInvalid("artifact root must be a canonical path without aliases")
    return resolved


def _designated_output(root: Path, output: Path | None = None) -> Path:
    root = _canonical_artifact_root(root)
    expected = root / IMAGE_NAME
    if output is not None:
        output = Path(output)
        if (not output.is_absolute() or output.name != IMAGE_NAME or
                os.path.normcase(str(output.absolute())) != os.path.normcase(str(expected))):
            raise CandidateInvalid("output must be the designated image in the isolated artifact root")
        if output.is_symlink():
            raise CandidateInvalid("output image cannot be a symbolic link")
    for path in (expected, expected.with_suffix(".manifest.json"),
                 expected.with_suffix(".invalid.json")):
        if path.exists():
            raise FileExistsError(f"refusing to overwrite existing artifact: {path}")
    return expected


def _release_iso_module():
    script = Path(__file__).resolve().parents[1] / "build_uefi_release_iso.py"
    spec = importlib.util.spec_from_file_location("guidexos_uefi_release_iso", script)
    if spec is None or spec.loader is None:
        raise RuntimeError(f"cannot load the repository FAT16 ESP builder: {script}")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _require_esp_sources(esp: Path) -> dict[str, Path]:
    if not esp.is_absolute() or not esp.is_dir():
        raise CandidateInvalid("ESP source must be an existing absolute directory")
    resolved = esp.resolve(strict=True)
    sources = {
        "kernel.elf": resolved / "kernel.elf",
        "ramdisk.img": resolved / "ramdisk.img",
        "bootx64.efi": resolved / "EFI" / "BOOT" / "BOOTX64.EFI",
    }
    for name, path in sources.items():
        if not path.is_file() or path.is_symlink() or path.stat().st_size == 0:
            raise FileNotFoundError(f"required authentic build asset is missing or empty: {path}")

    loader = sources["bootx64.efi"].read_bytes()
    if len(loader) < 0x88 or loader[:2] != b"MZ":
        raise CandidateInvalid("EFI loader is not a valid PE image")
    pe_offset = struct.unpack_from("<I", loader, 0x3C)[0]
    if (pe_offset > len(loader) - 26 or loader[pe_offset:pe_offset + 4] != b"PE\0\0" or
            struct.unpack_from("<H", loader, pe_offset + 4)[0] != 0x8664 or
            struct.unpack_from("<H", loader, pe_offset + 24)[0] != 0x20B):
        raise CandidateInvalid("EFI loader is not an AMD64 PE32+ executable")
    kernel = sources["kernel.elf"].read_bytes()
    if (len(kernel) < 64 or kernel[:4] != b"\x7fELF" or kernel[4] != 2 or
            kernel[5] != 1 or struct.unpack_from("<H", kernel, 18)[0] != 62):
        raise CandidateInvalid("kernel asset is not a little-endian x86-64 ELF image")
    return sources


def _partition_entry(type_guid: uuid.UUID, unique_guid: uuid.UUID,
                     first_lba: int, last_lba: int, name: str) -> bytes:
    if first_lba > last_lba:
        raise CandidateInvalid("partition bounds are invalid")
    encoded_name = name.encode("utf-16le")
    if len(encoded_name) > 72:
        raise CandidateInvalid("GPT partition name exceeds 36 UTF-16 code units")
    entry = bytearray(GPT_ENTRY_SIZE)
    entry[0:16] = type_guid.bytes_le
    entry[16:32] = unique_guid.bytes_le
    struct.pack_into("<QQQ", entry, 32, first_lba, last_lba, 0)
    entry[56:56 + len(encoded_name)] = encoded_name
    return bytes(entry)


def _gpt_header(current_lba: int, backup_lba: int, first_usable: int,
                last_usable: int, disk_guid: uuid.UUID, entries_lba: int,
                entries_crc: int) -> bytes:
    header = bytearray(SECTOR_SIZE)
    struct.pack_into(
        "<8sIIIIQQQQ16sQIII",
        header,
        0,
        b"EFI PART",
        0x00010000,
        92,
        0,
        0,
        current_lba,
        backup_lba,
        first_usable,
        last_usable,
        disk_guid.bytes_le,
        entries_lba,
        GPT_ENTRY_COUNT,
        GPT_ENTRY_SIZE,
        entries_crc,
    )
    header_crc = zlib.crc32(header[:92]) & 0xFFFFFFFF
    struct.pack_into("<I", header, 16, header_crc)
    return bytes(header)


def _write_at(stream, offset: int, data: bytes) -> None:
    stream.seek(offset)
    written = stream.write(data)
    if written != len(data):
        raise OSError(f"short image write at byte offset {offset}: {written}/{len(data)}")


def _write_gpt(stream, layout: dict, total_sectors: int) -> dict:
    disk_guid = uuid.uuid4()
    esp_guid = uuid.uuid4()
    root_guid = uuid.uuid4()
    entries = bytearray(GPT_ENTRY_COUNT * GPT_ENTRY_SIZE)
    entries[0:128] = _partition_entry(
        ESP_TYPE, esp_guid, layout["esp_first_lba"], layout["esp_last_lba"], "GUIDEXOS ESP")
    entries[128:256] = _partition_entry(
        LINUX_FS_TYPE, root_guid, layout["pending_root_first_lba"],
        layout["pending_root_last_lba"], "GUIDEXOS PENDING ROOT")
    entries_crc = zlib.crc32(entries) & 0xFFFFFFFF
    primary = _gpt_header(1, total_sectors - 1, layout["first_usable_lba"],
                          layout["last_usable_lba"], disk_guid, 2, entries_crc)
    backup_entries_lba = total_sectors - 33
    backup = _gpt_header(total_sectors - 1, 1, layout["first_usable_lba"],
                         layout["last_usable_lba"], disk_guid,
                         backup_entries_lba, entries_crc)

    mbr = bytearray(SECTOR_SIZE)
    protective = bytearray(16)
    protective[4] = 0xEE
    protective[1:4] = b"\xff\xff\xff"
    protective[5:8] = b"\xff\xff\xff"
    struct.pack_into("<II", protective, 8, 1, min(total_sectors - 1, 0xFFFFFFFF))
    mbr[446:462] = protective
    mbr[510:512] = b"\x55\xaa"

    _write_at(stream, 0, bytes(mbr))
    _write_at(stream, 2 * SECTOR_SIZE, bytes(entries))
    _write_at(stream, SECTOR_SIZE, primary)
    _write_at(stream, backup_entries_lba * SECTOR_SIZE, bytes(entries))
    _write_at(stream, (total_sectors - 1) * SECTOR_SIZE, backup)
    return {"disk_guid": disk_guid, "esp_guid": esp_guid, "pending_root_guid": root_guid}


def _write_failure_record(output: Path, error: BaseException) -> None:
    invalid_path = output.with_suffix(".invalid.json")
    try:
        with invalid_path.open("x", encoding="utf-8", newline="\n") as stream:
            json.dump({
                "phase": "UEFI_INSTALLER1",
                "candidate_valid": False,
                "installation_complete": False,
                "error_type": type(error).__name__,
                "error": str(error),
            }, stream, indent=2)
            stream.write("\n")
            stream.flush()
    except OSError:
        # The original failure is more useful than a secondary sidecar error.
        pass


def create_candidate(esp_dir: Path, artifact_root: Path,
                     output: Path | None = None) -> dict:
    root = _canonical_artifact_root(artifact_root)
    output_path = _designated_output(root, output)
    sources = _require_esp_sources(Path(esp_dir))
    total_sectors = IMAGE_BYTES // SECTOR_SIZE
    layout = plan_layout(total_sectors)
    if len(FAT_LABEL.encode("ascii")) != 11 or FAT_LABEL != FAT_LABEL.upper():
        raise AssertionError("candidate FAT label must be exactly 11 uppercase ASCII characters")

    created_output = False
    created_manifest = False
    manifest_path = output_path.with_suffix(".manifest.json")
    try:
        with tempfile.TemporaryDirectory(prefix="uefi-installer1-stage-", dir=root) as temp_dir:
            esp_image = Path(temp_dir) / "esp-fat16.img"
            _release_iso_module().create_fat16_image(Path(esp_dir).resolve(strict=True),
                                                     esp_image, FAT_LABEL)
            if esp_image.stat().st_size != ESP_BYTES:
                raise OSError("repository FAT16 builder produced an unexpected ESP capacity")

            with output_path.open("xb+") as target:
                created_output = True
                target.truncate(IMAGE_BYTES)
                identities = _write_gpt(target, layout, total_sectors)
                with esp_image.open("rb") as source:
                    target.seek(layout["esp_first_lba"] * SECTOR_SIZE)
                    shutil.copyfileobj(source, target, length=1024 * 1024)
                target.flush()
                os.fsync(target.fileno())

        report = inspect_candidate(output_path, root, sources)
        report["phase"] = "UEFI_INSTALLER1"
        report["image_status"] = "prepared UEFI boot candidate; guest boot not yet verified"
        report["partition_guids"] = {
            "disk": str(identities["disk_guid"]),
            "esp": str(identities["esp_guid"]),
            "pending_root": str(identities["pending_root_guid"]),
        }
        report["pending_root_disposition"] = (
            "unformatted and unpopulated: the kernel has no GPT partition mount or writable root")
        report["limitations"] = [
            "not an installed system",
            "no /etc/guidexos/config.ini was written",
            "installed-mode detection remains safely in LiveMode",
        ]
        with manifest_path.open("x", encoding="utf-8", newline="\n") as stream:
            created_manifest = True
            json.dump(report, stream, indent=2, sort_keys=True)
            stream.write("\n")
            stream.flush()
            os.fsync(stream.fileno())
        return report
    except BaseException as error:
        if created_manifest:
            try:
                manifest_path.unlink()
            except OSError:
                pass
        if created_output:
            _write_failure_record(output_path, error)
        raise


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--esp-dir", type=Path, required=True,
                        help="freshly built repository ESP directory")
    parser.add_argument("--artifact-root", type=Path, default=DEFAULT_ARTIFACT_ROOT,
                        help="existing isolated UEFI_INSTALLER1_ARTIFACTS directory")
    args = parser.parse_args()
    try:
        result = create_candidate(args.esp_dir, args.artifact_root)
    except Exception as error:
        parser.exit(1, f"UEFI_INSTALLER1 candidate preparation failed: {error}\n")
    print(json.dumps(result, indent=2, sort_keys=True))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
