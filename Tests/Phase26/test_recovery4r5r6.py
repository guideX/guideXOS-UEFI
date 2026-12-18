import hashlib
import importlib.util
import json
import re
import struct
import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
TOOLS = ROOT / "Tools/Recovery4R5R6"
spec = importlib.util.spec_from_file_location("qualify_package", TOOLS / "qualify_package.py")
qualify = importlib.util.module_from_spec(spec)
sys.modules[spec.name] = qualify
spec.loader.exec_module(qualify)


class ExperimentalIdentityTests(unittest.TestCase):
    def test_final_image_and_descriptor_match_generated_identity(self):
        record = json.loads((TOOLS / "admission.json").read_text())
        image = (ROOT / record["sourceImage"]).read_bytes()
        descriptor = (ROOT / record["sourceDescriptor"]).read_bytes()
        self.assertEqual(hashlib.sha256(image).hexdigest().upper(), record["imageSha256"])
        self.assertEqual(hashlib.sha256(descriptor).hexdigest().upper(), record["descriptorSha256"])
        self.assertEqual(descriptor[84:116], hashlib.sha256(image).digest())
        source = (TOOLS / "ExperimentalResolverIdentity.g.cs").read_text()
        words = re.findall(r"Read\(hash, (\d+)\) == 0x([0-9A-F]+)U", source)
        self.assertEqual([int(i) for i, _ in words], list(range(0, 32, 4)))
        self.assertEqual(b"".join(struct.pack("<I", int(w, 16)) for _, w in words), hashlib.sha256(image).digest())
        values = re.search(r"byte\[\] expected = new byte\[\] \{(.*?)\}", source).group(1)
        self.assertEqual(bytes(int(x, 16) for x in re.findall(r"0x([0-9A-F]{2})", values)), hashlib.sha256(descriptor).digest())

    def test_substitutions_and_bad_headers_fail(self):
        for name in ("kernel.elf", "EFI/BOOT/BOOTX64.EFI", "ramdisk.img", "experimental-resolver.json"):
            with self.subTest(name=name), self.assertRaises(ValueError):
                qualify.check_files({name: "changed"}, {name: "expected"})
        with self.assertRaises(ValueError):
            qualify.validate_elf(b"invalid")
        with self.assertRaises(ValueError):
            qualify.validate_loader(b"invalid")


@unittest.skipUnless((ROOT / "out/recovery4r5r6/package-evidence.json").is_file(), "package not built")
class BuiltPackageTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        out = ROOT / "out/recovery4r5r6"
        cls.esp = out / "ESP"
        cls.record = json.loads((out / "package-evidence.json").read_text())
        cls.admission = json.loads((TOOLS / "admission.json").read_text())
        cls.entries = qualify.read_ramdisk(cls.esp / "ramdisk.img")
        cls.exe = cls.entries["Native/guideXOS.Phase26ManagedProof.exe"]
        cls.gxmi = cls.entries["Native/guideXOS.Phase26ManagedProof.gxmi"]

    def test_payload_substitutions(self):
        qualify.validate_payload(self.exe, self.gxmi, self.admission)
        altered = bytearray(self.exe)
        altered[-1] ^= 1
        with self.assertRaises(ValueError):
            qualify.validate_payload(altered, self.gxmi, self.admission)
        altered = bytearray(self.gxmi)
        altered[16] ^= 1
        with self.assertRaises(ValueError):
            qualify.validate_payload(self.exe, altered, self.admission)

    def test_package_substitutions(self):
        expected = self.record["espFiles"]
        for name in expected:
            with self.subTest(name=name):
                changed = dict(expected)
                data = (self.esp / name).read_bytes()
                changed[name] = qualify.sha(data[:-1] + bytes([data[-1] ^ 1]))
                with self.assertRaises(ValueError):
                    qualify.check_files(changed, expected)

    def test_managed_artifact_substitution(self):
        import managed_artifacts
        pins = managed_artifacts.read_generated_kernel_hashes(ROOT / "guideXOS/obj/ManagedArtifactIdentities.g.cs")
        payload = managed_artifacts.PAYLOADS[0]
        data = self.entries["Native/" + payload.basename + ".exe"]
        self.assertEqual(qualify.sha(data), pins[payload.proof_flags])
        self.assertNotEqual(qualify.sha(data + b"\0"), pins[payload.proof_flags])


if __name__ == "__main__":
    unittest.main()
