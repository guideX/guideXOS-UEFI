"""Source-level regression checks for the Phase 22 inputs consumed by Phase 23."""

from __future__ import annotations

import unittest
from pathlib import Path


REPO = Path(__file__).resolve().parents[2]
BUILD_SCRIPT = REPO / "Tools" / "Phase22" / "build_guidexos_native_runtime.ps1"
PACK_SCRIPT = REPO / "Tools" / "Phase23" / "stage_guidexos_private_pack.ps1"


class Phase22PackInputTests(unittest.TestCase):
    def test_default_build_produces_all_phase23_pack_dependencies(self) -> None:
        build = BUILD_SCRIPT.read_text(encoding="utf-8")
        pack = PACK_SCRIPT.read_text(encoding="utf-8")

        self.assertIn("[string]$BuildTarget = 'Runtime.WorkstationGC bootstrapper Runtime.VxsortDisabled standalonegc-disabled zlibstatic.lib'", build)
        self.assertIn("--target ' + $BuildTarget + ' --config Release", build)
        self.assertIn("'Runtime.WorkstationGC.lib' = Join-Path $runtimeBuild", pack)
        self.assertIn("'Runtime.VxsortDisabled.lib' = Join-Path $runtimeBuild", pack)
        self.assertIn("'standalonegc-disabled.lib' = Join-Path $runtimeBuild", pack)
        self.assertIn("'zlibstatic.lib' = Join-Path $runtimeBuild", pack)
        self.assertIn("$runtimeObjects['bootstrapper.obj'] = $bootstrapObject.FullName", pack)

    def test_build_record_enumerates_compile_database_on_windows_powershell(self) -> None:
        build = BUILD_SCRIPT.read_text(encoding="utf-8")

        self.assertIn(
            "$entries = ConvertFrom-Json -InputObject (Get-Content -LiteralPath $compileCommands -Raw)",
            build,
        )
        self.assertNotIn(
            "$entries = @(Get-Content -LiteralPath $compileCommands -Raw | ConvertFrom-Json)",
            build,
        )


if __name__ == "__main__":
    unittest.main()
