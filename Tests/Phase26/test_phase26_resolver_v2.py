import importlib.util
import subprocess
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[2]
TOOL = ROOT / "Tools" / "Phase26" / "replay_phase26_resolver_v2.py"
RUNTIME = ROOT / "out" / "rt"
INSTRUCTIONS = TOOL.with_name("phase26_resolver_v2.transform.json")
SPEC = importlib.util.spec_from_file_location("resolver_v2", TOOL)
resolver = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(resolver)


class Phase26ResolverV2Tests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.phase23 = resolver.git_source(RUNTIME)
        cls.instructions = INSTRUCTIONS.read_bytes()

    def test_pinned_source_replays_deterministically(self):
        first = resolver.apply_transform(self.phase23, self.instructions)
        second = resolver.apply_transform(self.phase23, self.instructions)
        self.assertEqual(first, second)
        resolver.validate_corrected_source(first.decode("utf-8"))

    def test_rejects_modified_source_input(self):
        altered = self.phase23.replace(b"TARGET_WINDOWS", b"TARGET_LINUX", 1)
        with self.assertRaisesRegex(resolver.ReplayError, "source hash mismatch"):
            resolver.apply_transform(altered, self.instructions)

    def test_rejects_modified_transform_instructions(self):
        altered = self.instructions.replace(b"255 bytes", b"256 bytes", 1)
        with self.assertRaisesRegex(resolver.ReplayError, "instructions hash mismatch"):
            resolver.apply_transform(self.phase23, altered)

    def test_rejects_missing_runtime_source(self):
        with self.assertRaises(subprocess.CalledProcessError):
            resolver.git_source(ROOT / "missing-runtime-source")


if __name__ == "__main__":
    unittest.main()
