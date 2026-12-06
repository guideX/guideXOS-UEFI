#!/usr/bin/env python3
"""Verify the ISO1 EFI executable, FAT32 boot image, and El Torito catalog."""

from __future__ import annotations

import argparse
import hashlib
import json
import struct
import sys
import time
from pathlib import Path


SECTOR = 2048
FAT_SECTOR = 512
FAT_MASK = 0x0FFFFFFF


def require(condition: bool, message: str) -> None:
    if not condition:
        raise ValueError(message)


def sha256(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest().upper()


def u16(data: bytes, offset: int) -> int:
    return struct.unpack_from("<H", data, offset)[0]


def u32(data: bytes, offset: int) -> int:
    return struct.unpack_from("<I", data, offset)[0]


def iso_directory(data: bytes, extent: int, size: int) -> list[dict[str, object]]:
    start = extent * SECTOR
    require(start + size <= len(data), "ISO directory extends beyond the image")
    payload = data[start : start + size]
    entries: list[dict[str, object]] = []
    offset = 0
    while offset < len(payload):
        length = payload[offset]
        if length == 0:
            offset = ((offset // SECTOR) + 1) * SECTOR
            continue
        require(offset + length <= len(payload), "truncated ISO directory record")
        record = payload[offset : offset + length]
        require(length >= 34, "invalid ISO directory record length")
        name_len = record[32]
        require(33 + name_len <= len(record), "truncated ISO file identifier")
        raw_name = record[33 : 33 + name_len]
        if raw_name not in (b"\x00", b"\x01"):
            name = raw_name.decode("ascii", "replace").split(";", 1)[0]
            if name.endswith("."):
                name = name[:-1]
            entries.append({
                "name": name.upper(),
                "directory": bool(record[25] & 0x02),
                "extent": u32(record, 2),
                "size": u32(record, 10),
            })
        offset += length
    return entries


def locate_iso_file(data: bytes, path: str) -> dict[str, object]:
    pvd = None
    for lba in range(16, 64):
        descriptor = data[lba * SECTOR : (lba + 1) * SECTOR]
        require(len(descriptor) == SECTOR, "ISO has no complete volume descriptor")
        require(descriptor[1:6] == b"CD001", "invalid ISO volume descriptor identifier")
        if descriptor[0] == 1:
            pvd = descriptor
            break
        if descriptor[0] == 255:
            break
    require(pvd is not None, "primary ISO9660 volume descriptor not found")
    root_record = pvd[156:190]
    require(len(root_record) == 34 and root_record[0] >= 34,
            "invalid ISO root directory record")
    current = {"extent": u32(root_record, 2), "size": u32(root_record, 10)}
    components = [component.upper() for component in path.strip("/").split("/")]
    for index, component in enumerate(components):
        entries = iso_directory(data, int(current["extent"]), int(current["size"]))
        found = next((entry for entry in entries if entry["name"] == component), None)
        require(found is not None, f"ISO path is missing: /{'/'.join(components[:index + 1])}")
        current = found
        if index != len(components) - 1:
            require(bool(current["directory"]), f"ISO path component is not a directory: {component}")
    require(not bool(current.get("directory")), f"ISO path is a directory: {path}")
    return current


def extract_iso_extent(data: bytes, extent: int, size: int) -> bytes:
    start = extent * SECTOR
    require(start + size <= len(data), "ISO file extent extends beyond the image")
    return data[start : start + size]


class FatVolume:
    def __init__(self, image: bytes):
        require(len(image) >= FAT_SECTOR, "FAT image is shorter than a boot sector")
        boot = image[:FAT_SECTOR]
        require(boot[510:512] == b"\x55\xAA", "FAT boot-sector signature is missing")
        self.image = image
        self.bytes_per_sector = u16(boot, 11)
        self.sectors_per_cluster = boot[13]
        self.reserved = u16(boot, 14)
        self.fat_count = boot[16]
        self.root_entries = u16(boot, 17)
        self.total_sectors = u16(boot, 19) or u32(boot, 32)
        self.fat_size = u16(boot, 22) or u32(boot, 36)
        fs_type16 = boot[54:62].decode("ascii", "replace").strip()
        fs_type32 = boot[82:90].decode("ascii", "replace").strip()
        require(self.bytes_per_sector == FAT_SECTOR, "FAT boot image is not 512-byte-sector FAT")
        require(self.sectors_per_cluster > 0 and
                self.sectors_per_cluster & (self.sectors_per_cluster - 1) == 0,
                "invalid FAT32 sectors-per-cluster value")
        require(self.fat_count >= 1 and self.fat_size > 0, "invalid FAT32 allocation tables")
        self.is_fat32 = (self.root_entries == 0 and u16(boot, 22) == 0 and
                         fs_type32 == "FAT32")
        self.is_fat16 = (self.root_entries > 0 and u16(boot, 22) > 0 and
                         fs_type16 == "FAT16")
        require(self.is_fat16 or self.is_fat32,
                "boot image is neither FAT16 nor FAT32")
        require(self.total_sectors * self.bytes_per_sector <= len(image),
                "FAT volume size exceeds the boot image")
        self.fat_offset = self.reserved * self.bytes_per_sector
        self.root_sectors = ((self.root_entries * 32 + self.bytes_per_sector - 1) //
                             self.bytes_per_sector)
        self.data_sector = self.reserved + self.fat_count * self.fat_size + self.root_sectors
        self.data_offset = self.data_sector * self.bytes_per_sector
        self.cluster_bytes = self.sectors_per_cluster * self.bytes_per_sector
        self.cluster_count = ((self.total_sectors - self.data_sector) //
                              self.sectors_per_cluster)
        if self.is_fat32:
            self.root_cluster = u32(boot, 44) & FAT_MASK
            self.label = boot[71:82].decode("ascii", "replace").strip()
            require(65525 <= self.cluster_count <= 0x0FFFFFF5,
                    f"FAT32 cluster count is outside range: {self.cluster_count}")
            require(2 <= self.root_cluster < self.cluster_count + 2,
                    "invalid FAT32 root cluster")
            self.eoc_min = 0x0FFFFFF8
            self.bad_cluster = 0x0FFFFFF7
            self.reserved_min = 0x0FFFFFF0
        else:
            self.root_cluster = 0
            self.label = boot[43:54].decode("ascii", "replace").strip()
            require(4085 <= self.cluster_count <= 65524,
                    f"FAT16 cluster count is outside range: {self.cluster_count}")
            self.eoc_min = 0xFFF8
            self.bad_cluster = 0xFFF7
            self.reserved_min = 0xFFF0

    def cluster_data(self, cluster: int) -> bytes:
        require(2 <= cluster < self.cluster_count + 2, f"invalid FAT32 cluster {cluster}")
        offset = self.data_offset + (cluster - 2) * self.cluster_bytes
        require(offset + self.cluster_bytes <= len(self.image), "FAT32 cluster is outside image")
        return self.image[offset : offset + self.cluster_bytes]

    def next_cluster(self, cluster: int) -> int:
        width = 4 if self.is_fat32 else 2
        offset = self.fat_offset + cluster * width
        require(offset + width <= len(self.image), "FAT entry lies outside allocation table")
        return ((u32(self.image, offset) & FAT_MASK) if self.is_fat32
                else u16(self.image, offset))

    def chain(self, first: int) -> list[int]:
        require(first >= 2, "file or directory has no starting cluster")
        result: list[int] = []
        seen: set[int] = set()
        cluster = first
        while cluster < self.eoc_min:
            require(cluster not in seen, "FAT cluster chain contains a loop")
            require(2 <= cluster < self.cluster_count + 2, "FAT cluster chain is out of range")
            seen.add(cluster)
            result.append(cluster)
            cluster = self.next_cluster(cluster)
            require(cluster != 0 and cluster != self.bad_cluster,
                    "FAT cluster chain contains a free or bad cluster")
            require(cluster < self.reserved_min or cluster >= self.eoc_min,
                    "FAT cluster chain contains a reserved marker")
            require(len(result) <= self.cluster_count, "FAT chain exceeds volume size")
        return result

    def directory_entries(self, first: int) -> list[dict[str, object]]:
        if self.is_fat16 and first == 0:
            start = (self.reserved + self.fat_count * self.fat_size) * self.bytes_per_sector
            data = self.image[start : start + self.root_entries * 32]
        else:
            data = b"".join(self.cluster_data(cluster) for cluster in self.chain(first))
        entries: list[dict[str, object]] = []
        for offset in range(0, len(data), 32):
            entry = data[offset : offset + 32]
            if len(entry) < 32 or entry[0] == 0:
                break
            if entry[0] == 0xE5 or entry[11] == 0x0F:
                continue
            high = u16(entry, 20)
            low = u16(entry, 26)
            entries.append({
                "name": entry[:11],
                "directory": bool(entry[11] & 0x10),
                "attributes": entry[11],
                "cluster": ((high << 16) | low) & FAT_MASK,
                "size": u32(entry, 28),
            })
        return entries

    def find(self, directory_cluster: int, short_name: bytes) -> dict[str, object]:
        found = next((entry for entry in self.directory_entries(directory_cluster)
                      if entry["name"] == short_name), None)
        require(found is not None, f"FAT path is missing: {short_name.decode('ascii')}")
        return found

    def read_file(self, entry: dict[str, object]) -> bytes:
        require(not bool(entry["directory"]), "expected a FAT file")
        size = int(entry["size"])
        clusters = self.chain(int(entry["cluster"]))
        data = b"".join(self.cluster_data(cluster) for cluster in clusters)
        require(size <= len(data), "FAT32 file size exceeds its cluster chain")
        return data[:size]


def fat_efi_file(image: bytes, short_name: bytes) -> tuple[bytes, dict[str, object]]:
    fat = FatVolume(image)
    root_cluster = fat.root_cluster
    efi_dir = fat.find(root_cluster, b"EFI        ")
    require(bool(efi_dir["directory"]), "EFI entry is not a directory")
    boot_dir = fat.find(int(efi_dir["cluster"]), b"BOOT       ")
    require(bool(boot_dir["directory"]), "EFI/BOOT entry is not a directory")
    efi_entry = fat.find(int(boot_dir["cluster"]), short_name)
    payload = fat.read_file(efi_entry)
    return payload, {
        "format": "FAT32" if fat.is_fat32 else "FAT16",
        "volume_label": fat.label,
        "bytes_per_sector": fat.bytes_per_sector,
        "sectors_per_cluster": fat.sectors_per_cluster,
        "cluster_count": fat.cluster_count,
        "volume_bytes": fat.total_sectors * fat.bytes_per_sector,
        "efi_path": "EFI/BOOT/" + short_name[:8].decode("ascii").rstrip() + "." +
                    short_name[8:].decode("ascii").rstrip(),
    }


def verify(args: argparse.Namespace) -> dict[str, object]:
    efi_bytes = args.efi.read_bytes()
    probe_bytes = args.probe_efi.read_bytes()
    expected_efi_hash = sha256(efi_bytes)
    expected_probe_hash = sha256(probe_bytes)

    verify_dir = Path(__file__).resolve().parents[1] / "XhciProbe"
    sys.path.insert(0, str(verify_dir))
    from verify_efi import verify as verify_efi  # noqa: E402

    pe = verify_efi(args.efi)
    probe_pe = verify_efi(args.probe_efi)
    require(pe["result"] == "PASS", "EFI structural validation did not pass")
    require(probe_pe["result"] == "PASS", "Probe EFI structural validation did not pass")

    staged_boot = args.boot_image.read_bytes()
    staged_payload, fat_info = fat_efi_file(staged_boot, b"BOOTX64 EFI")
    require(sha256(staged_payload) == expected_efi_hash,
            "FAT boot image BOOTX64.EFI does not match the verified launcher")
    staged_probe, _ = fat_efi_file(staged_boot, b"PROBE   EFI")
    require(sha256(staged_probe) == expected_probe_hash,
            "FAT boot image PROBE.EFI does not match the verified diagnostic")

    iso_bytes = args.iso.read_bytes()
    boot_record_lba = None
    for lba in range(16, 64):
        descriptor = iso_bytes[lba * SECTOR : (lba + 1) * SECTOR]
        require(len(descriptor) == SECTOR, "ISO has a truncated volume descriptor sequence")
        require(descriptor[1:6] == b"CD001", "ISO volume descriptor signature is invalid")
        if descriptor[0] == 0 and descriptor[7:30] == b"EL TORITO SPECIFICATION":
            boot_record_lba = u32(descriptor, 71)
            break
        if descriptor[0] == 255:
            break
    require(boot_record_lba is not None, "El Torito boot record is missing")
    catalog_start = int(boot_record_lba) * SECTOR
    catalog = iso_bytes[catalog_start : catalog_start + SECTOR]
    require(len(catalog) == SECTOR, "El Torito catalog is truncated")
    validation = catalog[:32]
    require(validation[0] == 1, "El Torito validation entry header is invalid")
    require(validation[1] == 0xEF, "El Torito catalog platform is not EFI (0xEF)")
    require(validation[30:32] == b"\x55\xAA", "El Torito catalog signature is invalid")
    require(sum(struct.unpack_from("<16H", validation, 0)) & 0xFFFF == 0,
            "El Torito validation checksum is invalid")
    initial = catalog[32:64]
    require(initial[0] == 0x88, "default El Torito entry is not bootable")
    require(initial[1] == 0x00, "EFI entry is not no-emulation media")
    load_count = u16(initial, 6)
    boot_image_lba = u32(initial, 8)
    require(load_count > 0, "El Torito EFI boot entry has an empty load size")

    embedded_entry = locate_iso_file(iso_bytes, "/BOOT/EFIBOOT.IMG")
    require(int(embedded_entry["extent"]) == boot_image_lba,
            "El Torito boot LBA does not point to the staged FAT image")
    embedded_boot = extract_iso_extent(
        iso_bytes, int(embedded_entry["extent"]), int(embedded_entry["size"]))
    embedded_payload, embedded_fat_info = fat_efi_file(embedded_boot, b"BOOTX64 EFI")
    embedded_probe, _ = fat_efi_file(embedded_boot, b"PROBE   EFI")
    require(sha256(embedded_boot) == sha256(staged_boot),
            "ISO embedded boot image differs from the verified staged image")
    require(sha256(embedded_payload) == expected_efi_hash,
            "ISO boot image does not contain the verified launcher")
    require(sha256(embedded_probe) == expected_probe_hash,
            "ISO boot image does not contain the verified diagnostic copy")

    usb_efi_path = args.usb_root / "EFI" / "BOOT" / "BOOTX64.EFI"
    require(usb_efi_path.is_file(), "USB package is missing EFI/BOOT/BOOTX64.EFI")
    usb_hash = sha256(usb_efi_path.read_bytes())
    require(usb_hash == expected_efi_hash, "USB package launcher hash does not match input")
    usb_probe_path = args.usb_root / "EFI" / "BOOT" / "PROBE.EFI"
    require(usb_probe_path.is_file(), "USB package is missing EFI/BOOT/PROBE.EFI")
    usb_probe_hash = sha256(usb_probe_path.read_bytes())
    require(usb_probe_hash == expected_probe_hash, "USB package diagnostic hash does not match input")

    system_area = iso_bytes[:16 * SECTOR]
    mbr_partition_table_empty = system_area[446:510] == bytes(64)
    gpt_header_present = system_area[SECTOR : SECTOR + 8] == b"EFI PART"
    hybrid_usb = not mbr_partition_table_empty or gpt_header_present

    return {
        "result": "PASS",
        "efi": pe,
        "probe_efi": probe_pe,
        "launcher_sha256": expected_efi_hash,
        "probe_sha256": expected_probe_hash,
        "efi_boot_image": {
            **fat_info,
            "bytes": len(staged_boot),
            "sha256": sha256(staged_boot),
            "launcher_sha256": sha256(staged_payload),
            "probe_sha256": sha256(staged_probe),
        },
        "iso": {
            "path": str(args.iso.resolve()),
            "bytes": len(iso_bytes),
            "sha256": sha256(iso_bytes),
            "el_torito_catalog_lba": int(boot_record_lba),
            "platform_id": "0xEF EFI",
            "bootable": True,
            "media_type": "no-emulation",
            "load_512_byte_sectors": load_count,
            "boot_image_lba": boot_image_lba,
            "embedded_launcher_sha256": sha256(embedded_payload),
            "embedded_probe_sha256": sha256(embedded_probe),
            "embedded_fat": embedded_fat_info,
            "hybrid_usb": hybrid_usb,
        },
        "usb_package": {
            "path": str(args.usb_root.resolve()),
            "launcher_sha256": usb_hash,
            "probe_sha256": usb_probe_hash,
            "layout": "EFI/BOOT/BOOTX64.EFI and PROBE.EFI on an already FAT32-formatted volume",
        },
    }


def normalize_fat_timestamps(image_path: Path, epoch: int) -> None:
    """Set FAT directory-entry timestamps to SOURCE_DATE_EPOCH for stable images."""
    image = bytearray(image_path.read_bytes())
    fat = FatVolume(image)
    tm = time.gmtime(epoch)
    year = min(max(tm.tm_year, 1980), 2107)
    dos_date = ((year - 1980) << 9) | (tm.tm_mon << 5) | tm.tm_mday
    dos_time = (tm.tm_hour << 11) | (tm.tm_min << 5) | (tm.tm_sec // 2)
    visited: set[int] = set()

    def walk(directory_cluster: int) -> None:
        for cluster in fat.chain(directory_cluster):
            if cluster in visited:
                continue
            visited.add(cluster)
            offset = fat.data_offset + (cluster - 2) * fat.cluster_bytes
            block = image[offset : offset + fat.cluster_bytes]
            for entry_offset in range(0, len(block), 32):
                entry = block[entry_offset : entry_offset + 32]
                if len(entry) < 32 or entry[0] == 0:
                    break
                if entry[0] == 0xE5 or entry[11] == 0x0F:
                    continue
                entry_offset_abs = offset + entry_offset
                image[entry_offset_abs + 13] = 0
                struct.pack_into("<H", image, entry_offset_abs + 14, dos_time)
                struct.pack_into("<H", image, entry_offset_abs + 16, dos_date)
                struct.pack_into("<H", image, entry_offset_abs + 18, dos_date)
                struct.pack_into("<H", image, entry_offset_abs + 22, dos_time)
                struct.pack_into("<H", image, entry_offset_abs + 24, dos_date)
                attributes = entry[11]
                if attributes & 0x10 and entry[:11] not in (b".          ", b"..         "):
                    child = ((u16(entry, 20) << 16) | u16(entry, 26)) & FAT_MASK
                    walk(child)

    if fat.is_fat16:
        root_start = (fat.reserved + fat.fat_count * fat.fat_size) * fat.bytes_per_sector
        root_data = image[root_start : root_start + fat.root_entries * 32]
        for entry_offset in range(0, len(root_data), 32):
            entry = root_data[entry_offset : entry_offset + 32]
            if len(entry) < 32 or entry[0] == 0:
                break
            if entry[0] == 0xE5 or entry[11] == 0x0F:
                continue
            absolute = root_start + entry_offset
            image[absolute + 13] = 0
            struct.pack_into("<H", image, absolute + 14, dos_time)
            struct.pack_into("<H", image, absolute + 16, dos_date)
            struct.pack_into("<H", image, absolute + 18, dos_date)
            struct.pack_into("<H", image, absolute + 22, dos_time)
            struct.pack_into("<H", image, absolute + 24, dos_date)
            if entry[11] & 0x10 and entry[:11] not in (b".          ", b"..         "):
                walk(((u16(entry, 20) << 16) | u16(entry, 26)) & FAT_MASK)
    else:
        walk(fat.root_cluster)
    image_path.write_bytes(image)


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--iso", type=Path, required=True)
    parser.add_argument("--boot-image", type=Path, required=True)
    parser.add_argument("--efi", type=Path, required=True)
    parser.add_argument("--probe-efi", type=Path, required=True)
    parser.add_argument("--usb-root", type=Path, required=True)
    args = parser.parse_args()
    try:
        print(json.dumps(verify(args), indent=2))
    except (OSError, ValueError, struct.error) as error:
        raise SystemExit(f"ISO1 verification failed: {error}") from error
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
