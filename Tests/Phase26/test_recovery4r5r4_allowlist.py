"""Check the existing 41-entry generator; it does not govern Phase 26."""
import importlib.util
from pathlib import Path
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[2]
spec = importlib.util.spec_from_file_location("managed_artifacts", ROOT / "Tools/ManagedArtifacts/managed_artifacts.py")
tool = importlib.util.module_from_spec(spec)
import sys
sys.modules[spec.name] = tool
spec.loader.exec_module(tool)
BASE = ROOT / "out/recovery4r5r4"


class GeneratedAllowlistTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        BASE.mkdir(parents=True, exist_ok=True)
        cls.temp = tempfile.TemporaryDirectory(prefix="allowlist-test-", dir=BASE)
        cls.out = Path(cls.temp.name)
        cls.original = ROOT / "guideXOS/obj/ManagedArtifactIdentities.g.cs"
        cls.accepted = tool.read_generated_kernel_hashes(cls.original)

    @classmethod
    def tearDownClass(cls):
        cls.temp.cleanup()

    def test_generator_roundtrip_against_existing_inputs(self):
        rows = [{"raw_sha256": self.accepted[p.proof_flags]} for p in tool.PAYLOADS]
        output = self.out / "regenerated.cs"
        tool.emit_csharp(rows, output)
        self.assertEqual(tool.read_generated_kernel_hashes(output), self.accepted)
        self.assertEqual(output.read_bytes(), self.original.read_bytes())

    def test_rejects_wrong_compiled_word(self):
        text = self.original.read_text(encoding="utf-8")
        self.assertIn("0x7A31B393U", text)
        output = self.out / "altered.cs"
        output.write_text(text.replace("0x7A31B393U", "0x7A31B392U", 1), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "comment/code mismatch"):
            tool.read_generated_kernel_hashes(output)

    def test_rejects_missing_identity(self):
        text = self.original.read_text(encoding="utf-8")
        self.assertIn("// Phase29 success:", text)
        output = self.out / "missing.cs"
        output.write_text(text.replace("// Phase29 success:", "// removed:", 1), encoding="utf-8")
        with self.assertRaisesRegex(ValueError, "variants"):
            tool.read_generated_kernel_hashes(output)


if __name__ == "__main__":
    unittest.main()
