#!/usr/bin/env python3
"""Focused offline tests for the signed AMCONV3B candidate approval path."""

from __future__ import annotations

import base64
from contextlib import redirect_stdout
import io
import json
import shutil
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(Path(__file__).resolve().parent))
import validate_candidate_packages as trust  # noqa: E402


class CandidateApprovalTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.temp = tempfile.TemporaryDirectory(prefix="amconv3b-candidate-approval-")
        cls.work = Path(cls.temp.name)
        cls.root = cls.work / "package-root"
        cls.root.mkdir()
        source = REPO / "out" / "recovery2" / "packages"
        shutil.copy2(source / "kernel.elf", cls.root / "kernel.elf")
        for candidate in ("candidate-a", "candidate-b"):
            shutil.copytree(source / candidate / "ESP", cls.root / candidate / "ESP")
            audit_name = f"{candidate}-managed-artifacts.csv"
            shutil.copy2(source / audit_name, cls.root / audit_name)

        cls.key_id = "test-only-recovery4-key"
        cls.private_key = Ed25519PrivateKey.generate()
        public_key = cls.private_key.public_key().public_bytes(
            serialization.Encoding.Raw,
            serialization.PublicFormat.Raw,
        )
        cls.keyring_path = cls.work / "test-keyring.json"
        cls.keyring_path.write_text(
            json.dumps({
                "schema": trust.APPROVAL_KEYRING_SCHEMA,
                "keys": [{
                    "key_id": cls.key_id,
                    "public_key_base64": base64.b64encode(public_key).decode("ascii"),
                    "sha256": trust.hashlib.sha256(public_key).hexdigest().upper(),
                }],
            }, indent=2) + "\n",
            encoding="utf-8",
        )
        cls.approval_path = cls.work / "test-approval.json"
        cls.audit_a = cls.root / "candidate-a-managed-artifacts.csv"
        cls.audit_b = cls.root / "candidate-b-managed-artifacts.csv"
        cls.record = cls._make_record()
        cls._write_approval(cls.record)

    @classmethod
    def tearDownClass(cls) -> None:
        cls.temp.cleanup()

    @classmethod
    def _make_record(cls) -> dict[str, object]:
        audits: dict[str, dict[str, object]] = {}
        candidates: dict[str, dict[str, object]] = {}
        for name, audit_path in (("candidate-a", cls.audit_a), ("candidate-b", cls.audit_b)):
            esp_hash, _ = trust.tree_hash(cls.root / name / "ESP")
            audits[name] = {
                "csv_sha256": trust.sha256(audit_path),
                "row_count": 41,
                "descriptor_agreement": 41,
                "build_staging_agreement": 41,
                "ramdisk_staging_agreement": 41,
                "compiled_allowlist_agreement": 41,
            }
            candidates[name] = {
                "rdsk_version": 1 if name == "candidate-a" else 2,
                "loader_sha256": trust.sha256(
                    cls.root / name / "ESP" / "EFI" / "BOOT" / "BOOTX64.EFI"
                ),
                "kernel_sha256": trust.sha256(cls.root / "kernel.elf"),
                "rdsk_sha256": trust.sha256(cls.root / name / "ESP" / "ramdisk.img"),
                "esp_tree_sha256": esp_hash,
                "managed_audit_sha256": trust.sha256(audit_path),
            }
        evidence_paths = {
            "kernel_build_log": REPO / "out/recovery2/kernel-appruntime/build.log",
            "loader_build_log": REPO / "out/recovery2/bootloader/build.log",
            "converter": REPO / "Tools/pe_to_elf_v2.py",
        }
        return {
            "schema": trust.APPROVAL_RECORD_SCHEMA,
            "version": 1,
            "approval_id": "TEST-ONLY-AMCONV3B-APPROVAL",
            "status": "approved",
            "approved_at_utc": "2026-12-11T20:00:00Z",
            "approver_key_id": cls.key_id,
            "source": {"app_model_commit": "1939b316f54b2e9a2d038ad50b82444e6d5b9cce"},
            "runtime_provenance": {
                "kernel_nativeaot_packages": [
                    {
                        "id": "Microsoft.DotNet.ILCompiler",
                        "version": "7.0.0-alpha.1.22074.1",
                        "sha256": "D143C68E1600A53B4F4823A1BEBCA4A63859E6412CBCF8368C324B1610D10B54",
                    },
                    {
                        "id": "runtime.win-x64.Microsoft.DotNet.ILCompiler",
                        "version": "7.0.0-alpha.1.22074.1",
                        "sha256": "D6EC10854A9D8507B872F4A90EF0DC32CFE9507AA7E651BF453AF432B657AFB8",
                    },
                ],
                "managed_artifact_packages": [
                    {
                        "id": "Microsoft.DotNet.ILCompiler",
                        "version": "9.0.0",
                        "sha256": "57545AE891CBF760BFC0E34B0542C99FE03BB33B72CD8C701C70B23962B718E4",
                    },
                    {
                        "id": "runtime.guidexos-x64.Microsoft.DotNet.ILCompiler",
                        "version": "9.0.0",
                        "sha256": "FFA86177BFF33A3070A3C7C81F4BAD1EAE7AC9A1AB2918A5CE30A7750A7C4B5F",
                    },
                    {
                        "id": "runtime.win-x64.Microsoft.DotNet.ILCompiler",
                        "version": "9.0.0",
                        "sha256": "BD16433283A6A81EB2AB824ACD3468958AFCAA2D1D9E68BE6C6F845583981C18",
                    },
                ],
                "managed_artifact_source": {
                    "status": "verified",
                    "source_commit": "9d5a6a9aa463d6d10b0b0ba6d5982cc82f363dc3",
                    "expected_modified_files": 54,
                    "matched_modified_files": 54,
                    "mismatch": None,
                    "evidence_sha256": "B889C850116372680437EFA2E086A015FA7F3095CD8F3452451A5AE77430EAE3",
                },
            },
            "build": {
                "configuration": "Release/AppRuntime; Release x64 EFI loader; SkipISO=true",
                "toolchain": {
                    "dotnet_sdk": "10.0.401",
                    "visual_studio": "18.11.1",
                    "msvc_toolset": "14.51.36231",
                    "compiler": "19.51.36263.0",
                    "linker": "14.51.36263.0",
                    "nasm": "2.15.05",
                    "python": "3.12.14",
                },
                "evidence_sha256": {
                    name: trust.sha256(path) for name, path in evidence_paths.items()
                },
            },
            "managed_artifact_audit": audits,
            "candidates": candidates,
        }

    @classmethod
    def _write_approval(cls, record: dict[str, object]) -> None:
        signature = cls.private_key.sign(trust.canonical_json(record))
        envelope = {
            "schema": trust.APPROVAL_ENVELOPE_SCHEMA,
            "record": record,
            "signature": {
                "algorithm": "Ed25519",
                "key_id": cls.key_id,
                "value_base64": base64.b64encode(signature).decode("ascii"),
            },
        }
        cls.approval_path.write_text(
            json.dumps(envelope, indent=2) + "\n", encoding="utf-8"
        )

    def setUp(self) -> None:
        self._remove_manifests()

    def tearDown(self) -> None:
        self._remove_manifests()

    def _remove_manifests(self) -> None:
        for candidate in ("candidate-a", "candidate-b"):
            manifest = self.root / candidate / "package-manifest.json"
            if manifest.exists():
                manifest.unlink()

    def _validate(self, check_only: bool = False, approval: Path | None = None):
        with mock.patch.object(trust, "TRUSTED_APPROVAL_KEYS_PATH", self.keyring_path):
            return trust.validate_new_generation_packages(
                self.root,
                self.audit_a,
                self.audit_b,
                approval or self.approval_path,
                check_only,
            )

    def test_both_exact_candidates_pass_and_manifests_recheck(self) -> None:
        base_args = [
            "validate_candidate_packages.py",
            "--output-root", str(self.root),
            "--audit-a", str(self.audit_a),
            "--audit-b", str(self.audit_b),
            "--approval-file", str(self.approval_path),
        ]
        output = io.StringIO()
        with mock.patch.object(trust, "TRUSTED_APPROVAL_KEYS_PATH", self.keyring_path):
            with mock.patch.object(sys, "argv", base_args):
                with redirect_stdout(output):
                    self.assertEqual(trust.main(), 0)
            with mock.patch.object(sys, "argv", base_args + ["--check-only"]):
                with redirect_stdout(io.StringIO()):
                    self.assertEqual(trust.main(), 0)
        self.assertIn("candidate-a: PASS", output.getvalue())
        self.assertIn("candidate-b: PASS", output.getvalue())

    def test_empty_owner_keyring_fails_closed(self) -> None:
        empty = self.work / "empty-keyring.json"
        empty.write_text(json.dumps({"schema": trust.APPROVAL_KEYRING_SCHEMA, "keys": []}), encoding="utf-8")
        with mock.patch.object(trust, "TRUSTED_APPROVAL_KEYS_PATH", empty):
            with self.assertRaisesRegex(ValueError, "no owner-authorized"):
                trust.validate_new_generation_packages(
                    self.root, self.audit_a, self.audit_b, self.approval_path, False
                )

    def test_invalid_signature_is_rejected(self) -> None:
        envelope = json.loads(self.approval_path.read_text(encoding="utf-8"))
        envelope["signature"]["value_base64"] = base64.b64encode(bytes(64)).decode("ascii")
        invalid = self.work / "invalid-signature.json"
        invalid.write_text(json.dumps(envelope), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "signature verification failed"):
            self._validate(approval=invalid)

    def test_proposed_record_cannot_authorize_itself(self) -> None:
        proposal = dict(self.record)
        proposal["status"] = "proposed"
        self._write_approval(proposal)
        try:
            with self.assertRaisesRegex(ValueError, "is not approved"):
                self._validate()
        finally:
            self._write_approval(self.record)

    def test_unresolved_runtime_source_provenance_blocks_approval(self) -> None:
        blocked = dict(self.record)
        runtime = dict(self.record["runtime_provenance"])
        source = dict(runtime["managed_artifact_source"])
        source["status"] = "blocked"
        source["matched_modified_files"] = 53
        source["mismatch"] = {
            "path": "src/coreclr/nativeaot/Common/src/Internal/Runtime/CompilerHelpers/StartupCodeHelpers.cs",
            "expected_sha256": "2F344B56514381B52216611A2C955802EA48B5E4C66A9CF671C7EAFD6577324F",
            "actual_sha256": "FB29E5D225ACD2E7D0584FBA4C1CE67E553E9EDAE345DEFAA26747B2A925A9C3",
        }
        runtime["managed_artifact_source"] = source
        blocked["runtime_provenance"] = runtime
        self._write_approval(blocked)
        try:
            with self.assertRaisesRegex(ValueError, "runtime source provenance is unresolved"):
                self._validate()
        finally:
            self._write_approval(self.record)

    def test_corrupted_ramdisk_is_rejected(self) -> None:
        path = self.root / "candidate-a" / "ESP" / "ramdisk.img"
        with path.open("r+b") as stream:
            stream.seek(128)
            original = stream.read(1)
            stream.seek(128)
            stream.write(bytes((original[0] ^ 0x01,)))
        try:
            with self.assertRaisesRegex(ValueError, "RDSK image differs from signed"):
                self._validate()
        finally:
            source = REPO / "out/recovery2/packages/candidate-a/ESP/ramdisk.img"
            shutil.copy2(source, path)

    def test_substituted_kernel_is_not_authorized(self) -> None:
        paths = [self.root / "kernel.elf"] + [
            self.root / candidate / "ESP" / "kernel.elf"
            for candidate in ("candidate-a", "candidate-b")
        ]
        try:
            for path in paths:
                with path.open("r+b") as stream:
                    stream.seek(-1, 2)
                    value = stream.read(1)
                    stream.seek(-1, 2)
                    stream.write(bytes((value[0] ^ 1,)))
            with self.assertRaisesRegex(ValueError, "kernel differs from signed"):
                self._validate()
        finally:
            source = REPO / "out/recovery2/packages/kernel.elf"
            for path in paths:
                shutil.copy2(source, path)

    def test_loader_rebuild_is_not_authorized(self) -> None:
        path = self.root / "candidate-b" / "ESP" / "EFI" / "BOOT" / "BOOTX64.EFI"
        with path.open("r+b") as stream:
            stream.seek(-1, 2)
            original = stream.read(1)
            stream.seek(-1, 2)
            stream.write(bytes((original[0] ^ 0x01,)))
        try:
            with self.assertRaisesRegex(ValueError, "loader differs from signed"):
                self._validate()
        finally:
            source = REPO / "out/recovery2/packages/candidate-b/ESP/EFI/BOOT/BOOTX64.EFI"
            shutil.copy2(source, path)

    def test_approval_file_must_be_outside_package_root(self) -> None:
        embedded = self.root / "candidate-approval.json"
        shutil.copy2(self.approval_path, embedded)
        try:
            with self.assertRaisesRegex(ValueError, "stored outside"):
                self._validate(approval=embedded)
        finally:
            embedded.unlink(missing_ok=True)


if __name__ == "__main__":
    unittest.main()
