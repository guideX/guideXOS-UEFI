import copy
import sys
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[2] / "Tools/Recovery4R5R5"))
from qualification_contract import EVENTS, validate_trace, verify_identity

ROOT = Path(__file__).resolve().parents[2]


class QualificationTests(unittest.TestCase):
    def test_retained_identity(self):
        self.assertEqual(verify_identity(ROOT)["flags"], 31)

    def test_trace_contract(self):
        record = verify_identity(ROOT)
        trace = dict(diagnostic="experimental-resolver-v1", imageSha256=record["imageSha256"],
                     launches=1, returnCode=0, exitCode=0, events=list(EVENTS))
        self.assertTrue(validate_trace(trace, record))
        for changes in (dict(events=[]), dict(events=list(EVENTS[:-1])),
                        dict(diagnostic="phase26"), dict(imageSha256="0"*64),
                        dict(launches=2), dict(timeout=True), dict(fault=True),
                        dict(exitCode=42), dict(returnCode=1)):
            with self.subTest(changes=changes), self.assertRaises(ValueError):
                validate_trace(dict(trace, **changes), record)


if __name__ == "__main__":
    unittest.main()
