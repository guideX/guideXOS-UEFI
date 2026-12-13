"""Source-level regression checks for the Phase 19 NativeAOT prerequisite."""

from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path


REPO = Path(__file__).resolve().parents[2]
BUILD_SCRIPT = REPO / "Tools" / "build_phase19_runtime_pack.ps1"
AUDIT_DIR = REPO / "Tools" / "Phase19"
IMPORT_LOCK = AUDIT_DIR / "stock-imports.lock.json"
KERNEL_PROJECT = REPO / "guideXOS" / "guideXOS.csproj"
sys.path.insert(0, str(AUDIT_DIR))
import phase19_runtime_audit  # noqa: E402


class Phase19NativeToolsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.source = BUILD_SCRIPT.read_text(encoding="utf-8")
        start = cls.source.index("if ($BuildBaseline -or -not (Test-Path -LiteralPath $stockManifest")
        end = cls.source.index("Require-File $stockManifest", start)
        cls.baseline_block = cls.source[start:end]

    def test_nativeaot_baseline_uses_visual_studio_environment(self) -> None:
        self.assertIn("$baselineBuildScript = Join-Path $root 'Tools\\build_managed_user_proof.ps1'", self.baseline_block)
        self.assertIn("Invoke-NativeTools $baselineBuildCommand", self.baseline_block)
        self.assertIn('call `"$vcvars`" && $command', self.source)

    def test_clean_checkout_publish_can_restore_assets(self) -> None:
        self.assertIn("$baselineBuildCommand = \"powershell.exe -ExecutionPolicy Bypass -File `\"$baselineBuildScript`\"\"", self.baseline_block)
        self.assertNotIn("-NoRestore", self.baseline_block)

    def test_same_count_import_replacement_fails_with_both_identities(self) -> None:
        lock = json.loads(IMPORT_LOCK.read_text(encoding="utf-8"))
        expected = [
            {"dll": item["dll"].casefold(), "name": item["name"]}
            for item in lock["imports"]
        ]
        actual = [dict(item) for item in expected]
        replaced = actual[-1]
        removed = (replaced["dll"], replaced["name"])
        replaced["name"] = "R17UnexpectedImport"
        added = (replaced["dll"], replaced["name"])
        actual_imports = [{"dll": item["dll"], "names": [item["name"]]} for item in actual]
        expected_imports = [{"dll": item["dll"], "names": [item["name"]]} for item in expected]
        actual_identities, actual_duplicates = phase19_runtime_audit.canonical_import_identities(actual_imports)
        expected_identities, expected_duplicates = phase19_runtime_audit.canonical_import_identities(expected_imports)

        self.assertEqual(len(actual), len(expected))
        self.assertFalse(actual_duplicates)
        self.assertFalse(expected_duplicates)
        with self.assertRaisesRegex(ValueError, "Stock import identity set changed") as raised:
            phase19_runtime_audit.require_import_identity_match(actual_identities, expected_identities)
        self.assertIn(f"{added[0]}!{added[1]}", str(raised.exception))
        self.assertIn(f"{removed[0]}!{removed[1]}", str(raised.exception))

    def test_import_identity_normalizes_only_dll_case_and_keeps_ordinals(self) -> None:
        expected_imports = [{"dll": "kernel32.dll", "names": ["CreateThread", "ordinal:42"]}]
        actual_imports = [{"dll": "KERNEL32.DLL", "names": ["createthread", "ordinal:42"]}]
        expected, _ = phase19_runtime_audit.canonical_import_identities(expected_imports)
        actual, _ = phase19_runtime_audit.canonical_import_identities(actual_imports)

        self.assertEqual(expected, {("kernel32.dll", "CreateThread"), ("kernel32.dll", "ordinal:42")})
        with self.assertRaisesRegex(ValueError, "Stock import identity set changed"):
            phase19_runtime_audit.require_import_identity_match(actual, expected)
        with self.assertRaisesRegex(ValueError, "malformed symbol"):
            phase19_runtime_audit.canonical_import_identities(
                [{"dll": "KERNEL32.DLL", "names": ["CreateThread "]}]
            )

    def test_production_kernel_link_does_not_accept_unresolved_symbols(self) -> None:
        project = KERNEL_PROJECT.read_text(encoding="utf-8")
        self.assertNotIn("/FORCE:UNRESOLVED", project.upper())

    def test_phase19_baseline_uses_locked_native_toolchain(self) -> None:
        lock = json.loads((AUDIT_DIR / "runtime-pack.lock.json").read_text(encoding="utf-8"))
        self.assertEqual(lock["nativeToolchain"]["msvcToolsVersion"], "14.52.37025")
        self.assertEqual(lock["nativeToolchain"]["windowsSdkVersion"], "10.0.26100.0")
        hashes = [item["sha256"] for item in lock["nativeToolchain"]["lockedFiles"]]
        self.assertTrue(all(len(value) == 64 and all(char in "0123456789ABCDEF" for char in value) for value in hashes))
        lib_hash = next(
            item["sha256"]
            for item in lock["nativeToolchain"]["lockedFiles"]
            if item["relativePath"] == "bin/Hostx64/x64/lib.exe"
        )
        self.assertEqual(lib_hash, "C691EBED32B6A69B0EEED3138CA3CCBCEB43DAEABC951E249FB075EBAB463ACF")
        self.assertIn("Get-PinnedNativeToolchain $lock.nativeToolchain", self.source)
        self.assertIn("--stock-import-lock", self.source)

    def test_sdk_probe_uses_the_directory_with_pinned_global_json(self) -> None:
        self.assertIn("$proofProjectRoot = Join-Path $root 'UserManagedProof'", self.source)
        self.assertIn("Push-Location $proofProjectRoot", self.source)
        self.assertIn("Unable to resolve the SDK pinned by UserManagedProof/global.json", self.source)
        lock = json.loads((AUDIT_DIR / "runtime-pack.lock.json").read_text(encoding="utf-8"))
        self.assertEqual(lock["sdk"]["version"], "10.0.401")
        self.assertEqual(len(lock["sdk"]["archive"]["sha512"]), 128)
        self.assertEqual(lock["sdk"]["archive"]["url"].split("/")[-1], "dotnet-sdk-10.0.401-win-x64.zip")


if __name__ == "__main__":
    unittest.main()
