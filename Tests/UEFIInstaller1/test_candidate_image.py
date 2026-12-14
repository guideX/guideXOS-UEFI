from __future__ import annotations

import json
import os
import struct
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock


REPOSITORY = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPOSITORY / "Tools" / "UEFIInstaller1"))

import create_candidate  # noqa: E402
import inspect_candidate  # noqa: E402


ARTIFACTS = Path(r"D:\dev\UEFI_INSTALLER1_ARTIFACTS")


def _fake_esp(path: Path) -> Path:
    (path / "EFI" / "BOOT").mkdir(parents=True)
    loader = bytearray(256)
    loader[:2] = b"MZ"
    struct.pack_into("<I", loader, 0x3C, 0x80)
    loader[0x80:0x84] = b"PE\0\0"
    struct.pack_into("<H", loader, 0x84, 0x8664)
    struct.pack_into("<H", loader, 0x98, 0x20B)
    (path / "EFI" / "BOOT" / "BOOTX64.EFI").write_bytes(loader)

    kernel = bytearray(4096)
    kernel[:4] = b"\x7fELF"
    kernel[4] = 2
    kernel[5] = 1
    struct.pack_into("<H", kernel, 18, 62)
    (path / "kernel.elf").write_bytes(kernel)
    (path / "ramdisk.img").write_bytes(b"RDSK" + bytes(8192))
    return path


class CandidateImageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not ARTIFACTS.is_absolute() or ARTIFACTS.name != "UEFI_INSTALLER1_ARTIFACTS":
            raise RuntimeError("tests require the isolated installer artifact root")
        if not ARTIFACTS.is_dir() or ARTIFACTS.is_symlink():
            raise RuntimeError("installer artifact root is missing or aliased")
        cls._temp = tempfile.TemporaryDirectory(prefix="UEFI_INSTALLER1_TEST_",
                                                 dir=ARTIFACTS)
        cls.test_area = Path(cls._temp.name)
        cls.root = cls.test_area / "UEFI_INSTALLER1_ARTIFACTS"
        cls.root.mkdir()
        cls.esp = _fake_esp(cls.test_area / "authentic-esp-fixture")
        cls.expected = {
            "kernel.elf": cls.esp / "kernel.elf",
            "ramdisk.img": cls.esp / "ramdisk.img",
            "bootx64.efi": cls.esp / "EFI" / "BOOT" / "BOOTX64.EFI",
        }
        cls.report = create_candidate.create_candidate(cls.esp, cls.root)
        cls.image = cls.root / create_candidate.IMAGE_NAME

    @classmethod
    def tearDownClass(cls):
        cls._temp.cleanup()

    def test_gpt_primary_backup_entries_and_crcs_are_valid(self):
        report = inspect_candidate.inspect_candidate(self.image, self.root, self.expected)
        self.assertEqual(report["gpt"]["disk_guid"], self.report["gpt"]["disk_guid"])
        self.assertEqual(report["partitions"][0]["type_guid"], str(inspect_candidate.ESP_TYPE))
        self.assertEqual(report["partitions"][0]["first_lba"], 2048)
        self.assertEqual(report["partitions"][0]["sector_count"] * 512,
                         inspect_candidate.ESP_BYTES)
        self.assertEqual(report["partitions"][1]["first_lba"], 264192)
        self.assertEqual(report["partitions"][1]["last_lba"],
                         inspect_candidate.IMAGE_BYTES // 512 - 34)

    def test_gpt_header_crc_corruption_is_rejected(self):
        with self.image.open("r+b") as stream:
            stream.seek(512)
            original = stream.read(512)
            try:
                stream.seek(512 + 24)
                value = stream.read(1)
                stream.seek(512 + 24)
                stream.write(bytes([value[0] ^ 1]))
                stream.flush()
                with self.assertRaisesRegex(inspect_candidate.CandidateInvalid, "header CRC"):
                    inspect_candidate.inspect_candidate(self.image, self.root)
            finally:
                stream.seek(512)
                stream.write(original)
                stream.flush()

    def test_esp_is_initialized_as_fat16_and_has_required_loader_path(self):
        report = inspect_candidate.inspect_candidate(self.image, self.root, self.expected)
        self.assertEqual(report["partitions"][0]["filesystem"], "FAT16")
        self.assertEqual(report["partitions"][0]["volume_label"], "GXOSUEFI1")
        self.assertEqual(set(report["boot_files"]), {"kernel.elf", "ramdisk.img", "bootx64.efi"})
        for name, source in self.expected.items():
            self.assertEqual(report["boot_files"][name]["bytes"], source.stat().st_size)

    def test_persistent_config_is_not_claimed_or_written(self):
        with self.image.open("rb") as stream:
            esp = inspect_candidate._Fat16Reader(stream, 2048 * 512, 128 * 1024 * 1024 // 512)
            with self.assertRaises(FileNotFoundError):
                esp.read_file("etc/guidexos/config.ini")
        self.assertFalse(self.report["installation_complete"])
        self.assertIn("unformatted", self.report["persistent_configuration"])
        self.assertEqual(self.report["partitions"][1]["filesystem"],
                         "not formatted (kernel partition mount unsupported)")

    def test_capacity_plan_rejects_underflow_and_small_disks(self):
        with self.assertRaises(inspect_candidate.CandidateInvalid):
            create_candidate.plan_layout(0)
        with self.assertRaises(inspect_candidate.CandidateInvalid):
            create_candidate.plan_layout(262144)
        layout = create_candidate.plan_layout(inspect_candidate.IMAGE_BYTES // 512)
        self.assertEqual(layout["esp_first_lba"] % 2048, 0)
        self.assertEqual(layout["pending_root_first_lba"] % 2048, 0)
        self.assertLess(layout["pending_root_last_lba"], layout["total_sectors"])

    def test_only_designated_new_file_path_is_accepted(self):
        with self.assertRaises(FileExistsError):
            create_candidate._designated_output(self.root)
        with self.assertRaises(inspect_candidate.CandidateInvalid):
            create_candidate._designated_output(self.root, self.test_area / create_candidate.IMAGE_NAME)
        with self.assertRaises(inspect_candidate.CandidateInvalid):
            create_candidate._designated_output(self.root, self.root / "other.img")
        self.assertFalse((self.test_area / create_candidate.IMAGE_NAME).exists())

    def test_missing_required_asset_fails_before_any_image_is_created(self):
        incomplete = self.test_area / "incomplete-esp"
        _fake_esp(incomplete)
        (incomplete / "ramdisk.img").unlink()
        missing_root = self.test_area / "missing-asset-area" / "UEFI_INSTALLER1_ARTIFACTS"
        missing_root.mkdir(parents=True)
        output = missing_root / create_candidate.IMAGE_NAME
        with self.assertRaises(FileNotFoundError):
            create_candidate.create_candidate(incomplete, missing_root)
        self.assertFalse(output.exists())
        self.assertFalse(output.with_suffix(".manifest.json").exists())

    def test_target_capacity_and_partial_layout_boundaries(self):
        layout = create_candidate.plan_layout(inspect_candidate.IMAGE_BYTES // 512)
        self.assertLess(layout["esp_last_lba"], layout["pending_root_first_lba"])
        self.assertLessEqual(layout["pending_root_last_lba"], layout["last_usable_lba"])
        self.assertGreaterEqual(layout["pending_root_first_lba"], layout["first_usable_lba"])

    def test_image_verification_is_idempotent_and_read_only(self):
        before = (self.image.stat().st_size, self.image.stat().st_mtime_ns,
                  self.image.stat().st_ctime_ns)
        first = inspect_candidate.inspect_candidate(self.image, self.root, self.expected)
        second = inspect_candidate.inspect_candidate(self.image, self.root, self.expected)
        after = (self.image.stat().st_size, self.image.stat().st_mtime_ns,
                 self.image.stat().st_ctime_ns)
        self.assertEqual(first, second)
        self.assertEqual(before, after)

    def _failure_case(self, patch_target: str, error: BaseException, patch_fat: bool = False):
        failure_area = Path(tempfile.mkdtemp(prefix="failure-", dir=self.test_area))
        failure_root = failure_area / "UEFI_INSTALLER1_ARTIFACTS"
        failure_root.mkdir(parents=True)
        if patch_fat:
            def fake_fat_builder(_esp, image, _label):
                with image.open("wb") as stream:
                    stream.truncate(inspect_candidate.ESP_BYTES)
            module = type("ReleaseModule", (), {"create_fat16_image": staticmethod(fake_fat_builder)})
            release_patch = mock.patch.object(create_candidate, "_release_iso_module", return_value=module)
        else:
            release_patch = mock.patch.object(create_candidate, "_release_iso_module",
                                              return_value=create_candidate._release_iso_module())
        output = failure_root / create_candidate.IMAGE_NAME
        if patch_target == "_write_at":
            target, target_name = create_candidate, "_write_at"
        elif patch_target == "os.fsync":
            target, target_name = create_candidate.os, "fsync"
        else:
            raise AssertionError("unsupported injected failure target")
        with release_patch, mock.patch.object(target, target_name, side_effect=error):
            with self.assertRaises(type(error)):
                create_candidate.create_candidate(self.esp, failure_root)
        self.assertTrue(output.is_file())
        self.assertFalse(output.with_suffix(".manifest.json").exists())
        failure = json.loads(output.with_suffix(".invalid.json").read_text(encoding="utf-8"))
        self.assertFalse(failure["candidate_valid"])
        self.assertFalse(failure["installation_complete"])
        return output

    def test_write_failure_propagates_and_partial_image_is_marked_invalid(self):
        output = self._failure_case("_write_at", OSError("injected raw image write failure"), True)
        self.assertEqual(json.loads(output.with_suffix(".invalid.json").read_text())
                         ["error_type"], "OSError")

    def test_storage_sync_failure_propagates_and_never_writes_success_manifest(self):
        self._failure_case("os.fsync", OSError("injected image sync failure"), True)

    def test_interrupted_partial_image_is_marked_invalid(self):
        self._failure_case("_write_at", KeyboardInterrupt("injected interruption"), True)


if __name__ == "__main__":
    unittest.main(verbosity=2)
