"""Independent, read-only verifier for a disposable UEFI boot candidate."""

from __future__ import annotations

import hashlib
import os
import struct
import uuid
import zlib
from pathlib import Path


SECTOR_SIZE = 512
IMAGE_BYTES = 512 * 1024 * 1024
ESP_BYTES = 128 * 1024 * 1024
GPT_ENTRY_COUNT = 128
GPT_ENTRY_SIZE = 128
ESP_TYPE = uuid.UUID("C12A7328-F81F-11D2-BA4B-00A0C93EC93B")
LINUX_FS_TYPE = uuid.UUID("0FC63DAF-8483-4772-8E79-3D69D8477DE4")
REQUIRED_FILES = (
    ("KERNEL.ELF", "kernel.elf"),
    ("RAMDISK.IMG", "ramdisk.img"),
    ("EFI/BOOT/BOOTX64.EFI", "bootx64.efi"),
)


class CandidateInvalid(ValueError):
    """The image does not meet the UEFI_INSTALLER1 candidate contract."""


def _require_artifact_root(root: Path) -> Path:
    root = Path(root)
    if not root.is_absolute() or not root.is_dir() or root.is_symlink():
        raise CandidateInvalid("artifact root must be an existing absolute directory")
    resolved = root.resolve(strict=True)
    if resolved.name != "UEFI_INSTALLER1_ARTIFACTS":
        raise CandidateInvalid("artifact root must be named UEFI_INSTALLER1_ARTIFACTS")
    if os.path.normcase(str(resolved)) != os.path.normcase(str(root.absolute())):
        raise CandidateInvalid("artifact root must be a canonical path without aliases")
    return resolved


def _require_image_path(image: Path, artifact_root: Path) -> Path:
    root = _require_artifact_root(artifact_root)
    image = Path(image)
    expected = root / "guidexos-uefi-installer1.img"
    if not image.is_absolute() or image.name != expected.name:
        raise CandidateInvalid("image path must be the designated installer candidate path")
    if image.is_symlink():
        raise CandidateInvalid("image path cannot be a symbolic link")
    if os.path.normcase(str(image.absolute())) != os.path.normcase(str(expected)):
        raise CandidateInvalid("image must be a direct child of the isolated artifact root")
    if image.exists() and not image.is_file():
        raise CandidateInvalid("image path is not a regular file")
    return expected


def _read_at(stream, offset: int, count: int) -> bytes:
    stream.seek(offset)
    data = stream.read(count)
    if len(data) != count:
        raise CandidateInvalid(f"short image read at byte offset {offset}")
    return data


def _check_header_crc(sector: bytes, expected_lba: int) -> dict:
    if len(sector) != SECTOR_SIZE or sector[:8] != b"EFI PART":
        raise CandidateInvalid(f"GPT signature missing at LBA {expected_lba}")
    revision, header_size, stored_crc, reserved = struct.unpack_from("<IIII", sector, 8)
    if revision != 0x00010000 or header_size != 92 or reserved != 0:
        raise CandidateInvalid(f"unsupported or malformed GPT header at LBA {expected_lba}")
    current_lba, backup_lba, first_usable, last_usable = struct.unpack_from("<QQQQ", sector, 24)
    disk_guid = uuid.UUID(bytes_le=sector[56:72])
    entries_lba, entry_count, entry_size, entries_crc = struct.unpack_from("<QIII", sector, 72)
    header = bytearray(sector[:header_size])
    struct.pack_into("<I", header, 16, 0)
    actual_crc = zlib.crc32(header) & 0xFFFFFFFF
    if stored_crc != actual_crc:
        raise CandidateInvalid(f"GPT header CRC mismatch at LBA {expected_lba}")
    if current_lba != expected_lba:
        raise CandidateInvalid(f"GPT current-LBA mismatch at LBA {expected_lba}")
    if entry_count != GPT_ENTRY_COUNT or entry_size != GPT_ENTRY_SIZE:
        raise CandidateInvalid("GPT partition entry geometry is unsupported")
    return {
        "revision": revision,
        "header_size": header_size,
        "header_crc32": stored_crc,
        "current_lba": current_lba,
        "backup_lba": backup_lba,
        "first_usable_lba": first_usable,
        "last_usable_lba": last_usable,
        "disk_guid": str(disk_guid),
        "entries_lba": entries_lba,
        "entry_count": entry_count,
        "entry_size": entry_size,
        "entries_crc32": entries_crc,
    }


def _parse_entries(raw: bytes, total_sectors: int, first_usable: int,
                   last_usable: int) -> list[dict]:
    if len(raw) != GPT_ENTRY_COUNT * GPT_ENTRY_SIZE:
        raise CandidateInvalid("GPT entry array has an unexpected byte length")
    entries = []
    occupied = []
    for index in range(GPT_ENTRY_COUNT):
        entry = raw[index * GPT_ENTRY_SIZE:(index + 1) * GPT_ENTRY_SIZE]
        type_guid = uuid.UUID(bytes_le=entry[:16])
        if type_guid.int == 0:
            if any(entry):
                raise CandidateInvalid(f"unused GPT entry {index} contains nonzero data")
            continue
        unique_guid = uuid.UUID(bytes_le=entry[16:32])
        start_lba, end_lba, attributes = struct.unpack_from("<QQQ", entry, 32)
        try:
            name = entry[56:128].decode("utf-16le").split("\x00", 1)[0]
        except UnicodeDecodeError as exc:
            raise CandidateInvalid(f"GPT entry {index} has an invalid UTF-16 name") from exc
        if unique_guid.int == 0 or start_lba > end_lba:
            raise CandidateInvalid(f"GPT entry {index} has invalid identity or bounds")
        if start_lba < first_usable or end_lba > last_usable or end_lba >= total_sectors:
            raise CandidateInvalid(f"GPT entry {index} exceeds usable disk bounds")
        if start_lba % 2048:
            raise CandidateInvalid(f"GPT entry {index} is not aligned to 1 MiB")
        occupied.append((start_lba, end_lba, index))
        entries.append({
            "index": index,
            "type_guid": str(type_guid),
            "unique_guid": str(unique_guid),
            "first_lba": start_lba,
            "last_lba": end_lba,
            "sector_count": end_lba - start_lba + 1,
            "attributes": attributes,
            "name": name,
        })
    occupied.sort()
    for previous, current in zip(occupied, occupied[1:]):
        if current[0] <= previous[1]:
            raise CandidateInvalid("GPT partitions overlap")
    if len(entries) != 2:
        raise CandidateInvalid("candidate must contain exactly an ESP and a pending root partition")
    return entries


class _Fat16Reader:
    """Minimal, read-only FAT16 reader independent of the image writer."""

    def __init__(self, stream, partition_byte_offset: int, partition_sectors: int):
        self.stream = stream
        self.base = partition_byte_offset
        boot = _read_at(stream, self.base, SECTOR_SIZE)
        if boot[510:512] != b"\x55\xaa":
            raise CandidateInvalid("ESP FAT boot-sector signature is missing")
        bps = struct.unpack_from("<H", boot, 11)[0]
        self.sectors_per_cluster = boot[13]
        self.reserved_sectors = struct.unpack_from("<H", boot, 14)[0]
        self.fat_count = boot[16]
        self.root_entry_count = struct.unpack_from("<H", boot, 17)[0]
        total16 = struct.unpack_from("<H", boot, 19)[0]
        fat16 = struct.unpack_from("<H", boot, 22)[0]
        total32 = struct.unpack_from("<I", boot, 32)[0]
        self.total_sectors = total16 or total32
        self.fat_sectors = fat16
        self.label = boot[43:54].decode("ascii", errors="strict").rstrip()
        self.filesystem_type = boot[54:62].decode("ascii", errors="replace").strip()
        if (bps != SECTOR_SIZE or self.sectors_per_cluster == 0 or
                self.sectors_per_cluster & (self.sectors_per_cluster - 1) or
                self.reserved_sectors == 0 or self.fat_count != 2 or
                self.root_entry_count == 0 or self.fat_sectors == 0 or
                self.total_sectors != partition_sectors):
            raise CandidateInvalid("ESP FAT geometry is invalid or not FAT16")
        self.root_sectors = (self.root_entry_count * 32 + SECTOR_SIZE - 1) // SECTOR_SIZE
        self.root_sector = self.reserved_sectors + self.fat_count * self.fat_sectors
        self.data_sector = self.root_sector + self.root_sectors
        self.data_sectors = self.total_sectors - self.data_sector
        self.cluster_count = self.data_sectors // self.sectors_per_cluster
        if not 4085 <= self.cluster_count < 65525:
            raise CandidateInvalid("ESP cluster count does not identify FAT16")
        self.fat_bytes = self.fat_sectors * SECTOR_SIZE
        self.fat1 = _read_at(stream, self.base + self.reserved_sectors * SECTOR_SIZE,
                             self.fat_bytes)
        self.fat2 = _read_at(stream, self.base + (self.reserved_sectors + self.fat_sectors) * SECTOR_SIZE,
                             self.fat_bytes)
        if self.fat1 != self.fat2:
            raise CandidateInvalid("ESP FAT copies do not match")
        if self.filesystem_type != "FAT16" or not self.label:
            raise CandidateInvalid("ESP FAT16 type or volume label is invalid")

    @staticmethod
    def _decode_name(entry: bytes) -> str:
        stem = entry[:8].decode("ascii", errors="strict").rstrip()
        extension = entry[8:11].decode("ascii", errors="strict").rstrip()
        return stem + ("." + extension if extension else "")

    def _cluster_chain(self, first_cluster: int) -> list[int]:
        if first_cluster < 2:
            raise CandidateInvalid("FAT16 directory or file starts at an invalid cluster")
        chain = []
        seen = set()
        cluster = first_cluster
        while cluster < 0xFFF8:
            if cluster < 2 or cluster > self.cluster_count + 1 or cluster in seen:
                raise CandidateInvalid("FAT16 cluster chain is invalid or cyclic")
            seen.add(cluster)
            chain.append(cluster)
            offset = cluster * 2
            if offset + 2 > len(self.fat1):
                raise CandidateInvalid("FAT16 entry exceeds the FAT table")
            cluster = struct.unpack_from("<H", self.fat1, offset)[0]
            if cluster == 0xFFF7:
                raise CandidateInvalid("FAT16 chain reaches a bad cluster")
            if len(chain) > self.cluster_count:
                raise CandidateInvalid("FAT16 chain exceeds the volume")
        return chain

    def _cluster_data(self, cluster: int) -> bytes:
        lba = self.data_sector + (cluster - 2) * self.sectors_per_cluster
        return _read_at(self.stream, self.base + lba * SECTOR_SIZE,
                        self.sectors_per_cluster * SECTOR_SIZE)

    def _directory_entries(self, first_cluster: int | None) -> list[tuple[str, int, int, int]]:
        if first_cluster is None:
            raw = _read_at(self.stream, self.base + self.root_sector * SECTOR_SIZE,
                           self.root_entry_count * 32)
        else:
            raw = b"".join(self._cluster_data(c) for c in self._cluster_chain(first_cluster))
        entries = []
        for offset in range(0, len(raw) - 31, 32):
            entry = raw[offset:offset + 32]
            if entry[0] == 0:
                break
            if entry[0] == 0xE5 or entry[11] == 0x0F or entry[:1] == b".":
                continue
            name = self._decode_name(entry)
            first = struct.unpack_from("<H", entry, 26)[0]
            size = struct.unpack_from("<I", entry, 28)[0]
            entries.append((name, entry[11], first, size))
        return entries

    def read_file(self, path: str) -> bytes:
        components = [component.upper() for component in path.split("/") if component]
        if not components:
            raise CandidateInvalid("FAT16 file path is empty")
        directory_cluster = None
        found = None
        for index, component in enumerate(components):
            found = next((entry for entry in self._directory_entries(directory_cluster)
                          if entry[0].upper() == component), None)
            if found is None:
                raise FileNotFoundError(path)
            if index < len(components) - 1:
                if not found[1] & 0x10:
                    raise CandidateInvalid(f"FAT16 path component is not a directory: {component}")
                directory_cluster = found[2]
        assert found is not None
        _, attributes, first_cluster, size = found
        if attributes & 0x10:
            raise CandidateInvalid(f"FAT16 path resolves to a directory: {path}")
        if size == 0:
            return b""
        data = b"".join(self._cluster_data(c) for c in self._cluster_chain(first_cluster))
        if len(data) < size:
            raise CandidateInvalid(f"FAT16 file chain is shorter than its directory size: {path}")
        return data[:size]


def inspect_candidate(image: Path, artifact_root: Path,
                      expected_files: dict[str, Path] | None = None) -> dict:
    image = _require_image_path(image, artifact_root)
    if not image.is_file():
        raise CandidateInvalid("candidate image does not exist")
    if image.stat().st_size != IMAGE_BYTES:
        raise CandidateInvalid("candidate image byte length is not the fixed 512 MiB capacity")
    total_sectors = IMAGE_BYTES // SECTOR_SIZE
    with image.open("rb") as stream:
        mbr = _read_at(stream, 0, SECTOR_SIZE)
        if mbr[510:512] != b"\x55\xaa":
            raise CandidateInvalid("protective MBR signature is missing")
        protective = mbr[446:462]
        if protective[4] != 0xEE or struct.unpack_from("<I", protective, 8)[0] != 1:
            raise CandidateInvalid("protective MBR partition entry is invalid")
        protective_count = struct.unpack_from("<I", protective, 12)[0]
        if protective_count != min(total_sectors - 1, 0xFFFFFFFF):
            raise CandidateInvalid("protective MBR capacity does not match the image")

        primary = _check_header_crc(_read_at(stream, SECTOR_SIZE, SECTOR_SIZE), 1)
        backup_lba = total_sectors - 1
        backup = _check_header_crc(_read_at(stream, backup_lba * SECTOR_SIZE, SECTOR_SIZE), backup_lba)
        if (primary["backup_lba"] != backup_lba or backup["backup_lba"] != 1 or
                primary["disk_guid"] != backup["disk_guid"] or
                primary["first_usable_lba"] != 34 or
                primary["last_usable_lba"] != total_sectors - 34 or
                primary["first_usable_lba"] != backup["first_usable_lba"] or
                primary["last_usable_lba"] != backup["last_usable_lba"]):
            raise CandidateInvalid("primary and backup GPT headers disagree")

        entries_bytes = GPT_ENTRY_COUNT * GPT_ENTRY_SIZE
        primary_entries = _read_at(stream, primary["entries_lba"] * SECTOR_SIZE, entries_bytes)
        backup_entries = _read_at(stream, backup["entries_lba"] * SECTOR_SIZE, entries_bytes)
        entries_crc = zlib.crc32(primary_entries) & 0xFFFFFFFF
        if entries_crc != primary["entries_crc32"] or entries_crc != backup["entries_crc32"]:
            raise CandidateInvalid("GPT partition entry CRC mismatch")
        if primary_entries != backup_entries:
            raise CandidateInvalid("primary and backup GPT partition entries disagree")
        if primary["entries_lba"] != 2 or backup["entries_lba"] != total_sectors - 33:
            raise CandidateInvalid("GPT partition entry arrays are in unexpected locations")

        partitions = _parse_entries(primary_entries, total_sectors,
                                    primary["first_usable_lba"], primary["last_usable_lba"])
        esp, pending_root = sorted(partitions, key=lambda p: p["first_lba"])
        if (uuid.UUID(esp["type_guid"]) != ESP_TYPE or esp["first_lba"] != 2048 or
                esp["sector_count"] * SECTOR_SIZE != ESP_BYTES or
                esp["name"] != "GUIDEXOS ESP"):
            raise CandidateInvalid("EFI System Partition type, start, capacity, or name is invalid")
        if (uuid.UUID(pending_root["type_guid"]) != LINUX_FS_TYPE or
                pending_root["name"] != "GUIDEXOS PENDING ROOT" or
                pending_root["first_lba"] != 264192 or
                pending_root["last_lba"] != total_sectors - 34):
            raise CandidateInvalid("pending root partition type, start, capacity, or name is invalid")

        pending_root_offset = pending_root["first_lba"] * SECTOR_SIZE
        if _read_at(stream, pending_root_offset, SECTOR_SIZE) != bytes(SECTOR_SIZE):
            raise CandidateInvalid("pending root partition is unexpectedly formatted or populated")
        if _read_at(stream, (pending_root["last_lba"] - 1) * SECTOR_SIZE,
                    SECTOR_SIZE) != bytes(SECTOR_SIZE):
            raise CandidateInvalid("pending root partition tail contains unexpected data")

        fat = _Fat16Reader(stream, esp["first_lba"] * SECTOR_SIZE, esp["sector_count"])
        files = {}
        for disk_path, report_name in REQUIRED_FILES:
            content = fat.read_file(disk_path)
            files[report_name] = {"bytes": len(content), "sha256": hashlib.sha256(content).hexdigest()}
            if expected_files is not None:
                source = expected_files[report_name]
                if len(content) != source.stat().st_size:
                    raise CandidateInvalid(f"installed file length differs from source: {disk_path}")
                if hashlib.sha256(content).digest() != hashlib.sha256(source.read_bytes()).digest():
                    raise CandidateInvalid(f"installed file hash differs from source: {disk_path}")

        digest = hashlib.sha256()
        stream.seek(0)
        while True:
            block = stream.read(8 * 1024 * 1024)
            if not block:
                break
            digest.update(block)

    return {
        "image_path": str(image),
        "image_bytes": IMAGE_BYTES,
        "image_sha256": digest.hexdigest(),
        "gpt": {
            "primary_header_crc32": f"{primary['header_crc32']:08X}",
            "backup_header_crc32": f"{backup['header_crc32']:08X}",
            "partition_entries_crc32": f"{entries_crc:08X}",
            "disk_guid": primary["disk_guid"],
        },
        "partitions": [
            {**esp, "filesystem": "FAT16", "volume_label": fat.label},
            {**pending_root, "filesystem": "not formatted (kernel partition mount unsupported)"},
        ],
        "boot_files": files,
        "persistent_configuration": "not prepared; pending root is unformatted",
        "installation_complete": False,
        "guest_boot_verified": False,
    }
