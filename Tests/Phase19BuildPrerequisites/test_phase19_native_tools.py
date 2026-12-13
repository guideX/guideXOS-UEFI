"""Source-level regression checks for the Phase 19 NativeAOT prerequisite."""

from __future__ import annotations

import unittest
from pathlib import Path


REPO = Path(__file__).resolve().parents[2]
BUILD_SCRIPT = REPO / "Tools" / "build_phase19_runtime_pack.ps1"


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


if __name__ == "__main__":
    unittest.main()
